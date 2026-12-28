"""Xuất dữ liệu chuẩn hóa cho trang trình bày GitHub Pages (`docs/assets/data/site_data.js`)
và sao chép bộ 7 biểu đồ chính thức (14–20) vào `docs/assets/figures/`,
đồng thời chuẩn hóa cột `quan_huyen` trong `powerbi_amenities_v2_2861.csv` để khớp 100% với Power BI V2.

Chạy trực tiếp:
    .\\.venv\\Scripts\\python.exe -m src.analysis.utils.export_web_data
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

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
    bench_sum = json.loads(BENCH_V2_JSON.read_text(encoding="utf-8"))
    coord_audit = json.loads(COORD_AUDIT_JSON.read_text(encoding="utf-8"))
    net_meta = json.loads(NET_META_V2_JSON.read_text(encoding="utf-8"))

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
        "hc_3ring": bench_sum["healthcare_3ring_summary"],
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
    #  14:park400(0/1), 15:edu5m, 16:cho1k, 17:st1k, 18:hc1k, 19:cult1k]
    prop_rows = []
    for r in c_m.itertuples(index=False):
        # Rút gọn đuôi ", Thành phố Hồ Chí Minh" cho nhẹ file
        addr_short = str(r.dia_chi).replace(", Thành phố Hồ Chí Minh", "").replace(", TP.HCM", "").strip()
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

    dash_payload = {
        "districts": dist_vocab,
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
