"""Bộ lọc không gian 3 màng cứng cho tọa độ BĐS TP.HCM (phía DA, chỉ gắn cờ, không sửa bảng gốc DE).

Kế thừa phương pháp luận lọc không gian từ `phantichbds` (Attic OSM 2024-12-01 + mạng lưới đường OSM):
- Màng 1: Khoảng cách từ ghim tới đường gấp khúc OSM trùng tên `d(Pin, Polyline)`
          (Mặt tiền <= 80 m; Hẻm <= 1 xẹt <= 250 m; Hẻm >= 2 xẹt <= 400 m; Chung cư <= 250 m).
- Màng 2: Point-in-Polygon trong đa giác 273 Phường/Xã hoặc 22 Quận/Huyện cũ (Attic 2024-12-01)
          cộng dung sai biên 50 m (dự phòng cấp Quận nếu phường cũ đã sáp nhập trước 2024-12-01).
- Màng 3: Khử ghim làm tròn thô (`max_dec <= 4`) và ghim trùng khít tọa độ với tin khác địa chỉ.

Đọc 2 file đã parse cục bộ (`hcmc_admin_verified.json`, `roads_named.json`) thông qua biến
môi trường `OSM_SNAPSHOT_DIR` trong `.env`.
"""

from __future__ import annotations

import json
import math
import os
import re
import unicodedata
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.analysis.utils.cleaning import extract_district
from src.analysis.utils.db import load_db_env

WGS84_A = 6378137.0
WGS84_E2 = 0.00669437999014

# Ánh xạ tên Quận/TP giữa chuẩn DA/amenities (`TP Thủ Đức`) và chuẩn OSM (`Thành phố Thủ Đức`)
_DA_TO_OSM_DISTRICT = {
    "TP Thủ Đức": "Thành phố Thủ Đức",
}
_OSM_TO_DA_DISTRICT = {v: k for k, v in _DA_TO_OSM_DISTRICT.items()}

_STREET_SYNONYMS: dict[str, list[str]] = {
    "3 thang 2": ["3 thang 2", "3/2", "ba thang hai"],
    "3/2": ["3 thang 2", "3/2", "ba thang hai"],
    "ba thang hai": ["3 thang 2", "3/2", "ba thang hai"],
    "30 thang 4": ["30 thang 4", "30/4", "ba muoi thang tu"],
    "30/4": ["30 thang 4", "30/4", "ba muoi thang tu"],
    "2 thang 9": ["2 thang 9", "2/9", "hai thang chin"],
    "2/9": ["2 thang 9", "2/9", "hai thang chin"],
    "19 thang 5": ["19 thang 5", "19/5"],
    "19/5": ["19 thang 5", "19/5"],
    "cmt8": ["cach mang thang 8", "cach mang thang tam", "cmt8"],
    "cach mang thang 8": ["cach mang thang 8", "cach mang thang tam", "cmt8"],
    "cach mang thang tam": ["cach mang thang 8", "cach mang thang tam", "cmt8"],
    "xvnt": ["xo viet nghe tinh", "xvnt"],
    "xo viet nghe tinh": ["xo viet nghe tinh", "xvnt"],
}


def strip_vn_accents(s: str | None) -> str:
    if not s:
        return ""
    text = str(s).replace("\xa0", " ").strip()
    text = text.replace("đ", "d").replace("Đ", "D")
    text = unicodedata.normalize("NFD", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    text = re.sub(r"\s+", " ", text.lower()).strip()
    return text


def meters_per_deg(lat_deg: float) -> tuple[float, float]:
    lat_rad = math.radians(lat_deg)
    sin_lat = math.sin(lat_rad)
    cos_lat = math.cos(lat_rad)
    denom = 1.0 - WGS84_E2 * sin_lat * sin_lat
    m_lat = (math.pi / 180.0) * WGS84_A * (1.0 - WGS84_E2) / (denom ** 1.5)
    m_lon = (math.pi / 180.0) * WGS84_A * cos_lat / math.sqrt(denom)
    return float(m_lon), float(m_lat)


def point_to_polyline_m(lon: float, lat: float, pts: np.ndarray) -> float:
    """Khoảng cách nhỏ nhất (mét) từ điểm (lon, lat) đến đường gấp khúc `pts` shape (N, 2)."""
    m_lon, m_lat = meters_per_deg(lat)
    dx = (pts[:, 0] - lon) * m_lon
    dy = (pts[:, 1] - lat) * m_lat
    if pts.shape[0] == 1:
        return float(math.hypot(dx[0], dy[0]))
    ax = dx[:-1]
    ay = dy[:-1]
    vx = dx[1:] - ax
    vy = dy[1:] - ay
    len2 = vx * vx + vy * vy
    safe_len2 = np.where(len2 > 0.0, len2, 1.0)
    t = -(ax * vx + ay * vy) / safe_len2
    t = np.where(len2 > 0.0, np.clip(t, 0.0, 1.0), 0.0)
    px = ax + t * vx
    py = ay + t * vy
    dist2 = px * px + py * py
    return float(math.sqrt(max(0.0, float(np.min(dist2)))))


def point_in_ring(lon: float, lat: float, ring: np.ndarray) -> bool:
    """Kiểm tra điểm nằm trong vòng đa giác khép kín (ray-casting vectorized)."""
    x1 = ring[:-1, 0]
    y1 = ring[:-1, 1]
    x2 = ring[1:, 0]
    y2 = ring[1:, 1]
    cond = (y1 > lat) != (y2 > lat)
    if not np.any(cond):
        return False
    x1c, y1c, x2c, y2c = x1[cond], y1[cond], x2[cond], y2[cond]
    x_int = x1c + (lat - y1c) * (x2c - x1c) / (y2c - y1c)
    return bool(np.sum(lon < x_int) % 2 == 1)


def point_in_multipolygon_with_margin(
    lon: float,
    lat: float,
    polygons: list[dict[str, Any]],
    tol_m: float = 50.0,
) -> tuple[str, float | None]:
    """Kiểm tra (lon, lat) nằm trong multipolygon hoặc trong dung sai biên `tol_m` (m)."""
    if not polygons:
        return "outside", None

    for poly in polygons:
        bb = poly["bbox"]
        if not (bb[0] <= lon <= bb[2] and bb[1] <= lat <= bb[3]):
            continue
        if point_in_ring(lon, lat, poly["outer_arr"]):
            in_hole = any(point_in_ring(lon, lat, ir) for ir in poly["inner_arrs"])
            if not in_hole:
                return "inside", 0.0

    # Nếu không nằm trong lõi, tính khoảng cách tới ranh giới gần nhất
    min_dist: float | None = None
    for poly in polygons:
        d = point_to_polyline_m(lon, lat, poly["outer_arr"])
        if min_dist is None or d < min_dist:
            min_dist = d
        for ir in poly["inner_arrs"]:
            d_in = point_to_polyline_m(lon, lat, ir)
            if d_in < min_dist:
                min_dist = d_in

    if min_dist is not None and min_dist <= tol_m:
        return "within_margin", float(min_dist)
    return "outside", float(min_dist) if min_dist is not None else None


def normalize_ward_name(s: str | None) -> str:
    text = strip_vn_accents(s)
    if not text:
        return ""
    text = re.sub(r"[.,]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s+(ward|commune|township|town)$", "", text).strip()
    text = re.sub(r"^(phuong|xa|thi tran|p|x|tt)\s+", "", text).strip()
    m_p = re.match(r"^p0*(\d+)$", text)
    if m_p:
        return str(int(m_p.group(1)))
    if re.fullmatch(r"0*\d+", text):
        return str(int(text))
    return text


def expand_street_keys(s: str | None) -> list[str]:
    norm = strip_vn_accents(s)
    if not norm:
        return []
    norm = re.sub(r"\([^)]*\)", " ", norm)
    norm = re.sub(r"\s*[-–—]\s*", " ", norm)
    norm = re.sub(r"\s*/\s*", "/", norm)
    norm = re.sub(r"^[.,:;]+|[.,:;]+$", "", norm).strip()
    norm = re.sub(r"\s+", " ", norm)

    keys: list[str] = []

    def add(k: str) -> None:
        k = re.sub(r"\s+", " ", k).strip()
        if k and k not in keys:
            keys.append(k)

    add(norm)
    stripped = re.sub(r"^(duong|pho|dai lo|xa lo|tinh lo|quoc lo)\s+", "", norm).strip()
    if stripped != norm:
        add(stripped)
    stripped_d = re.sub(r"^(duong|pho|dai lo|xa lo)\s+", "", norm).strip()
    add(stripped_d)

    # Quốc lộ / Tỉnh lộ viết tắt
    for pat, repl_fn in [
        (r"^ql\s*([0-9]+[a-z]?)$", lambda m: [f"quoc lo {m.group(1)}", f"ql {m.group(1)}", f"ql{m.group(1)}"]),
        (r"^quoc lo\s*([0-9]+[a-z]?)$", lambda m: [f"ql {m.group(1)}", f"ql{m.group(1)}"]),
        (r"^(?:tl|dt)\s*([0-9]+[a-z]?)$", lambda m: [f"tinh lo {m.group(1)}", f"tl {m.group(1)}", f"dt {m.group(1)}"]),
        (r"^tinh lo\s*([0-9]+[a-z]?)$", lambda m: [f"tl {m.group(1)}", f"dt {m.group(1)}"]),
    ]:
        m = re.match(pat, stripped_d)
        if m:
            for v in repl_fn(m):
                add(v)

    # Đường đánh số: Đường số 1, Đường 01, Số 1
    m_num = re.match(r"^(?:so\s+)?0*(\d+(?:[a-z]\d*)?)$", stripped_d)
    if m_num:
        code = m_num.group(1)
        for v in (f"so {code}", code, f"duong so {code}", f"duong {code}"):
            add(v)

    m_num_ctx = re.match(r"^(?:so\s+)?0*(\d+[a-z]?)\s+(.+)$", stripped_d)
    if m_num_ctx and not stripped_d.startswith(("3 thang ", "30 thang ", "2 thang ", "19 thang ", "3/2", "30/4", "2/9", "19/5")):
        num_part, rest_part = m_num_ctx.group(1), m_num_ctx.group(2)
        if not rest_part.startswith(("thang ", "/")):
            add(f"so {num_part} {rest_part}")
            add(f"{num_part} {rest_part}")

    for k in list(keys):
        if k in _STREET_SYNONYMS:
            for syn in _STREET_SYNONYMS[k]:
                add(syn)

    return keys


def _extract_house_and_street(segment: str) -> tuple[int, str]:
    """Từ đoạn địa chỉ kiểu '135/17-18 Trần Hưng Đạo' hoặc 'số 23 Đường Nguyễn Hữu Thọ',
    trả về (số dấu '/' trong số nhà, tên đường).
    """
    seg = segment.strip()
    # Bỏ tiền tố 'số ' / 'nhà số ' nếu có
    seg_clean = re.sub(r"^(?:nha\s+)?s[oố]\s+", "", seg, flags=re.IGNORECASE).strip()

    # Trường hợp mở đầu bằng cụm số nhà (có thể gồm '-', '+', '/', chữ cái đi kèm số)
    # Tránh cắt nhầm tên đường '3/2', '30/4', '2/9', '19/5' nếu không có số nhà đứng trước
    m_date_street = re.match(r"^(?:đường\s+)?(3/2|30/4|2/9|19/5)\b", seg_clean, flags=re.IGNORECASE)
    if m_date_street:
        return 0, seg_clean

    # Khớp cụm số nhà dạng: 123, 123A, 123/4/5B, 148-148A-148B, 277 + 277b, A12/3, NN6, D18/27
    m = re.match(
        r"^([A-Za-z]{0,3}\d+[A-Za-z0-9/\-\.\+]*(?:\s*(?:\+|&)\s*[A-Za-z]{0,3}\d+[A-Za-z0-9/\-\.]*)?)\s+(.+)$",
        seg_clean,
    )
    if m:
        house_tok = m.group(1).strip()
        rest = m.group(2).strip()
        # Nếu phần còn lại bắt đầu bằng 'tháng' (VD '3 tháng 2') thì không phải số nhà
        if re.match(r"^th[aá]ng\b", rest, flags=re.IGNORECASE):
            return 0, seg_clean
        slashes = house_tok.count("/")
        return slashes, rest

    return 0, seg_clean


def parse_address_components(dia_chi: str) -> dict[str, Any]:
    """Tách phường/xã, danh sách ứng viên tên đường và độ sâu hẻm (số xẹt '/') từ `dia_chi`."""
    parts = [p.strip() for p in str(dia_chi).split(",") if p.strip()]
    ward_raw = ""
    street_candidates: list[str] = []
    alley_slashes = 0

    if len(parts) >= 4:
        ward_raw = parts[-3]
        # Ứng viên chính: phần đầu (nhà phố/hẻm) và phần ngay trước phường (chung cư/KDC)
        s0_slashes, s0_street = _extract_house_and_street(parts[0])
        alley_slashes = s0_slashes
        if s0_street:
            street_candidates.append(s0_street)
        if len(parts) >= 5:
            s_prev_slashes, s_prev_street = _extract_house_and_street(parts[-4])
            if s_prev_street and s_prev_street not in street_candidates:
                street_candidates.append(s_prev_street)
            if alley_slashes == 0 and s_prev_slashes > 0:
                alley_slashes = s_prev_slashes
    elif len(parts) == 3:
        # Thiếu phường (chỉ có đường, quận, TP.HCM)
        s0_slashes, s0_street = _extract_house_and_street(parts[0])
        alley_slashes = s0_slashes
        if s0_street:
            street_candidates.append(s0_street)

    return {
        "ward_raw": ward_raw,
        "norm_ward": normalize_ward_name(ward_raw),
        "street_candidates": street_candidates,
        "alley_slashes": alley_slashes,
    }


def _count_decimals(val: float) -> int:
    s = f"{float(val):.10f}".rstrip("0").rstrip(".")
    return len(s.split(".")[1]) if "." in s else 0


def _prepare_polygons(raw_polys: list[dict[str, Any]]) -> list[dict[str, Any]]:
    prepped = []
    for p in raw_polys:
        prepped.append({
            "bbox": p["bbox"],
            "outer_arr": np.asarray(p["outer"], dtype=np.float64),
            "inner_arrs": [np.asarray(ir, dtype=np.float64) for ir in (p.get("inners") or [])],
        })
    return prepped


def _load_osm_snapshot(snapshot_dir: Path | str | None = None) -> tuple[dict[str, Any], dict[tuple[str, str], list[dict[str, Any]]], dict[str, list[tuple[list[float], np.ndarray]]]]:
    load_db_env()
    snap = Path(snapshot_dir or os.getenv("OSM_SNAPSHOT_DIR", ""))
    admin_path = snap / "hcmc_admin_verified.json"
    roads_path = snap / "roads_named.json"
    if not admin_path.exists() or not roads_path.exists():
        raise FileNotFoundError(
            f"Không tìm thấy `hcmc_admin_verified.json` hoặc `roads_named.json` tại '{snap}'. "
            "Hãy thiết lập biến `OSM_SNAPSHOT_DIR` trong file `.env` cục bộ."
        )

    admin_raw = json.loads(admin_path.read_text(encoding="utf-8"))
    districts: dict[str, list[dict[str, Any]]] = {}
    for d_name, d_obj in admin_raw["districts"].items():
        districts[d_name] = _prepare_polygons(d_obj["polygons"])

    wards: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for w in admin_raw["wards"]:
        key = (w["canonical_district"], w["norm_ward"])
        wards.setdefault(key, []).extend(_prepare_polygons(w["polygons"]))

    roads_raw = json.loads(roads_path.read_text(encoding="utf-8"))
    road_index: dict[str, list[tuple[list[float], np.ndarray]]] = {}
    for way in roads_raw["ways"]:
        coords = way.get("coords")
        if not coords or len(coords) < 2:
            continue
        pts = np.asarray(coords, dtype=np.float64)
        bb = way.get("bbox") or [
            float(pts[:, 0].min()),
            float(pts[:, 1].min()),
            float(pts[:, 0].max()),
            float(pts[:, 1].max()),
        ]
        tags = way.get("tags") or {}
        raw_names: list[str] = []
        for tk in ("name", "name:vi", "alt_name", "old_name", "short_name", "official_name"):
            val = tags.get(tk)
            if val:
                raw_names.extend([x.strip() for x in str(val).split(";") if x.strip()])
        seen_keys: set[str] = set()
        for rn in raw_names:
            for k in expand_street_keys(rn):
                if k not in seen_keys:
                    seen_keys.add(k)
                    road_index.setdefault(k, []).append((bb, pts))

    return districts, wards, road_index


def run_spatial_3filters(
    df: pd.DataFrame,
    snapshot_dir: Path | str | None = None,
    boundary_tol_m: float = 50.0,
) -> pd.DataFrame:
    """Chạy 3 màng lọc không gian trên DataFrame tin rao (1 dòng / `property_id`).

    Yêu cầu cột đầu vào: `property_id`, `dia_chi`, `vi_do`, `kinh_do`, `loai_hinh`.
    Trả về DataFrame mới gồm `property_id` và các cột kết quả / cờ chất lượng không gian.
    """
    districts, wards, road_index = _load_osm_snapshot(snapshot_dir)

    work = df[["property_id", "dia_chi", "vi_do", "kinh_do", "loai_hinh"]].copy()
    work["quan_huyen"] = extract_district(work["dia_chi"])
    work["_addr_norm"] = work["dia_chi"].map(strip_vn_accents)

    # Màng 3(a): Trùng tọa độ với địa chỉ khác vs cùng địa chỉ
    coord_group_addrs = work.groupby(["vi_do", "kinh_do"])["_addr_norm"].transform("nunique")
    coord_group_size = work.groupby(["vi_do", "kinh_do"])["property_id"].transform("size")
    is_shared_diff_addr = coord_group_addrs > 1
    is_shared_same_addr = (coord_group_size > 1) & (coord_group_addrs == 1)

    # Màng 3(b): Độ chính xác tọa độ làm tròn thô
    lat_dec = work["vi_do"].map(_count_decimals)
    lon_dec = work["kinh_do"].map(_count_decimals)
    max_dec = np.maximum(lat_dec.to_numpy(), lon_dec.to_numpy())
    is_low_prec = max_dec <= 4

    records: list[dict[str, Any]] = []

    for idx, row in enumerate(work.itertuples(index=False)):
        lon = float(row.kinh_do)
        lat = float(row.vi_do)
        da_district = row.quan_huyen
        osm_district = _DA_TO_OSM_DISTRICT.get(da_district, da_district)
        comp = parse_address_components(row.dia_chi)

        # --- Màng 2: Point-in-Polygon Phường/Quận (Attic 2024-12-01 + 50 m) ---
        ward_key = (osm_district, comp["norm_ward"])
        ward_polys = wards.get(ward_key)
        dist_polys = districts.get(osm_district)

        ward_fallback = False
        if ward_polys:
            b_status, b_dist_m = point_in_multipolygon_with_margin(lon, lat, ward_polys, tol_m=boundary_tol_m)
            b_level = "ward"
        elif dist_polys:
            ward_fallback = True
            b_status, b_dist_m = point_in_multipolygon_with_margin(lon, lat, dist_polys, tol_m=boundary_tol_m)
            b_level = "district_fallback"
        else:
            b_status, b_dist_m, b_level = "outside", None, "missing_polygon"

        pass_f2 = b_status in ("inside", "within_margin")

        # Xác định quận thực tế mà ghim GPS rơi vào (để chẩn đoán ghim nhảy sai quận)
        pin_actual_district: str | None = None
        if pass_f2 and dist_polys:
            pin_actual_district = da_district
        else:
            for d_osm, d_p in districts.items():
                st, _ = point_in_multipolygon_with_margin(lon, lat, d_p, tol_m=boundary_tol_m)
                if st in ("inside", "within_margin"):
                    pin_actual_district = _OSM_TO_DA_DISTRICT.get(d_osm, d_osm)
                    break

        pin_district_mismatch = (pin_actual_district != da_district)

        # --- Màng 1: Khoảng cách tới đường gấp khúc OSM `d(Pin, Polyline)` ---
        if row.loai_hinh == "Nhà mặt tiền":
            street_thresh_m = 80.0
        elif row.loai_hinh == "Nhà hẻm":
            street_thresh_m = 250.0 if comp["alley_slashes"] <= 1 else 400.0
        else:
            street_thresh_m = 250.0

        matched_ways: list[tuple[list[float], np.ndarray]] = []
        matched_key: str | None = None
        for cand in comp["street_candidates"]:
            for k in expand_street_keys(cand):
                if k in road_index:
                    matched_ways = road_index[k]
                    matched_key = k
                    break
            if matched_ways:
                break

        if matched_ways:
            # Sàng nhanh bằng bbox (chuyển sang độ ~ +0.02° ≈ 2.2 km quanh điểm trước khi quét hết)
            d_min: float | None = None
            near_ways = [
                pts
                for bb, pts in matched_ways
                if (bb[0] - 0.02 <= lon <= bb[2] + 0.02) and (bb[1] - 0.02 <= lat <= bb[3] + 0.02)
            ]
            pool = near_ways if near_ways else [pts for _, pts in matched_ways]
            for pts in pool:
                d = point_to_polyline_m(lon, lat, pts)
                if d_min is None or d < d_min:
                    d_min = d
                    if d_min <= 2.0:
                        break
            dist_to_street_m = round(float(d_min), 2) if d_min is not None else None
            if dist_to_street_m is not None and dist_to_street_m <= street_thresh_m:
                f1_status = "pass_street"
            else:
                f1_status = "fail_street_distance"
        else:
            dist_to_street_m = None
            f1_status = "unmatched_street"

        # --- Màng 3 & Tổng hợp ---
        low_prec_i = bool(is_low_prec[idx])
        shared_diff_i = bool(is_shared_diff_addr.iloc[idx])
        shared_same_i = bool(is_shared_same_addr.iloc[idx])

        fail_reasons: list[str] = []
        if f1_status == "fail_street_distance":
            fail_reasons.append("fail_street_distance")
        if not pass_f2:
            fail_reasons.append("fail_ward_polygon" if b_level == "ward" else "fail_district_polygon")
        if low_prec_i:
            fail_reasons.append("fail_low_precision")
        if shared_diff_i:
            fail_reasons.append("fail_shared_pin_diff_addr")

        if fail_reasons:
            spatial_status = "fail_hard_filter"
        elif f1_status == "unmatched_street":
            spatial_status = "unmatched_street_pass_f2_f3"
        else:
            spatial_status = "pass_all_3_filters"

        records.append({
            "property_id": row.property_id,
            "ward_parsed": comp["ward_raw"],
            "alley_slashes": comp["alley_slashes"],
            "street_matched_key": matched_key,
            "street_threshold_m": street_thresh_m,
            "dist_to_street_m": dist_to_street_m,
            "f1_street_status": f1_status,
            "f2_boundary_level": b_level,
            "f2_boundary_status": b_status,
            "f2_boundary_dist_m": round(b_dist_m, 2) if b_dist_m is not None else None,
            "ward_boundary_fallback": ward_fallback,
            "pin_actual_district": pin_actual_district,
            "is_pin_district_mismatch": pin_district_mismatch,
            "coord_max_decimals": int(max_dec[idx]),
            "is_low_precision_pin": low_prec_i,
            "is_shared_pin_diff_addr": shared_diff_i,
            "is_shared_pin_same_addr": shared_same_i,
            "spatial_fail_reasons": "|".join(fail_reasons) if fail_reasons else None,
            "spatial_status": spatial_status,
            "pass_spatial_3filters": spatial_status == "pass_all_3_filters",
            "pass_spatial_f2_f3": (not fail_reasons),
        })

    return pd.DataFrame(records)
