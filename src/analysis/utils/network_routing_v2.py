"""Định tuyến mạng lưới đường bộ & hẻm đầy đủ Vòng 2 (OSM PBF 2025-01-01 + Tọa độ sạch Tầng 1 + Chiếu cạnh liên tục).

Các nâng cấp cốt lõi so với Vòng 1 (`network_routing.py`):
1. Nguồn dữ liệu đầy đủ 100% hẻm không tên TP.HCM từ Geofabrik `vietnam-250101.osm.pbf`
   (~305.000 ways, gấp 4,2 lần Vòng 1; bao gồm đầy đủ `residential`, `living_street`, `service` hẻm, `footway`, `steps`, `pedestrian`, `ferry` và `restriction`).
2. Dùng tọa độ sạch Tầng 1 (`vi_do_clean`, `kinh_do_clean`) từ `hcmc_coords_clean_10661.parquet`.
3. Nén đồ thị bảo toàn 100% khoảng cách (`Lossless Degree-2 Topology Contraction`): gom các nút hình học bậc 2
   về cạnh chuỗi `(u_anchor -> v_anchor)` để giảm 3–4× số nút Dijkstra mà không xấp xỉ sai số.
4. Bắt điểm chiếu vuông góc liên tục lên CẠNH (`Continuous Point-to-Segment Edge Projection`)
   thay cho bắt nút (`vertex`), xóa hoàn toàn độ trượt giả tạo 10–125 m trên đoạn đường thẳng.
5. Giải làn đại lộ có con lươn (`Dual-Carriageway Parity/Side Resolver`) cho Nhà mặt tiền:
   kết hợp quy luật số nhà Chẵn/Lẻ từ `osm_street_parity_anchors.json` với khoảng cách vuông góc tới đúng từng làn.

Chạy trực tiếp:
    .\\.venv\\Scripts\\python.exe -m src.analysis.utils.network_routing_v2
"""

from __future__ import annotations

import json
import math
import pickle
import re
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
import osmium
import pandas as pd
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

from src.analysis.utils.spatial_filter import expand_street_keys, meters_per_deg

PROJECT_ROOT = Path(__file__).resolve().parents[3]
PROC_DIR = PROJECT_ROOT / "src" / "analysis" / ".processed"
DATA_DIR = PROJECT_ROOT / "data"

PBF_IN = PROC_DIR / "osm_pbf" / "vietnam-250101.osm.pbf"
PBF_CACHE_PKL = PROC_DIR / "hcmc_osm_20250101_ways.pkl"
FEATURES_IN = PROC_DIR / "hcmc_hedonic_features_10661.parquet"
COORDS_CLEAN_IN = PROC_DIR / "hcmc_coords_clean_10661.parquet"
PARITY_ANCHORS_IN = PROC_DIR / "osm_street_parity_anchors.json"
AMENITIES_CSV = DATA_DIR / "amenities" / "osm_amenities_hcm.csv"

NET_V2_OUT = PROC_DIR / "hcmc_network_features_v2_10661.parquet"
NET_V2_META_OUT = PROC_DIR / "network_routing_v2_meta.json"

BBOX_HCMC = (10.35, 106.33, 11.18, 107.05)  # S, W, N, E
CBD_LAT = 10.7725
CBD_LON = 106.6980
REF_LAT = 10.775
M_LON, M_LAT = meters_per_deg(REF_LAT)
EARTH_R_M = 6_371_000.0
EPS_ZERO = 1e-4

MC_HIGHWAYS = {
    "trunk",
    "trunk_link",
    "primary",
    "primary_link",
    "secondary",
    "secondary_link",
    "tertiary",
    "tertiary_link",
    "unclassified",
    "residential",
    "living_street",
    "service",
    "road",
}
EXCLUDED_MC_SERVICES = {"driveway", "parking_aisle", "drive-through", "emergency_access"}
WALK_EXTRA_HIGHWAYS = {"footway", "pedestrian", "steps", "path", "track"}
WALK_HIGHWAYS = MC_HIGHWAYS | WALK_EXTRA_HIGHWAYS
MAJOR_SIGNAL_HIGHWAYS = {"trunk", "primary", "secondary"}

# Vận tốc hành trình thực tế xe máy TP.HCM (km/h); hẻm không tên chạy chậm hơn phố có tên
MC_SPEED_KMH = {
    "trunk": 38.0,
    "trunk_link": 38.0,
    "primary": 32.0,
    "primary_link": 32.0,
    "secondary": 28.0,
    "secondary_link": 28.0,
    "tertiary": 24.0,
    "tertiary_link": 24.0,
    "unclassified": 20.0,
    "residential": 20.0,
    "living_street": 14.0,
    "service": 13.0,
    "road": 14.0,
}

AMENITY_SLUGS = [
    "education",
    "traditional_market",
    "modern_retail",
    "park",
    "healthcare",
    "culture_tourism",
]


def map_amenity_group_v3(df_am: pd.DataFrame) -> pd.Series:
    """Ánh xạ 2.861 tiện ích OSM về 6 nhóm chức năng chuẩn hóa theo kiểm định Wald:
    - education = school (1.529) + vocational_school (38) = 1.567 điểm
    - traditional_market = market_supermarket có Loai_OSM == 'marketplace' (216 điểm)
    - modern_retail = market_supermarket còn lại (supermarket/convenience/mall/department_store = 581 điểm)
    - park = park (182 điểm)
    - healthcare = hospital (119) + health_station (87) = 206 điểm
    - culture_tourism = tourism_heritage (65) + cultural_center (44) = 109 điểm
    """
    loai = df_am["Loai"].astype(str)
    osm = df_am["Loai_OSM"].astype(str).str.lower()
    out = pd.Series(index=df_am.index, dtype=object)
    out[loai.isin(["school", "vocational_school"])] = "education"
    out[(loai == "market_supermarket") & (osm == "marketplace")] = "traditional_market"
    out[(loai == "market_supermarket") & (osm != "marketplace")] = "modern_retail"
    out[loai == "park"] = "park"
    out[loai.isin(["hospital", "health_station"])] = "healthcare"
    out[loai.isin(["tourism_heritage", "cultural_center"])] = "culture_tourism"
    assert out.notna().all(), "Phát hiện tiện ích chưa được ánh xạ vào 6 nhóm chuẩn!"
    return out

KEEP_TAGS = (
    "highway",
    "route",
    "oneway",
    "oneway:motorcycle",
    "junction",
    "maxspeed",
    "motorcycle",
    "motor_vehicle",
    "access",
    "foot",
    "service",
    "name",
    "name:vi",
    "alt_name",
    "old_name",
    "short_name",
    "official_name",
)


def _haversine_vec_m(lat1: np.ndarray, lon1: np.ndarray, lat2: float, lon2: float) -> np.ndarray:
    r_lat1 = np.radians(lat1)
    r_lon1 = np.radians(lon1)
    r_lat2 = math.radians(lat2)
    r_lon2 = math.radians(lon2)
    h = (
        np.sin((r_lat2 - r_lat1) * 0.5) ** 2
        + math.cos(r_lat2) * np.cos(r_lat1) * np.sin((r_lon2 - r_lon1) * 0.5) ** 2
    )
    return 2.0 * EARTH_R_M * np.arcsin(np.sqrt(np.clip(h, 0.0, 1.0)))


def _parse_maxspeed_kmh(val: str | None) -> float | None:
    if not val:
        return None
    s = str(val).strip().lower()
    m = re.match(r"^(\d+(?:\.\d+)?)\s*(km/h|kmh|kph)?$", s)
    if m:
        v = float(m.group(1))
        return v if v > 0 else None
    m_mph = re.match(r"^(\d+(?:\.\d+)?)\s*mph$", s)
    if m_mph:
        return float(m_mph.group(1)) * 1.60934
    return None


def extract_or_load_hcmc_pbf(
    pbf_path: Path = PBF_IN,
    cache_path: Path = PBF_CACHE_PKL,
) -> tuple[dict[int, dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Trích xuất 1 lần toàn bộ đường, hẻm và cấm rẽ TP.HCM từ file `.osm.pbf`."""
    if cache_path.exists():
        t0 = time.perf_counter()
        with open(cache_path, "rb") as f:
            payload = pickle.load(f)
        print(
            f"[PBF-Cache] Đọc {cache_path.name} trong {time.perf_counter()-t0:.2f}s | "
            f"{len(payload['ways']):,} ways, {len(payload['restrictions']):,} restrictions"
        )
        return payload["ways"], payload["restrictions"], payload["meta"]

    if not pbf_path.exists():
        raise FileNotFoundError(f"Không tìm thấy file PBF tại {pbf_path}")

    t0 = time.perf_counter()
    print(f"[PBF] Đang trích xuất TP.HCM từ {pbf_path.name} ...")
    s_lat, w_lon, n_lat, e_lon = BBOX_HCMC
    ways: dict[int, dict[str, Any]] = {}
    raw_restrictions: list[dict[str, Any]] = []
    n_named = 0
    n_unnamed = 0

    class HcmcExtractor(osmium.SimpleHandler):
        def way(self, w: Any) -> None:
            nonlocal n_named, n_unnamed
            tags = w.tags
            hw = tags.get("highway", "")
            is_ferry = tags.get("route") == "ferry"
            if not is_ferry and hw not in WALK_HIGHWAYS:
                return
            if len(w.nodes) < 2:
                return
            nids: list[int] = []
            lats: list[float] = []
            lons: list[float] = []
            in_bbox = False
            for nd in w.nodes:
                if not nd.location.valid():
                    continue
                lat = float(nd.location.lat)
                lon = float(nd.location.lon)
                if not in_bbox and (s_lat <= lat <= n_lat and w_lon <= lon <= e_lon):
                    in_bbox = True
                nids.append(int(nd.ref))
                lats.append(lat)
                lons.append(lon)
            if not in_bbox or len(nids) < 2:
                return
            t_dict = {k: tags.get(k) for k in KEEP_TAGS if k in tags}
            if t_dict.get("name") or t_dict.get("name:vi"):
                n_named += 1
            else:
                n_unnamed += 1
            ways[int(w.id)] = {
                "tags": t_dict,
                "nodes": nids,
                "lats": lats,
                "lons": lons,
            }

        def relation(self, r: Any) -> None:
            tags = r.tags
            if tags.get("type") != "restriction":
                return
            mems = [{"type": m.type, "ref": int(m.ref), "role": m.role} for m in r.members]
            t_dict = {
                k: tags.get(k)
                for k in ("type", "restriction", "restriction:motorcycle", "except")
                if k in tags
            }
            raw_restrictions.append({"id": int(r.id), "tags": t_dict, "members": mems})

    handler = HcmcExtractor()
    handler.apply_file(str(pbf_path), locations=True)

    # Giữ lại quan hệ cấm rẽ thuộc phạm vi ways TP.HCM
    hcmc_restrictions = [
        rel
        for rel in raw_restrictions
        if any(m["type"] == "w" and m["ref"] in ways for m in rel["members"])
    ]
    meta = {
        "source_pbf": pbf_path.name,
        "bbox_hcmc": list(BBOX_HCMC),
        "n_named_ways": n_named,
        "n_unnamed_ways": n_unnamed,
        "n_total_ways": len(ways),
        "n_hcmc_restrictions": len(hcmc_restrictions),
    }
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    with open(cache_path, "wb") as f:
        pickle.dump({"ways": ways, "restrictions": hcmc_restrictions, "meta": meta}, f, protocol=pickle.HIGHEST_PROTOCOL)
    print(
        f"[PBF] Xong trong {time.perf_counter()-t0:.1f}s -> {len(ways):,} ways "
        f"({n_named:,} có tên + {n_unnamed:,} hẻm/đường không tên), {len(hcmc_restrictions):,} cấm rẽ "
        f"| cache {cache_path.stat().st_size/1e6:.1f} MB"
    )
    return ways, hcmc_restrictions, meta


def _parse_mc_access(tags: dict[str, Any]) -> bool:
    hw = tags.get("highway", "")
    is_ferry = tags.get("route") == "ferry"
    if not is_ferry and hw not in MC_HIGHWAYS:
        return False
    if hw == "service":
        svc = str(tags.get("service", "")).lower().strip()
        if svc in EXCLUDED_MC_SERVICES:
            return False
    mc = str(tags.get("motorcycle", "")).lower().strip()
    if mc == "no":
        return False
    mv = str(tags.get("motor_vehicle", "")).lower().strip()
    acc = str(tags.get("access", "")).lower().strip()
    if (mv == "no" or acc in {"no", "private"}) and mc not in {"yes", "designated", "permissive"}:
        return False
    return True


def _parse_mc_oneway(tags: dict[str, Any]) -> str:
    ow_mc = str(tags.get("oneway:motorcycle", "")).lower().strip()
    ow = ow_mc if ow_mc else str(tags.get("oneway", "")).lower().strip()
    if not ow and tags.get("junction") in {"roundabout", "circular"}:
        ow = "yes"
    if ow in {"yes", "1", "true"}:
        return "fwd"
    if ow in {"-1", "reverse"}:
        return "bwd"
    return "both"


def _parse_turn_restrictions(
    restrictions: list[dict[str, Any]],
    valid_way_ids: set[int],
) -> tuple[set[tuple[int, int, int]], dict[tuple[int, int], set[int]], dict[str, int]]:
    no_turns: set[tuple[int, int, int]] = set()
    only_turns: dict[tuple[int, int], set[int]] = defaultdict(set)
    skipped_except = 0
    skipped_shape = 0
    skipped_missing = 0

    for rel in restrictions:
        tags = rel.get("tags") or {}
        if tags.get("type") != "restriction":
            continue
        exc_raw = str(tags.get("except", "")).lower()
        if exc_raw:
            exc_tokens = {t.strip() for t in re.split(r"[;,]", exc_raw) if t.strip()}
            if exc_tokens & {"motorcycle", "moped", "mofa", "motor_vehicle"}:
                skipped_except += 1
                continue
        members = rel.get("members") or []
        froms = [m for m in members if m.get("role") == "from" and m.get("type") in ("w", "way")]
        vias = [m for m in members if m.get("role") == "via" and m.get("type") in ("n", "node")]
        tos = [m for m in members if m.get("role") == "to" and m.get("type") in ("w", "way")]
        if len(froms) != 1 or len(vias) != 1 or len(tos) != 1:
            skipped_shape += 1
            continue
        fw, vn, tw = int(froms[0]["ref"]), int(vias[0]["ref"]), int(tos[0]["ref"])
        if fw not in valid_way_ids or tw not in valid_way_ids:
            skipped_missing += 1
            continue
        rtype = str(tags.get("restriction:motorcycle") or tags.get("restriction") or "").lower().strip()
        if rtype.startswith("no_"):
            no_turns.add((fw, vn, tw))
        elif rtype.startswith("only_"):
            only_turns[(fw, vn)].add(tw)

    return no_turns, only_turns, {
        "n_no_turns": len(no_turns),
        "n_only_turn_keys": len(only_turns),
        "skipped_except_mc": skipped_except,
        "skipped_non_simple_shape": skipped_shape,
        "skipped_missing_way": skipped_missing,
    }


def _extract_street_keys(tags: dict[str, Any]) -> list[str]:
    raw_names: list[str] = []
    for tk in ("name", "name:vi", "alt_name", "old_name", "short_name", "official_name"):
        val = tags.get(tk)
        if val:
            raw_names.extend([x.strip() for x in str(val).split(";") if x.strip()])
    if not raw_names:
        return []
    out: list[str] = []
    seen: set[str] = set()
    for rn in raw_names:
        for k in expand_street_keys(rn):
            if k not in seen:
                seen.add(k)
                out.append(k)
    return out


def _build_segment_spatial_index(
    chains: list[dict[str, Any]],
    sample_step_m: float = 40.0,
) -> dict[str, Any]:
    """Xây chỉ mục segment liên tục (mảng numpy vectorized + cKDTree lấy mẫu dày <= 40 m) để chiếu cạnh tức thì."""
    p0_x: list[float] = []
    p0_y: list[float] = []
    p1_x: list[float] = []
    p1_y: list[float] = []
    seg_chain_idx: list[int] = []
    seg_d_start: list[float] = []
    seg_d_len: list[float] = []
    seg_t_start: list[float] = []
    seg_t_len: list[float] = []

    sample_x: list[float] = []
    sample_y: list[float] = []
    sample_seg_id: list[int] = []

    street_segs: dict[str, list[int]] = defaultdict(list)

    for c_idx, ch in enumerate(chains):
        pts = ch["pts_xy"]
        cum_d = ch["cum_d"]
        cum_t = ch["cum_t"]
        skeys = ch["street_keys"]
        k_pts = len(pts)
        for i in range(k_pts - 1):
            x0, y0 = float(pts[i, 0]), float(pts[i, 1])
            x1, y1 = float(pts[i + 1, 0]), float(pts[i + 1, 1])
            dl = float(cum_d[i + 1] - cum_d[i])
            tl = float(cum_t[i + 1] - cum_t[i])
            s_id = len(seg_chain_idx)
            p0_x.append(x0)
            p0_y.append(y0)
            p1_x.append(x1)
            p1_y.append(y1)
            seg_chain_idx.append(c_idx)
            seg_d_start.append(float(cum_d[i]))
            seg_d_len.append(dl)
            seg_t_start.append(float(cum_t[i]))
            seg_t_len.append(tl)

            for sk in skeys:
                street_segs[sk].append(s_id)

            # Lấy mẫu điểm dọc đoạn dài để cKDTree luôn tìm trúng đoạn thẳng dài (> 80 m)
            n_samp = max(1, int(math.ceil(dl / sample_step_m)))
            for m in range(n_samp):
                frac = (m + 0.5) / n_samp
                sample_x.append(x0 + frac * (x1 - x0))
                sample_y.append(y0 + frac * (y1 - y0))
                sample_seg_id.append(s_id)

    seg_arrays = {
        "p0_x": np.asarray(p0_x, dtype=np.float64),
        "p0_y": np.asarray(p0_y, dtype=np.float64),
        "p1_x": np.asarray(p1_x, dtype=np.float64),
        "p1_y": np.asarray(p1_y, dtype=np.float64),
        "chain_idx": np.asarray(seg_chain_idx, dtype=np.int32),
        "d_start": np.asarray(seg_d_start, dtype=np.float64),
        "d_len": np.asarray(seg_d_len, dtype=np.float64),
        "t_start": np.asarray(seg_t_start, dtype=np.float64),
        "t_len": np.asarray(seg_t_len, dtype=np.float64),
        "sample_seg_id": np.asarray(sample_seg_id, dtype=np.int32),
        "tree": cKDTree(np.column_stack([sample_x, sample_y])),
        "street_segs": {k: np.asarray(v, dtype=np.int32) for k, v in street_segs.items()},
    }
    return seg_arrays


def _project_point_to_segs(
    px: float,
    py: float,
    seg_ids: np.ndarray,
    seg_idx: dict[str, Any],
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Chiếu điểm (px, py) lên tập đoạn `seg_ids`. Trả về (d_perp, t_frac, ux, uy)."""
    x0 = seg_idx["p0_x"][seg_ids]
    y0 = seg_idx["p0_y"][seg_ids]
    vx = seg_idx["p1_x"][seg_ids] - x0
    vy = seg_idx["p1_y"][seg_ids] - y0
    len2 = vx * vx + vy * vy
    safe_l2 = np.where(len2 > 1e-9, len2, 1.0)
    t = np.where(len2 > 1e-9, np.clip(((px - x0) * vx + (py - y0) * vy) / safe_l2, 0.0, 1.0), 0.0)
    qx = x0 + t * vx
    qy = y0 + t * vy
    d_perp = np.hypot(px - qx, py - qy)
    l_norm = np.sqrt(safe_l2)
    return d_perp, t, vx / l_norm, vy / l_norm


def build_contracted_mc_graph(
    ways: dict[int, dict[str, Any]],
    restrictions: list[dict[str, Any]],
) -> dict[str, Any]:
    """Xây đồ thị Xe máy có hướng + nén bậc-2 bảo toàn 100% + tách nút ảo cấm rẽ."""
    t0 = time.perf_counter()
    mc_wids: list[int] = []
    node_occurrence: dict[int, int] = defaultdict(int)
    node_ways_count: dict[int, int] = defaultdict(int)

    for wid, w in ways.items():
        if not _parse_mc_access(w["tags"]):
            continue
        ns = w["nodes"]
        if len(ns) < 2:
            continue
        mc_wids.append(wid)
        for nid in ns:
            node_occurrence[nid] += 1
        for nid in set(ns):
            node_ways_count[nid] += 1

    valid_way_set = set(mc_wids)
    no_turns, only_turns, tr_stats = _parse_turn_restrictions(restrictions, valid_way_set)

    # Nút via của cấm rẽ bắt buộc là anchor
    restricted_osm_nodes: set[int] = set()
    for _, vn, _ in no_turns:
        restricted_osm_nodes.add(vn)
    for (_, vn) in only_turns:
        restricted_osm_nodes.add(vn)

    # Tạo danh sách chuỗi (chains) giữa các nút Anchor (bảo toàn 100% đường đi ngắn nhất)
    osm_to_anchor: dict[int, int] = {}
    anchor_deg: dict[int, int] = defaultdict(int)
    raw_chains: list[dict[str, Any]] = []
    oneway_counts = {"fwd": 0, "bwd": 0, "both": 0}
    ferry_chains = 0
    n_raw_osm_nodes = len(node_occurrence)

    def _get_anchor(nid: int) -> int:
        aid = osm_to_anchor.get(nid)
        if aid is None:
            aid = len(osm_to_anchor)
            osm_to_anchor[nid] = aid
        return aid

    for wid in mc_wids:
        w = ways[wid]
        tags = w["tags"]
        ns = w["nodes"]
        lats = w["lats"]
        lons = w["lons"]
        hw = tags.get("highway", "")
        is_ferry = tags.get("route") == "ferry"
        ow = _parse_mc_oneway(tags)
        oneway_counts[ow] += 1
        has_name = bool(tags.get("name") or tags.get("name:vi"))
        skeys = _extract_street_keys(tags)

        if is_ferry:
            speed_mps = 10.0 / 3.6
            ferry_wait_total = 180.0
        else:
            base_kmh = MC_SPEED_KMH.get(hw, 14.0)
            # Hẻm residential không tên chạy tốc độ hẻm (14 km/h)
            if hw == "residential" and not has_name:
                base_kmh = 14.0
            ms_kmh = _parse_maxspeed_kmh(tags.get("maxspeed"))
            eff_kmh = min(base_kmh, ms_kmh) if ms_kmh else base_kmh
            speed_mps = max(2.0, eff_kmh / 3.6)
            ferry_wait_total = 0.0

        # Tìm các vị trí cắt Anchor trên way này
        split_indices = [0]
        for i in range(1, len(ns) - 1):
            nid = ns[i]
            if node_ways_count[nid] > 1 or node_occurrence[nid] > 1 or nid in restricted_osm_nodes:
                split_indices.append(i)
        split_indices.append(len(ns) - 1)

        n_splits = len(split_indices) - 1
        ferry_wait_per_chain = ferry_wait_total / max(1, n_splits)

        for si in range(n_splits):
            i0, i1 = split_indices[si], split_indices[si + 1]
            u_osm, v_osm = ns[i0], ns[i1]
            if u_osm == v_osm and (i1 - i0) <= 1:
                continue
            u_a = _get_anchor(u_osm)
            v_a = _get_anchor(v_osm)
            pts_xy = np.column_stack(
                [
                    np.asarray(lons[i0 : i1 + 1], dtype=np.float64) * M_LON,
                    np.asarray(lats[i0 : i1 + 1], dtype=np.float64) * M_LAT,
                ]
            )
            seg_d = np.maximum(0.1, np.hypot(np.diff(pts_xy[:, 0]), np.diff(pts_xy[:, 1])))
            cum_d = np.concatenate([[0.0], np.cumsum(seg_d)])
            d_tot = float(cum_d[-1])
            seg_t = seg_d / speed_mps
            if ferry_wait_per_chain > 0.0:
                seg_t = seg_t + (ferry_wait_per_chain / len(seg_t))
            cum_t = np.concatenate([[0.0], np.cumsum(seg_t)])
            t_tot = float(cum_t[-1])

            anchor_deg[u_a] += 1
            anchor_deg[v_a] += 1
            if is_ferry:
                ferry_chains += 1

            raw_chains.append(
                {
                    "u": u_a,
                    "v": v_a,
                    "wid": wid,
                    "ow": ow,
                    "hw": hw,
                    "is_ferry": is_ferry,
                    "d_tot": d_tot,
                    "t_tot": t_tot,
                    "pts_xy": pts_xy,
                    "cum_d": cum_d,
                    "cum_t": cum_t,
                    "street_keys": skeys,
                }
            )

    n_anchor = len(osm_to_anchor)
    # Xây danh sách cạnh có hướng (cộng phạt giao lộ +3.5s khi vào nút bậc >= 3 trên đường lớn)
    edges_pen: list[tuple[int, int, int, float, float]] = []
    for ch in raw_chains:
        u, v, wid, ow, hw, d_tot, t_tot = ch["u"], ch["v"], ch["wid"], ch["ow"], ch["hw"], ch["d_tot"], ch["t_tot"]
        if ow in ("fwd", "both"):
            t_eff = t_tot + (3.5 if (anchor_deg[v] >= 3 and hw in MAJOR_SIGNAL_HIGHWAYS) else 0.0)
            edges_pen.append((u, v, wid, d_tot, t_eff))
        if ow in ("bwd", "both"):
            t_eff = t_tot + (3.5 if (anchor_deg[u] >= 3 and hw in MAJOR_SIGNAL_HIGHWAYS) else 0.0)
            edges_pen.append((v, u, wid, d_tot, t_eff))

    # Thành phần liên thông mạnh lớn nhất (main_scc) trên đồ thị Anchor
    bu = np.fromiter((e[0] for e in edges_pen), dtype=np.int32, count=len(edges_pen))
    bv = np.fromiter((e[1] for e in edges_pen), dtype=np.int32, count=len(edges_pen))
    bd = np.fromiter((e[3] for e in edges_pen), dtype=np.float64, count=len(edges_pen))
    G_base = csr_matrix((bd, (bu, bv)), shape=(n_anchor, n_anchor))
    _, labels = connected_components(G_base, directed=True, connection="strong")
    vals, cnts = np.unique(labels, return_counts=True)
    main_scc_id = vals[int(np.argmax(cnts))]
    main_scc_mask = labels == main_scc_id

    # Tách nút ảo cho các nút cấm rẽ
    restricted_anchors: set[int] = set()
    no_map: dict[tuple[int, int], set[int]] = defaultdict(set)
    only_map: dict[tuple[int, int], set[int]] = defaultdict(set)
    for fw, vn, tw in no_turns:
        if vn in osm_to_anchor:
            aid = osm_to_anchor[vn]
            restricted_anchors.add(aid)
            no_map[(aid, fw)].add(tw)
    for (fw, vn), tws in only_turns.items():
        if vn in osm_to_anchor:
            aid = osm_to_anchor[vn]
            restricted_anchors.add(aid)
            only_map[(aid, fw)].update(tws)

    incoming_ways: dict[int, set[int]] = defaultdict(set)
    for u, v, wid, _, _ in edges_pen:
        if v in restricted_anchors:
            incoming_ways[v].add(wid)

    start_node = np.arange(n_anchor, dtype=np.int32)
    end_node = np.arange(n_anchor, dtype=np.int32)
    next_id = n_anchor
    in_virt: dict[tuple[int, int], int] = {}

    edge_min: dict[tuple[int, int], tuple[float, float]] = {}

    def _add_edge(u_i: int, v_i: int, d_i: float, t_i: float) -> None:
        key = (u_i, v_i)
        prev = edge_min.get(key)
        if prev is None:
            edge_min[key] = (d_i, t_i)
        else:
            edge_min[key] = (min(prev[0], d_i), min(prev[1], t_i))

    for b in sorted(restricted_anchors):
        b_end = next_id
        next_id += 1
        end_node[b] = b_end
        _add_edge(b, b_end, EPS_ZERO, EPS_ZERO)
        for in_wid in sorted(incoming_ways[b]):
            vnode = next_id
            next_id += 1
            in_virt[(b, in_wid)] = vnode
            _add_edge(vnode, b_end, EPS_ZERO, EPS_ZERO)

    n_blocked = 0
    for u, v, wid, d_i, t_i in edges_pen:
        dest = in_virt[(v, wid)] if v in restricted_anchors else v
        if u not in restricted_anchors:
            _add_edge(u, dest, d_i, t_i)
        else:
            _add_edge(u, dest, d_i, t_i)
            for in_wid in incoming_ways[u]:
                forb = no_map.get((u, in_wid))
                only_r = only_map.get((u, in_wid))
                if (forb and wid in forb) or (only_r and wid not in only_r):
                    n_blocked += 1
                    continue
                _add_edge(in_virt[(u, in_wid)], dest, d_i, t_i)

    ku = np.fromiter((k[0] for k in edge_min), dtype=np.int32, count=len(edge_min))
    kv = np.fromiter((k[1] for k in edge_min), dtype=np.int32, count=len(edge_min))
    kd = np.fromiter((v[0] for v in edge_min.values()), dtype=np.float64, count=len(edge_min))
    kt = np.fromiter((v[1] for v in edge_min.values()), dtype=np.float64, count=len(edge_min))
    G_dist = csr_matrix((kd, (ku, kv)), shape=(next_id, next_id))
    G_time = csr_matrix((kt, (ku, kv)), shape=(next_id, next_id))

    # Giữ các chuỗi nằm hoàn toàn trong main_scc để chiếu cạnh
    scc_chains = [ch for ch in raw_chains if main_scc_mask[ch["u"]] and main_scc_mask[ch["v"]]]
    seg_idx = _build_segment_spatial_index(scc_chains, sample_step_m=40.0)

    stats = {
        "n_mc_ways": len(mc_wids),
        "n_raw_osm_nodes": n_raw_osm_nodes,
        "n_contracted_anchor_nodes": n_anchor,
        "contraction_ratio": round(n_raw_osm_nodes / max(1, n_anchor), 2),
        "n_split_nodes": next_id,
        "n_directed_edges": int(G_dist.nnz),
        "n_main_scc_anchors": int(main_scc_mask.sum()),
        "main_scc_pct": round(100.0 * float(main_scc_mask.sum()) / max(1, n_anchor), 2),
        "n_scc_chains": len(scc_chains),
        "n_scc_segments": len(seg_idx["chain_idx"]),
        "oneway_fwd_ways": oneway_counts["fwd"],
        "oneway_bwd_ways": oneway_counts["bwd"],
        "twoway_ways": oneway_counts["both"],
        "ferry_chains": ferry_chains,
        "n_restricted_anchors": len(restricted_anchors),
        "n_blocked_transitions": n_blocked,
        **tr_stats,
        "build_sec": round(time.perf_counter() - t0, 1),
    }
    print(f"[Graph-MC-V2] {stats}")
    return {
        "G_dist": G_dist,
        "G_time": G_time,
        "G_dist_T": G_dist.T.tocsr(),
        "G_time_T": G_time.T.tocsr(),
        "start_node": start_node,
        "end_node": end_node,
        "chains": scc_chains,
        "seg_idx": seg_idx,
        "stats": stats,
    }


def build_contracted_walk_graph(ways: dict[int, dict[str, Any]]) -> dict[str, Any]:
    """Xây đồ thị Đi bộ 2 chiều đầy đủ hẻm & đường bộ hành + nén bậc-2 bảo toàn 100%."""
    t0 = time.perf_counter()
    walk_wids: list[int] = []
    node_occ: dict[int, int] = defaultdict(int)
    node_wc: dict[int, int] = defaultdict(int)

    for wid, w in ways.items():
        tags = w["tags"]
        hw = tags.get("highway", "")
        is_ferry = tags.get("route") == "ferry"
        if not is_ferry and hw not in WALK_HIGHWAYS:
            continue
        if str(tags.get("foot", "")).lower().strip() == "no":
            continue
        if str(tags.get("access", "")).lower().strip() == "private" and str(tags.get("foot", "")).lower().strip() not in {"yes", "permissive"}:
            continue
        ns = w["nodes"]
        if len(ns) < 2:
            continue
        walk_wids.append(wid)
        for nid in ns:
            node_occ[nid] += 1
        for nid in set(ns):
            node_wc[nid] += 1

    osm_to_anchor: dict[int, int] = {}
    raw_chains: list[dict[str, Any]] = []
    edge_min: dict[tuple[int, int], float] = {}

    def _get_a(nid: int) -> int:
        aid = osm_to_anchor.get(nid)
        if aid is None:
            aid = len(osm_to_anchor)
            osm_to_anchor[nid] = aid
        return aid

    for wid in walk_wids:
        w = ways[wid]
        ns, lats, lons = w["nodes"], w["lats"], w["lons"]
        splits = [0]
        for i in range(1, len(ns) - 1):
            nid = ns[i]
            if node_wc[nid] > 1 or node_occ[nid] > 1:
                splits.append(i)
        splits.append(len(ns) - 1)
        for si in range(len(splits) - 1):
            i0, i1 = splits[si], splits[si + 1]
            if ns[i0] == ns[i1] and (i1 - i0) <= 1:
                continue
            u_a, v_a = _get_a(ns[i0]), _get_a(ns[i1])
            pts_xy = np.column_stack(
                [
                    np.asarray(lons[i0 : i1 + 1], dtype=np.float64) * M_LON,
                    np.asarray(lats[i0 : i1 + 1], dtype=np.float64) * M_LAT,
                ]
            )
            seg_d = np.maximum(0.1, np.hypot(np.diff(pts_xy[:, 0]), np.diff(pts_xy[:, 1])))
            cum_d = np.concatenate([[0.0], np.cumsum(seg_d)])
            d_tot = float(cum_d[-1])
            a, b = (u_a, v_a) if u_a < v_a else (v_a, u_a)
            prev = edge_min.get((a, b))
            if prev is None or d_tot < prev:
                edge_min[(a, b)] = d_tot
            raw_chains.append(
                {
                    "u": u_a,
                    "v": v_a,
                    "ow": "both",
                    "d_tot": d_tot,
                    "t_tot": d_tot / 1.25,
                    "pts_xy": pts_xy,
                    "cum_d": cum_d,
                    "cum_t": cum_d / 1.25,
                    "street_keys": [],
                }
            )

    n_a = len(osm_to_anchor)
    u_arr = np.empty(len(edge_min) * 2, dtype=np.int32)
    v_arr = np.empty(len(edge_min) * 2, dtype=np.int32)
    d_arr = np.empty(len(edge_min) * 2, dtype=np.float64)
    for idx, ((a, b), dm) in enumerate(edge_min.items()):
        u_arr[idx * 2] = a
        v_arr[idx * 2] = b
        d_arr[idx * 2] = dm
        u_arr[idx * 2 + 1] = b
        v_arr[idx * 2 + 1] = a
        d_arr[idx * 2 + 1] = dm

    G_walk = csr_matrix((d_arr, (u_arr, v_arr)), shape=(n_a, n_a))
    _, labels = connected_components(G_walk, directed=False)
    vals, cnts = np.unique(labels, return_counts=True)
    main_id = vals[int(np.argmax(cnts))]
    main_mask = labels == main_id

    comp_chains = [ch for ch in raw_chains if main_mask[ch["u"]] and main_mask[ch["v"]]]
    seg_idx = _build_segment_spatial_index(comp_chains, sample_step_m=40.0)

    stats = {
        "n_walk_ways": len(walk_wids),
        "n_raw_osm_nodes": len(node_occ),
        "n_contracted_anchor_nodes": n_a,
        "contraction_ratio": round(len(node_occ) / max(1, n_a), 2),
        "n_undirected_edges": len(edge_min),
        "n_main_comp_anchors": int(main_mask.sum()),
        "main_comp_pct": round(100.0 * float(main_mask.sum()) / max(1, n_a), 2),
        "n_comp_segments": len(seg_idx["chain_idx"]),
        "build_sec": round(time.perf_counter() - t0, 1),
    }
    print(f"[Graph-Walk-V2] {stats}")
    return {
        "G_dist": G_walk,
        "chains": comp_chains,
        "seg_idx": seg_idx,
        "stats": stats,
    }


def snap_points_edge_projection_mc(
    lats: np.ndarray,
    lons: np.ndarray,
    mc_graph: dict[str, Any],
    loai_hinh: np.ndarray | None = None,
    street_keys: np.ndarray | None = None,
    quan_huyen: np.ndarray | None = None,
    hn_parity: np.ndarray | None = None,
    parity_anchors: dict[str, dict[str, list[list[float]]]] | None = None,
    street_radius_m: float = 60.0,
) -> dict[str, np.ndarray]:
    """Chiếu vuông góc liên tục lên cạnh đường (kèm giải làn con lươn bằng quy luật Chẵn/Lẻ cho Nhà mặt tiền)."""
    n = len(lats)
    xy = np.column_stack([lons * M_LON, lats * M_LAT])
    seg_idx = mc_graph["seg_idx"]
    chains = mc_graph["chains"]
    start_node = mc_graph["start_node"]
    end_node = mc_graph["end_node"]

    # Truy vấn trước top 24 điểm mẫu segment gần nhất cho toàn bộ điểm
    _, cand_sample_i = seg_idx["tree"].query(xy, k=24)
    sample_seg_id = seg_idx["sample_seg_id"]
    street_segs_map = seg_idx["street_segs"]

    # Tiền xử lý parity anchor xy theo khóa (quan_huyen||street_key)
    par_xy_cache: dict[tuple[str, str], np.ndarray] = {}
    if parity_anchors:
        for k, obj in parity_anchors.items():
            for pl in ("even", "odd"):
                pts = obj.get(pl)
                if pts and len(pts) >= 2:
                    arr = np.asarray(pts, dtype=np.float64)
                    par_xy_cache[(k, pl)] = np.column_stack([arr[:, 0] * M_LON, arr[:, 1] * M_LAT])

    out_n1 = np.empty(n, dtype=np.int32)
    out_n2 = np.empty(n, dtype=np.int32)
    out_d1 = np.empty(n, dtype=np.float64)
    out_d2 = np.empty(n, dtype=np.float64)
    out_t1 = np.empty(n, dtype=np.float64)
    out_t2 = np.empty(n, dtype=np.float64)

    in_n1 = np.empty(n, dtype=np.int32)
    in_n2 = np.empty(n, dtype=np.int32)
    in_d1 = np.empty(n, dtype=np.float64)
    in_d2 = np.empty(n, dtype=np.float64)
    in_t1 = np.empty(n, dtype=np.float64)
    in_t2 = np.empty(n, dtype=np.float64)

    snap_perp = np.empty(n, dtype=np.float64)
    snapped_chain = np.empty(n, dtype=np.int32)
    snapped_d_pos = np.empty(n, dtype=np.float64)
    snapped_t_pos = np.empty(n, dtype=np.float64)
    street_snapped = np.zeros(n, dtype=bool)
    dual_cw_flag = np.zeros(n, dtype=bool)
    parity_resolved = np.zeros(n, dtype=bool)

    for i in range(n):
        px, py = float(xy[i, 0]), float(xy[i, 1])
        chosen_seg: int = -1
        chosen_d_perp: float = 1e9
        chosen_t: float = 0.0

        # Ưu tiên bắt đúng tên đường + giải con lươn cho Nhà mặt tiền
        is_front = loai_hinh is not None and loai_hinh[i] == "Nhà mặt tiền"
        if is_front and street_keys is not None:
            sk = street_keys[i]
            if sk and not (isinstance(sk, float) and math.isnan(sk)):
                s_cands = street_segs_map.get(str(sk))
                if s_cands is not None and len(s_cands) > 0:
                    # Lọc nhanh theo bbox 120 m quanh điểm
                    p0x = seg_idx["p0_x"][s_cands]
                    p0y = seg_idx["p0_y"][s_cands]
                    p1x = seg_idx["p1_x"][s_cands]
                    p1y = seg_idx["p1_y"][s_cands]
                    near_m = (
                        (np.minimum(p0x, p1x) - 120.0 <= px)
                        & (px <= np.maximum(p0x, p1x) + 120.0)
                        & (np.minimum(p0y, p1y) - 120.0 <= py)
                        & (py <= np.maximum(p0y, p1y) + 120.0)
                    )
                    sub_s = s_cands[near_m]
                    if len(sub_s) > 0:
                        dp, tf, ux, uy = _project_point_to_segs(px, py, sub_s, seg_idx)
                        best_k = int(np.argmin(dp))
                        if dp[best_k] <= street_radius_m:
                            chosen_seg = int(sub_s[best_k])
                            chosen_d_perp = float(dp[best_k])
                            chosen_t = float(tf[best_k])
                            street_snapped[i] = True

                            # Kiểm tra Đại lộ có Con lươn (2 làn 1 chiều ngược hướng cách <= 45 m)
                            close_idx = np.where(dp <= 45.0)[0]
                            if len(close_idx) >= 2:
                                ow_cands = []
                                for ci in close_idx:
                                    ch_c = chains[int(seg_idx["chain_idx"][sub_s[ci]])]
                                    ow_c = ch_c["ow"]
                                    if ow_c in ("fwd", "bwd"):
                                        sgn = 1.0 if ow_c == "fwd" else -1.0
                                        ow_cands.append((ci, float(dp[ci]), float(ux[ci] * sgn), float(uy[ci] * sgn)))
                                if len(ow_cands) >= 2:
                                    ow_cands.sort(key=lambda x: x[1])
                                    c_a = ow_cands[0]
                                    opp_list = [c for c in ow_cands[1:] if (c_a[2] * c[2] + c_a[3] * c[3]) < -0.5]
                                    if opp_list:
                                        c_b = opp_list[0]
                                        dual_cw_flag[i] = True
                                        # Thử giải làn bằng quy luật Chẵn/Lẻ OSM trong vòng 400 m
                                        if quan_huyen is not None and hn_parity is not None and hn_parity[i] in ("even", "odd"):
                                            par_pts = par_xy_cache.get((f"{quan_huyen[i]}||{sk}", str(hn_parity[i])))
                                            if par_pts is not None:
                                                d_par = np.hypot(par_pts[:, 0] - px, par_pts[:, 1] - py)
                                                near_par = par_pts[d_par <= 400.0]
                                                if len(near_par) >= 2:
                                                    # So khoảng cách của các mốc cùng chẵn/lẻ tới 2 làn ngược chiều
                                                    seg_a = int(sub_s[c_a[0]])
                                                    seg_b = int(sub_s[c_b[0]])
                                                    # Tính khoảng cách từ từng mốc cùng chẵn/lẻ tới đường thẳng chứa làn A vs làn B
                                                    xa0, ya0 = seg_idx["p0_x"][seg_a], seg_idx["p0_y"][seg_a]
                                                    xb0, yb0 = seg_idx["p0_x"][seg_b], seg_idx["p0_y"][seg_b]
                                                    # Vector pháp tuyến làn A
                                                    nx_a, ny_a = -c_a[3], c_a[2]
                                                    da_line = np.abs((near_par[:, 0] - xa0) * nx_a + (near_par[:, 1] - ya0) * ny_a)
                                                    db_line = np.abs((near_par[:, 0] - xb0) * nx_a + (near_par[:, 1] - yb0) * ny_a)
                                                    frac_b_closer = float(np.mean(db_line + 2.0 < da_line))
                                                    frac_a_closer = float(np.mean(da_line + 2.0 < db_line))
                                                    if frac_b_closer >= 0.75:
                                                        chosen_seg = seg_b
                                                        chosen_d_perp = float(dp[c_b[0]])
                                                        chosen_t = float(tf[c_b[0]])
                                                        parity_resolved[i] = True
                                                    elif frac_a_closer >= 0.75:
                                                        chosen_seg = seg_a
                                                        chosen_d_perp = float(dp[c_a[0]])
                                                        chosen_t = float(tf[c_a[0]])
                                                        parity_resolved[i] = True

        # Fallback (Nhà hẻm hoặc mặt tiền không có cạnh đường cùng tên <= 60 m): chiếu lên top 24 đoạn gần nhất (đã có đủ hẻm!)
        if chosen_seg < 0:
            c_segs = np.unique(sample_seg_id[cand_sample_i[i]])
            dp, tf, _, _ = _project_point_to_segs(px, py, c_segs, seg_idx)
            best_k = int(np.argmin(dp))
            chosen_seg = int(c_segs[best_k])
            chosen_d_perp = float(dp[best_k])
            chosen_t = float(tf[best_k])

        c_id = int(seg_idx["chain_idx"][chosen_seg])
        ch = chains[c_id]
        d_pos = float(seg_idx["d_start"][chosen_seg] + chosen_t * seg_idx["d_len"][chosen_seg])
        t_pos = float(seg_idx["t_start"][chosen_seg] + chosen_t * seg_idx["t_len"][chosen_seg])
        d_rem = max(0.0, ch["d_tot"] - d_pos)
        t_rem = max(0.0, ch["t_tot"] - t_pos)

        u_a, v_a, ow = ch["u"], ch["v"], ch["ow"]
        u_st, v_st = int(start_node[u_a]), int(start_node[v_a])
        u_en, v_en = int(end_node[u_a]), int(end_node[v_a])

        if ow == "fwd":
            # Đi ra phải đi về phía v_a; đi vào phải tới từ u_a
            out_n1[i], out_d1[i], out_t1[i] = v_st, d_rem, t_rem
            out_n2[i], out_d2[i], out_t2[i] = v_st, d_rem, t_rem
            in_n1[i], in_d1[i], in_t1[i] = u_en, d_pos, t_pos
            in_n2[i], in_d2[i], in_t2[i] = u_en, d_pos, t_pos
        elif ow == "bwd":
            # Đường 1 chiều ngược (v_a -> u_a)
            out_n1[i], out_d1[i], out_t1[i] = u_st, d_pos, t_pos
            out_n2[i], out_d2[i], out_t2[i] = u_st, d_pos, t_pos
            in_n1[i], in_d1[i], in_t1[i] = v_en, d_rem, t_rem
            in_n2[i], in_d2[i], in_t2[i] = v_en, d_rem, t_rem
        else:
            # Đường 2 chiều: được phép ra/vào cả 2 đầu u_a và v_a
            out_n1[i], out_d1[i], out_t1[i] = v_st, d_rem, t_rem
            out_n2[i], out_d2[i], out_t2[i] = u_st, d_pos, t_pos
            in_n1[i], in_d1[i], in_t1[i] = u_en, d_pos, t_pos
            in_n2[i], in_d2[i], in_t2[i] = v_en, d_rem, t_rem

        snap_perp[i] = chosen_d_perp
        snapped_chain[i] = c_id
        snapped_d_pos[i] = d_pos
        snapped_t_pos[i] = t_pos

    return {
        "out_n1": out_n1,
        "out_n2": out_n2,
        "out_d1": out_d1,
        "out_d2": out_d2,
        "out_t1": out_t1,
        "out_t2": out_t2,
        "in_n1": in_n1,
        "in_n2": in_n2,
        "in_d1": in_d1,
        "in_d2": in_d2,
        "in_t1": in_t1,
        "in_t2": in_t2,
        "snap_perp": snap_perp,
        "chain": snapped_chain,
        "d_pos": snapped_d_pos,
        "t_pos": snapped_t_pos,
        "street_snapped": street_snapped,
        "dual_cw_flag": dual_cw_flag,
        "parity_resolved": parity_resolved,
    }


def snap_points_edge_projection_walk(
    lats: np.ndarray,
    lons: np.ndarray,
    walk_graph: dict[str, Any],
) -> dict[str, np.ndarray]:
    """Chiếu vuông góc liên tục lên cạnh đồ thị Đi bộ 2 chiều."""
    n = len(lats)
    xy = np.column_stack([lons * M_LON, lats * M_LAT])
    seg_idx = walk_graph["seg_idx"]
    chains = walk_graph["chains"]
    _, cand_sample_i = seg_idx["tree"].query(xy, k=20)
    sample_seg_id = seg_idx["sample_seg_id"]

    n1 = np.empty(n, dtype=np.int32)
    n2 = np.empty(n, dtype=np.int32)
    d1 = np.empty(n, dtype=np.float64)
    d2 = np.empty(n, dtype=np.float64)
    snap_perp = np.empty(n, dtype=np.float64)
    chain_arr = np.empty(n, dtype=np.int32)
    d_pos_arr = np.empty(n, dtype=np.float64)

    for i in range(n):
        c_segs = np.unique(sample_seg_id[cand_sample_i[i]])
        dp, tf, _, _ = _project_point_to_segs(float(xy[i, 0]), float(xy[i, 1]), c_segs, seg_idx)
        bk = int(np.argmin(dp))
        s_id = int(c_segs[bk])
        c_id = int(seg_idx["chain_idx"][s_id])
        ch = chains[c_id]
        d_pos = float(seg_idx["d_start"][s_id] + tf[bk] * seg_idx["d_len"][s_id])
        n1[i], d1[i] = ch["u"], d_pos
        n2[i], d2[i] = ch["v"], max(0.0, ch["d_tot"] - d_pos)
        snap_perp[i] = float(dp[bk])
        chain_arr[i] = c_id
        d_pos_arr[i] = d_pos

    return {
        "n1": n1,
        "n2": n2,
        "d1": d1,
        "d2": d2,
        "snap_perp": snap_perp,
        "chain": chain_arr,
        "d_pos": d_pos_arr,
    }


def compute_all_network_features_v2(
    df: pd.DataFrame,
    coords_clean: pd.DataFrame,
    amenities: pd.DataFrame,
    mc_graph: dict[str, Any],
    walk_graph: dict[str, Any],
    parity_anchors: dict[str, dict[str, list[list[float]]]],
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Tính toàn bộ đặc trưng mạng lưới Vòng 2 (đủ hẻm + chiếu cạnh liên tục + tọa độ sạch Tầng 1)."""
    t_start = time.perf_counter()
    work = df[["property_id", "loai_hinh", "quan_huyen", "street_matched_key", "in_hedonic_core_landed"]].merge(
        coords_clean[["property_id", "vi_do_clean", "kinh_do_clean", "hn_parity", "in_hedonic_core_v2"]],
        on="property_id",
        how="inner",
        validate="one_to_one",
    )
    assert len(work) == 10_661

    p_lat = work["vi_do_clean"].to_numpy(dtype=np.float64)
    p_lon = work["kinh_do_clean"].to_numpy(dtype=np.float64)
    a_lat = amenities["Vi_do"].to_numpy(dtype=np.float64)
    a_lon = amenities["Kinh_do"].to_numpy(dtype=np.float64)
    a_groups = amenities["nhom_chuc_nang"].to_numpy()
    n_p = len(work)

    # 1) Bắt điểm chiếu cạnh liên tục cho 10.661 BĐS, 2.861 Tiện ích và CBD Quận 1
    t0 = time.perf_counter()
    p_mc = snap_points_edge_projection_mc(
        p_lat,
        p_lon,
        mc_graph,
        loai_hinh=work["loai_hinh"].to_numpy(),
        street_keys=work["street_matched_key"].to_numpy(),
        quan_huyen=work["quan_huyen"].to_numpy(),
        hn_parity=work["hn_parity"].to_numpy(),
        parity_anchors=parity_anchors,
        street_radius_m=60.0,
    )
    a_mc = snap_points_edge_projection_mc(a_lat, a_lon, mc_graph)
    cbd_mc = snap_points_edge_projection_mc(np.array([CBD_LAT]), np.array([CBD_LON]), mc_graph)

    p_wk = snap_points_edge_projection_walk(p_lat, p_lon, walk_graph)
    a_wk = snap_points_edge_projection_walk(a_lat, a_lon, walk_graph)
    cbd_wk = snap_points_edge_projection_walk(np.array([CBD_LAT]), np.array([CBD_LON]), walk_graph)

    is_front = work["loai_hinh"].to_numpy() == "Nhà mặt tiền"
    is_alley = work["loai_hinh"].to_numpy() == "Nhà hẻm"
    core_v2 = work["in_hedonic_core_v2"].to_numpy(dtype=bool)
    snap_stats = {
        "snap_sec": round(time.perf_counter() - t0, 1),
        "frontage_street_snapped_pct": round(100.0 * float(p_mc["street_snapped"][core_v2 & is_front].mean()), 2),
        "frontage_dual_cw_detected": int(p_mc["dual_cw_flag"][core_v2 & is_front].sum()),
        "frontage_parity_resolved": int(p_mc["parity_resolved"][core_v2 & is_front].sum()),
        "mc_snap_perp_median_frontage_m": round(float(np.median(p_mc["snap_perp"][core_v2 & is_front])), 2),
        "mc_snap_perp_median_alley_m": round(float(np.median(p_mc["snap_perp"][core_v2 & is_alley])), 2),
        "mc_snap_perp_p90_alley_m": round(float(np.percentile(p_mc["snap_perp"][core_v2 & is_alley], 90)), 2),
        "walk_snap_perp_median_core_m": round(float(np.median(p_wk["snap_perp"][core_v2])), 2),
    }
    print(f"[Snap-V2] {snap_stats}")

    # 2) Khoảng cách & thời gian tới CBD Quận 1 (UNBOUNDED Dijkstra, chiếu cạnh liên tục cả 2 đầu)
    t1 = time.perf_counter()
    hav_cbd = _haversine_vec_m(p_lat, p_lon, CBD_LAT, CBD_LON)

    # Chiều ĐI (Prop -> CBD): Dijkstra trên G^T từ 2 đầu vào của CBD (in_n1, in_n2)
    cbd_in_nodes = np.unique([int(cbd_mc["in_n1"][0]), int(cbd_mc["in_n2"][0])])
    d_gt_cbd = dijkstra(mc_graph["G_dist_T"], directed=True, indices=cbd_in_nodes)
    t_gt_cbd = dijkstra(mc_graph["G_time_T"], directed=True, indices=cbd_in_nodes)
    cbd_in_map = {int(nd): idx for idx, nd in enumerate(cbd_in_nodes)}

    d_cbd_fwd_raw = np.full(n_p, np.inf, dtype=np.float64)
    t_cbd_fwd_raw = np.full(n_p, np.inf, dtype=np.float64)
    for c_nd, c_d_in, c_t_in in [
        (int(cbd_mc["in_n1"][0]), float(cbd_mc["in_d1"][0]), float(cbd_mc["in_t1"][0])),
        (int(cbd_mc["in_n2"][0]), float(cbd_mc["in_d2"][0]), float(cbd_mc["in_t2"][0])),
    ]:
        row_d = d_gt_cbd[cbd_in_map[c_nd]]
        row_t = t_gt_cbd[cbd_in_map[c_nd]]
        cand_d = np.minimum(row_d[p_mc["out_n1"]] + p_mc["out_d1"], row_d[p_mc["out_n2"]] + p_mc["out_d2"]) + c_d_in
        cand_t = np.minimum(row_t[p_mc["out_n1"]] + p_mc["out_t1"], row_t[p_mc["out_n2"]] + p_mc["out_t2"]) + c_t_in
        d_cbd_fwd_raw = np.minimum(d_cbd_fwd_raw, cand_d)
        t_cbd_fwd_raw = np.minimum(t_cbd_fwd_raw, cand_t)

    # Chiều VỀ (CBD -> Prop): Dijkstra trên G từ 2 đầu ra của CBD (out_n1, out_n2)
    cbd_out_nodes = np.unique([int(cbd_mc["out_n1"][0]), int(cbd_mc["out_n2"][0])])
    d_g_cbd = dijkstra(mc_graph["G_dist"], directed=True, indices=cbd_out_nodes)
    t_g_cbd = dijkstra(mc_graph["G_time"], directed=True, indices=cbd_out_nodes)
    cbd_out_map = {int(nd): idx for idx, nd in enumerate(cbd_out_nodes)}

    d_cbd_bwd_raw = np.full(n_p, np.inf, dtype=np.float64)
    t_cbd_bwd_raw = np.full(n_p, np.inf, dtype=np.float64)
    for c_nd, c_d_out, c_t_out in [
        (int(cbd_mc["out_n1"][0]), float(cbd_mc["out_d1"][0]), float(cbd_mc["out_t1"][0])),
        (int(cbd_mc["out_n2"][0]), float(cbd_mc["out_d2"][0]), float(cbd_mc["out_t2"][0])),
    ]:
        row_d = d_g_cbd[cbd_out_map[c_nd]]
        row_t = t_g_cbd[cbd_out_map[c_nd]]
        cand_d = c_d_out + np.minimum(row_d[p_mc["in_n1"]] + p_mc["in_d1"], row_d[p_mc["in_n2"]] + p_mc["in_d2"])
        cand_t = c_t_out + np.minimum(row_t[p_mc["in_n1"]] + p_mc["in_t1"], row_t[p_mc["in_n2"]] + p_mc["in_t2"])
        d_cbd_bwd_raw = np.minimum(d_cbd_bwd_raw, cand_d)
        t_cbd_bwd_raw = np.minimum(t_cbd_bwd_raw, cand_t)

    # Đi bộ về CBD
    cbd_wk_nodes = np.unique([int(cbd_wk["n1"][0]), int(cbd_wk["n2"][0])])
    dw_cbd = dijkstra(walk_graph["G_dist"], directed=False, indices=cbd_wk_nodes)
    cbd_wk_map = {int(nd): idx for idx, nd in enumerate(cbd_wk_nodes)}
    d_cbd_walk_raw = np.full(n_p, np.inf, dtype=np.float64)
    for c_nd, c_dw in [
        (int(cbd_wk["n1"][0]), float(cbd_wk["d1"][0])),
        (int(cbd_wk["n2"][0]), float(cbd_wk["d2"][0])),
    ]:
        rw = dw_cbd[cbd_wk_map[c_nd]]
        d_cbd_walk_raw = np.minimum(d_cbd_walk_raw, c_dw + np.minimum(rw[p_wk["n1"]] + p_wk["d1"], rw[p_wk["n2"]] + p_wk["d2"]))

    cbd_snap_sum = p_mc["snap_perp"] + float(cbd_mc["snap_perp"][0])
    net_cbd_fwd = np.maximum(hav_cbd, d_cbd_fwd_raw + 0.5 * cbd_snap_sum)
    net_cbd_bwd = np.maximum(hav_cbd, d_cbd_bwd_raw + 0.5 * cbd_snap_sum)
    net_cbd_rt = 0.5 * (net_cbd_fwd + net_cbd_bwd)
    net_cbd_asym = np.abs(net_cbd_fwd - net_cbd_bwd)
    net_cbd_circuity = net_cbd_rt / np.maximum(hav_cbd, 1.0)

    time_cbd_fwd_min = (t_cbd_fwd_raw + cbd_snap_sum / 3.5) / 60.0
    time_cbd_bwd_min = (t_cbd_bwd_raw + cbd_snap_sum / 3.5) / 60.0
    time_cbd_rt_min = 0.5 * (time_cbd_fwd_min + time_cbd_bwd_min)
    walk_cbd_m = np.maximum(hav_cbd, d_cbd_walk_raw + 0.5 * (p_wk["snap_perp"] + float(cbd_wk["snap_perp"][0])))

    print(
        f"[CBD-V2] Xong trong {time.perf_counter()-t1:.2f}s | Finite={int(np.isfinite(net_cbd_rt).sum())}/{n_p} | "
        f"Median circuity={np.nanmedian(net_cbd_circuity[core_v2]):.3f}x | Median |fwd-bwd|={np.nanmedian(net_cbd_asym[core_v2]):.1f}m"
    )

    out: dict[str, Any] = {
        "property_id": work["property_id"].to_numpy(),
        "mc_snap_perp_m": np.round(p_mc["snap_perp"], 2),
        "mc_street_snapped": p_mc["street_snapped"],
        "mc_dual_carriageway": p_mc["dual_cw_flag"],
        "mc_parity_resolved": p_mc["parity_resolved"],
        "walk_snap_perp_m": np.round(p_wk["snap_perp"], 2),
        "hav_dist_cbd_clean_m": np.round(hav_cbd, 2),
        "net_cbd_fwd_m": np.round(net_cbd_fwd, 2),
        "net_cbd_bwd_m": np.round(net_cbd_bwd, 2),
        "net_cbd_roundtrip_m": np.round(net_cbd_rt, 2),
        "net_cbd_asym_m": np.round(net_cbd_asym, 2),
        "net_cbd_circuity": np.round(net_cbd_circuity, 4),
        "time_cbd_fwd_min": np.round(time_cbd_fwd_min, 3),
        "time_cbd_bwd_min": np.round(time_cbd_bwd_min, 3),
        "time_cbd_roundtrip_min": np.round(time_cbd_rt_min, 3),
        "walk_cbd_m": np.round(walk_cbd_m, 2),
    }

    # 3) Ma trận BĐS (10.661) x Tiện ích (2.861) cho Haversine clean + Xe máy + Đi bộ
    hav_cnt_500_clean = {s: np.zeros(n_p, dtype=np.int32) for s in AMENITY_SLUGS}
    hav_cnt_1000_clean = {s: np.zeros(n_p, dtype=np.int32) for s in AMENITY_SLUGS}
    hav_cnt_2000_clean = {s: np.zeros(n_p, dtype=np.int32) for s in AMENITY_SLUGS}
    hav_min_clean = {s: np.full(n_p, np.inf, dtype=np.float64) for s in AMENITY_SLUGS}

    net_min_d = {s: np.full(n_p, np.inf, dtype=np.float64) for s in AMENITY_SLUGS}
    net_min_asym = {s: np.full(n_p, np.nan, dtype=np.float64) for s in AMENITY_SLUGS}
    net_cnt_500 = {s: np.zeros(n_p, dtype=np.int32) for s in AMENITY_SLUGS}
    net_cnt_1000 = {s: np.zeros(n_p, dtype=np.int32) for s in AMENITY_SLUGS}
    net_cnt_2000 = {s: np.zeros(n_p, dtype=np.int32) for s in AMENITY_SLUGS}
    net_fwd_cnt_1000 = {s: np.zeros(n_p, dtype=np.int32) for s in AMENITY_SLUGS}

    time_min_s = {s: np.full(n_p, np.inf, dtype=np.float64) for s in AMENITY_SLUGS}
    iso_cnt_3m = {s: np.zeros(n_p, dtype=np.int32) for s in AMENITY_SLUGS}
    iso_cnt_5m = {s: np.zeros(n_p, dtype=np.int32) for s in AMENITY_SLUGS}

    walk_min_d = {s: np.full(n_p, np.inf, dtype=np.float64) for s in AMENITY_SLUGS}
    walk_cnt_400 = {s: np.zeros(n_p, dtype=np.int32) for s in AMENITY_SLUGS}
    walk_cnt_500 = {s: np.zeros(n_p, dtype=np.int32) for s in AMENITY_SLUGS}
    walk_cnt_800 = {s: np.zeros(n_p, dtype=np.int32) for s in AMENITY_SLUGS}
    walk_cnt_1000 = {s: np.zeros(n_p, dtype=np.int32) for s in AMENITY_SLUGS}

    # --- 3A) Xe máy: chạy Dijkstra theo batch tiện ích (mỗi tiện ích chiếu tới 1 hoặc 2 anchor đầu mút) ---
    pair_stats_by_group: dict[str, list[np.ndarray]] = {s: [] for s in AMENITY_SLUGS}
    n_amen = len(amenities)
    AMEN_BATCH = 60
    t2 = time.perf_counter()
    print(f"[Amenities-MC-V2] Chạy Dijkstra chiếu cạnh liên tục trên {n_amen:,} tiện ích (batch={AMEN_BATCH})...")

    p_out1, p_out2 = p_mc["out_n1"], p_mc["out_n2"]
    p_od1, p_od2 = p_mc["out_d1"], p_mc["out_d2"]
    p_ot1, p_ot2 = p_mc["out_t1"], p_mc["out_t2"]
    p_in1, p_in2 = p_mc["in_n1"], p_mc["in_n2"]
    p_id1, p_id2 = p_mc["in_d1"], p_mc["in_d2"]
    p_it1, p_it2 = p_mc["in_t1"], p_mc["in_t2"]
    p_ch = p_mc["chain"]
    p_dp = p_mc["d_pos"]
    p_tp = p_mc["t_pos"]
    p_sp = p_mc["snap_perp"]

    for b0 in range(0, n_amen, AMEN_BATCH):
        b1 = min(n_amen, b0 + AMEN_BATCH)
        # Gom các nút anchor duy nhất của batch này
        u_in_nodes = np.unique(np.concatenate([a_mc["in_n1"][b0:b1], a_mc["in_n2"][b0:b1]]))
        u_out_nodes = np.unique(np.concatenate([a_mc["out_n1"][b0:b1], a_mc["out_n2"][b0:b1]]))
        in_map = {int(nd): idx for idx, nd in enumerate(u_in_nodes)}
        out_map = {int(nd): idx for idx, nd in enumerate(u_out_nodes)}

        # Chiều ĐI (Prop -> Amenity): G^T từ a_in_nodes, đọc tại p_out1 & p_out2
        d_fwd_all = dijkstra(mc_graph["G_dist_T"], directed=True, indices=u_in_nodes, limit=6500.0)
        t_fwd_all = dijkstra(mc_graph["G_time_T"], directed=True, indices=u_in_nodes, limit=950.0)
        # Chiều VỀ (Amenity -> Prop): G từ a_out_nodes, đọc tại p_in1 & p_in2
        d_bwd_all = dijkstra(mc_graph["G_dist"], directed=True, indices=u_out_nodes, limit=6500.0)
        t_bwd_all = dijkstra(mc_graph["G_time"], directed=True, indices=u_out_nodes, limit=950.0)

        for a_idx in range(b0, b1):
            slug = str(a_groups[a_idx])
            hav_row = _haversine_vec_m(p_lat, p_lon, float(a_lat[a_idx]), float(a_lon[a_idx]))
            hav_cnt_500_clean[slug] += (hav_row <= 500.0).astype(np.int32)
            hav_cnt_1000_clean[slug] += (hav_row <= 1000.0).astype(np.int32)
            hav_cnt_2000_clean[slug] += (hav_row <= 2000.0).astype(np.int32)
            hav_min_clean[slug] = np.minimum(hav_min_clean[slug], hav_row)

            # Chiều ĐI: min trên 2 đầu vào của tiện ích × 2 đầu ra của BĐS
            i1, i2 = in_map[int(a_mc["in_n1"][a_idx])], in_map[int(a_mc["in_n2"][a_idx])]
            r_df1 = d_fwd_all[i1]
            df_row = np.minimum(r_df1[p_out1] + p_od1, r_df1[p_out2] + p_od2) + float(a_mc["in_d1"][a_idx])
            r_tf1 = t_fwd_all[i1]
            tf_row = np.minimum(r_tf1[p_out1] + p_ot1, r_tf1[p_out2] + p_ot2) + float(a_mc["in_t1"][a_idx])
            if i2 != i1:
                r_df2 = d_fwd_all[i2]
                df_row = np.minimum(df_row, np.minimum(r_df2[p_out1] + p_od1, r_df2[p_out2] + p_od2) + float(a_mc["in_d2"][a_idx]))
                r_tf2 = t_fwd_all[i2]
                tf_row = np.minimum(tf_row, np.minimum(r_tf2[p_out1] + p_ot1, r_tf2[p_out2] + p_ot2) + float(a_mc["in_t2"][a_idx]))

            # Chiều VỀ: min trên 2 đầu ra của tiện ích × 2 đầu vào của BĐS
            o1, o2 = out_map[int(a_mc["out_n1"][a_idx])], out_map[int(a_mc["out_n2"][a_idx])]
            r_db1 = d_bwd_all[o1]
            db_row = float(a_mc["out_d1"][a_idx]) + np.minimum(r_db1[p_in1] + p_id1, r_db1[p_in2] + p_id2)
            r_tb1 = t_bwd_all[o1]
            tb_row = float(a_mc["out_t1"][a_idx]) + np.minimum(r_tb1[p_in1] + p_it1, r_tb1[p_in2] + p_it2)
            if o2 != o1:
                r_db2 = d_bwd_all[o2]
                db_row = np.minimum(db_row, float(a_mc["out_d2"][a_idx]) + np.minimum(r_db2[p_in1] + p_id1, r_db2[p_in2] + p_id2))
                r_tb2 = t_bwd_all[o2]
                tb_row = np.minimum(tb_row, float(a_mc["out_t2"][a_idx]) + np.minimum(r_tb2[p_in1] + p_it1, r_tb2[p_in2] + p_it2))

            # Xử lý chính xác trường hợp BĐS và Tiện ích nằm trên CÙNG 1 chuỗi cạnh
            same_c = p_ch == int(a_mc["chain"][a_idx])
            if np.any(same_c):
                ow_sc = mc_graph["chains"][int(a_mc["chain"][a_idx])]["ow"]
                adp, atp = float(a_mc["d_pos"][a_idx]), float(a_mc["t_pos"][a_idx])
                if ow_sc == "both":
                    dd = np.abs(p_dp[same_c] - adp)
                    dt = np.abs(p_tp[same_c] - atp)
                    df_row[same_c] = np.minimum(df_row[same_c], dd)
                    db_row[same_c] = np.minimum(db_row[same_c], dd)
                    tf_row[same_c] = np.minimum(tf_row[same_c], dt)
                    tb_row[same_c] = np.minimum(tb_row[same_c], dt)
                elif ow_sc == "fwd":
                    fwd_ok = same_c & (p_dp <= adp)
                    bwd_ok = same_c & (p_dp >= adp)
                    if np.any(fwd_ok):
                        df_row[fwd_ok] = np.minimum(df_row[fwd_ok], adp - p_dp[fwd_ok])
                        tf_row[fwd_ok] = np.minimum(tf_row[fwd_ok], atp - p_tp[fwd_ok])
                    if np.any(bwd_ok):
                        db_row[bwd_ok] = np.minimum(db_row[bwd_ok], p_dp[bwd_ok] - adp)
                        tb_row[bwd_ok] = np.minimum(tb_row[bwd_ok], p_tp[bwd_ok] - atp)
                else:
                    fwd_ok = same_c & (p_dp >= adp)
                    bwd_ok = same_c & (p_dp <= adp)
                    if np.any(fwd_ok):
                        df_row[fwd_ok] = np.minimum(df_row[fwd_ok], p_dp[fwd_ok] - adp)
                        tf_row[fwd_ok] = np.minimum(tf_row[fwd_ok], p_tp[fwd_ok] - atp)
                    if np.any(bwd_ok):
                        db_row[bwd_ok] = np.minimum(db_row[bwd_ok], adp - p_dp[bwd_ok])
                        tb_row[bwd_ok] = np.minimum(tb_row[bwd_ok], atp - p_tp[bwd_ok])

            snap_sum = p_sp + float(a_mc["snap_perp"][a_idx])
            d_fwd = np.maximum(hav_row, df_row + 0.5 * snap_sum)
            d_bwd = np.maximum(hav_row, db_row + 0.5 * snap_sum)
            d_rt = 0.5 * (d_fwd + d_bwd)
            d_asym = np.abs(d_fwd - d_bwd)

            t_fwd = tf_row + snap_sum / 3.5
            t_bwd = tb_row + snap_sum / 3.5
            t_rt = 0.5 * (t_fwd + t_bwd)

            net_cnt_500[slug] += (d_rt <= 500.0).astype(np.int32)
            net_cnt_1000[slug] += (d_rt <= 1000.0).astype(np.int32)
            net_cnt_2000[slug] += (d_rt <= 2000.0).astype(np.int32)
            net_fwd_cnt_1000[slug] += (d_fwd <= 1000.0).astype(np.int32)

            better = (d_rt <= 5000.0) & (d_rt < net_min_d[slug])
            if np.any(better):
                net_min_d[slug][better] = d_rt[better]
                net_min_asym[slug][better] = d_asym[better]

            iso_cnt_3m[slug] += (t_rt <= 180.0).astype(np.int32)
            iso_cnt_5m[slug] += (t_rt <= 300.0).astype(np.int32)
            t_better = (t_rt <= 950.0) & (t_rt < time_min_s[slug])
            if np.any(t_better):
                time_min_s[slug][t_better] = t_rt[t_better]

            sel = core_v2 & (hav_row <= 1000.0) & np.isfinite(d_rt) & (hav_row >= 20.0)
            if np.any(sel):
                pair_stats_by_group[slug].append(np.column_stack([hav_row[sel], d_rt[sel], d_asym[sel]]))

        if (b1 % 600 == 0) or (b1 == n_amen):
            print(f"  MC-V2 batch {b1:,}/{n_amen:,} ({time.perf_counter()-t2:.1f}s)")

    # --- 3B) Đi bộ 2 chiều (đủ hẻm + bộ hành) ---
    t3 = time.perf_counter()
    WBATCH = 100
    print(f"[Amenities-Walk-V2] Chạy Dijkstra đi bộ trên {n_amen:,} tiện ích (batch={WBATCH})...")
    pw_n1, pw_n2 = p_wk["n1"], p_wk["n2"]
    pw_d1, pw_d2 = p_wk["d1"], p_wk["d2"]
    pw_ch, pw_dp, pw_sp = p_wk["chain"], p_wk["d_pos"], p_wk["snap_perp"]

    for b0 in range(0, n_amen, WBATCH):
        b1 = min(n_amen, b0 + WBATCH)
        u_w = np.unique(np.concatenate([a_wk["n1"][b0:b1], a_wk["n2"][b0:b1]]))
        w_map = {int(nd): idx for idx, nd in enumerate(u_w)}
        dw_all = dijkstra(walk_graph["G_dist"], directed=False, indices=u_w, limit=5500.0)

        for a_idx in range(b0, b1):
            slug = str(a_groups[a_idx])
            hav_row = _haversine_vec_m(p_lat, p_lon, float(a_lat[a_idx]), float(a_lon[a_idx]))
            w1, w2 = w_map[int(a_wk["n1"][a_idx])], w_map[int(a_wk["n2"][a_idx])]
            r1 = dw_all[w1]
            dw_row = float(a_wk["d1"][a_idx]) + np.minimum(r1[pw_n1] + pw_d1, r1[pw_n2] + pw_d2)
            if w2 != w1:
                r2 = dw_all[w2]
                dw_row = np.minimum(dw_row, float(a_wk["d2"][a_idx]) + np.minimum(r2[pw_n1] + pw_d1, r2[pw_n2] + pw_d2))
            same_c = pw_ch == int(a_wk["chain"][a_idx])
            if np.any(same_c):
                dw_row[same_c] = np.minimum(dw_row[same_c], np.abs(pw_dp[same_c] - float(a_wk["d_pos"][a_idx])))

            d_walk = np.maximum(hav_row, dw_row + 0.5 * (pw_sp + float(a_wk["snap_perp"][a_idx])))
            walk_cnt_400[slug] += (d_walk <= 400.0).astype(np.int32)
            walk_cnt_500[slug] += (d_walk <= 500.0).astype(np.int32)
            walk_cnt_800[slug] += (d_walk <= 800.0).astype(np.int32)
            walk_cnt_1000[slug] += (d_walk <= 1000.0).astype(np.int32)
            wb = (d_walk <= 5000.0) & (d_walk < walk_min_d[slug])
            if np.any(wb):
                walk_min_d[slug][wb] = d_walk[wb]

        if (b1 % 800 == 0) or (b1 == n_amen):
            print(f"  Walk-V2 batch {b1:,}/{n_amen:,} ({time.perf_counter()-t3:.1f}s)")

    # Đóng gói toàn bộ cột đặc trưng
    for s in AMENITY_SLUGS:
        out[f"hav_cnt_{s}_500m_clean"] = hav_cnt_500_clean[s]
        out[f"hav_cnt_{s}_1000m_clean"] = hav_cnt_1000_clean[s]
        out[f"hav_cnt_{s}_2000m_clean"] = hav_cnt_2000_clean[s]
        out[f"hav_min_dist_{s}_clean_m"] = np.round(hav_min_clean[s], 2)

        md = net_min_d[s]
        has_mc = np.isfinite(md)
        out[f"net_min_dist_{s}_m"] = np.where(has_mc, np.round(md, 2), np.nan)
        out[f"net_has_{s}_5km"] = has_mc.astype(np.int8)
        out[f"net_nearest_asym_{s}_m"] = np.where(has_mc, np.round(net_min_asym[s], 2), np.nan)
        out[f"net_cnt_{s}_500m"] = net_cnt_500[s]
        out[f"net_cnt_{s}_1000m"] = net_cnt_1000[s]
        out[f"net_cnt_{s}_2000m"] = net_cnt_2000[s]
        out[f"net_fwd_cnt_{s}_1000m"] = net_fwd_cnt_1000[s]

        tm = time_min_s[s]
        has_tm = np.isfinite(tm)
        out[f"time_min_{s}_min"] = np.where(has_tm, np.round(tm / 60.0, 3), np.nan)
        out[f"iso_cnt_{s}_3min"] = iso_cnt_3m[s]
        out[f"iso_cnt_{s}_5min"] = iso_cnt_5m[s]

        wd = walk_min_d[s]
        has_w = np.isfinite(wd)
        out[f"walk_min_dist_{s}_m"] = np.where(has_w, np.round(wd, 2), np.nan)
        out[f"walk_cnt_{s}_400m"] = walk_cnt_400[s]
        out[f"walk_cnt_{s}_500m"] = walk_cnt_500[s]
        out[f"walk_cnt_{s}_800m"] = walk_cnt_800[s]
        out[f"walk_cnt_{s}_1000m"] = walk_cnt_1000[s]

    pair_summary = {}
    for s in AMENITY_SLUGS:
        chunks = pair_stats_by_group[s]
        if chunks:
            arr = np.vstack(chunks)
            circ = arr[:, 1] / arr[:, 0]
            pair_summary[s] = {
                "n_pairs_core_v2_1km": int(len(arr)),
                "median_circuity": round(float(np.median(circ)), 3),
                "p90_circuity": round(float(np.percentile(circ, 90)), 3),
                "median_asym_m": round(float(np.median(arr[:, 2])), 1),
                "p90_asym_m": round(float(np.percentile(arr[:, 2], 90)), 1),
                "pct_pairs_gt_1000m_net": round(float(100.0 * np.mean(arr[:, 1] > 1000.0)), 1),
                "pct_pairs_asym_gt_200m": round(float(100.0 * np.mean(arr[:, 2] > 200.0)), 1),
            }

    net_df = pd.DataFrame(out)
    assert len(net_df) == len(df) and net_df["property_id"].is_unique
    print(f"[Done-V2] Hoàn tất Vòng 2 trong {time.perf_counter()-t_start:.1f}s -> shape {net_df.shape}")
    return net_df, {"snap_stats": snap_stats, "amenity_pair_summary_core_v2_1km_hav": pair_summary}


def main() -> None:
    df = pd.read_parquet(FEATURES_IN)
    coords_clean = pd.read_parquet(COORDS_CLEAN_IN)
    parity_anchors = json.loads(PARITY_ANCHORS_IN.read_text(encoding="utf-8"))
    amenities = pd.read_csv(AMENITIES_CSV)
    amenities["nhom_chuc_nang"] = map_amenity_group_v3(amenities)
    print("[Amenities-V3] Phân bố 6 nhóm chuẩn Wald:", amenities["nhom_chuc_nang"].value_counts().to_dict())

    ways, restrictions, pbf_meta = extract_or_load_hcmc_pbf()
    mc_graph = build_contracted_mc_graph(ways, restrictions)
    walk_graph = build_contracted_walk_graph(ways)

    net_df, extra_meta = compute_all_network_features_v2(
        df, coords_clean, amenities, mc_graph, walk_graph, parity_anchors
    )
    PROC_DIR.mkdir(parents=True, exist_ok=True)
    net_df.to_parquet(NET_V2_OUT, index=False)

    NET_V2_META_OUT.write_text(
        json.dumps(
            {
                "pbf_meta": pbf_meta,
                "mc_graph_v2_stats": mc_graph["stats"],
                "walk_graph_v2_stats": walk_graph["stats"],
                **extra_meta,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"[Saved] {NET_V2_OUT} ({NET_V2_OUT.stat().st_size/1e6:.2f} MB)")
    print(f"[Saved] {NET_V2_META_OUT}")


if __name__ == "__main__":
    main()
