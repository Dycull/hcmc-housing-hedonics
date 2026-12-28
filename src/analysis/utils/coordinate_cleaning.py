"""Làm sạch & chuẩn hóa tọa độ Tầng 1 (Asymmetric Evidence Cleaning + Siết mặt tiền 50 m).

Chiến lược bảo toàn tối đa mẫu (~97,5% tập lõi) và không gây thiên lệch chọn mẫu không gian:
- Giữ mặc định mọi căn đã đạt 3 màng lọc không gian cứng (`in_hedonic_core_landed`, n = 7.295).
- Chỉ loại khi có bằng chứng sai số rõ ràng:
  1) Siết ngưỡng vuông góc Nhà mặt tiền từ 80 m xuống 50 m (`dist_to_street_m > 50 m`).
  2) Tự mâu thuẫn nội bộ MOSO (`clustered_street_centroid`): cặp tin cùng Phường + Đường có
     ghim chụm sát <= 15 m nhưng số nhà cách nhau >= 50 số.
  3) Mâu thuẫn trực tiếp với mốc/khung kẹp chẵn-lẻ số nhà OSM CÙNG PHƯỜNG
     (`> 250 m` với Nhà mặt tiền, `> 350 m` với Nhà hẻm).
- Neo chuẩn bảo thủ (`re-anchor`) cho các căn mặt tiền khớp 1-1 duy nhất số nhà OSM cùng Phường
  nằm trong khoảng lệch 15–250 m (đảm bảo điểm neo vẫn nằm đúng Phường và <= 50 m tới tim đường).
- Xuất thêm chỉ mục chẵn-lẻ số nhà OSM theo `(quan_huyen, street_key)` phục vụ phân làn đại lộ
  có con lươn ở Tầng 2 (`network_routing.py`).

Chạy trực tiếp:
    .\\.venv\\Scripts\\python.exe -m src.analysis.utils.coordinate_cleaning
"""

from __future__ import annotations

import json
import math
import os
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.analysis.utils.db import load_db_env
from src.analysis.utils.spatial_filter import (
    _OSM_TO_DA_DISTRICT,
    _prepare_polygons,
    expand_street_keys,
    meters_per_deg,
    normalize_ward_name,
    point_in_multipolygon_with_margin,
    strip_vn_accents,
)

PROJECT_ROOT = Path(__file__).resolve().parents[3]
PROC_DIR = PROJECT_ROOT / "src" / "analysis" / ".processed"
TAB_DIR = PROJECT_ROOT / "reports" / "tables"

FEATURES_IN = PROC_DIR / "hcmc_hedonic_features_10661.parquet"
COORDS_CLEAN_OUT = PROC_DIR / "hcmc_coords_clean_10661.parquet"
PARITY_ANCHORS_OUT = PROC_DIR / "osm_street_parity_anchors.json"
AUDIT_JSON_OUT = PROC_DIR / "coord_cleaning_audit.json"
AUDIT_CSV_OUT = TAB_DIR / "18_coordinate_cleaning_audit.csv"

M_LON, M_LAT = meters_per_deg(10.775)


def parse_house_number_detail(dia_chi: str) -> dict[str, Any]:
    """Tách số nhà gốc, số nguyên mặt đường/đầu hẻm và tính chẵn/lẻ từ `dia_chi`."""
    parts = [p.strip() for p in str(dia_chi).split(",") if p.strip()]
    if not parts:
        return {"hn_raw": None, "hn_main_num": None, "hn_parity": None}
    seg = re.sub(r"^(?:nha\s+)?s[oố]\s+", "", parts[0].strip(), flags=re.IGNORECASE).strip()
    if re.match(r"^(?:đường|duong)\b", seg, flags=re.IGNORECASE):
        return {"hn_raw": None, "hn_main_num": None, "hn_parity": None}
    if re.match(r"^(?:đường\s+)?(3/2|30/4|2/9|19/5)\b", seg, flags=re.IGNORECASE):
        return {"hn_raw": None, "hn_main_num": None, "hn_parity": None}
    m = re.match(
        r"^([A-Za-z]{0,3}\d+[A-Za-z0-9/\-\.\+]*(?:\s*(?:\+|&)\s*[A-Za-z0-9/\-\.]*)?)\s+(.+)$",
        seg,
    )
    if not m:
        return {"hn_raw": None, "hn_main_num": None, "hn_parity": None}
    tok = m.group(1).strip()
    rest = m.group(2).strip()
    if re.match(r"^th[aá]ng\b", rest, flags=re.IGNORECASE):
        return {"hn_raw": None, "hn_main_num": None, "hn_parity": None}
    first_tok = tok.split("/")[0].split("-")[0].split("+")[0].strip()
    m_num = re.match(r"^(\d+)([A-Za-z]?)$", first_tok)
    if not m_num:
        return {"hn_raw": tok, "hn_main_num": None, "hn_parity": None}
    n_int = int(m_num.group(1))
    return {
        "hn_raw": tok,
        "hn_main_num": n_int,
        "hn_parity": "even" if (n_int % 2 == 0) else "odd",
    }


def _load_ward_polygons(snap_dir: Path) -> tuple[list[tuple[str, str, list[dict[str, Any]]]], dict[tuple[str, str], list[dict[str, Any]]]]:
    admin_raw = json.loads((snap_dir / "hcmc_admin_verified.json").read_text(encoding="utf-8"))
    wards_list: list[tuple[str, str, list[dict[str, Any]]]] = []
    wards_map: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for w in admin_raw["wards"]:
        d_da = _OSM_TO_DA_DISTRICT.get(w["canonical_district"], w["canonical_district"])
        nw = w["norm_ward"]
        polys = _prepare_polygons(w["polygons"])
        wards_list.append((d_da, nw, polys))
        wards_map[(d_da, nw)].extend(polys)
    return wards_list, wards_map


def _find_ward(lon: float, lat: float, wards_list: list[tuple[str, str, list[dict[str, Any]]]]) -> tuple[str | None, str]:
    for d_da, nw, polys in wards_list:
        for p in polys:
            bb = p["bbox"]
            if bb[0] <= lon <= bb[2] and bb[1] <= lat <= bb[3]:
                st, _ = point_in_multipolygon_with_margin(lon, lat, [p], tol_m=20.0)
                if st in ("inside", "within_margin"):
                    return d_da, nw
    return None, ""


def run_coordinate_cleaning(
    frontage_perp_max_m: float = 50.0,
    centroid_dist_m: float = 15.0,
    centroid_num_gap: int = 50,
    frontage_osm_contra_m: float = 250.0,
    alley_osm_contra_m: float = 350.0,
    reanchor_min_m: float = 15.0,
    reanchor_max_m: float = 250.0,
    snapshot_dir: Path | str | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Chạy làm sạch & chuẩn hóa tọa độ Tầng 1 trên toàn tập 10.661 tin."""
    load_db_env()
    snap = Path(snapshot_dir or os.getenv("OSM_SNAPSHOT_DIR", ""))
    hn_path = snap / "osm_housenumbers_urban.json"
    if not hn_path.exists():
        raise FileNotFoundError(f"Không tìm thấy {hn_path}. Kiểm tra OSM_SNAPSHOT_DIR trong .env.")

    df = pd.read_parquet(FEATURES_IN)
    assert len(df) == 10_661 and df["property_id"].is_unique

    wards_list, wards_map = _load_ward_polygons(snap)
    hn_raw = json.loads(hn_path.read_text(encoding="utf-8"))

    # Lập chỉ mục số nhà OSM theo cùng Phường & xuất bảng mốc chẵn/lẻ theo đường
    osm_exact_front: dict[tuple[str, str, str, str], list[tuple[float, float]]] = defaultdict(list)
    osm_ward_num: dict[tuple[str, str, str, int], list[tuple[float, float]]] = defaultdict(list)
    osm_ward_street_pts: dict[tuple[str, str, str], list[tuple[int, float, float]]] = defaultdict(list)
    # Parity anchors: (quan_huyen, street_key) -> {"even": [[lon, lat], ...], "odd": [[lon, lat], ...]}
    parity_anchors: dict[str, dict[str, list[list[float]]]] = {}

    n_osm_indexed = 0
    for el in hn_raw.get("elements", []):
        st_raw, hn_val, ctr = el.get("street"), el.get("housenumber"), el.get("center")
        if not st_raw or not hn_val or not ctr:
            continue
        lon, lat = float(ctr[0]), float(ctr[1])
        d_da, nw = _find_ward(lon, lat, wards_list)
        if not d_da or not nw:
            continue
        n_osm_indexed += 1
        st_norm = strip_vn_accents(st_raw)
        m_hem = re.match(r"^(?:hem|ngo)\s+(\d+[a-z]?)\s+(.+)$", st_norm)
        if m_hem:
            am_m = re.match(r"^(\d+)", m_hem.group(1))
            if am_m:
                n_int = int(am_m.group(1))
                for sk in expand_street_keys(m_hem.group(2)):
                    osm_ward_num[(d_da, nw, sk, n_int)].append((lon, lat))
            continue

        hn_clean = str(hn_val).strip().lower()
        if "/" in hn_clean:
            continue
        first_tok = hn_clean.split("-")[0].split(";")[0].strip()
        m_n = re.match(r"^(\d+)([a-z]?)$", first_tok)
        if not m_n:
            continue
        n_int = int(m_n.group(1))
        par_lbl = "even" if (n_int % 2 == 0) else "odd"
        for sk in expand_street_keys(st_raw):
            osm_exact_front[(d_da, nw, sk, first_tok)].append((lon, lat))
            osm_ward_num[(d_da, nw, sk, n_int)].append((lon, lat))
            if m_n.group(2) == "":
                osm_ward_street_pts[(d_da, nw, sk)].append((n_int, lon, lat))
            pk = f"{d_da}||{sk}"
            if pk not in parity_anchors:
                parity_anchors[pk] = {"even": [], "odd": []}
            parity_anchors[pk][par_lbl].append([round(lon, 7), round(lat, 7)])

    # Parse số nhà cho toàn tập 10.661 dòng
    work = df[
        [
            "property_id",
            "dia_chi",
            "quan_huyen",
            "ward_parsed",
            "loai_hinh",
            "vi_do",
            "kinh_do",
            "street_matched_key",
            "dist_to_street_m",
            "in_hedonic_core_landed",
            "in_hedonic_urban17_strict",
        ]
    ].copy()
    work["norm_ward"] = work["ward_parsed"].map(normalize_ward_name)
    parsed = [parse_house_number_detail(x) for x in work["dia_chi"]]
    work["hn_raw"] = [p["hn_raw"] for p in parsed]
    work["hn_main_num"] = [p["hn_main_num"] for p in parsed]
    work["hn_parity"] = [p["hn_parity"] for p in parsed]

    # 1) Siết ngưỡng vuông góc Nhà mặt tiền <= 50 m
    fail_frontage_50m = (work["loai_hinh"] == "Nhà mặt tiền") & (work["dist_to_street_m"] > frontage_perp_max_m)

    # 2) Tự mâu thuẫn nội bộ MOSO: Ghim chụm <= 15 m cùng Phường + Đường nhưng số nhà cách nhau >= 50
    #    (Kiểm tra trên nhóm đã qua 3 màng cứng để tránh nhiễm tin sai quận/trùng tọa độ sẵn có)
    centroid_pids: set[str] = set()
    core_sub = work[work["in_hedonic_core_landed"]].dropna(subset=["hn_main_num", "street_matched_key"])
    for _, grp in core_sub.groupby(["quan_huyen", "norm_ward", "street_matched_key"]):
        if len(grp) < 2:
            continue
        xy = np.column_stack([grp["kinh_do"].to_numpy() * M_LON, grp["vi_do"].to_numpy() * M_LAT])
        nums = grp["hn_main_num"].to_numpy(dtype=int)
        pids = grp["property_id"].to_numpy()
        for i in range(len(grp)):
            for j in range(i + 1, len(grp)):
                if math.hypot(xy[i, 0] - xy[j, 0], xy[i, 1] - xy[j, 1]) <= centroid_dist_m and abs(nums[i] - nums[j]) >= centroid_num_gap:
                    centroid_pids.add(str(pids[i]))
                    centroid_pids.add(str(pids[j]))
    fail_clustered_centroid = work["property_id"].isin(centroid_pids)

    # 3) Đối chiếu cùng Phường với OSM housenumbers (khử mâu thuẫn + neo chuẩn bảo thủ 1-1)
    n_rows = len(work)
    osm_hn_status = np.full(n_rows, "unmatched", dtype=object)
    osm_hn_ref_dist_m = np.full(n_rows, np.nan, dtype=np.float64)
    fail_osm_contra = np.zeros(n_rows, dtype=bool)
    coord_reanchored = np.zeros(n_rows, dtype=bool)
    reanchor_shift_m = np.full(n_rows, 0.0, dtype=np.float64)
    vi_do_clean = work["vi_do"].to_numpy(dtype=np.float64).copy()
    kinh_do_clean = work["kinh_do"].to_numpy(dtype=np.float64).copy()

    for idx, row in enumerate(work.itertuples(index=False)):
        if not row.in_hedonic_core_landed:
            continue
        if pd.isna(row.hn_main_num) or not row.street_matched_key or not row.norm_ward:
            continue
        n_int = int(row.hn_main_num)
        lon, lat = float(row.kinh_do), float(row.vi_do)
        key_w = (row.quan_huyen, row.norm_ward, str(row.street_matched_key))
        contra_thr = frontage_osm_contra_m if row.loai_hinh == "Nhà mặt tiền" else alley_osm_contra_m

        # Ưu tiên khớp chính xác số nhà cùng Phường
        pts_num = osm_ward_num.get((*key_w, n_int), [])
        if pts_num:
            dists = [math.hypot((lon - x) * M_LON, (lat - y) * M_LAT) for x, y in pts_num]
            best_i = int(np.argmin(dists))
            d_best = float(dists[best_i])
            osm_hn_ref_dist_m[idx] = round(d_best, 2)
            if d_best > contra_thr:
                osm_hn_status[idx] = "contradict_exact"
                fail_osm_contra[idx] = True
            else:
                osm_hn_status[idx] = "verified_exact"
                # Neo chuẩn bảo thủ CHỈ cho Nhà mặt tiền khớp chính xác 1-1 duy nhất (cụm OSM <= 20 m)
                if row.loai_hinh == "Nhà mặt tiền" and reanchor_min_m < d_best <= reanchor_max_m:
                    hn_first_tok = str(row.hn_raw).split("/")[0].split("-")[0].split("+")[0].strip().lower()
                    exact_pts = osm_exact_front.get((*key_w, hn_first_tok), [])
                    if exact_pts:
                        xs = np.array([p[0] for p in exact_pts])
                        ys = np.array([p[1] for p in exact_pts])
                        spread_m = math.hypot((xs.max() - xs.min()) * M_LON, (ys.max() - ys.min()) * M_LAT)
                        if spread_m <= 20.0:
                            cx, cy = float(xs.mean()), float(ys.mean())
                            # Đảm bảo điểm neo nằm đúng trong đa giác Phường
                            w_polys = wards_map.get((row.quan_huyen, row.norm_ward), [])
                            st_w, _ = point_in_multipolygon_with_margin(cx, cy, w_polys, tol_m=30.0)
                            if st_w in ("inside", "within_margin"):
                                shift_d = math.hypot((lon - cx) * M_LON, (lat - cy) * M_LAT)
                                if reanchor_min_m < shift_d <= reanchor_max_m:
                                    kinh_do_clean[idx] = cx
                                    vi_do_clean[idx] = cy
                                    coord_reanchored[idx] = True
                                    reanchor_shift_m[idx] = round(shift_d, 2)
            continue

        # Thử khung kẹp chẵn/lẻ cùng Phường (span <= 300 m, cách <= 60 số)
        cands = [c for c in osm_ward_street_pts.get(key_w, []) if (c[0] % 2) == (n_int % 2)]
        lows = [c for c in cands if c[0] < n_int]
        highs = [c for c in cands if c[0] > n_int]
        if lows and highs:
            nl_max = max(c[0] for c in lows)
            nh_min = min(c[0] for c in highs)
            if (nh_min - nl_max) <= 60:
                lpt = [c for c in lows if c[0] == nl_max][0]
                hpt = [c for c in highs if c[0] == nh_min][0]
                span = math.hypot((hpt[1] - lpt[1]) * M_LON, (hpt[2] - lpt[2]) * M_LAT)
                if span <= 300.0:
                    w_int = (n_int - lpt[0]) / max(1, (hpt[0] - lpt[0]))
                    xi = lpt[1] + w_int * (hpt[1] - lpt[1])
                    yi = lpt[2] + w_int * (hpt[2] - lpt[2])
                    di = math.hypot((lon - xi) * M_LON, (lat - yi) * M_LAT)
                    osm_hn_ref_dist_m[idx] = round(di, 2)
                    if di > contra_thr:
                        osm_hn_status[idx] = "contradict_bracket"
                        fail_osm_contra[idx] = True
                    else:
                        osm_hn_status[idx] = "verified_bracket"

    in_core_v2 = (
        work["in_hedonic_core_landed"].to_numpy(dtype=bool)
        & (~fail_frontage_50m.to_numpy(dtype=bool))
        & (~fail_clustered_centroid.to_numpy(dtype=bool))
        & (~fail_osm_contra)
    )
    in_strict_v2 = work["in_hedonic_urban17_strict"].to_numpy(dtype=bool) & in_core_v2

    out_df = pd.DataFrame(
        {
            "property_id": work["property_id"].to_numpy(),
            "hn_raw": work["hn_raw"].to_numpy(),
            "hn_main_num": work["hn_main_num"].to_numpy(),
            "hn_parity": work["hn_parity"].to_numpy(),
            "vi_do_clean": np.round(vi_do_clean, 7),
            "kinh_do_clean": np.round(kinh_do_clean, 7),
            "coord_reanchored": coord_reanchored,
            "reanchor_shift_m": reanchor_shift_m,
            "osm_hn_status": osm_hn_status,
            "osm_hn_ref_dist_m": osm_hn_ref_dist_m,
            "fail_frontage_50m": fail_frontage_50m.to_numpy(dtype=bool),
            "fail_clustered_centroid": fail_clustered_centroid.to_numpy(dtype=bool),
            "fail_osm_hn_contradiction": fail_osm_contra,
            "in_hedonic_core_v2": in_core_v2,
            "in_hedonic_urban17_strict_v2": in_strict_v2,
        }
    )

    # Tính thống kê kiểm toán trước vs sau làm sạch
    core_m = work["in_hedonic_core_landed"].to_numpy(dtype=bool)
    front_v2 = in_core_v2 & (work["loai_hinh"].to_numpy() == "Nhà mặt tiền")
    alley_v2 = in_core_v2 & (work["loai_hinh"].to_numpy() == "Nhà hẻm")

    # Đo sai số sau làm sạch trên tập kiểm định cùng Phường (có tính cả điểm vừa re-anchor -> shift về 0)
    err_f_before = osm_hn_ref_dist_m[core_m & (work["loai_hinh"].to_numpy() == "Nhà mặt tiền") & (osm_hn_status != "unmatched")]
    err_f_after_arr = np.where(
        coord_reanchored,
        0.0,
        osm_hn_ref_dist_m,
    )[front_v2 & (osm_hn_status != "unmatched")]
    err_a_before = osm_hn_ref_dist_m[core_m & (work["loai_hinh"].to_numpy() == "Nhà hẻm") & (osm_hn_status != "unmatched")]
    err_a_after = osm_hn_ref_dist_m[alley_v2 & (osm_hn_status != "unmatched")]

    # Độ phủ theo Quận/Huyện để kiểm chứng không thiên lệch không gian
    dist_audit = (
        work.assign(in_core_v2=in_core_v2, f50=fail_frontage_50m, fcent=fail_clustered_centroid, fosm=fail_osm_contra, reanc=coord_reanchored)
        .loc[core_m]
        .groupby("quan_huyen", as_index=False)
        .agg(
            n_core_v1=("property_id", "count"),
            n_core_v2=("in_core_v2", "sum"),
            n_fail_frontage_50m=("f50", "sum"),
            n_fail_centroid=("fcent", "sum"),
            n_fail_osm_contra=("fosm", "sum"),
            n_reanchored=("reanc", "sum"),
        )
    )
    dist_audit["pct_retained"] = (100.0 * dist_audit["n_core_v2"] / dist_audit["n_core_v1"]).round(2)
    dist_audit = dist_audit.sort_values("n_core_v1", ascending=False).reset_index(drop=True)

    # Thêm dòng tổng toàn TP.HCM vào đầu bảng CSV
    tot_row = pd.DataFrame(
        [
            {
                "quan_huyen": "TOÀN TP.HCM (Core)",
                "n_core_v1": int(core_m.sum()),
                "n_core_v2": int(in_core_v2.sum()),
                "n_fail_frontage_50m": int((core_m & fail_frontage_50m.to_numpy(bool)).sum()),
                "n_fail_centroid": int((core_m & fail_clustered_centroid.to_numpy(bool)).sum()),
                "n_fail_osm_contra": int((core_m & fail_osm_contra).sum()),
                "n_reanchored": int((in_core_v2 & coord_reanchored).sum()),
                "pct_retained": round(100.0 * float(in_core_v2.sum()) / float(core_m.sum()), 2),
            }
        ]
    )
    audit_csv = pd.concat([tot_row, dist_audit], ignore_index=True)

    def _err_stats(arr: np.ndarray) -> dict[str, float]:
        a = arr[~np.isnan(arr)]
        if len(a) == 0:
            return {"n": 0}
        return {
            "n": int(len(a)),
            "mean_m": round(float(np.mean(a)), 1),
            "median_m": round(float(np.median(a)), 1),
            "p75_m": round(float(np.percentile(a, 75)), 1),
            "p90_m": round(float(np.percentile(a, 90)), 1),
            "max_m": round(float(np.max(a)), 1),
        }

    audit = {
        "n_osm_hn_indexed_in_wards": n_osm_indexed,
        "n_street_parity_keys": len(parity_anchors),
        "n_core_v1": int(core_m.sum()),
        "n_core_v2": int(in_core_v2.sum()),
        "n_frontage_v2": int(front_v2.sum()),
        "n_alley_v2": int(alley_v2.sum()),
        "n_strict_v2": int(in_strict_v2.sum()),
        "pct_retained_vs_v1": round(100.0 * float(in_core_v2.sum()) / float(core_m.sum()), 2),
        "n_removed_total": int(core_m.sum() - in_core_v2.sum()),
        "n_fail_frontage_50m_core": int((core_m & fail_frontage_50m.to_numpy(bool)).sum()),
        "n_fail_clustered_centroid_core": int((core_m & fail_clustered_centroid.to_numpy(bool)).sum()),
        "n_fail_osm_contradiction_core": int((core_m & fail_osm_contra).sum()),
        "n_reanchored_v2": int((in_core_v2 & coord_reanchored).sum()),
        "reanchor_median_shift_m": round(float(np.median(reanchor_shift_m[in_core_v2 & coord_reanchored])), 1)
        if np.any(in_core_v2 & coord_reanchored)
        else 0.0,
        "frontage_perp_median_v2_m": round(float(work.loc[front_v2, "dist_to_street_m"].median()), 2),
        "frontage_perp_p90_v2_m": round(float(work.loc[front_v2, "dist_to_street_m"].quantile(0.90)), 2),
        "frontage_osm_err_before": _err_stats(err_f_before),
        "frontage_osm_err_after": _err_stats(err_f_after_arr),
        "alley_osm_mouth_dist_before": _err_stats(err_a_before),
        "alley_osm_mouth_dist_after": _err_stats(err_a_after),
        "min_district_retention_pct": float(dist_audit["pct_retained"].min()),
        "n_districts_covered_v2": int((dist_audit["n_core_v2"] > 0).sum()),
    }

    PROC_DIR.mkdir(parents=True, exist_ok=True)
    TAB_DIR.mkdir(parents=True, exist_ok=True)
    out_df.to_parquet(COORDS_CLEAN_OUT, index=False)
    PARITY_ANCHORS_OUT.write_text(json.dumps(parity_anchors, ensure_ascii=False), encoding="utf-8")
    AUDIT_JSON_OUT.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
    audit_csv.to_csv(AUDIT_CSV_OUT, index=False, encoding="utf-8-sig")

    print("[CoordClean] Tóm tắt kiểm toán Tầng 1:")
    print(json.dumps(audit, ensure_ascii=False, indent=2))
    print(f"[Saved] {COORDS_CLEAN_OUT}")
    print(f"[Saved] {AUDIT_CSV_OUT}")
    return out_df, audit


if __name__ == "__main__":
    run_coordinate_cleaning()
