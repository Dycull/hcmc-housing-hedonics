"""Định tuyến mạng lưới đường bộ thực tế (OSM Attic 2024-12-01) cho dữ liệu BĐS TP.HCM.

Hỗ trợ đầy đủ:
- Đường 1 chiều (`oneway`, `oneway:motorcycle`), vòng xoay (`roundabout`, `circular`), phà (`route=ferry`).
- Dải phân cách cứng / con lươn (thể hiện qua cặp đường song song ngược chiều trên OSM).
- Luật cấm rẽ / bắt buộc rẽ (`relation["type"="restriction"]`) bằng kỹ thuật tách nút ảo (Virtual-Node Splitting).
- 2 chế độ di chuyển:
    1) Xe máy TP.HCM (`motorcycle`): cả khoảng cách (m) và thời gian (giây) có hướng (bất đối xứng lượt đi/về).
    2) Đi bộ vỉa hè (`foot`): 2 chiều trên mọi tuyến phố cộng đường bộ hành/công viên.
- Street-Aware Snapping cho Nhà mặt tiền (ưu tiên bắt điểm vào chính tên đường khớp Màng 1 trong bán kính 100 m).
- Áp sàn bất đẳng thức tam giác d_network >= d_haversine và cộng khoảng cách tiếp cận từ ghim tới nút đường.

Chạy trực tiếp:
    .\\.venv\\Scripts\\python.exe -m src.analysis.utils.network_routing
"""

from __future__ import annotations

import glob
import gzip
import json
import math
import os
import re
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import requests
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

from src.analysis.utils.db import load_db_env
from src.analysis.utils.spatial_filter import expand_street_keys, meters_per_deg

PROJECT_ROOT = Path(__file__).resolve().parents[3]
PROC_DIR = PROJECT_ROOT / "src" / "analysis" / ".processed"
DATA_DIR = PROJECT_ROOT / "data"

CONNECTORS_CACHE = PROC_DIR / "osm_connectors_restrictions_20241201.json.gz"
FEATURES_IN = PROC_DIR / "hcmc_hedonic_features_10661.parquet"
AMENITIES_CSV = DATA_DIR / "amenities" / "osm_amenities_hcm.csv"
NET_FEATURES_OUT = PROC_DIR / "hcmc_network_features_10661.parquet"

CBD_LAT = 10.7725
CBD_LON = 106.6980
REF_LAT = 10.775
M_LON, M_LAT = meters_per_deg(REF_LAT)
EARTH_R_M = 6_371_000.0

OVERPASS_MIRRORS = [
    "https://overpass-api.de/api/interpreter",
    "https://lz4.overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]
OVERPASS_HEADERS = {
    "User-Agent": "hcmc-housing-hedonics-research/1.0 (academic hedonic analysis)",
    "Accept": "application/json",
}
OVERPASS_QUERY = """[out:json][timeout:60][date:"2024-12-01T00:00:00Z"];
(
  way["highway"~"^(trunk|trunk_link|primary|primary_link|secondary|secondary_link|tertiary|tertiary_link|unclassified)$"][!"name"][!"ref"](10.35,106.33,11.18,107.05);
  way["junction"~"^(roundabout|circular)$"][!"name"](10.35,106.33,11.18,107.05);
  way["route"="ferry"](10.35,106.33,11.18,107.05);
  relation["type"="restriction"](10.35,106.33,11.18,107.05);
);
out body geom qt;"""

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
WALK_EXTRA_HIGHWAYS = {
    "footway",
    "pedestrian",
    "steps",
    "path",
    "track",
}
WALK_HIGHWAYS = MC_HIGHWAYS | WALK_EXTRA_HIGHWAYS
MAJOR_SIGNAL_HIGHWAYS = {"trunk", "primary", "secondary"}

# Vận tốc hành trình thực tế xe máy đô thị TP.HCM (km/h)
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
    "service": 14.0,
    "road": 14.0,
}

# Ánh xạ 8 loại gốc -> 6 nhóm chức năng chuẩn hóa của dự án
AMENITY_GROUP_MAP = {
    "school": "school",
    "market_supermarket": "market",
    "park": "park",
    "hospital": "healthcare",
    "health_station": "healthcare",
    "tourism_heritage": "culture_tourism",
    "cultural_center": "culture_tourism",
    "vocational_school": "vocational",
}
AMENITY_SLUGS = ["school", "market", "park", "healthcare", "culture_tourism", "vocational"]

# Trọng số rất nhỏ thay cho 0.0 để scipy.sparse.csr_matrix không tự loại cạnh
EPS_ZERO = 1e-4


def _haversine_matrix_m(lat1: np.ndarray, lon1: np.ndarray, lat2: np.ndarray, lon2: np.ndarray) -> np.ndarray:
    """Ma trận khoảng cách Haversine (mét) shape (len(lat1), len(lat2))."""
    r_lat1 = np.radians(lat1)[:, None]
    r_lon1 = np.radians(lon1)[:, None]
    r_lat2 = np.radians(lat2)[None, :]
    r_lon2 = np.radians(lon2)[None, :]
    dlat = r_lat2 - r_lat1
    dlon = r_lon2 - r_lon1
    h = np.sin(dlat * 0.5) ** 2 + np.cos(r_lat1) * np.cos(r_lat2) * np.sin(dlon * 0.5) ** 2
    return 2.0 * EARTH_R_M * np.arcsin(np.sqrt(np.clip(h, 0.0, 1.0)))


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


def load_or_fetch_connectors(cache_path: Path = CONNECTORS_CACHE) -> dict[str, Any]:
    """Tải 1 lần duy nhất các đường nối không tên, vòng xoay, phà và cấm rẽ (Attic 2024-12-01)."""
    if cache_path.exists():
        print(f"[OSM] Đọc cache phụ trợ: {cache_path}")
        with gzip.open(cache_path, "rt", encoding="utf-8") as f:
            return json.load(f)

    cache_path.parent.mkdir(parents=True, exist_ok=True)
    last_err: Exception | None = None
    for url in OVERPASS_MIRRORS:
        try:
            t0 = time.perf_counter()
            print(f"[OSM] Đang tải Attic 2024-12-01 connectors & restrictions từ {url} ...")
            resp = requests.post(
                url,
                data={"data": OVERPASS_QUERY},
                headers=OVERPASS_HEADERS,
                timeout=90,
            )
            resp.raise_for_status()
            payload = resp.json()
            els = payload.get("elements", [])
            if not els:
                raise RuntimeError(f"Overpass trả về danh sách rỗng từ {url}")
            with gzip.open(cache_path, "wt", encoding="utf-8") as f:
                json.dump(payload, f)
            sz_mb = cache_path.stat().st_size / 1e6
            print(
                f"[OSM] OK: {len(els):,} elements trong {time.perf_counter()-t0:.2f}s -> cache {sz_mb:.2f} MB"
            )
            return payload
        except Exception as exc:
            last_err = exc
            print(f"[OSM] Mirror lỗi ({url}): {exc}")

    raise RuntimeError(f"Tất cả mirror Overpass đều thất bại. Lỗi cuối: {last_err}")


def load_combined_osm_roads(snapshot_dir: str | Path | None = None) -> tuple[dict[int, dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Gộp 22 file raw/roads_*.json với dữ liệu phụ trợ connectors/ferries/restrictions."""
    load_db_env()
    snap_parsed = Path(snapshot_dir or os.getenv("OSM_SNAPSHOT_DIR", ""))
    raw_dir = snap_parsed.parent / "raw"
    road_files = sorted(glob.glob(str(raw_dir / "roads_*.json")))
    if not road_files:
        raise FileNotFoundError(f"Không tìm thấy raw/roads_*.json trong '{raw_dir}'")

    ways: dict[int, dict[str, Any]] = {}
    for fp in road_files:
        with open(fp, encoding="utf-8") as f:
            data = json.load(f)
        for el in data.get("elements", []):
            if el.get("type") == "way":
                ways[int(el["id"])] = el
    n_named_raw = len(ways)

    extra = load_or_fetch_connectors()
    restrictions: list[dict[str, Any]] = []
    n_extra_ways = 0
    for el in extra.get("elements", []):
        etype = el.get("type")
        if etype == "way":
            wid = int(el["id"])
            if wid not in ways:
                ways[wid] = el
                n_extra_ways += 1
        elif etype == "relation":
            restrictions.append(el)

    meta = {
        "n_road_files": len(road_files),
        "n_named_raw_ways": n_named_raw,
        "n_extra_connector_ferry_ways": n_extra_ways,
        "n_total_unique_ways": len(ways),
        "n_raw_restrictions": len(restrictions),
    }
    print(
        f"[OSM] Tổng hợp mạng lưới: {n_named_raw:,} ways có tên + {n_extra_ways:,} ways phụ trợ "
        f"= {len(ways):,} ways duy nhất | {len(restrictions):,} relations cấm rẽ"
    )
    return ways, restrictions, meta


def _parse_motorcycle_access(tags: dict[str, Any]) -> bool:
    hw = tags.get("highway", "")
    is_ferry = tags.get("route") == "ferry"
    if not is_ferry and hw not in MC_HIGHWAYS:
        return False
    mc = str(tags.get("motorcycle", "")).lower().strip()
    if mc == "no":
        return False
    mv = str(tags.get("motor_vehicle", "")).lower().strip()
    acc = str(tags.get("access", "")).lower().strip()
    if (mv == "no" or acc in {"no", "private"}) and mc not in {"yes", "designated", "permissive"}:
        return False
    return True


def _parse_motorcycle_oneway(tags: dict[str, Any]) -> str:
    """Trả về 'fwd' (1 chiều xuôi), 'bwd' (1 chiều ngược), hoặc 'both' (2 chiều)."""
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
    """Phân tích quan hệ cấm rẽ cho xe máy.

    Trả về:
    - no_turns: tập (from_way_id, via_osm_node_id, to_way_id) bị cấm
    - only_turns: dict (from_way_id, via_osm_node_id) -> tập to_way_id bắt buộc
    - stats: thống kê kiểm toán
    """
    no_turns: set[tuple[int, int, int]] = set()
    only_turns: dict[tuple[int, int], set[int]] = defaultdict(set)
    skipped_except = 0
    skipped_shape = 0
    skipped_missing_way = 0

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
        froms = [m for m in members if m.get("role") == "from" and m.get("type") == "way"]
        vias = [m for m in members if m.get("role") == "via" and m.get("type") == "node"]
        tos = [m for m in members if m.get("role") == "to" and m.get("type") == "way"]
        if len(froms) != 1 or len(vias) != 1 or len(tos) != 1:
            skipped_shape += 1
            continue

        fw = int(froms[0]["ref"])
        vn = int(vias[0]["ref"])
        tw = int(tos[0]["ref"])
        if fw not in valid_way_ids or tw not in valid_way_ids:
            skipped_missing_way += 1
            continue

        rtype = str(tags.get("restriction:motorcycle") or tags.get("restriction") or "").lower().strip()
        if rtype.startswith("no_"):
            no_turns.add((fw, vn, tw))
        elif rtype.startswith("only_"):
            only_turns[(fw, vn)].add(tw)

    stats = {
        "n_no_turns": len(no_turns),
        "n_only_turn_keys": len(only_turns),
        "skipped_except_mc": skipped_except,
        "skipped_non_simple_shape": skipped_shape,
        "skipped_missing_way": skipped_missing_way,
    }
    return no_turns, only_turns, stats


def _build_street_node_index(
    way_ids: list[int],
    ways: dict[int, dict[str, Any]],
    osm_to_base: dict[int, int],
    main_scc_mask: np.ndarray,
    base_xy_m: np.ndarray,
) -> dict[str, tuple[np.ndarray, cKDTree]]:
    """Tạo chỉ mục cKDTree theo tên đường chuẩn hóa (phục vụ Street-Aware Snapping cho Nhà mặt tiền)."""
    street_nodes: dict[str, set[int]] = defaultdict(set)
    for wid in way_ids:
        tags = ways[wid].get("tags") or {}
        raw_names: list[str] = []
        for tk in ("name", "name:vi", "alt_name", "old_name", "short_name", "official_name"):
            val = tags.get(tk)
            if val:
                raw_names.extend([x.strip() for x in str(val).split(";") if x.strip()])
        if not raw_names:
            continue
        scc_nids = [
            osm_to_base[nid]
            for nid in ways[wid].get("nodes", [])
            if nid in osm_to_base and main_scc_mask[osm_to_base[nid]]
        ]
        if not scc_nids:
            continue
        seen_k: set[str] = set()
        for rn in raw_names:
            for k in expand_street_keys(rn):
                if k not in seen_k:
                    seen_k.add(k)
                    street_nodes[k].update(scc_nids)

    idx_map: dict[str, tuple[np.ndarray, cKDTree]] = {}
    for k, nid_set in street_nodes.items():
        arr = np.array(sorted(nid_set), dtype=np.int32)
        idx_map[k] = (arr, cKDTree(base_xy_m[arr]))
    return idx_map


def build_motorcycle_graph(
    ways: dict[int, dict[str, Any]],
    restrictions: list[dict[str, Any]],
) -> dict[str, Any]:
    """Xây dựng đồ thị định tuyến Xe máy có hướng (oneway + turn restrictions qua tách nút ảo)."""
    mc_way_ids: list[int] = []
    osm_to_base: dict[int, int] = {}
    base_to_osm: list[int] = []
    base_coords: list[tuple[float, float]] = []

    # Danh sách cạnh cơ sở: (u_base, v_base, way_id, dist_m, time_s, hw)
    raw_edges: list[tuple[int, int, int, float, float, str]] = []
    deg_count: dict[int, int] = defaultdict(int)
    oneway_counts = {"fwd": 0, "bwd": 0, "both": 0}
    ferry_edges = 0

    for wid, w in ways.items():
        tags = w.get("tags") or {}
        if not _parse_motorcycle_access(tags):
            continue
        ns = w.get("nodes") or []
        geom = w.get("geometry") or []
        if len(ns) < 2 or len(ns) != len(geom):
            continue

        mc_way_ids.append(wid)
        hw = tags.get("highway", "")
        is_ferry = tags.get("route") == "ferry"
        ow = _parse_motorcycle_oneway(tags)
        oneway_counts[ow] += 1

        if is_ferry:
            speed_mps = 10.0 / 3.6
            ferry_wait_per_seg = 180.0 / (len(ns) - 1)
        else:
            base_kmh = MC_SPEED_KMH.get(hw, 20.0)
            ms_kmh = _parse_maxspeed_kmh(tags.get("maxspeed"))
            eff_kmh = min(base_kmh, ms_kmh) if ms_kmh else base_kmh
            speed_mps = max(2.0, eff_kmh / 3.6)
            ferry_wait_per_seg = 0.0

        for nid, g in zip(ns, geom):
            if nid not in osm_to_base:
                osm_to_base[nid] = len(base_coords)
                base_to_osm.append(int(nid))
                base_coords.append((float(g["lat"]), float(g["lon"])))

        for i in range(len(ns) - 1):
            u = osm_to_base[ns[i]]
            v = osm_to_base[ns[i + 1]]
            if u == v:
                continue
            lat1, lon1 = base_coords[u]
            lat2, lon2 = base_coords[v]
            dist_m = max(0.1, math.hypot((lon2 - lon1) * M_LON, (lat2 - lat1) * M_LAT))
            time_s = dist_m / speed_mps + ferry_wait_per_seg
            deg_count[u] += 1
            deg_count[v] += 1
            if is_ferry:
                ferry_edges += 1
            if ow == "fwd":
                raw_edges.append((u, v, wid, dist_m, time_s, hw))
            elif ow == "bwd":
                raw_edges.append((v, u, wid, dist_m, time_s, hw))
            else:
                raw_edges.append((u, v, wid, dist_m, time_s, hw))
                raw_edges.append((v, u, wid, dist_m, time_s, hw))

    n_base = len(base_coords)
    # Cộng phạt giao lộ +3.5s khi đi vào nút bậc >= 3 trên đường trunk/primary/secondary
    edges_penalized: list[tuple[int, int, int, float, float]] = []
    for u, v, wid, dist_m, time_s, hw in raw_edges:
        t_eff = time_s + (3.5 if (deg_count[v] >= 3 and hw in MAJOR_SIGNAL_HIGHWAYS) else 0.0)
        edges_penalized.append((u, v, wid, dist_m, t_eff))

    # Thành phần liên thông mạnh lớn nhất (main_scc) trên đồ thị nút gốc
    bu = np.fromiter((e[0] for e in edges_penalized), dtype=np.int32, count=len(edges_penalized))
    bv = np.fromiter((e[1] for e in edges_penalized), dtype=np.int32, count=len(edges_penalized))
    bd = np.fromiter((e[3] for e in edges_penalized), dtype=np.float64, count=len(edges_penalized))
    G_base = csr_matrix((bd, (bu, bv)), shape=(n_base, n_base))
    _, labels = connected_components(G_base, directed=True, connection="strong")
    vals, cnts = np.unique(labels, return_counts=True)
    main_scc_id = vals[int(np.argmax(cnts))]
    main_scc_mask = labels == main_scc_id

    # Phân tích luật cấm rẽ
    valid_way_set = set(mc_way_ids)
    no_turns, only_turns, tr_stats = _parse_turn_restrictions(restrictions, valid_way_set)

    # Xác định các nút gốc có luật cấm rẽ hiệu lực
    restricted_base_nodes: set[int] = set()
    for fw, vn, tw in no_turns:
        if vn in osm_to_base:
            restricted_base_nodes.add(osm_to_base[vn])
    for (fw, vn), tws in only_turns.items():
        if vn in osm_to_base:
            restricted_base_nodes.add(osm_to_base[vn])

    # Tạo bản đồ cấm theo nút gốc: forbidden[(base_u, in_way_id)] = set(out_way_id), only_map[(base_u, in_way_id)] = set(out_way_id)
    no_map: dict[tuple[int, int], set[int]] = defaultdict(set)
    for fw, vn, tw in no_turns:
        if vn in osm_to_base:
            no_map[(osm_to_base[vn], fw)].add(tw)
    only_map: dict[tuple[int, int], set[int]] = defaultdict(set)
    for (fw, vn), tws in only_turns.items():
        if vn in osm_to_base:
            only_map[(osm_to_base[vn], fw)].update(tws)

    # Nhóm cạnh ra theo u_base và cạnh vào way_id theo v_base
    incoming_ways: dict[int, set[int]] = defaultdict(set)
    outgoing_by_u: dict[int, list[tuple[int, int, float, float]]] = defaultdict(list)
    for u, v, wid, dist_m, t_eff in edges_penalized:
        if v in restricted_base_nodes:
            incoming_ways[v].add(wid)
        if u in restricted_base_nodes:
            outgoing_by_u[u].append((v, wid, dist_m, t_eff))

    # Tách nút ảo (Virtual-Node Splitting)
    # Nút gốc b không bị cấm -> node index = b (cả start và end)
    # Nút gốc b bị cấm -> b_start = b (chỉ đi ra), b_end = new_id (chỉ đi vào, out-degree = 0),
    #                     (b, in_way_id) = new_id (nhận cạnh vào thuộc in_way_id, nối tới b_end và các cạnh ra hợp lệ)
    start_node = np.arange(n_base, dtype=np.int32)
    end_node = np.arange(n_base, dtype=np.int32)
    next_id = n_base
    in_virt: dict[tuple[int, int], int] = {}

    su_list: list[int] = []
    sv_list: list[int] = []
    sd_list: list[float] = []
    st_list: list[float] = []

    for b in sorted(restricted_base_nodes):
        b_end = next_id
        next_id += 1
        end_node[b] = b_end
        # Cho phép origin == dest tại chính giao lộ bị cấm mà không phải đi vòng cả khu phố
        su_list.append(b)
        sv_list.append(b_end)
        sd_list.append(EPS_ZERO)
        st_list.append(EPS_ZERO)
        for in_wid in sorted(incoming_ways[b]):
            vnode = next_id
            next_id += 1
            in_virt[(b, in_wid)] = vnode
            su_list.append(vnode)
            sv_list.append(b_end)
            sd_list.append(EPS_ZERO)
            st_list.append(EPS_ZERO)

    n_blocked_transitions = 0
    for u, v, wid, dist_m, t_eff in edges_penalized:
        dest = in_virt[(v, wid)] if v in restricted_base_nodes else v
        if u not in restricted_base_nodes:
            su_list.append(u)
            sv_list.append(dest)
            sd_list.append(dist_m)
            st_list.append(t_eff)
        else:
            # Từ b_start (xuất phát ngay tại nút giao) đi ra tự do
            su_list.append(u)
            sv_list.append(dest)
            sd_list.append(dist_m)
            st_list.append(t_eff)
            # Từ mỗi nút ảo (u, in_wid) chỉ đi tiếp nếu không bị cấm rẽ
            for in_wid in incoming_ways[u]:
                forbidden = no_map.get((u, in_wid))
                only_req = only_map.get((u, in_wid))
                if (forbidden and wid in forbidden) or (only_req and wid not in only_req):
                    n_blocked_transitions += 1
                    continue
                su_list.append(in_virt[(u, in_wid)])
                sv_list.append(dest)
                sd_list.append(dist_m)
                st_list.append(t_eff)

    su_arr = np.asarray(su_list, dtype=np.int32)
    sv_arr = np.asarray(sv_list, dtype=np.int32)
    sd_arr = np.asarray(sd_list, dtype=np.float64)
    st_arr = np.asarray(st_list, dtype=np.float64)

    # Dùng CSR matrix tối thiểu hóa nếu có cạnh trùng (giữ cạnh nhỏ nhất) -> tự nhiên xử lý bằng scipy
    G_dist = csr_matrix((sd_arr, (su_arr, sv_arr)), shape=(next_id, next_id))
    G_time = csr_matrix((st_arr, (su_arr, sv_arr)), shape=(next_id, next_id))
    G_dist.sum_duplicates()
    G_time.sum_duplicates()
    # Lưu ý: sum_duplicates cộng trọng số khi trùng (u, v) — rất hiếm nhưng ta kiểm tra bằng cách tạo min qua dict?
    # Đảm bảo an toàn tuyệt đối với đa cạnh: chỉ xảy ra nếu 2 way song song chung cặp (u, v). Tái tạo min-edge:
    if len(G_dist.data) < len(sd_arr):
        edge_min: dict[tuple[int, int], tuple[float, float]] = {}
        for u_i, v_i, d_i, t_i in zip(su_list, sv_list, sd_list, st_list):
            key = (u_i, v_i)
            prev = edge_min.get(key)
            if prev is None:
                edge_min[key] = (d_i, t_i)
            else:
                edge_min[key] = (min(prev[0], d_i), min(prev[1], t_i))
        ku = np.fromiter((k[0] for k in edge_min), dtype=np.int32, count=len(edge_min))
        kv = np.fromiter((k[1] for k in edge_min), dtype=np.int32, count=len(edge_min))
        kd = np.fromiter((v[0] for v in edge_min.values()), dtype=np.float64, count=len(edge_min))
        kt = np.fromiter((v[1] for v in edge_min.values()), dtype=np.float64, count=len(edge_min))
        G_dist = csr_matrix((kd, (ku, kv)), shape=(next_id, next_id))
        G_time = csr_matrix((kt, (ku, kv)), shape=(next_id, next_id))

    base_coords_arr = np.asarray(base_coords, dtype=np.float64)
    base_xy_m = np.column_stack([base_coords_arr[:, 1] * M_LON, base_coords_arr[:, 0] * M_LAT])
    scc_base_ids = np.where(main_scc_mask)[0].astype(np.int32)
    tree_scc = cKDTree(base_xy_m[scc_base_ids])
    street_index = _build_street_node_index(mc_way_ids, ways, osm_to_base, main_scc_mask, base_xy_m)

    stats = {
        "n_mc_ways": len(mc_way_ids),
        "n_base_nodes": n_base,
        "n_split_nodes": next_id,
        "n_virtual_nodes_added": next_id - n_base,
        "n_directed_edges": int(G_dist.nnz),
        "n_main_scc_nodes": int(main_scc_mask.sum()),
        "main_scc_pct": round(100.0 * float(main_scc_mask.sum()) / n_base, 2),
        "oneway_fwd_ways": oneway_counts["fwd"],
        "oneway_bwd_ways": oneway_counts["bwd"],
        "twoway_ways": oneway_counts["both"],
        "ferry_segments": ferry_edges,
        "n_restricted_base_nodes": len(restricted_base_nodes),
        "n_blocked_transitions": n_blocked_transitions,
        **tr_stats,
    }
    print(f"[Graph-MC] {stats}")
    return {
        "G_dist": G_dist,
        "G_time": G_time,
        "G_dist_T": G_dist.T.tocsr(),
        "G_time_T": G_time.T.tocsr(),
        "start_node": start_node,
        "end_node": end_node,
        "base_coords": base_coords_arr,
        "base_xy_m": base_xy_m,
        "scc_base_ids": scc_base_ids,
        "tree_scc": tree_scc,
        "street_index": street_index,
        "stats": stats,
    }


def build_pedestrian_graph(ways: dict[int, dict[str, Any]]) -> dict[str, Any]:
    """Xây dựng đồ thị Đi bộ vỉa hè 2 chiều (không chịu oneway xe cơ giới hay cấm rẽ)."""
    osm_to_base: dict[int, int] = {}
    base_coords: list[tuple[float, float]] = []
    edge_min: dict[tuple[int, int], float] = {}
    n_walk_ways = 0

    for wid, w in ways.items():
        tags = w.get("tags") or {}
        hw = tags.get("highway", "")
        is_ferry = tags.get("route") == "ferry"
        if not is_ferry and hw not in WALK_HIGHWAYS:
            continue
        if str(tags.get("foot", "")).lower().strip() == "no":
            continue
        ns = w.get("nodes") or []
        geom = w.get("geometry") or []
        if len(ns) < 2 or len(ns) != len(geom):
            continue
        n_walk_ways += 1
        for nid, g in zip(ns, geom):
            if nid not in osm_to_base:
                osm_to_base[nid] = len(base_coords)
                base_coords.append((float(g["lat"]), float(g["lon"])))
        for i in range(len(ns) - 1):
            u = osm_to_base[ns[i]]
            v = osm_to_base[ns[i + 1]]
            if u == v:
                continue
            lat1, lon1 = base_coords[u]
            lat2, lon2 = base_coords[v]
            dist_m = max(0.1, math.hypot((lon2 - lon1) * M_LON, (lat2 - lat1) * M_LAT))
            a, b = (u, v) if u < v else (v, u)
            prev = edge_min.get((a, b))
            if prev is None or dist_m < prev:
                edge_min[(a, b)] = dist_m

    n_nodes = len(base_coords)
    u_arr = np.empty(len(edge_min) * 2, dtype=np.int32)
    v_arr = np.empty(len(edge_min) * 2, dtype=np.int32)
    d_arr = np.empty(len(edge_min) * 2, dtype=np.float64)
    for idx, ((a, b), dist_m) in enumerate(edge_min.items()):
        u_arr[idx * 2] = a
        v_arr[idx * 2] = b
        d_arr[idx * 2] = dist_m
        u_arr[idx * 2 + 1] = b
        v_arr[idx * 2 + 1] = a
        d_arr[idx * 2 + 1] = dist_m

    G_walk = csr_matrix((d_arr, (u_arr, v_arr)), shape=(n_nodes, n_nodes))
    _, labels = connected_components(G_walk, directed=False)
    vals, cnts = np.unique(labels, return_counts=True)
    main_comp_id = vals[int(np.argmax(cnts))]
    main_comp_ids = np.where(labels == main_comp_id)[0].astype(np.int32)

    base_coords_arr = np.asarray(base_coords, dtype=np.float64)
    base_xy_m = np.column_stack([base_coords_arr[:, 1] * M_LON, base_coords_arr[:, 0] * M_LAT])
    tree_comp = cKDTree(base_xy_m[main_comp_ids])

    stats = {
        "n_walk_ways": n_walk_ways,
        "n_nodes": n_nodes,
        "n_undirected_edges": len(edge_min),
        "n_main_comp_nodes": int(len(main_comp_ids)),
        "main_comp_pct": round(100.0 * len(main_comp_ids) / n_nodes, 2),
    }
    print(f"[Graph-Walk] {stats}")
    return {
        "G_dist": G_walk,
        "base_coords": base_coords_arr,
        "base_xy_m": base_xy_m,
        "main_comp_ids": main_comp_ids,
        "tree_comp": tree_comp,
        "stats": stats,
    }


def snap_properties_mc(
    df: pd.DataFrame,
    mc_graph: dict[str, Any],
    street_radius_m: float = 100.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Bắt điểm thông minh cho BĐS lên đồ thị Xe máy (ưu tiên cùng tên đường cho Nhà mặt tiền)."""
    lats = df["vi_do"].to_numpy(dtype=np.float64)
    lons = df["kinh_do"].to_numpy(dtype=np.float64)
    xy = np.column_stack([lons * M_LON, lats * M_LAT])

    snap_d, local_i = mc_graph["tree_scc"].query(xy)
    base_ids = mc_graph["scc_base_ids"][local_i].astype(np.int32)
    street_snapped = np.zeros(len(df), dtype=bool)

    street_idx = mc_graph["street_index"]
    loai_hinh = df["loai_hinh"].to_numpy()
    skeys = df["street_matched_key"].to_numpy() if "street_matched_key" in df.columns else np.full(len(df), None)

    for i in range(len(df)):
        if loai_hinh[i] != "Nhà mặt tiền":
            continue
        sk = skeys[i]
        if not sk or (isinstance(sk, float) and math.isnan(sk)):
            continue
        entry = street_idx.get(str(sk))
        if entry is None:
            continue
        cand_ids, cand_tree = entry
        d_s, li_s = cand_tree.query(xy[i])
        if d_s <= street_radius_m:
            base_ids[i] = cand_ids[li_s]
            snap_d[i] = d_s
            street_snapped[i] = True

    return base_ids, snap_d.astype(np.float64), street_snapped


def compute_all_network_features(
    df: pd.DataFrame,
    amenities: pd.DataFrame,
    mc_graph: dict[str, Any],
    walk_graph: dict[str, Any],
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Tính toàn bộ đặc trưng mạng lưới đường bộ (CBD + 6 nhóm tiện ích) cho 10.661 BĐS."""
    t_start = time.perf_counter()

    # 0) Đối chứng nhanh Haversine cnt_school_1000m để xác nhận đồng bộ dữ liệu
    am_school = amenities[amenities["nhom_chuc_nang"] == "school"]
    p_lat = df["vi_do"].to_numpy(dtype=np.float64)
    p_lon = df["kinh_do"].to_numpy(dtype=np.float64)
    s_lat = am_school["Vi_do"].to_numpy(dtype=np.float64)
    s_lon = am_school["Kinh_do"].to_numpy(dtype=np.float64)
    hav_school_cnt = np.zeros(len(df), dtype=np.int32)
    for b0 in range(0, len(df), 500):
        b1 = min(len(df), b0 + 500)
        dmat = _haversine_matrix_m(p_lat[b0:b1], p_lon[b0:b1], s_lat, s_lon)
        hav_school_cnt[b0:b1] = (dmat <= 1000.0).sum(axis=1)
    ref_cnt = df["cnt_school_1000m"].to_numpy(dtype=np.int32)
    diff_cnt = int(np.sum(hav_school_cnt != ref_cnt))
    assert diff_cnt == 0, f"Haversine cnt_school_1000m lệch {diff_cnt} dòng so với feature mart!"
    print("[Check] Đối chứng Haversine cnt_school_1000m khớp 100% (10.661/10.661 dòng).")

    # 1) Bắt điểm BĐS, Tiện ích và CBD Quận 1
    p_mc_base, p_mc_snap, p_street_snapped = snap_properties_mc(df, mc_graph, street_radius_m=100.0)
    p_mc_start = mc_graph["start_node"][p_mc_base]
    p_mc_end = mc_graph["end_node"][p_mc_base]

    p_xy = np.column_stack([p_lon * M_LON, p_lat * M_LAT])
    p_walk_snap, p_walk_li = walk_graph["tree_comp"].query(p_xy)
    p_walk_node = walk_graph["main_comp_ids"][p_walk_li].astype(np.int32)

    a_lat = amenities["Vi_do"].to_numpy(dtype=np.float64)
    a_lon = amenities["Kinh_do"].to_numpy(dtype=np.float64)
    a_xy = np.column_stack([a_lon * M_LON, a_lat * M_LAT])
    a_mc_snap, a_mc_li = mc_graph["tree_scc"].query(a_xy)
    a_mc_base = mc_graph["scc_base_ids"][a_mc_li].astype(np.int32)
    a_walk_snap, a_walk_li = walk_graph["tree_comp"].query(a_xy)
    a_walk_node = walk_graph["main_comp_ids"][a_walk_li].astype(np.int32)

    cbd_xy = np.array([[CBD_LON * M_LON, CBD_LAT * M_LAT]])
    cbd_mc_snap_arr, cbd_mc_li = mc_graph["tree_scc"].query(cbd_xy)
    cbd_mc_snap = float(cbd_mc_snap_arr[0])
    cbd_mc_base = int(mc_graph["scc_base_ids"][cbd_mc_li[0]])
    cbd_mc_start = int(mc_graph["start_node"][cbd_mc_base])
    cbd_mc_end = int(mc_graph["end_node"][cbd_mc_base])
    cbd_walk_snap_arr, cbd_walk_li = walk_graph["tree_comp"].query(cbd_xy)
    cbd_walk_snap = float(cbd_walk_snap_arr[0])
    cbd_walk_node = int(walk_graph["main_comp_ids"][cbd_walk_li[0]])

    print(
        f"[Snap] Nhà mặt tiền bắt đúng tên đường: {int(p_street_snapped.sum()):,} / "
        f"{int((df['loai_hinh'] == 'Nhà mặt tiền').sum()):,} | "
        f"Snap median BĐS MC={np.median(p_mc_snap):.1f}m, Walk={np.median(p_walk_snap):.1f}m"
    )

    # 2) Khoảng cách & thời gian thực tế tới CBD Quận 1 (UNBOUNDED Dijkstra)
    t0 = time.perf_counter()
    hav_cbd = _haversine_vec_m(p_lat, p_lon, CBD_LAT, CBD_LON)
    # Chiều ĐI (Nhà -> CBD): chạy trên G^T từ cbd_end, đọc tại prop_start
    d_cbd_fwd_raw = dijkstra(mc_graph["G_dist_T"], directed=True, indices=cbd_mc_end)[p_mc_start]
    t_cbd_fwd_raw = dijkstra(mc_graph["G_time_T"], directed=True, indices=cbd_mc_end)[p_mc_start]
    # Chiều VỀ (CBD -> Nhà): chạy trên G từ cbd_start, đọc tại prop_end
    d_cbd_bwd_raw = dijkstra(mc_graph["G_dist"], directed=True, indices=cbd_mc_start)[p_mc_end]
    t_cbd_bwd_raw = dijkstra(mc_graph["G_time"], directed=True, indices=cbd_mc_start)[p_mc_end]
    # Đi bộ 2 chiều
    d_cbd_walk_raw = dijkstra(walk_graph["G_dist"], directed=False, indices=cbd_walk_node)[p_walk_node]

    net_cbd_fwd = np.maximum(hav_cbd, d_cbd_fwd_raw + 0.5 * (p_mc_snap + cbd_mc_snap))
    net_cbd_bwd = np.maximum(hav_cbd, d_cbd_bwd_raw + 0.5 * (p_mc_snap + cbd_mc_snap))
    net_cbd_rt = 0.5 * (net_cbd_fwd + net_cbd_bwd)
    net_cbd_asym = np.abs(net_cbd_fwd - net_cbd_bwd)
    net_cbd_circuity = net_cbd_rt / np.maximum(hav_cbd, 1.0)

    time_cbd_fwd_min = (t_cbd_fwd_raw + (p_mc_snap + cbd_mc_snap) / 3.5) / 60.0
    time_cbd_bwd_min = (t_cbd_bwd_raw + (p_mc_snap + cbd_mc_snap) / 3.5) / 60.0
    time_cbd_rt_min = 0.5 * (time_cbd_fwd_min + time_cbd_bwd_min)

    walk_cbd_m = np.maximum(hav_cbd, d_cbd_walk_raw + 0.5 * (p_walk_snap + cbd_walk_snap))
    print(
        f"[CBD] Xong trong {time.perf_counter()-t0:.2f}s | "
        f"Finite MC={int(np.isfinite(net_cbd_rt).sum())}/{len(df)} | "
        f"Median circuity={np.nanmedian(net_cbd_circuity[np.isfinite(net_cbd_circuity)]):.3f}x | "
        f"Median |fwd-bwd|={np.nanmedian(net_cbd_asym[np.isfinite(net_cbd_asym)]):.1f}m"
    )

    # 3) Ma trận BĐS (10.661) x Tiện ích (2.861) theo batch để tiết kiệm RAM
    n_p = len(df)
    out: dict[str, Any] = {
        "property_id": df["property_id"].to_numpy(),
        "mc_snap_m": np.round(p_mc_snap, 2),
        "mc_street_snapped": p_street_snapped,
        "walk_snap_m": np.round(p_walk_snap, 2),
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

    # Tiền xử lý danh sách nút duy nhất của 2.861 tiện ích
    uniq_a_mc_base, inv_a_mc = np.unique(a_mc_base, return_inverse=True)
    uniq_a_mc_start = mc_graph["start_node"][uniq_a_mc_base]
    uniq_a_mc_end = mc_graph["end_node"][uniq_a_mc_base]

    uniq_a_walk_node, inv_a_walk = np.unique(a_walk_node, return_inverse=True)

    # Khởi tạo các mảng tích lũy theo nhóm tiện ích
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
    walk_cnt_500 = {s: np.zeros(n_p, dtype=np.int32) for s in AMENITY_SLUGS}
    walk_cnt_1000 = {s: np.zeros(n_p, dtype=np.int32) for s in AMENITY_SLUGS}

    # Chạy Dijkstra cho xe máy theo batch 100 nút tiện ích duy nhất
    # Lưu ý: 1 nút tiện ích duy nhất có thể chứa >= 1 tiện ích (chỉ mục qua grp_to_a)
    uniq_mc_to_amen: list[list[int]] = [[] for _ in range(len(uniq_a_mc_base))]
    a_groups = amenities["nhom_chuc_nang"].to_numpy()
    for a_idx, u_idx in enumerate(inv_a_mc):
        uniq_mc_to_amen[int(u_idx)].append(a_idx)

    # Thống kê circuity / asymmetry cấp cặp tiện ích trong <= 1000m Haversine (trên core)
    core_mask = df["in_hedonic_core_landed"].to_numpy(dtype=bool)
    pair_stats_by_group: dict[str, list[np.ndarray]] = {s: [] for s in AMENITY_SLUGS}

    t1 = time.perf_counter()
    BATCH = 100
    n_umc = len(uniq_a_mc_base)
    print(f"[Amenities-MC] Chạy Dijkstra limit=8500m & 1200s trên {n_umc:,} nút tiện ích duy nhất (batch={BATCH})...")
    for b0 in range(0, n_umc, BATCH):
        b1 = min(n_umc, b0 + BATCH)
        src_end = uniq_a_mc_end[b0:b1]
        src_start = uniq_a_mc_start[b0:b1]

        # Chiều ĐI (Prop -> Amenity) = G^T từ amenity_end, đọc tại prop_start
        d_fwd_mat = dijkstra(mc_graph["G_dist_T"], directed=True, indices=src_end, limit=8500.0)[:, p_mc_start]
        t_fwd_mat = dijkstra(mc_graph["G_time_T"], directed=True, indices=src_end, limit=1200.0)[:, p_mc_start]
        # Chiều VỀ (Amenity -> Prop) = G từ amenity_start, đọc tại prop_end
        d_bwd_mat = dijkstra(mc_graph["G_dist"], directed=True, indices=src_start, limit=8500.0)[:, p_mc_end]
        t_bwd_mat = dijkstra(mc_graph["G_time"], directed=True, indices=src_start, limit=1200.0)[:, p_mc_end]

        for local_k in range(b1 - b0):
            u_idx = b0 + local_k
            df_row = d_fwd_mat[local_k]
            db_row = d_bwd_mat[local_k]
            tf_row = t_fwd_mat[local_k]
            tb_row = t_bwd_mat[local_k]

            for a_idx in uniq_mc_to_amen[u_idx]:
                slug = str(a_groups[a_idx])
                hav_row = _haversine_vec_m(p_lat, p_lon, float(a_lat[a_idx]), float(a_lon[a_idx]))
                snap_sum = p_mc_snap + float(a_mc_snap[a_idx])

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
                t_better = (t_rt <= 1200.0) & (t_rt < time_min_s[slug])
                if np.any(t_better):
                    time_min_s[slug][t_better] = t_rt[t_better]

                # Thu mẫu thống kê cặp trong vòng 1000m Haversine (chỉ lưu cặp hữu hạn trên tập core)
                sel = core_mask & (hav_row <= 1000.0) & np.isfinite(d_rt) & (hav_row >= 20.0)
                if np.any(sel):
                    pair_stats_by_group[slug].append(
                        np.column_stack([hav_row[sel], d_rt[sel], d_asym[sel]])
                    )

        if (b1 % 500 == 0) or (b1 == n_umc):
            print(f"  MC batch {b1:,}/{n_umc:,} ({time.perf_counter()-t1:.1f}s)")

    # Chạy Dijkstra cho Đi bộ vỉa hè (2 chiều) theo batch 150 nút duy nhất
    uniq_walk_to_amen: list[list[int]] = [[] for _ in range(len(uniq_a_walk_node))]
    for a_idx, u_idx in enumerate(inv_a_walk):
        uniq_walk_to_amen[int(u_idx)].append(a_idx)

    t2 = time.perf_counter()
    WBATCH = 150
    n_uw = len(uniq_a_walk_node)
    print(f"[Amenities-Walk] Chạy Dijkstra limit=6500m trên {n_uw:,} nút tiện ích duy nhất (batch={WBATCH})...")
    for b0 in range(0, n_uw, WBATCH):
        b1 = min(n_uw, b0 + WBATCH)
        dw_mat = dijkstra(walk_graph["G_dist"], directed=False, indices=uniq_a_walk_node[b0:b1], limit=6500.0)[
            :, p_walk_node
        ]
        for local_k in range(b1 - b0):
            u_idx = b0 + local_k
            dw_row = dw_mat[local_k]
            for a_idx in uniq_walk_to_amen[u_idx]:
                slug = str(a_groups[a_idx])
                hav_row = _haversine_vec_m(p_lat, p_lon, float(a_lat[a_idx]), float(a_lon[a_idx]))
                d_walk = np.maximum(hav_row, dw_row + 0.5 * (p_walk_snap + float(a_walk_snap[a_idx])))
                walk_cnt_500[slug] += (d_walk <= 500.0).astype(np.int32)
                walk_cnt_1000[slug] += (d_walk <= 1000.0).astype(np.int32)
                w_better = (d_walk <= 5000.0) & (d_walk < walk_min_d[slug])
                if np.any(w_better):
                    walk_min_d[slug][w_better] = d_walk[w_better]
        if (b1 % 600 == 0) or (b1 == n_uw):
            print(f"  Walk batch {b1:,}/{n_uw:,} ({time.perf_counter()-t2:.1f}s)")

    # Đóng gói toàn bộ cột đặc trưng
    for s in AMENITY_SLUGS:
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
        out[f"walk_cnt_{s}_500m"] = walk_cnt_500[s]
        out[f"walk_cnt_{s}_1000m"] = walk_cnt_1000[s]

    # Tóm tắt độ vòng vèo cấp cặp theo 6 nhóm tiện ích
    amenity_pair_summary = {}
    for s in AMENITY_SLUGS:
        chunks = pair_stats_by_group[s]
        if chunks:
            arr = np.vstack(chunks)
            circ = arr[:, 1] / arr[:, 0]
            amenity_pair_summary[s] = {
                "n_pairs_core_1km": int(len(arr)),
                "median_circuity": round(float(np.median(circ)), 3),
                "p90_circuity": round(float(np.percentile(circ, 90)), 3),
                "median_asym_m": round(float(np.median(arr[:, 2])), 1),
                "p90_asym_m": round(float(np.percentile(arr[:, 2], 90)), 1),
                "pct_pairs_gt_1000m_net": round(float(100.0 * np.mean(arr[:, 1] > 1000.0)), 1),
                "pct_pairs_asym_gt_200m": round(float(100.0 * np.mean(arr[:, 2] > 200.0)), 1),
            }

    net_df = pd.DataFrame(out)
    assert len(net_df) == len(df) and net_df["property_id"].is_unique
    print(f"[Done] Hoàn tất tính toàn bộ đặc trưng mạng lưới trong {time.perf_counter()-t_start:.1f}s -> shape {net_df.shape}")
    return net_df, amenity_pair_summary


def main() -> None:
    df = pd.read_parquet(FEATURES_IN)
    amenities = pd.read_csv(AMENITIES_CSV)
    amenities["nhom_chuc_nang"] = amenities["Loai"].map(AMENITY_GROUP_MAP)
    assert amenities["nhom_chuc_nang"].notna().all(), "Phát hiện Loai tiện ích chưa ánh xạ!"

    ways, restrictions, osm_meta = load_combined_osm_roads()
    mc_graph = build_motorcycle_graph(ways, restrictions)
    walk_graph = build_pedestrian_graph(ways)

    net_df, pair_summary = compute_all_network_features(df, amenities, mc_graph, walk_graph)
    PROC_DIR.mkdir(parents=True, exist_ok=True)
    net_df.to_parquet(NET_FEATURES_OUT, index=False)

    meta_out = PROC_DIR / "network_routing_meta.json"
    meta_out.write_text(
        json.dumps(
            {
                "osm_meta": osm_meta,
                "mc_graph_stats": mc_graph["stats"],
                "walk_graph_stats": walk_graph["stats"],
                "amenity_pair_summary_core_1km_hav": pair_summary,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"[Saved] {NET_FEATURES_OUT} ({NET_FEATURES_OUT.stat().st_size/1e6:.2f} MB)")
    print(f"[Saved] {meta_out}")


if __name__ == "__main__":
    main()
