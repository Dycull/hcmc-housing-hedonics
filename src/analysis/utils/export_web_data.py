"""Xuất dữ liệu chuẩn hóa cho trang trình bày GitHub Pages (`docs/assets/data/site_data.js`)
và sao chép bộ 7 biểu đồ chính thức (14–20) vào `docs/assets/figures/`,
đồng thời chuẩn hóa cột `quan_huyen` trong `powerbi_amenities_v2_2861.csv` để khớp 100% với Power BI V2.

Chạy trực tiếp:
    .\\.venv\\Scripts\\python.exe -m src.analysis.utils.export_web_data
"""

from __future__ import annotations

import json
import math
import os
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

from src.analysis.utils.db import load_db_env

PROJECT_ROOT = Path(__file__).resolve().parents[3]
PROC_DIR = PROJECT_ROOT / "src" / "analysis" / ".processed"
TAB_DIR = PROJECT_ROOT / "reports" / "tables"
FIG_DIR = PROJECT_ROOT / "reports" / "figures"
DOCS_DIR = PROJECT_ROOT / "docs"
DOCS_DATA_DIR = DOCS_DIR / "assets" / "data"
DOCS_FIG_DIR = DOCS_DIR / "assets" / "figures"

FINAL_MART = PROC_DIR / "hcmc_final_hybrid_features_10661.parquet"
PBI_AMEN_V2 = PROC_DIR / "powerbi_amenities_v2_2861.csv"
BENCH_V2_JSON = PROC_DIR / "network_benchmark_v2_summary.json"
COORD_AUDIT_JSON = PROC_DIR / "coord_cleaning_audit.json"
NET_META_V2_JSON = PROC_DIR / "network_routing_v2_meta.json"

FIGURES_TO_COPY = [
    "14_v2_coordinate_cleaning_and_alley_impact.png",
    "15_v2_hybrid_hedonic_results.png",
    "16_final_hybrid_methodology_and_data_funnel.png",
    "17_final_simpsons_paradox_hybrid_v2.png",
    "18_final_frontage_vs_alley_hybrid_v2.png",
    "19_final_model_performance_and_valuation_map.png",
    "20_final_nonlinear_distance_curves.png",
]


def _rdp_simplify(coords: list[list[float]], eps: float = 0.00022) -> list[list[float]]:
    """Đơn giản hóa đường đa giác bằng Ramer-Douglas-Peucker để nhẹ file GeoJSON mà vẫn giữ sắc nét ranh sông/quận."""
    if len(coords) <= 6:
        return [[round(pt[0], 5), round(pt[1], 5)] for pt in coords]

    closed = coords[0][0] == coords[-1][0] and coords[0][1] == coords[-1][1]
    pts = coords[:-1] if closed else coords

    def _perp_dist(pt: list[float], a: list[float], b: list[float]) -> float:
        dx, dy = b[0] - a[0], b[1] - a[1]
        if dx == 0.0 and dy == 0.0:
            return math.hypot(pt[0] - a[0], pt[1] - a[1])
        t = ((pt[0] - a[0]) * dx + (pt[1] - a[1]) * dy) / (dx * dx + dy * dy)
        t = max(0.0, min(1.0, t))
        return math.hypot(pt[0] - (a[0] + t * dx), pt[1] - (a[1] + t * dy))

    def _recurse(arr: list[list[float]]) -> list[list[float]]:
        if len(arr) <= 2:
            return arr
        a, b = arr[0], arr[-1]
        max_d, idx = -1.0, 0
        for i in range(1, len(arr) - 1):
            d = _perp_dist(arr[i], a, b)
            if d > max_d:
                max_d, idx = d, i
        if max_d > eps:
            left = _recurse(arr[: idx + 1])
            right = _recurse(arr[idx:])
            return left[:-1] + right
        return [a, b]

    if closed and len(pts) >= 4:
        mid = len(pts) // 2
        h1 = _recurse(pts[: mid + 1])
        h2 = _recurse(pts[mid:] + [pts[0]])
        simp = h1[:-1] + h2
    else:
        simp = _recurse(coords)

    rounded = [[round(p[0], 5), round(p[1], 5)] for p in simp]
    if closed and rounded[0] != rounded[-1]:
        rounded.append(rounded[0])
    return rounded


def build_district_geojson(dist_vocab: list[str]) -> dict:
    """Trích xuất GeoJSON ranh giới chuẩn 22 Quận/Huyện từ `hcmc_admin_verified.json`."""
    load_db_env()
    snap_dir = os.environ.get("OSM_SNAPSHOT_DIR", "")
    admin_path = Path(snap_dir) / "hcmc_admin_verified.json" if snap_dir else Path("__missing__")
    if not admin_path.exists():
        print("[WARN] hcmc_admin_verified.json not found; skipping district polygons.")
        return {"type": "FeatureCollection", "features": []}

    raw = json.loads(admin_path.read_text(encoding="utf-8"))
    raw_dists = raw.get("districts", {})
    osm_to_da = {"Thành phố Thủ Đức": "TP Thủ Đức"}
    dist_to_i = {d: i for i, d in enumerate(dist_vocab)}

    features = []
    for osm_name, info in raw_dists.items():
        da_name = osm_to_da.get(osm_name, osm_name)
        if da_name not in dist_to_i:
            continue
        polys_out = []
        all_lons, all_lats = [], []
        for poly in info.get("polygons", []):
            outer = _rdp_simplify(poly["outer"], eps=0.00022)
            if len(outer) < 4:
                continue
            inners = []
            for ir in poly.get("inners", []):
                ir_s = _rdp_simplify(ir, eps=0.00022)
                if len(ir_s) >= 4:
                    inners.append(ir_s)
            polys_out.append([outer] + inners)
            all_lons.extend(p[0] for p in outer)
            all_lats.extend(p[1] for p in outer)

        if not polys_out:
            continue
        geom = (
            {"type": "Polygon", "coordinates": polys_out[0]}
            if len(polys_out) == 1
            else {"type": "MultiPolygon", "coordinates": polys_out}
        )
        bb = info.get("bbox", [min(all_lons), min(all_lats), max(all_lons), max(all_lats)])
        c_lon = round((bb[0] + bb[2]) / 2.0, 5)
        c_lat = round((bb[1] + bb[3]) / 2.0, 5)
        features.append({
            "type": "Feature",
            "properties": {
                "quan_huyen": da_name,
                "dist_i": dist_to_i[da_name],
                "c_lon": c_lon,
                "c_lat": c_lat,
                "area_km2": round(float(info.get("area_km2", 0.0)), 2),
            },
            "geometry": geom,
        })

    features.sort(key=lambda f: f["properties"]["dist_i"])
    print(f"[Polygons] Exported {len(features)} HCMC district boundaries.")
    return {"type": "FeatureCollection", "features": features}


def build_unified_6g_nonlinear(core: pd.DataFrame) -> list[dict]:
    """Ước lượng đường cong khoảng cách đồng nhất 6 mốc cho cả 6 nhóm tiện ích (mốc so sánh: 1.200–2.000 m)."""
    f_struct = "so_tang_imp + so_tang_miss_int + ln1p_so_pn_imp + ln1p_so_pn_imp_miss"
    # Dùng đúng 4 biến kết cấu trong core
    base_ctrl = (
        "C(loai_hinh) + ln_dien_tich + ln_net_cbd_km + mc_speed_cbd_kmh "
        "+ C(quan_huyen) + so_tang_imp + so_tang_miss_int + ln1p_so_pn_imp + so_pn_miss_int"
    )
    specs = [
        ("park", "Công viên", "walk_min_dist_park_m", "ln1p_walk_park_400m"),
        ("education", "Giáo dục", "walk_min_dist_education_m", "ln1p_iso_education_5min"),
        ("traditional_market", "Chợ truyền thống", "net_min_dist_traditional_market_m", "ln1p_net_traditional_market_1000m"),
        ("modern_retail", "Bán lẻ hiện đại (ST & TTTM)", "net_min_dist_modern_retail_m", "ln1p_net_modern_retail_1000m"),
        ("healthcare", "Y tế (BV & TYT)", "hav_min_dist_healthcare_clean_m", "ln1p_hav_healthcare_1000m"),
        ("culture_tourism", "Văn hóa – Du lịch", "net_min_dist_culture_tourism_m", "ln1p_net_culture_tourism_1000m"),
    ]
    all_main = [s[3] for s in specs]
    bins = [0, 250, 500, 800, 1200, 2000, 1e9]
    labels = ["0–250 m", "250–500 m", "500–800 m", "800–1.200 m", "1.200–2.000 m", "> 2.000 m"]
    ref_lbl = "1.200–2.000 m"

    rows = []
    for slug, vn, col_d, mvar in specs:
        tmp = core.copy()
        d_val = tmp[col_d].fillna(1e9).clip(lower=1.0)
        tmp["band"] = pd.cut(d_val, bins=bins, labels=labels, include_lowest=True)
        vc = tmp["band"].value_counts()
        other_rhs = " + ".join([v for v in all_main if v != mvar])
        formula = f"ln_tien_m2 ~ {base_ctrl} + {other_rhs} + C(band, Treatment(reference='{ref_lbl}'))"
        mh = smf.ols(formula, data=tmp).fit(cov_type="HC3")
        mc = smf.ols(formula, data=tmp).fit(cov_type="cluster", cov_kwds={"groups": tmp["ward_cluster"]})
        for ord_i, lbl in enumerate(labels):
            if lbl == ref_lbl:
                rows.append({
                    "nhom": slug,
                    "ten_nhom": vn,
                    "thu_tu": ord_i,
                    "vanh_dai": lbl,
                    "n_obs": int(vc.get(lbl, 0)),
                    "pct_effect": 0.0,
                    "ci95_lo": 0.0,
                    "ci95_hi": 0.0,
                    "p_hc3": 1.0,
                    "p_ward_cluster": 1.0,
                    "is_ref": True,
                })
            else:
                k = f"C(band, Treatment(reference='{ref_lbl}'))[T.{lbl}]"
                b, se = float(mh.params[k]), float(mh.bse[k])
                rows.append({
                    "nhom": slug,
                    "ten_nhom": vn,
                    "thu_tu": ord_i,
                    "vanh_dai": lbl,
                    "n_obs": int(vc.get(lbl, 0)),
                    "pct_effect": round((np.exp(b) - 1.0) * 100.0, 2),
                    "ci95_lo": round((np.exp(b - 1.96 * se) - 1.0) * 100.0, 2),
                    "ci95_hi": round((np.exp(b + 1.96 * se) - 1.0) * 100.0, 2),
                    "p_hc3": round(float(mh.pvalues[k]), 5),
                    "p_ward_cluster": round(float(mc.pvalues[k]), 5),
                    "is_ref": False,
                })
    return rows


def build_segment_fwl_matrices(core: pd.DataFrame) -> dict:
    """Xuất ma trận thống kê đủ Frisch-Waugh-Lovell (FWL) cho Nhà mặt tiền (3.191) và Nhà hẻm (3.923)
    để trình duyệt tính tức thì (0,02 ms) hệ số hồi quy đa biến chính xác 100% khi người dùng đổi bán kính
    bất kỳ tiện ích nào (Chuẩn Hybrid, Đi bộ ≤ 400 m, ≤ 500 m, ≤ 1.000 m, ≤ 2.000 m).
    """
    amen_defs = [
        ("park", "Công viên", {
            "hybrid": ("ln1p_walk_park_400m", "Đi bộ ≤ 400 m (Hybrid)"),
            "w400": ("walk_cnt_park_400m", "Đi bộ ≤ 400 m"),
            "r500": ("net_cnt_park_500m", "Xe máy ≤ 500 m"),
            "r1000": ("net_cnt_park_1000m", "Xe máy ≤ 1 km"),
            "r2000": ("net_cnt_park_2000m", "Xe máy ≤ 2 km"),
        }),
        ("education", "Giáo dục", {
            "hybrid": ("ln1p_iso_education_5min", "5 phút xe máy (Hybrid)"),
            "w400": ("walk_cnt_education_400m", "Đi bộ ≤ 400 m"),
            "r500": ("net_cnt_education_500m", "Xe máy ≤ 500 m"),
            "r1000": ("net_cnt_education_1000m", "Xe máy ≤ 1 km"),
            "r2000": ("net_cnt_education_2000m", "Xe máy ≤ 2 km"),
        }),
        ("traditional_market", "Chợ truyền thống", {
            "hybrid": ("ln1p_net_traditional_market_1000m", "Xe máy ≤ 1 km (Hybrid)"),
            "w400": ("walk_cnt_traditional_market_400m", "Đi bộ ≤ 400 m"),
            "r500": ("net_cnt_traditional_market_500m", "Xe máy ≤ 500 m"),
            "r1000": ("net_cnt_traditional_market_1000m", "Xe máy ≤ 1 km"),
            "r2000": ("net_cnt_traditional_market_2000m", "Xe máy ≤ 2 km"),
        }),
        ("modern_retail", "Bán lẻ hiện đại (ST/TTTM)", {
            "hybrid": ("ln1p_net_modern_retail_1000m", "Xe máy ≤ 1 km (Hybrid)"),
            "w400": ("walk_cnt_modern_retail_400m", "Đi bộ ≤ 400 m"),
            "r500": ("net_cnt_modern_retail_500m", "Xe máy ≤ 500 m"),
            "r1000": ("net_cnt_modern_retail_1000m", "Xe máy ≤ 1 km"),
            "r2000": ("net_cnt_modern_retail_2000m", "Xe máy ≤ 2 km"),
        }),
        ("healthcare", "Y tế (BV & TYT)", {
            "hybrid": ("ln1p_hav_healthcare_1000m", "Chim bay ≤ 1 km (Hybrid)"),
            "w400": ("walk_cnt_healthcare_400m", "Đi bộ ≤ 400 m"),
            "r500": ("hav_cnt_healthcare_500m_clean", "Chim bay ≤ 500 m"),
            "r1000": ("hav_cnt_healthcare_1000m_clean", "Chim bay ≤ 1 km"),
            "r2000": ("hav_cnt_healthcare_2000m_clean", "Chim bay ≤ 2 km"),
        }),
        ("culture_tourism", "Văn hóa – Du lịch", {
            "hybrid": ("ln1p_net_culture_tourism_1000m", "Xe máy ≤ 1 km (Hybrid)"),
            "w400": ("walk_cnt_culture_tourism_400m", "Đi bộ ≤ 400 m"),
            "r500": ("net_cnt_culture_tourism_500m", "Xe máy ≤ 500 m"),
            "r1000": ("net_cnt_culture_tourism_1000m", "Xe máy ≤ 1 km"),
            "r2000": ("net_cnt_culture_tourism_2000m", "Xe máy ≤ 2 km"),
        }),
    ]

    col_names = ["ln_net_cbd_km", "mc_speed_cbd_kmh"]
    col_map: dict[str, dict[str, int]] = {"cbd": {"km": 0, "spd": 1}}
    amen_meta = []

    for slug, vn, radii in amen_defs:
        col_map[slug] = {}
        r_labels = {}
        for r_key, (src_col, r_lbl) in radii.items():
            idx = len(col_names)
            col_names.append(f"{slug}__{r_key}__{src_col}")
            col_map[slug][r_key] = idx
            r_labels[r_key] = r_lbl
        amen_meta.append({"key": slug, "label": vn, "radii_labels": r_labels})

    def _compute_seg_fwl(sub: pd.DataFrame) -> dict:
        sub = sub.reset_index(drop=True)
        # Ma trận biến kiểm soát Z: Intercept + Quận dummies + ln_dien_tich + kết cấu
        z_df = pd.get_dummies(sub["quan_huyen"], prefix="q", drop_first=True, dtype=float)
        z_df["intercept"] = 1.0
        z_df["ln_dien_tich"] = sub["ln_dien_tich"].to_numpy(dtype=float)
        z_df["so_tang_imp"] = sub["so_tang_imp"].to_numpy(dtype=float)
        z_df["so_tang_miss_int"] = sub["so_tang_miss_int"].to_numpy(dtype=float)
        z_df["ln1p_so_pn_imp"] = sub["ln1p_so_pn_imp"].to_numpy(dtype=float)
        z_df["so_pn_miss_int"] = sub["so_pn_miss_int"].to_numpy(dtype=float)
        Z = z_df.to_numpy(dtype=float)
        rank_z = int(np.linalg.matrix_rank(Z))

        X_list = [
            sub["ln_net_cbd_km"].to_numpy(dtype=float),
            sub["mc_speed_cbd_kmh"].to_numpy(dtype=float),
        ]
        for slug, _vn, radii in amen_defs:
            for _rk, (src_col, _rl) in radii.items():
                arr = sub[src_col].to_numpy(dtype=float)
                if not src_col.startswith("ln1p_"):
                    arr = np.log1p(np.maximum(0.0, arr))
                X_list.append(arr)
        X = np.column_stack(X_list)
        y = sub["ln_tien_m2"].to_numpy(dtype=float)

        # Khử Z khỏi X và y bằng bình phương tối thiểu (QR/lstsq ổn định số học)
        coef_zx, _, _, _ = np.linalg.lstsq(Z, X, rcond=None)
        X_til = X - Z @ coef_zx
        coef_zy, _, _, _ = np.linalg.lstsq(Z, y, rcond=None)
        y_til = y - Z @ coef_zy

        XtX = (X_til.T @ X_til).round(8).tolist()
        Xty = (X_til.T @ y_til).round(8).tolist()
        yty = round(float(y_til.T @ y_til), 8)
        tss = round(float(np.sum((y - np.mean(y)) ** 2)), 8)
        return {
            "n_obs": int(len(sub)),
            "rank_z": rank_z,
            "XtX": XtX,
            "Xty": Xty,
            "yty": yty,
            "tss": tss,
        }

    mt_fwl = _compute_seg_fwl(core[core["loai_hinh"] == "Nhà mặt tiền"])
    hm_fwl = _compute_seg_fwl(core[core["loai_hinh"] == "Nhà hẻm"])
    all_fwl = _compute_seg_fwl(core)

    return {
        "amenities": amen_meta,
        "col_map": col_map,
        "frontage": mt_fwl,
        "alley": hm_fwl,
        "pooled": all_fwl,
    }


def normalize_pbi_amenities_district() -> None:
    """Bổ sung cột `quan_huyen` chuẩn hóa khớp 1-1 với `powerbi_properties_v2_10661.csv` cho Power BI."""
    am = pd.read_csv(PBI_AMEN_V2)
    props = pd.read_csv(PROC_DIR / "powerbi_properties_v2_10661.csv", usecols=["quan_huyen"])
    prop_dists = set(props["quan_huyen"].dropna().unique())
    am_dists = set(am["Quan_huyen_cu"].dropna().unique())
    diff_am = sorted(am_dists - prop_dists)
    print("Amenities districts not in props:", diff_am)

    # Chuẩn hóa tên quận khớp 100%
    mapping = {
        "Thành phố Thủ Đức": "TP Thủ Đức",
    }
    am["quan_huyen"] = am["Quan_huyen_cu"].replace(mapping)
    # Kiểm tra các điểm ngoài 22 quận (nếu có do bbox OSM chạm Bình Dương/Đồng Nai)
    in_22 = am["quan_huyen"].isin(prop_dists)
    print(f"Amenities inside 22 HCMC districts: {int(in_22.sum()):,} / {len(am):,}")
    am.to_csv(PBI_AMEN_V2, index=False, encoding="utf-8-sig")


def export_site_data() -> None:
    normalize_pbi_amenities_district()

    df = pd.read_parquet(FINAL_MART)
    core = df[df["in_hedonic_core_v2"]].copy().reset_index(drop=True)

    # Fit lại chính xác mô hình M_Hybrid_HCMC_Main để trích xuất đầy đủ hệ số cho Simulator trình duyệt
    formula = (
        "ln_tien_m2 ~ is_frontage + ln_dien_tich + ln_net_cbd_km + mc_speed_cbd_kmh "
        "+ C(quan_huyen) + so_tang_imp + so_tang_miss_int + ln1p_so_pn_imp + so_pn_miss_int "
        "+ ln1p_iso_education_5min + ln1p_net_traditional_market_1000m + ln1p_net_modern_retail_1000m "
        "+ ln1p_walk_park_400m + ln1p_hav_healthcare_1000m + ln1p_net_culture_tourism_1000m"
    )
    mod = smf.ols(formula, data=core).fit()
    resid = core["ln_tien_m2"].to_numpy() - mod.fittedvalues.to_numpy()
    smearing = float(np.mean(np.exp(resid)))

    # Trích xuất hệ số 22 quận (quận tham chiếu là quận đầu tiên theo thứ tự alphabet trong C(quan_huyen))
    all_dists = sorted(core["quan_huyen"].unique().tolist())
    ref_dist = all_dists[0]
    dist_effects: dict[str, float] = {ref_dist: 0.0}
    for d in all_dists[1:]:
        k = f"C(quan_huyen)[T.{d}]"
        dist_effects[d] = round(float(mod.params.get(k, 0.0)), 6)

    sim_params = {
        "intercept": round(float(mod.params["Intercept"]), 6),
        "smearing": round(smearing, 6),
        "r2": round(float(mod.rsquared), 4),
        "is_frontage": round(float(mod.params["is_frontage"]), 6),
        "ln_dien_tich": round(float(mod.params["ln_dien_tich"]), 6),
        "ln_net_cbd_km": round(float(mod.params["ln_net_cbd_km"]), 6),
        "mc_speed_cbd_kmh": round(float(mod.params["mc_speed_cbd_kmh"]), 6),
        "so_tang_imp": round(float(mod.params["so_tang_imp"]), 6),
        "ln1p_so_pn_imp": round(float(mod.params["ln1p_so_pn_imp"]), 6),
        "ln1p_iso_education_5min": round(float(mod.params["ln1p_iso_education_5min"]), 6),
        "ln1p_net_traditional_market_1000m": round(float(mod.params["ln1p_net_traditional_market_1000m"]), 6),
        "ln1p_net_modern_retail_1000m": round(float(mod.params["ln1p_net_modern_retail_1000m"]), 6),
        "ln1p_walk_park_400m": round(float(mod.params["ln1p_walk_park_400m"]), 6),
        "ln1p_hav_healthcare_1000m": round(float(mod.params["ln1p_hav_healthcare_1000m"]), 6),
        "ln1p_net_culture_tourism_1000m": round(float(mod.params["ln1p_net_culture_tourism_1000m"]), 6),
        "district_effects": dist_effects,
    }

    # Nạp toàn bộ bảng tổng hợp cho web
    dist_tbl = pd.read_csv(TAB_DIR / "23_final_district_summary_v2.csv").replace({np.nan: None})
    simp_tbl = pd.read_csv(TAB_DIR / "22_final_simpsons_paradox_hybrid_v2.csv").replace({np.nan: None})
    model_tbl = pd.read_csv(TAB_DIR / "20_v2_hybrid_model_benchmark.csv").replace({np.nan: None})
    nl_tbl = pd.read_csv(TAB_DIR / "24_final_nonlinear_distance_curves.csv").replace({np.nan: None})
    coef_tbl = pd.read_csv(TAB_DIR / "21_v2_hybrid_coefficients_and_segments.csv").replace({np.nan: None})
    audit_tbl = pd.read_csv(TAB_DIR / "18_coordinate_cleaning_audit.csv").replace({np.nan: None})
    circ_tbl = pd.read_csv(TAB_DIR / "19_v2_full_alley_circuity_comparison.csv").replace({np.nan: None})
    bench_sum = json.loads(BENCH_V2_JSON.read_text(encoding="utf-8"))
    coord_audit = json.loads(COORD_AUDIT_JSON.read_text(encoding="utf-8"))
    net_meta = json.loads(NET_META_V2_JSON.read_text(encoding="utf-8"))

    # Tính KTC 95% HC3 chính xác cho 3 vành đai Y tế (M_Hybrid_HCMC_3RingHC)
    formula_3r = (
        "ln_tien_m2 ~ is_frontage + ln_dien_tich + ln_net_cbd_km + mc_speed_cbd_kmh "
        "+ C(quan_huyen) + so_tang_imp + so_tang_miss_int + ln1p_so_pn_imp + so_pn_miss_int "
        "+ ln1p_iso_education_5min + ln1p_net_traditional_market_1000m + ln1p_net_modern_retail_1000m "
        "+ ln1p_walk_park_400m + ln1p_hc_ring_0_500 + ln1p_hc_ring_500_1000 + ln1p_hc_ring_1000_2000 "
        "+ ln1p_net_culture_tourism_1000m"
    )
    mod_3r = smf.ols(formula_3r, data=core).fit(cov_type="HC3")
    hc_3ring_detail = []
    ring_labels = [
        ("ln1p_hc_ring_0_500", "0 – 500 m (Vành sát nhà)"),
        ("ln1p_hc_ring_500_1000", "500 – 1.000 m (Vành cận kề)"),
        ("ln1p_hc_ring_1000_2000", "1.000 – 2.000 m (Vành mở rộng)"),
    ]
    ln2 = float(np.log(2.0))
    for rk, rlbl in ring_labels:
        b = float(mod_3r.params[rk])
        se = float(mod_3r.bse[rk])
        lo = (np.exp((b - 1.96 * se) * ln2) - 1.0) * 100.0
        hi = (np.exp((b + 1.96 * se) * ln2) - 1.0) * 100.0
        eff = (np.exp(b * ln2) - 1.0) * 100.0
        meta_r = bench_sum["healthcare_3ring_summary"][rk]
        hc_3ring_detail.append({
            "key": rk,
            "label": rlbl,
            "beta": round(b, 4),
            "pct_effect": round(float(eff), 2),
            "ci95_lo": round(float(lo), 2),
            "ci95_hi": round(float(hi), 2),
            "p_hc3": round(float(meta_r["p_hc3"]), 6),
            "p_ward_cluster": round(float(meta_r["p_ward_cluster"]), 6),
        })

    # Giá trị mặc định cho Simulator theo từng quận (median quận)
    dist_defaults = {}
    for d, g in core.groupby("quan_huyen"):
        dist_defaults[d] = {
            "dien_tich": round(float(g["dien_tich"].median()), 0),
            "so_tang": round(float(g["so_tang_imp"].median()), 0),
            "so_pn": round(float(np.expm1(g["ln1p_so_pn_imp"].median())), 0),
            "cbd_km": round(float(g["net_cbd_roundtrip_m"].median() / 1000.0), 1),
            "cbd_speed": round(float(g["mc_speed_cbd_kmh"].median()), 1),
            "edu_5m": int(round(float(g["iso_cnt_education_5min"].median()))),
            "cho_1k": int(round(float(g["net_cnt_traditional_market_1000m"].median()))),
            "st_1k": int(round(float(g["net_cnt_modern_retail_1000m"].median()))),
            "park_400": int(round(float(g["walk_cnt_park_400m"].median()))),
            "hc_1k": int(round(float(g["hav_cnt_healthcare_1000m_clean"].median()))),
            "cult_1k": int(round(float(g["net_cnt_culture_tourism_1000m"].median()))),
        }

    nonlinear_6g = build_unified_6g_nonlinear(core)
    segment_fwl = build_segment_fwl_matrices(core)

    payload = {
        "kpis": {
            "n_total_raw": 10661,
            "n_core_v1": int(coord_audit["n_core_v1"]),
            "n_core_v2": int(coord_audit["n_core_v2"]),
            "n_frontage_v2": int(coord_audit["n_frontage_v2"]),
            "n_alley_v2": int(coord_audit["n_alley_v2"]),
            "pct_retained": float(coord_audit["pct_retained_vs_v1"]),
            "n_amenities": 2861,
            "n_ways_v2": int(net_meta["pbf_meta"]["n_total_ways"]),
            "n_unnamed_alleys": int(net_meta["pbf_meta"]["n_unnamed_ways"]),
            "alley_snap_median_m": float(net_meta["snap_stats"]["mc_snap_perp_median_alley_m"]),
            "frontage_p90_err_m": float(coord_audit["frontage_osm_err_after"]["p90_m"]),
            "median_price_core": round(float(core["tien_m2"].median()), 1),
            "r2_main": 0.6570,
            "cv5_r2_main": 0.6523,
            "daic_main": -34.6,
            "daic_vs_unsplit": -81.2,
            "r2_3ring": 0.6589,
            "cv5_r2_3ring": 0.6541,
            "daic_3ring": -70.1,
            "duan_smearing": round(smearing, 4),
        },
        "districts": dist_tbl.to_dict(orient="records"),
        "simpson": simp_tbl.to_dict(orient="records"),
        "models": model_tbl.to_dict(orient="records"),
        "nonlinear": nl_tbl.to_dict(orient="records"),
        "nonlinear_6g": nonlinear_6g,
        "segment_fwl": segment_fwl,
        "coefficients": coef_tbl.to_dict(orient="records"),
        "coord_audit_table": audit_tbl.to_dict(orient="records"),
        "coord_audit_meta": coord_audit,
        "circuity_table": circ_tbl.to_dict(orient="records"),
        "hc_3ring": bench_sum["healthcare_3ring_summary"],
        "hc_3ring_detail": hc_3ring_detail,
        "wald_market_split": bench_sum["wald_market_split"],
        "segment_comparison": bench_sum["segment_comparison_v2"],
        "interaction": bench_sum["interaction_frontage_vs_alley"],
        "simulator": sim_params,
        "district_defaults": dist_defaults,
    }

    DOCS_DATA_DIR.mkdir(parents=True, exist_ok=True)
    DOCS_FIG_DIR.mkdir(parents=True, exist_ok=True)

    js_out = DOCS_DATA_DIR / "site_data.js"
    js_out.write_text(
        "// Auto-generated by src/analysis/utils/export_web_data.py (M_Hybrid_HCMC_Main, n=7.114)\n"
        "window.HCMC_DATA = " + json.dumps(payload, ensure_ascii=False, indent=2) + ";\n",
        encoding="utf-8",
    )

    # Xuất thêm bundle siêu gọn cho Interactive 4-Tab Web Dashboard (`docs/dashboard.html`)
    # 7.114 căn sạch + 2.861 tiện ích dạng mảng tuple để tải nhanh (< 1 MB, gzip ~250 KB)
    preds = pd.read_csv(PROC_DIR / "powerbi_hedonic_predictions_v2_7114.csv")
    c_m = core.merge(
        preds[["property_id", "pred_tien_m2_hybrid_v2", "pct_chenh_lech_gia_chao"]],
        on="property_id",
        how="inner",
        validate="one_to_one",
    )
    dist_vocab = sorted(c_m["quan_huyen"].unique().tolist())
    dist_to_i = {d: i for i, d in enumerate(dist_vocab)}

    # Tuple schema `props`:
    # [0:id, 1:dia_chi_ngan, 2:dist_i, 3:is_front(0/1), 4:lat, 5:lon, 6:dt, 7:tien_m2,
    #  8:pred_m2, 9:pct_diff, 10:cbd_km, 11:cbd_min, 12:cbd_spd, 13:circuity,
    #  14:park400(0/1), 15:edu5m, 16:cho1k, 17:st1k, 18:hc1k, 19:cult1k,
    #  20:tong_gia_tr, 21:so_tang, 22:so_pn, 23:walk_park_m, 24:cbd_asym_m]
    prop_rows = []
    for r in c_m.itertuples(index=False):
        # Rút gọn đuôi ", Thành phố Hồ Chí Minh" cho nhẹ file
        addr_short = str(r.dia_chi).replace(", Thành phố Hồ Chí Minh", "").replace(", TP.HCM", "").strip()
        wp_m = int(round(float(r.walk_min_dist_park_m))) if pd.notna(r.walk_min_dist_park_m) and float(r.walk_min_dist_park_m) < 9000 else -1
        asym_m = int(round(float(r.net_cbd_asym_m))) if pd.notna(r.net_cbd_asym_m) else 0
        prop_rows.append([
            str(r.property_id),
            addr_short,
            dist_to_i[str(r.quan_huyen)],
            1 if r.loai_hinh == "Nhà mặt tiền" else 0,
            round(float(r.vi_do_clean), 5),
            round(float(r.kinh_do_clean), 5),
            round(float(r.dien_tich), 1),
            round(float(r.tien_m2), 1),
            round(float(r.pred_tien_m2_hybrid_v2), 1),
            round(float(r.pct_chenh_lech_gia_chao), 1),
            round(float(r.net_cbd_roundtrip_m) / 1000.0, 2),
            round(float(r.time_cbd_roundtrip_min), 1),
            round(float(r.mc_speed_cbd_kmh), 1),
            round(float(r.net_cbd_circuity), 2),
            int(r.has_park_w400),
            int(r.iso_cnt_education_5min),
            int(r.net_cnt_traditional_market_1000m),
            int(r.net_cnt_modern_retail_1000m),
            int(r.hav_cnt_healthcare_1000m_clean),
            int(r.net_cnt_culture_tourism_1000m),
            int(round(float(r.tong_gia))),
            int(round(float(r.so_tang_imp))),
            int(round(float(np.expm1(r.ln1p_so_pn_imp)))),
            wp_m,
            asym_m,
        ])

    # Lớp kiểm toán không gian: 272 tin ghim GPS nhảy sai quận (đã bị lọc chặn ở Tầng cứng)
    mis_df = df[df["is_pin_district_mismatch"] == True].copy()
    mismatch_rows = []
    for r in mis_df.itertuples(index=False):
        addr_s = str(r.dia_chi).replace(", Thành phố Hồ Chí Minh", "").replace(", TP.HCM", "").strip()
        mismatch_rows.append([
            str(r.property_id),
            addr_s,
            str(r.quan_huyen),
            str(r.pin_actual_district) if pd.notna(r.pin_actual_district) else "Ngoài ranh",
            round(float(r.vi_do), 5),
            round(float(r.kinh_do), 5),
            round(float(r.tien_m2), 1),
        ])

    am_df = pd.read_csv(PBI_AMEN_V2)
    grp_vocab = ["education", "traditional_market", "modern_retail", "park", "healthcare", "culture_tourism"]
    grp_to_i = {g: i for i, g in enumerate(grp_vocab)}
    # Tuple schema `amenities`: [0:name, 1:grp_i, 2:lat, 3:lon, 4:dist_i (-1 if buffer)]
    amen_rows = []
    for r in am_df.itertuples(index=False):
        qh_val = str(r.quan_huyen) if pd.notna(r.quan_huyen) else ""
        amen_rows.append([
            str(r.Ten) if pd.notna(r.Ten) else "(Không tên)",
            grp_to_i[str(r.nhom_chuc_nang)],
            round(float(r.Vi_do), 5),
            round(float(r.Kinh_do), 5),
            dist_to_i.get(qh_val, -1),
        ])

    district_geojson = build_district_geojson(dist_vocab)

    dash_payload = {
        "districts": dist_vocab,
        "district_geojson": district_geojson,
        "amenity_groups": [
            {"key": "education", "label": "Giáo dục (1.567)", "color": "#2563eb"},
            {"key": "traditional_market", "label": "Chợ truyền thống (216)", "color": "#dc2626"},
            {"key": "modern_retail", "label": "Bán lẻ hiện đại ST/TTTM (581)", "color": "#0284c7"},
            {"key": "park", "label": "Công viên (182)", "color": "#16a34a"},
            {"key": "healthcare", "label": "Y tế BV/TYT (206)", "color": "#9333ea"},
            {"key": "culture_tourism", "label": "Văn hóa – Du lịch (109)", "color": "#d97706"},
        ],
        "props": prop_rows,
        "amenities": amen_rows,
        "gps_mismatches": mismatch_rows,
    }
    dash_out = DOCS_DATA_DIR / "dashboard_data.js"
    dash_out.write_text(
        "// Auto-generated compact dataset (7,114 clean properties + 2,861 OSM amenities)\n"
        "window.HCMC_DASH = " + json.dumps(dash_payload, ensure_ascii=False, separators=(",", ":")) + ";\n",
        encoding="utf-8",
    )

    for fn in FIGURES_TO_COPY:
        shutil.copy2(FIG_DIR / fn, DOCS_FIG_DIR / fn)

    print(f"[Saved] {js_out} ({js_out.stat().st_size/1e3:.1f} KB)")
    print(f"[Saved] {dash_out} ({dash_out.stat().st_size/1e3:.1f} KB)")
    print(f"[Copied] {len(FIGURES_TO_COPY)} figures -> {DOCS_FIG_DIR}")


if __name__ == "__main__":
    export_site_data()
