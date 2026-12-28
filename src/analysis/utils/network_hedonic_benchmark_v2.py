"""Đối chứng kinh tế lượng Vòng 2 (Bản Chốt Chính thức — 6 Nhóm Chuẩn Wald & Hành vi Khí hậu TP.HCM).

Cấu trúc 6 nhóm chức năng tối ưu (đã gộp Giáo dục và tách đôi Chợ truyền thống vs Bán lẻ hiện đại theo kiểm định Wald p < 0,000001):
1. `education`          — Giáo dục (1.567 điểm = school + vocational_school)       -> Đẳng thời 5 phút xe máy
2. `traditional_market` — Chợ truyền thống (216 điểm, Loai_OSM = marketplace)      -> Xe máy thực tế 1 km
3. `modern_retail`      — Bán lẻ hiện đại: Siêu thị & TTTM (581 điểm)              -> Xe máy thực tế 1 km
4. `park`               — Công viên (182 điểm)                                     -> Đi bộ thực tế ngắn <= 400 m
5. `healthcare`         — Y tế: Bệnh viện + Trạm y tế (206 điểm)                   -> Đường chim bay 1 km (+ đối chứng 3 vành đai)
6. `culture_tourism`    — Văn hóa – Du lịch (109 điểm)                             -> Xe máy thực tế 1 km
Cùng CBD Quận 1: Khoảng cách xe máy thực tế (`ln_net_cbd_km`) + Tốc độ tuyến (`mc_speed_cbd_kmh`).

Thực hiện đầy đủ:
- 5-Fold CV (Strict Featurization Ordering), Paired Bootstrap 95% CI (1.000 lần), HC3 & Ward-Clustered SE, VIF, J-test.
- Kiểm định Wald bình đẳng (Chợ truyền thống == Bán lẻ hiện đại).
- Kiểm định Tương tác Chính thức (`is_frontage * X`) cho Mặt tiền vs Hẻm (HC3 & Ward-Clustered SE).
- Xuất bảng 19, 20, 21, biểu đồ 14, 15, Feature Mart cuối cùng & bộ dữ liệu Power BI V2 đồng bộ 100%.

Chạy trực tiếp:
    .\\.venv\\Scripts\\python.exe -m src.analysis.utils.network_hedonic_benchmark_v2
"""

from __future__ import annotations

import json
import math
import warnings
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import statsmodels.formula.api as smf
from sklearn.model_selection import KFold
from statsmodels.stats.outliers_influence import variance_inflation_factor

from src.analysis.utils.network_routing_v2 import AMENITIES_CSV, map_amenity_group_v3

warnings.filterwarnings("ignore", category=FutureWarning)

PROJECT_ROOT = Path(__file__).resolve().parents[3]
PROC_DIR = PROJECT_ROOT / "src" / "analysis" / ".processed"
FIG_DIR = PROJECT_ROOT / "reports" / "figures"
TAB_DIR = PROJECT_ROOT / "reports" / "tables"

FEATURES_IN = PROC_DIR / "hcmc_hedonic_features_10661.parquet"
COORDS_CLEAN_IN = PROC_DIR / "hcmc_coords_clean_10661.parquet"
NET_V1_IN = PROC_DIR / "hcmc_network_features_10661.parquet"
NET_V2_IN = PROC_DIR / "hcmc_network_features_v2_10661.parquet"
NET_V1_META_IN = PROC_DIR / "network_routing_meta.json"
NET_V2_META_IN = PROC_DIR / "network_routing_v2_meta.json"
COORD_AUDIT_IN = PROC_DIR / "coord_cleaning_audit.json"

BENCH_V2_JSON = PROC_DIR / "network_benchmark_v2_summary.json"
FINAL_MART_OUT = PROC_DIR / "hcmc_final_hybrid_features_10661.parquet"
PBI_PROPS_V2_OUT = PROC_DIR / "powerbi_properties_v2_10661.csv"
PBI_PREDS_V2_OUT = PROC_DIR / "powerbi_hedonic_predictions_v2_7114.csv"
PBI_AMEN_V2_OUT = PROC_DIR / "powerbi_amenities_v2_2861.csv"

AMENITIES = [
    ("education", "Giáo dục"),
    ("traditional_market", "Chợ truyền thống"),
    ("modern_retail", "Bán lẻ hiện đại (ST & TTTM)"),
    ("park", "Công viên"),
    ("healthcare", "Y tế (BV + TYT)"),
    ("culture_tourism", "Văn hóa – Du lịch"),
]
SLUGS = [s for s, _ in AMENITIES]
VN_LABELS = dict(AMENITIES)

RIVER_DISTRICTS = {"Quận 4", "TP Thủ Đức", "Quận 7", "Quận 8", "Quận Bình Thạnh", "Huyện Nhà Bè"}
GRID_DISTRICTS = {"Quận 1", "Quận 3", "Quận 5", "Quận 10", "Quận 11", "Quận Phú Nhuận", "Quận Tân Bình"}
F_STRUCT_COLS = "so_tang_imp + so_tang_miss_int + ln1p_so_pn_imp + so_pn_miss_int"


def load_v2_merged() -> tuple[pd.DataFrame, pd.DataFrame]:
    df_base = pd.read_parquet(FEATURES_IN)
    df_cc = pd.read_parquet(COORDS_CLEAN_IN)
    df_v2 = pd.read_parquet(NET_V2_IN)
    df_v1 = pd.read_parquet(NET_V1_IN)
    assert len(df_base) == len(df_cc) == len(df_v2) == 10_661

    df = df_base.merge(df_cc, on="property_id", how="inner", validate="one_to_one")
    df = df.merge(df_v2, on="property_id", how="inner", validate="one_to_one")
    assert len(df) == 10_661 and df["property_id"].is_unique

    new_cols: dict[str, Any] = {
        "ward_cluster": df["quan_huyen"].astype(str) + " | " + df["ward_parsed"].fillna("NA").astype(str),
        "slice_geography": np.where(
            df["quan_huyen"].isin(RIVER_DISTRICTS),
            "Ven sông/kênh",
            np.where(df["quan_huyen"].isin(GRID_DISTRICTS), "Bàn cờ nội thành", "Khu vực khác"),
        ),
        "is_frontage": (df["loai_hinh"] == "Nhà mặt tiền").astype(int),
        "ln_hav_cbd_clean_km": np.log(np.maximum(df["hav_dist_cbd_clean_m"] / 1000.0, 1e-3)),
        "ln_net_cbd_km": np.log(np.maximum(df["net_cbd_roundtrip_m"] / 1000.0, 1e-3)),
        "ln_net_cbd_fwd_km": np.log(np.maximum(df["net_cbd_fwd_m"] / 1000.0, 1e-3)),
        "ln_time_cbd_min": np.log(np.maximum(df["time_cbd_roundtrip_min"], 1e-2)),
        "ln_walk_cbd_km": np.log(np.maximum(df["walk_cbd_m"] / 1000.0, 1e-3)),
        "mc_speed_cbd_kmh": (df["net_cbd_roundtrip_m"] / 1000.0) / np.maximum(df["time_cbd_roundtrip_min"] / 60.0, 1e-3),
    }

    for s in SLUGS:
        new_cols[f"ln1p_hav_{s}_1000m"] = np.log1p(df[f"hav_cnt_{s}_1000m_clean"])
        new_cols[f"ln1p_net_{s}_1000m"] = np.log1p(df[f"net_cnt_{s}_1000m"])
        new_cols[f"ln1p_net_fwd_{s}_1000m"] = np.log1p(df[f"net_fwd_cnt_{s}_1000m"])
        new_cols[f"ln1p_iso_{s}_3min"] = np.log1p(df[f"iso_cnt_{s}_3min"])
        new_cols[f"ln1p_iso_{s}_5min"] = np.log1p(df[f"iso_cnt_{s}_5min"])
        new_cols[f"ln1p_walk_{s}_400m"] = np.log1p(df[f"walk_cnt_{s}_400m"])
        new_cols[f"ln1p_walk_{s}_500m"] = np.log1p(df[f"walk_cnt_{s}_500m"])
        new_cols[f"ln1p_walk_{s}_1000m"] = np.log1p(df[f"walk_cnt_{s}_1000m"])

    # Biến đặc thù Công viên <= 400 m đi bộ + Vành đai đồng tâm Y tế + Biến gộp đối chứng Market 5-group
    new_cols["has_park_w400"] = (df["walk_cnt_park_400m"] > 0).astype(int)
    new_cols["ln1p_net_market_all_1000m"] = np.log1p(df["net_cnt_traditional_market_1000m"] + df["net_cnt_modern_retail_1000m"])
    new_cols["ln1p_hc_ring_0_500"] = np.log1p(df["hav_cnt_healthcare_500m_clean"])
    new_cols["ln1p_hc_ring_500_1000"] = np.log1p(np.maximum(0, df["hav_cnt_healthcare_1000m_clean"] - df["hav_cnt_healthcare_500m_clean"]))
    new_cols["ln1p_hc_ring_1000_2000"] = np.log1p(np.maximum(0, df["hav_cnt_healthcare_2000m_clean"] - df["hav_cnt_healthcare_1000m_clean"]))

    c_m = df["in_hedonic_core_v2"]
    new_cols["so_tang_imp"] = df["so_tang_clean"].fillna(float(df.loc[c_m, "so_tang_clean"].median()))
    new_cols["ln1p_so_pn_imp"] = np.log1p(df["so_phong_ngu_clean"].fillna(float(df.loc[c_m, "so_phong_ngu_clean"].median())))
    new_cols["so_tang_miss_int"] = df["so_tang_missing_flag"].astype(int)
    new_cols["so_pn_miss_int"] = df["so_phong_ngu_missing_flag"].astype(int)
    df = pd.concat([df, pd.DataFrame(new_cols, index=df.index)], axis=1)

    return df, df_v1


def fit_hc3(formula: str, data: pd.DataFrame):
    return smf.ols(formula, data=data).fit(cov_type="HC3")


def fit_cluster(formula: str, data: pd.DataFrame):
    return smf.ols(formula, data=data).fit(cov_type="cluster", cov_kwds={"groups": data["ward_cluster"]})


def cv5_oof_strict(formula: str, data: pd.DataFrame, seed: int = 42) -> tuple[np.ndarray, np.ndarray, float, float, float]:
    vc = data["quan_huyen"].value_counts()
    sub = data[data["quan_huyen"].isin(vc[vc >= 5].index)].copy().reset_index(drop=True)
    kf = KFold(n_splits=5, shuffle=True, random_state=seed)
    y_true = np.empty(len(sub), dtype=np.float64)
    y_pred = np.empty(len(sub), dtype=np.float64)

    for tr_idx, va_idx in kf.split(sub):
        tr = sub.iloc[tr_idx].copy()
        va = sub.iloc[va_idx].copy()
        med_t = float(tr["so_tang_clean"].median())
        med_p = float(tr["so_phong_ngu_clean"].median())
        for part in (tr, va):
            part["so_tang_imp"] = part["so_tang_clean"].fillna(med_t)
            part["ln1p_so_pn_imp"] = np.log1p(part["so_phong_ngu_clean"].fillna(med_p))
        m = smf.ols(formula, data=tr).fit()
        y_true[va_idx] = va["ln_tien_m2"].to_numpy(dtype=np.float64)
        y_pred[va_idx] = m.predict(va).to_numpy(dtype=np.float64)

    r2 = 1.0 - float(np.sum((y_true - y_pred) ** 2) / np.sum((y_true - y_true.mean()) ** 2))
    rmse = float(np.sqrt(np.mean((y_true - y_pred) ** 2)))
    mdape = float(np.median(np.abs(np.exp(y_pred) - np.exp(y_true)) / np.exp(y_true)) * 100.0)
    return y_true, y_pred, r2, rmse, mdape


def paired_bootstrap_delta(
    y_true: np.ndarray,
    y_pred_base: np.ndarray,
    y_pred_cand: np.ndarray,
    n_boot: int = 1000,
    seed: int = 42,
) -> dict[str, float]:
    rng = np.random.default_rng(seed)
    n = len(y_true)
    e_b2 = (y_true - y_pred_base) ** 2
    e_c2 = (y_true - y_pred_cand) ** 2
    tot_y = (y_true - float(y_true.mean())) ** 2

    d_rmse = np.empty(n_boot, dtype=np.float64)
    d_r2 = np.empty(n_boot, dtype=np.float64)
    for b in range(n_boot):
        idx = rng.integers(0, n, size=n)
        mb = float(np.mean(e_b2[idx]))
        mc = float(np.mean(e_c2[idx]))
        mt = float(np.mean(tot_y[idx]))
        d_rmse[b] = np.sqrt(mc) - np.sqrt(mb)
        d_r2[b] = (1.0 - mc / mt) - (1.0 - mb / mt)

    return {
        "delta_cv_rmse_pt": float(np.sqrt(np.mean(e_c2)) - np.sqrt(np.mean(e_b2))),
        "delta_cv_rmse_lo": float(np.percentile(d_rmse, 2.5)),
        "delta_cv_rmse_hi": float(np.percentile(d_rmse, 97.5)),
        "delta_cv_r2_pt": float((1.0 - np.mean(e_c2) / np.mean(tot_y)) - (1.0 - np.mean(e_b2) / np.mean(tot_y))),
        "delta_cv_r2_lo": float(np.percentile(d_r2, 2.5)),
        "delta_cv_r2_hi": float(np.percentile(d_r2, 97.5)),
    }


def build_v1_vs_v2_circuity_table(
    core_v2: pd.DataFrame,
    df_v1: pd.DataFrame,
    meta_v1: dict[str, Any],
    meta_v2: dict[str, Any],
) -> pd.DataFrame:
    """Bảng 19: So sánh Vòng 1 (thiếu hẻm) vs Vòng 2 (đủ 305.873 ways) theo 22 địa bàn & 6 nhóm chuẩn Wald."""
    v1_sub = df_v1.set_index("property_id").loc[core_v2["property_id"]].reset_index()
    rows: list[dict[str, Any]] = []

    for d_name, grp in core_v2.groupby("quan_huyen"):
        g1 = v1_sub.loc[grp.index]
        rows.append(
            {
                "cap_thong_ke": "Dia_ban_CBD",
                "ten_nhom": d_name,
                "n_core_v2": int(len(grp)),
                "v1_circuity_median": round(float(g1["net_cbd_circuity"].median()), 3),
                "v2_circuity_median": round(float(grp["net_cbd_circuity"].median()), 3),
                "v1_asym_median_m": round(float(g1["net_cbd_asym_m"].median()), 1),
                "v2_asym_median_m": round(float(grp["net_cbd_asym_m"].median()), 1),
                "v2_mc_1km_mean": np.nan,
                "v2_walk_400m_mean": np.nan,
                "v2_iso_5min_mean": np.nan,
                "v2_hav_1km_mean": np.nan,
                "v2_shrink_mc1k_vs_hav_pct": np.nan,
            }
        )

    p1 = meta_v1.get("amenity_pair_summary_core_1km_hav", {})
    p2 = meta_v2.get("amenity_pair_summary_core_v2_1km_hav", {})
    v1_map_equiv = {
        "education": "school",
        "traditional_market": "market",
        "modern_retail": "market",
        "park": "park",
        "healthcare": "healthcare",
        "culture_tourism": "culture_tourism",
    }
    for s, vn in AMENITIES:
        hav_m = float(core_v2[f"hav_cnt_{s}_1000m_clean"].mean())
        mc_m = float(core_v2[f"net_cnt_{s}_1000m"].mean())
        wk4_m = float(core_v2[f"walk_cnt_{s}_400m"].mean())
        iso5_m = float(core_v2[f"iso_cnt_{s}_5min"].mean())
        ps1 = p1.get(v1_map_equiv[s], {})
        ps2 = p2.get(s, {})
        rows.append(
            {
                "cap_thong_ke": "Nhom_tien_ich_1km",
                "ten_nhom": vn,
                "n_core_v2": int(ps2.get("n_pairs_core_v2_1km", 0)),
                "v1_circuity_median": ps1.get("median_circuity", np.nan),
                "v2_circuity_median": ps2.get("median_circuity", np.nan),
                "v1_asym_median_m": ps1.get("median_asym_m", np.nan),
                "v2_asym_median_m": ps2.get("median_asym_m", np.nan),
                "v2_mc_1km_mean": round(mc_m, 3),
                "v2_walk_400m_mean": round(wk4_m, 3),
                "v2_iso_5min_mean": round(iso5_m, 3),
                "v2_hav_1km_mean": round(hav_m, 3),
                "v2_shrink_mc1k_vs_hav_pct": round((mc_m - hav_m) / hav_m * 100.0, 1) if hav_m > 0 else np.nan,
            }
        )

    out_df = pd.DataFrame(rows)
    out_df.to_csv(TAB_DIR / "19_v2_full_alley_circuity_comparison.csv", index=False, encoding="utf-8-sig")
    return out_df


def run_benchmark_v2() -> dict[str, Any]:
    df, df_v1 = load_v2_merged()
    meta_v1 = json.loads(NET_V1_META_IN.read_text(encoding="utf-8")) if NET_V1_META_IN.exists() else {}
    meta_v2 = json.loads(NET_V2_META_IN.read_text(encoding="utf-8")) if NET_V2_META_IN.exists() else {}
    coord_audit = json.loads(COORD_AUDIT_IN.read_text(encoding="utf-8")) if COORD_AUDIT_IN.exists() else {}

    core = df[df["in_hedonic_core_v2"]].copy().reset_index(drop=True)
    frontage = core[core["loai_hinh"] == "Nhà mặt tiền"].copy().reset_index(drop=True)
    alley = core[core["loai_hinh"] == "Nhà hẻm"].copy().reset_index(drop=True)
    strict = df[df["in_hedonic_urban17_strict_v2"]].copy().reset_index(drop=True)

    assert np.isfinite(core["net_cbd_roundtrip_m"]).all()
    assert (core["net_cbd_circuity"] >= 1.0 - 1e-4).all()

    circ_df = build_v1_vs_v2_circuity_table(core, df_v1, meta_v1, meta_v2)

    ctrl_hav = f"ln_tien_m2 ~ C(loai_hinh) + ln_dien_tich + ln_hav_cbd_clean_km + C(quan_huyen) + {F_STRUCT_COLS}"
    ctrl_net = f"ln_tien_m2 ~ C(loai_hinh) + ln_dien_tich + ln_net_cbd_km + C(quan_huyen) + {F_STRUCT_COLS}"
    ctrl_time = f"ln_tien_m2 ~ C(loai_hinh) + ln_dien_tich + ln_time_cbd_min + C(quan_huyen) + {F_STRUCT_COLS}"
    ctrl_net_spd = f"ln_tien_m2 ~ C(loai_hinh) + ln_dien_tich + ln_net_cbd_km + mc_speed_cbd_kmh + C(quan_huyen) + {F_STRUCT_COLS}"

    amen_hav6 = " + ".join([f"ln1p_hav_{s}_1000m" for s in SLUGS])
    amen_net6 = " + ".join([f"ln1p_net_{s}_1000m" for s in SLUGS])
    amen_iso5_6 = " + ".join([f"ln1p_iso_{s}_5min" for s in SLUGS])
    amen_walk1k_6 = " + ".join([f"ln1p_walk_{s}_1000m" for s in SLUGS])

    # Mô hình Chính thức HCMC (6 nhóm chuẩn Wald & khí hậu nhiệt đới TP.HCM):
    # - Giáo dục: 5 phút xe máy
    # - Chợ truyền thống: xe máy 1 km
    # - Bán lẻ hiện đại (Siêu thị & TTTM): xe máy 1 km
    # - Công viên: đi bộ ngắn <= 400 m (mật độ ln1p_walk_park_400m vs nhị phân has_park_w400)
    # - Y tế: chim bay 1 km (và mở rộng 3 vành đai đồng tâm 0-500 / 500-1000 / 1000-2000 m)
    # - Văn hóa – Du lịch: xe máy 1 km
    amen_hcmc_main = (
        "ln1p_iso_education_5min + ln1p_net_traditional_market_1000m + ln1p_net_modern_retail_1000m "
        "+ ln1p_walk_park_400m + ln1p_hav_healthcare_1000m + ln1p_net_culture_tourism_1000m"
    )
    amen_hcmc_parkbin = (
        "ln1p_iso_education_5min + ln1p_net_traditional_market_1000m + ln1p_net_modern_retail_1000m "
        "+ has_park_w400 + ln1p_hav_healthcare_1000m + ln1p_net_culture_tourism_1000m"
    )
    amen_hcmc_3ring_hc = (
        "ln1p_iso_education_5min + ln1p_net_traditional_market_1000m + ln1p_net_modern_retail_1000m "
        "+ ln1p_walk_park_400m + ln1p_hc_ring_0_500 + ln1p_hc_ring_500_1000 + ln1p_hc_ring_1000_2000 "
        "+ ln1p_net_culture_tourism_1000m"
    )
    amen_merged5_ref = (
        "ln1p_iso_education_5min + ln1p_net_market_all_1000m "
        "+ ln1p_walk_park_400m + ln1p_hav_healthcare_1000m + ln1p_net_culture_tourism_1000m"
    )

    specs = [
        ("M_Hav_6G_Baseline", "Haversine 1 km — 6 nhóm chuẩn Wald (Baseline)", ctrl_hav + " + " + amen_hav6),
        ("M_Hybrid_HCMC_Main", "Hybrid HCMC Chính (CBD tốc độ + GD 5p + Chợ/ST 1km + CV đi bộ ≤400m + YT chim bay)", ctrl_net_spd + " + " + amen_hcmc_main),
        ("M_Hybrid_HCMC_ParkBin400", "Hybrid HCMC (Công viên nhị phân ≤400m đi bộ)", ctrl_net_spd + " + " + amen_hcmc_parkbin),
        ("M_Hybrid_HCMC_3RingHC", "Hybrid HCMC Mở rộng (Y tế 3 vành đai đồng tâm 0–500–1000–2000m)", ctrl_net_spd + " + " + amen_hcmc_3ring_hc),
        ("M_Hybrid_HCMC_TimeCBD", "Hybrid HCMC Gọn (CBD thuần thời gian đi xe máy)", ctrl_time + " + " + amen_hcmc_main),
        ("M_Hybrid_Merged5G_Ref", "Đối chứng 5 nhóm (chưa tách Chợ truyền thống vs Siêu thị/TTTM)", ctrl_net_spd + " + " + amen_merged5_ref),
        ("M_NetCBD_Speed_Hav6G", "Chỉ nâng cấp CBD xe máy + tốc độ (tiện ích chim bay)", ctrl_net_spd + " + " + amen_hav6),
        ("M_Iso5m_Full_6G", "Đẳng thời 5 phút xe máy (full 6 nhóm)", ctrl_time + " + " + amen_iso5_6),
        ("M_Walk1km_Full_6G", "Đi bộ 1 km (full 6 nhóm)", ctrl_net + " + " + amen_walk1k_6),
        ("M_Net1km_MC_Full_6G", "Xe máy khứ hồi 1 km (full 6 nhóm)", ctrl_net + " + " + amen_net6),
    ]

    vc = core["quan_huyen"].value_counts()
    sub_cv = core[core["quan_huyen"].isin(vc[vc >= 5].index)].reset_index(drop=True)
    river_m = (sub_cv["slice_geography"] == "Ven sông/kênh").to_numpy()
    grid_m = (sub_cv["slice_geography"] == "Bàn cờ nội thành").to_numpy()

    fitted_hc3: dict[str, Any] = {}
    fitted_cl: dict[str, Any] = {}
    oof_preds: dict[str, np.ndarray] = {}
    y_true_cv: np.ndarray | None = None
    model_rows: list[dict[str, Any]] = []

    for code, label, formula in specs:
        mh = fit_hc3(formula, core)
        mc = fit_cluster(formula, core)
        fitted_hc3[code] = mh
        fitted_cl[code] = mc

        yt, yp, cv_r2, cv_rmse, cv_mdape = cv5_oof_strict(formula, core, seed=42)
        if y_true_cv is None:
            y_true_cv = yt
        oof_preds[code] = yp

        rmse_river = float(np.sqrt(np.mean((yt[river_m] - yp[river_m]) ** 2)))
        rmse_grid = float(np.sqrt(np.mean((yt[grid_m] - yp[grid_m]) ** 2)))

        if code == "M_Hav_6G_Baseline":
            boot = {k: 0.0 for k in ("delta_cv_rmse_pt", "delta_cv_rmse_lo", "delta_cv_rmse_hi", "delta_cv_r2_pt", "delta_cv_r2_lo", "delta_cv_r2_hi")}
        else:
            boot = paired_bootstrap_delta(y_true_cv, oof_preds["M_Hav_6G_Baseline"], yp, n_boot=1000, seed=42)

        model_rows.append(
            {
                "ma_mo_hinh": code,
                "mo_ta": label,
                "n_obs": int(mh.nobs),
                "r2": round(float(mh.rsquared), 4),
                "adj_r2": round(float(mh.rsquared_adj), 4),
                "aic": round(float(mh.aic), 1),
                "bic": round(float(mh.bic), 1),
                "delta_aic_vs_hav": round(float(mh.aic - fitted_hc3["M_Hav_6G_Baseline"].aic), 1),
                "cv5_r2": round(cv_r2, 4),
                "cv5_rmse_ln": round(cv_rmse, 4),
                "cv5_mdape_pct": round(cv_mdape, 2),
                "delta_cv_rmse_vs_hav": round(boot["delta_cv_rmse_pt"], 5),
                "boot95_drmse_lo": round(boot["delta_cv_rmse_lo"], 5),
                "boot95_drmse_hi": round(boot["delta_cv_rmse_hi"], 5),
                "delta_cv_r2_vs_hav": round(boot["delta_cv_r2_pt"], 5),
                "boot95_dr2_lo": round(boot["delta_cv_r2_lo"], 5),
                "boot95_dr2_hi": round(boot["delta_cv_r2_hi"], 5),
                "cv_rmse_river_districts": round(rmse_river, 4),
                "cv_rmse_grid_districts": round(rmse_grid, 4),
            }
        )

    models_df = pd.DataFrame(model_rows).sort_values("aic", ascending=True).reset_index(drop=True)
    models_df.to_csv(TAB_DIR / "20_v2_hybrid_model_benchmark.csv", index=False, encoding="utf-8-sig")

    MAIN_CODE = "M_Hybrid_HCMC_Main"
    m_main_hc = fitted_hc3[MAIN_CODE]
    m_main_cl = fitted_cl[MAIN_CODE]

    # Kiểm định Wald bình đẳng: Chợ truyền thống == Bán lẻ hiện đại (trên đúng xe máy 1 km đủ hẻm!)
    wt_mk_hc = m_main_hc.t_test("ln1p_net_traditional_market_1000m = ln1p_net_modern_retail_1000m")
    wt_mk_cl = m_main_cl.t_test("ln1p_net_traditional_market_1000m = ln1p_net_modern_retail_1000m")
    wald_market_split = {
        "p_hc3": float(wt_mk_hc.pvalue),
        "p_ward_cluster": float(wt_mk_cl.pvalue),
        "delta_aic_vs_merged5": round(float(m_main_hc.aic - fitted_hc3["M_Hybrid_Merged5G_Ref"].aic), 1),
    }

    # Davidson-MacKinnon J-test: M_Hav_6G_Baseline vs M_Hybrid_HCMC_Main
    core_j = core.copy()
    core_j["yhat_hav"] = fitted_hc3["M_Hav_6G_Baseline"].fittedvalues
    core_j["yhat_hyb"] = m_main_hc.fittedvalues
    f_map = {c: f for c, _, f in specs}
    j1 = fit_hc3(f_map["M_Hav_6G_Baseline"] + " + yhat_hyb", core_j)
    j2 = fit_hc3(f_map[MAIN_CODE] + " + yhat_hav", core_j)
    j_test = {
        "main_model": MAIN_CODE,
        "hav_add_yhat_hyb_coef": round(float(j1.params["yhat_hyb"]), 4),
        "hav_add_yhat_hyb_p": float(j1.pvalues["yhat_hyb"]),
        "hyb_add_yhat_hav_coef": round(float(j2.params["yhat_hav"]), 4),
        "hyb_add_yhat_hav_p": float(j2.pvalues["yhat_hav"]),
    }

    # Kiểm định Tương tác Chính thức (`is_frontage * X`) cho Mặt tiền vs Hẻm (không suy diễn chủ quan!)
    main_amap = {
        "education": "ln1p_iso_education_5min",
        "traditional_market": "ln1p_net_traditional_market_1000m",
        "modern_retail": "ln1p_net_modern_retail_1000m",
        "park": "ln1p_walk_park_400m",
        "healthcare": "ln1p_hav_healthcare_1000m",
        "culture_tourism": "ln1p_net_culture_tourism_1000m",
    }
    int_vars = ["ln_net_cbd_km", "mc_speed_cbd_kmh"] + list(main_amap.values())
    int_terms = " + ".join(int_vars)
    f_int = f"ln_tien_m2 ~ is_frontage * ({int_terms}) + ln_dien_tich + C(quan_huyen) + {F_STRUCT_COLS}"
    m_int_hc = fit_hc3(f_int, core)
    m_int_cl = fit_cluster(f_int, core)

    interaction_results: dict[str, dict[str, Any]] = {}
    for col in int_vars:
        k_i = f"is_frontage:{col}"
        interaction_results[col] = {
            "beta_hem": round(float(m_int_hc.params[col]), 4),
            "beta_mat_tien": round(float(m_int_hc.params[col] + m_int_hc.params[k_i]), 4),
            "diff_mt_minus_hem": round(float(m_int_hc.params[k_i]), 4),
            "p_diff_hc3": round(float(m_int_hc.pvalues[k_i]), 6),
            "p_diff_ward_cluster": round(float(m_int_cl.pvalues[k_i]), 6),
            "is_sig_diff_5pct_hc3": bool(m_int_hc.pvalues[k_i] < 0.05),
            "is_sig_diff_5pct_cluster": bool(m_int_cl.pvalues[k_i] < 0.05),
        }

    # Xuất bảng 21: Hệ số chi tiết cho Baseline, Main, 3RingHC + phân tách Mặt tiền/Hẻm kèm p_interaction!
    coef_rows: list[dict[str, Any]] = []

    def _append_coefs(model_tag: str, seg_tag: str, mh, mc, data_frame: pd.DataFrame, cbd_cols: list[str], amap: dict[str, str]):
        vif_cols = ["ln_dien_tich"] + cbd_cols + list(amap.values())
        Xv = data_frame[vif_cols].copy()
        Xv["const"] = 1.0
        vif_d = {col: round(float(variance_inflation_factor(Xv.values, i)), 2) for i, col in enumerate(Xv.columns) if col != "const"}
        for cc in cbd_cols:
            b, se = float(mh.params[cc]), float(mh.bse[cc])
            is_log = cc.startswith("ln_")
            ir = interaction_results.get(cc, {})
            coef_rows.append(
                {
                    "ma_mo_hinh": model_tag,
                    "phan_khuc": seg_tag,
                    "bien": cc,
                    "ten_tieng_viet": "Khoảng cách xe máy CBD Q.1" if is_log else "Tốc độ tuyến CBD (km/h)",
                    "ten_cot": cc,
                    "beta": round(b, 4),
                    "se_hc3": round(se, 4),
                    "se_ward_cluster": round(float(mc.bse[cc]), 4),
                    "p_hc3": round(float(mh.pvalues[cc]), 6),
                    "p_ward_cluster": round(float(mc.pvalues[cc]), 6),
                    "pct_when_double": round((2.0 ** b - 1.0) * 100.0, 2) if is_log else round((math.exp(b) - 1.0) * 100.0, 2),
                    "pct_ci95_low": round((2.0 ** (b - 1.96 * se) - 1.0) * 100.0, 2) if is_log else round((math.exp(b - 1.96 * se) - 1.0) * 100.0, 2),
                    "pct_ci95_high": round((2.0 ** (b + 1.96 * se) - 1.0) * 100.0, 2) if is_log else round((math.exp(b + 1.96 * se) - 1.0) * 100.0, 2),
                    "vif": vif_d[cc],
                    "p_interaction_mt_vs_hem_hc3": ir.get("p_diff_hc3", np.nan) if model_tag == MAIN_CODE else np.nan,
                    "p_interaction_mt_vs_hem_cluster": ir.get("p_diff_ward_cluster", np.nan) if model_tag == MAIN_CODE else np.nan,
                }
            )
        for s, vn in AMENITIES:
            col = amap[s]
            b, se = float(mh.params[col]), float(mh.bse[col])
            ir = interaction_results.get(col, {})
            coef_rows.append(
                {
                    "ma_mo_hinh": model_tag,
                    "phan_khuc": seg_tag,
                    "bien": s,
                    "ten_tieng_viet": vn,
                    "ten_cot": col,
                    "beta": round(b, 4),
                    "se_hc3": round(se, 4),
                    "se_ward_cluster": round(float(mc.bse[col]), 4),
                    "p_hc3": round(float(mh.pvalues[col]), 6),
                    "p_ward_cluster": round(float(mc.pvalues[col]), 6),
                    "pct_when_double": round((2.0 ** b - 1.0) * 100.0, 2),
                    "pct_ci95_low": round((2.0 ** (b - 1.96 * se) - 1.0) * 100.0, 2),
                    "pct_ci95_high": round((2.0 ** (b + 1.96 * se) - 1.0) * 100.0, 2),
                    "vif": vif_d[col],
                    "p_interaction_mt_vs_hem_hc3": ir.get("p_diff_hc3", np.nan) if model_tag == MAIN_CODE else np.nan,
                    "p_interaction_mt_vs_hem_cluster": ir.get("p_diff_ward_cluster", np.nan) if model_tag == MAIN_CODE else np.nan,
                }
            )

    _append_coefs("M_Hav_6G_Baseline", "Toàn lõi V2 (n=7.114)", fitted_hc3["M_Hav_6G_Baseline"], fitted_cl["M_Hav_6G_Baseline"], core, ["ln_hav_cbd_clean_km"], {s: f"ln1p_hav_{s}_1000m" for s in SLUGS})
    _append_coefs(MAIN_CODE, "Toàn lõi V2 (n=7.114)", m_main_hc, m_main_cl, core, ["ln_net_cbd_km", "mc_speed_cbd_kmh"], main_amap)

    # Phân khúc Mặt tiền / Hẻm / Urban17 Strict V2
    seg_summary = []
    for seg_lbl, seg_df, has_lh in [("Nhà mặt tiền", frontage, False), ("Nhà hẻm", alley, False), ("Urban17 Strict V2", strict, True)]:
        lh_t = "C(loai_hinh) + " if has_lh else ""
        fh = f"ln_tien_m2 ~ {lh_t}ln_dien_tich + ln_hav_cbd_clean_km + C(quan_huyen) + {F_STRUCT_COLS} + {amen_hav6}"
        fm = f"ln_tien_m2 ~ {lh_t}ln_dien_tich + ln_net_cbd_km + mc_speed_cbd_kmh + C(quan_huyen) + {F_STRUCT_COLS} + {amen_hcmc_main}"
        mh_s = fit_hc3(fh, seg_df)
        mm_s = fit_hc3(fm, seg_df)
        mm_cl = fit_cluster(fm, seg_df)
        _, _, cvr_h, cvrmse_h, _ = cv5_oof_strict(fh, seg_df)
        _, _, cvr_m, cvrmse_m, _ = cv5_oof_strict(fm, seg_df)
        seg_summary.append(
            {
                "phan_khuc": seg_lbl,
                "n_obs": int(len(seg_df)),
                "hav_6g_r2": round(float(mh_s.rsquared), 4),
                "hybrid_hcmc_r2": round(float(mm_s.rsquared), 4),
                "delta_aic_hyb_vs_hav": round(float(mm_s.aic - mh_s.aic), 1),
                "hav_6g_cv5_r2": round(cvr_h, 4),
                "hybrid_hcmc_cv5_r2": round(cvr_m, 4),
                "hav_6g_cv5_rmse": round(cvrmse_h, 4),
                "hybrid_hcmc_cv5_rmse": round(cvrmse_m, 4),
            }
        )
        if seg_lbl in ("Nhà mặt tiền", "Nhà hẻm"):
            _append_coefs(MAIN_CODE, f"{seg_lbl} (n={len(seg_df):,})", mm_s, mm_cl, seg_df, ["ln_net_cbd_km", "mc_speed_cbd_kmh"], main_amap)

    # Ghi nhận thêm hệ số 3 vành đai Y tế từ M_Hybrid_HCMC_3RingHC
    m_3r_hc = fitted_hc3["M_Hybrid_HCMC_3RingHC"]
    m_3r_cl = fitted_cl["M_Hybrid_HCMC_3RingHC"]
    hc_rings_summary = {}
    for rc in ("ln1p_hc_ring_0_500", "ln1p_hc_ring_500_1000", "ln1p_hc_ring_1000_2000"):
        b = float(m_3r_hc.params[rc])
        hc_rings_summary[rc] = {
            "beta": round(b, 4),
            "pct_when_double": round((2.0 ** b - 1.0) * 100.0, 2),
            "p_hc3": round(float(m_3r_hc.pvalues[rc]), 6),
            "p_ward_cluster": round(float(m_3r_cl.pvalues[rc]), 6),
        }

    coef_df = pd.DataFrame(coef_rows)
    coef_df.to_csv(TAB_DIR / "21_v2_hybrid_coefficients_and_segments.csv", index=False, encoding="utf-8-sig")

    # ---------------------------------------------------------
    # Xuất Feature Mart cuối cùng & trọn bộ 3 file Power BI V2
    # ---------------------------------------------------------
    resid_ln = core["ln_tien_m2"].to_numpy(dtype=np.float64) - m_main_hc.fittedvalues.to_numpy(dtype=np.float64)
    duan_smearing = float(np.mean(np.exp(resid_ln)))
    pred_tien_m2 = np.exp(m_main_hc.fittedvalues.to_numpy(dtype=np.float64)) * duan_smearing
    actual_tien_m2 = core["tien_m2"].to_numpy(dtype=np.float64)
    pct_diff = (actual_tien_m2 - pred_tien_m2) / pred_tien_m2 * 100.0

    df.to_parquet(FINAL_MART_OUT, index=False)

    pbi_cols = [
        "property_id", "dia_chi", "quan_huyen", "ward_parsed", "loai_hinh",
        "vi_do", "kinh_do", "vi_do_clean", "kinh_do_clean", "coord_reanchored",
        "dien_tich", "tong_gia", "tien_m2", "so_tang_clean", "so_phong_ngu_clean",
        "spatial_status", "in_hedonic_core_landed", "in_hedonic_core_v2", "in_hedonic_urban17_strict_v2",
        "fail_frontage_50m", "fail_clustered_centroid", "fail_osm_hn_contradiction",
        "dist_to_street_m", "mc_snap_perp_m", "mc_dual_carriageway", "mc_parity_resolved",
        "hav_dist_cbd_clean_m", "net_cbd_roundtrip_m", "net_cbd_asym_m", "net_cbd_circuity",
        "time_cbd_roundtrip_min", "mc_speed_cbd_kmh", "walk_cbd_m", "has_park_w400",
    ]
    for s in SLUGS:
        pbi_cols.extend([
            f"hav_cnt_{s}_1000m_clean", f"net_cnt_{s}_1000m", f"iso_cnt_{s}_5min",
            f"walk_cnt_{s}_400m", f"walk_min_dist_{s}_m", f"net_min_dist_{s}_m", f"time_min_{s}_min",
        ])
    df[[c for c in pbi_cols if c in df.columns]].to_csv(PBI_PROPS_V2_OUT, index=False, encoding="utf-8-sig")

    pred_cols = [
        "property_id", "dia_chi", "quan_huyen", "ward_parsed", "loai_hinh",
        "vi_do_clean", "kinh_do_clean", "dien_tich", "tien_m2",
        "net_cbd_roundtrip_m", "time_cbd_roundtrip_min", "mc_speed_cbd_kmh",
        "iso_cnt_education_5min", "net_cnt_traditional_market_1000m", "net_cnt_modern_retail_1000m",
        "walk_cnt_park_400m", "has_park_w400", "hav_cnt_healthcare_1000m_clean", "net_cnt_culture_tourism_1000m",
    ]
    pbi_preds = core[[c for c in pred_cols if c in core.columns]].copy()
    pbi_preds["mo_hinh_chinh"] = MAIN_CODE
    pbi_preds["duan_smearing_factor"] = round(duan_smearing, 4)
    pbi_preds["pred_tien_m2_hybrid_v2"] = np.round(pred_tien_m2, 2)
    pbi_preds["pct_chenh_lech_gia_chao"] = np.round(pct_diff, 2)
    pbi_preds.to_csv(PBI_PREDS_V2_OUT, index=False, encoding="utf-8-sig")

    # Xuất bảng Power BI Amenities V2 (2.861 điểm khớp 1-1 với 6 nhóm chuẩn Wald!)
    am = pd.read_csv(AMENITIES_CSV)
    am["nhom_chuc_nang"] = map_amenity_group_v3(am)
    am["ten_nhom_chuc_nang"] = am["nhom_chuc_nang"].map(VN_LABELS)
    am.to_csv(PBI_AMEN_V2_OUT, index=False, encoding="utf-8-sig")

    # Vẽ lại biểu đồ 14 & 15 đồng bộ 6 nhóm chuẩn Wald
    _plot_figure_14(core, df_v1, circ_df, coord_audit)
    _plot_figure_15(models_df, coef_df, MAIN_CODE)

    summary = {
        "n_core_v2": int(len(core)),
        "main_model_code": MAIN_CODE,
        "duan_smearing_factor": round(duan_smearing, 4),
        "wald_market_split": wald_market_split,
        "j_test_hav_vs_main": j_test,
        "healthcare_3ring_summary": hc_rings_summary,
        "interaction_frontage_vs_alley": interaction_results,
        "segment_comparison_v2": seg_summary,
        "pbi_exports": {
            "final_mart_parquet": FINAL_MART_OUT.name,
            "powerbi_properties_v2_csv": PBI_PROPS_V2_OUT.name,
            "powerbi_hedonic_predictions_v2_csv": PBI_PREDS_V2_OUT.name,
            "powerbi_amenities_v2_csv": PBI_AMEN_V2_OUT.name,
        },
    }
    BENCH_V2_JSON.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n=== TỔNG HỢP 10 MÔ HÌNH CHỐT CHÍNH THỨC (6 NHÓM CHUẨN WALD, n = 7.114) ===")
    print(
        models_df[
            ["ma_mo_hinh", "r2", "adj_r2", "aic", "delta_aic_vs_hav", "cv5_r2", "cv5_rmse_ln", "boot95_drmse_lo", "boot95_drmse_hi", "cv_rmse_river_districts"]
        ].to_string(index=False)
    )
    print("\n=== WALD TEST TÁCH CHỢ TRUYỀN THỐNG vs BÁN LẺ HIỆN ĐẠI ===", wald_market_split)
    print("=== J-TEST HAVERSINE vs MAIN HYBRID ===", j_test)
    print("=== Y TẾ 3 VÀNH ĐAI ĐỒNG TÂM ===", hc_rings_summary)
    print("\n=== KIỂM ĐỊNH TƯƠNG TÁC MẶT TIỀN vs HẺM (MAIN HYBRID) ===")
    for k, v in interaction_results.items():
        print(f"  {k:34s}: Hem={v['beta_hem']:+.4f} | MT={v['beta_mat_tien']:+.4f} | Diff={v['diff_mt_minus_hem']:+.4f} | p_HC3={v['p_diff_hc3']:.4f} | p_cl={v['p_diff_ward_cluster']:.4f}")
    return summary


def _plot_figure_14(core_v2: pd.DataFrame, df_v1: pd.DataFrame, circ_df: pd.DataFrame, coord_audit: dict[str, Any]) -> None:
    sns.set_theme(style="whitegrid", context="notebook")
    plt.rcParams["figure.dpi"] = 160
    fig, axes = plt.subplots(2, 2, figsize=(15.4, 10.6))

    # (a) Hiệu quả Tầng 1
    fb, fa = coord_audit.get("frontage_osm_err_before", {}), coord_audit.get("frontage_osm_err_after", {})
    ab, aa = coord_audit.get("alley_osm_mouth_dist_before", {}), coord_audit.get("alley_osm_mouth_dist_after", {})
    cats = ["Mặt tiền\n(Mean)", "Mặt tiền\n(P90)", "Hẻm→Đầu hẻm\n(Mean)", "Hẻm→Đầu hẻm\n(P90)"]
    before_v = [fb.get("mean_m", 0), fb.get("p90_m", 0), ab.get("mean_m", 0), ab.get("p90_m", 0)]
    after_v = [fa.get("mean_m", 0), fa.get("p90_m", 0), aa.get("mean_m", 0), aa.get("p90_m", 0)]
    x = np.arange(len(cats))
    w = 0.34
    axes[0, 0].bar(x - w / 2, before_v, width=w, color="#bdbdbd", label="Trước làm sạch Tầng 1 (n=7.295)")
    axes[0, 0].bar(x + w / 2, after_v, width=w, color="#2b8cbe", label="Sau làm sạch Tầng 1 + 50m (n=7.114)")
    for xi, bv, av in zip(x, before_v, after_v):
        axes[0, 0].text(xi - w / 2, bv + 3, f"{bv:.1f}m", ha="center", va="bottom", fontsize=8.3, color="#444444")
        axes[0, 0].text(xi + w / 2, av + 3, f"{av:.1f}m", ha="center", va="bottom", fontsize=8.3, color="#045a8d", fontweight="bold")
    axes[0, 0].set_xticks(x)
    axes[0, 0].set_xticklabels(cats, fontsize=9.2)
    axes[0, 0].set_ylabel("Khoảng cách đối chiếu số nhà OSM cùng Phường (m)")
    axes[0, 0].set_ylim(0, max(before_v) * 1.22)
    axes[0, 0].set_title("(a) Hiệu quả Tầng 1: Siết mặt tiền 50 m & khử nhảy cóc (giữ 97,5%)", fontweight="bold", fontsize=11)
    axes[0, 0].legend(loc="upper left", fontsize=8.4, frameon=True)

    # (b) Khoảng cách bắt điểm V1 vs V2
    v1_sub = df_v1.set_index("property_id").loc[core_v2["property_id"]].reset_index()
    is_a = core_v2["loai_hinh"].to_numpy() == "Nhà hẻm"
    is_f = core_v2["loai_hinh"].to_numpy() == "Nhà mặt tiền"
    snap_cats = ["Mặt tiền\n(Trung vị)", "Mặt tiền\n(P90)", "Nhà hẻm\n(Trung vị)", "Nhà hẻm\n(P90)"]
    s_v1 = [
        float(np.median(v1_sub.loc[is_f, "mc_snap_m"])), float(np.percentile(v1_sub.loc[is_f, "mc_snap_m"], 90)),
        float(np.median(v1_sub.loc[is_a, "mc_snap_m"])), float(np.percentile(v1_sub.loc[is_a, "mc_snap_m"], 90)),
    ]
    s_v2 = [
        float(np.median(core_v2.loc[is_f, "mc_snap_perp_m"])), float(np.percentile(core_v2.loc[is_f, "mc_snap_perp_m"], 90)),
        float(np.median(core_v2.loc[is_a, "mc_snap_perp_m"])), float(np.percentile(core_v2.loc[is_a, "mc_snap_perp_m"], 90)),
    ]
    axes[0, 1].bar(x - w / 2, s_v1, width=w, color="#fdae6b", label="Vòng 1 (72,7k ways thiếu hẻm, bắt nút)")
    axes[0, 1].bar(x + w / 2, s_v2, width=w, color="#238b45", label="Vòng 2 (305,9k ways đủ hẻm, chiếu cạnh)")
    for xi, v1_val, v2_val in zip(x, s_v1, s_v2):
        axes[0, 1].text(xi - w / 2, v1_val + 1.2, f"{v1_val:.1f}m", ha="center", va="bottom", fontsize=8.3, color="#a63603")
        axes[0, 1].text(xi + w / 2, v2_val + 1.2, f"{v2_val:.1f}m", ha="center", va="bottom", fontsize=8.3, color="#005a32", fontweight="bold")
    axes[0, 1].set_xticks(x)
    axes[0, 1].set_xticklabels(snap_cats, fontsize=9.2)
    axes[0, 1].set_ylabel("Khoảng cách từ ghim BĐS tới mạng đường/hẻm (m)")
    axes[0, 1].set_ylim(0, max(s_v1) * 1.32)
    axes[0, 1].set_title("(b) Hiệu quả Tầng 2–3: Chiếu cạnh liên tục & nạp đủ 248.801 hẻm", fontweight="bold", fontsize=11)
    axes[0, 1].legend(loc="upper left", fontsize=8.4, frameon=True)

    # (c) Hệ số vòng vèo cự ly 1 km trên 6 nhóm chuẩn Wald
    am_df = circ_df[circ_df["cap_thong_ke"] == "Nhom_tien_ich_1km"].copy()
    xa = np.arange(len(am_df))
    axes[1, 0].bar(xa - w / 2, am_df["v1_circuity_median"], width=w, color="#fdae6b", label="Vòng 1 (thiếu hẻm)")
    axes[1, 0].bar(xa + w / 2, am_df["v2_circuity_median"], width=w, color="#2171b5", label="Vòng 2 (đủ 305,9k ways & hẻm)")
    axes[1, 0].axhline(1.0, color="#333333", linestyle="--", linewidth=1.0)
    for xi, c1, c2 in zip(xa, am_df["v1_circuity_median"], am_df["v2_circuity_median"]):
        axes[1, 0].text(xi - w / 2, c1 + 0.02, f"{c1:.2f}×", ha="center", va="bottom", fontsize=8.0, color="#a63603")
        axes[1, 0].text(xi + w / 2, c2 + 0.02, f"{c2:.2f}×", ha="center", va="bottom", fontsize=8.0, color="#08306b", fontweight="bold")
    axes[1, 0].set_xticks(xa)
    axes[1, 0].set_xticklabels(am_df["ten_nhom"], rotation=16, ha="right", fontsize=8.8)
    axes[1, 0].set_ylim(0.95, 1.85)
    axes[1, 0].set_ylabel("Trung vị hệ số vòng vèo (d_xe máy / d_chim bay)")
    axes[1, 0].set_title("(c) Giảm phồng hệ số đường vòng ở cự ly ≤ 1 km khi đủ hẻm", fontweight="bold", fontsize=11)
    axes[1, 0].legend(loc="upper right", fontsize=8.4, frameon=True)

    # (d) Mật độ trung bình theo 3 thước đo thực tế trên 6 nhóm chuẩn Wald
    w3 = 0.26
    axes[1, 1].bar(xa - w3, am_df["v2_hav_1km_mean"], width=w3, color="#bdbdbd", label="Chim bay 1.000 m")
    axes[1, 1].bar(xa, am_df["v2_mc_1km_mean"], width=w3, color="#2171b5", label="Xe máy thực tế 1.000 m")
    axes[1, 1].bar(xa + w3, am_df["v2_iso_5min_mean"], width=w3, color="#238b45", label="Đẳng thời 5 phút xe máy")
    axes[1, 1].set_xticks(xa)
    axes[1, 1].set_xticklabels(am_df["ten_nhom"], rotation=16, ha="right", fontsize=8.8)
    axes[1, 1].set_ylabel("Số tiện ích trung bình / căn nhà")
    axes[1, 1].set_title("(d) Mật độ tiếp cận thực tế trên 6 nhóm chuẩn Wald (Vòng 2)", fontweight="bold", fontsize=11)
    axes[1, 1].legend(loc="upper right", fontsize=8.3, frameon=True)

    fig.suptitle(
        "Kiểm chứng hiệu quả nâng cấp Vòng 2: Làm sạch tọa độ 3 tầng + Nạp đầy đủ 305.873 đường & hẻm OSM TP.HCM",
        fontsize=13.2, fontweight="bold", y=0.995,
    )
    plt.tight_layout(rect=[0, 0, 1, 0.975])
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG_DIR / "14_v2_coordinate_cleaning_and_alley_impact.png", bbox_inches="tight")
    plt.close(fig)


def _plot_figure_15(models_df: pd.DataFrame, coef_df: pd.DataFrame, main_code: str) -> None:
    sns.set_theme(style="whitegrid", context="notebook")
    plt.rcParams["figure.dpi"] = 160
    fig, axes = plt.subplots(1, 2, figsize=(16.5, 6.8), gridspec_kw={"width_ratios": [1.15, 1.05]})

    order_vn = [vn for _, vn in AMENITIES][::-1]
    yb = np.arange(len(order_vn))
    plot_items = [
        ("M_Hav_6G_Baseline", "Toàn lõi V2 (n=7.114)", +0.24, "#737373", "o", "Baseline Haversine 1 km (6 nhóm)"),
        (main_code, "Toàn lõi V2 (n=7.114)", +0.08, "#08519c", "D", "Hybrid HCMC Chính (n=7.114)"),
        (main_code, "Nhà mặt tiền (n=3,191)", -0.08, "#d95f02", "^", "Hybrid HCMC — Nhà mặt tiền"),
        (main_code, "Nhà hẻm (n=3,923)", -0.24, "#1b9e77", "s", "Hybrid HCMC — Nhà hẻm"),
    ]
    for m_code, seg_tag, dy, col, mk, lbl in plot_items:
        sub = coef_df[(coef_df["ma_mo_hinh"] == m_code) & (coef_df["phan_khuc"] == seg_tag) & (coef_df["bien"].isin(SLUGS))]
        if len(sub) != len(order_vn):
            continue
        sub = sub.set_index("ten_tieng_viet").loc[order_vn]
        xv, xlo, xhi = sub["pct_when_double"].to_numpy(), sub["pct_ci95_low"].to_numpy(), sub["pct_ci95_high"].to_numpy()
        axes[0].errorbar(xv, yb + dy, xerr=[xv - xlo, xhi - xv], fmt=mk, color=col, ecolor=col, elinewidth=1.45, capsize=2.6, markersize=5.8, label=lbl, alpha=0.93)
    axes[0].axvline(0, color="#222222", linestyle="--", linewidth=1.1)
    axes[0].set_yticks(yb)
    axes[0].set_yticklabels(order_vn, fontsize=9.8, fontweight="bold")
    axes[0].set_xlabel("% thay đổi đơn giá khi (1 + số tiện ích) tăng gấp đôi (KTC 95% HC3)")
    axes[0].set_title("(a) Tác động ròng 6 nhóm chuẩn Wald: Hybrid HCMC vs Haversine", fontweight="bold", fontsize=11.3)
    axes[0].legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=2, fontsize=8.6, frameon=True)

    comp = models_df[models_df["ma_mo_hinh"] != "M_Hav_6G_Baseline"].copy().sort_values("delta_cv_rmse_vs_hav", ascending=False).reset_index(drop=True)
    ym = np.arange(len(comp))
    dx = comp["delta_cv_rmse_vs_hav"].to_numpy() * 1000.0
    dlo = comp["boot95_drmse_lo"].to_numpy() * 1000.0
    dhi = comp["boot95_drmse_hi"].to_numpy() * 1000.0
    cols = ["#1b7837" if v < 0 else "#b2182b" for v in dx]

    axes[1].axvline(0, color="#222222", linestyle="--", linewidth=1.2)
    for i in range(len(comp)):
        axes[1].errorbar(dx[i], ym[i], xerr=[[dx[i] - dlo[i]], [dhi[i] - dx[i]]], fmt="o", color=cols[i], ecolor=cols[i], elinewidth=2.0, capsize=3.5, markersize=7.0)
        daic = comp.loc[i, "delta_aic_vs_hav"]
        x_lbl = max(dhi[i], dx[i], 0.0) + 0.22 if (-0.45 < dhi[i] < 0) else max(dhi[i], dx[i]) + 0.20
        axes[1].text(x_lbl, ym[i], f"ΔAIC {daic:+.1f}", va="center", ha="left", fontsize=8.2, color="#222222")

    pretty_map = {
        "M_Hybrid_HCMC_3RingHC": "Hybrid HCMC + Y tế 3 vành đai (Tối ưu nhất)",
        "M_Hybrid_HCMC_Main": "Hybrid HCMC Chính (6 nhóm, CV ≤400m)",
        "M_Hybrid_HCMC_ParkBin400": "Hybrid HCMC (CV nhị phân ≤400m)",
        "M_NetCBD_Speed_Hav6G": "CBD tốc độ + 6 nhóm chim bay",
        "M_Hybrid_HCMC_TimeCBD": "Hybrid HCMC Gọn (CBD thời gian)",
        "M_Iso5m_Full_6G": "Đẳng thời 5 phút xe máy (full 6 nhóm)",
        "M_Hybrid_Merged5G_Ref": "Đối chứng 5 nhóm (chưa tách Chợ/ST)",
        "M_Walk1km_Full_6G": "Đi bộ 1 km (full 6 nhóm)",
        "M_Net1km_MC_Full_6G": "Xe máy khứ hồi 1 km (full 6 nhóm)",
    }
    axes[1].set_yticks(ym)
    axes[1].set_yticklabels([pretty_map.get(c, c) for c in comp["ma_mo_hinh"]], fontsize=8.9)
    axes[1].set_xlim(min(dlo.min(), -4.5) - 0.8, max(dhi.max(), 3.0) + 2.8)
    axes[1].set_xlabel(r"$\Delta$ CV RMSE ($\times 10^{-3}$ đơn vị ln, âm = tốt hơn Baseline Haversine 6 nhóm)" + "\nKTC Paired Bootstrap 95% (1.000 lần)")
    axes[1].set_title("(b) Đối chứng 5-Fold CV & ΔAIC 10 mô hình (6 nhóm chuẩn Wald)", fontweight="bold", fontsize=11.3)

    fig.suptitle(
        "Đối chứng mô hình Hedonic Pricing Chính thức: 6 Nhóm Chuẩn Wald & Hành vi Di chuyển TP.HCM (n = 7.114)",
        fontsize=13.2, fontweight="bold", y=1.01,
    )
    plt.tight_layout(rect=[0, 0.04, 1, 0.98])
    fig.savefig(FIG_DIR / "15_v2_hybrid_hedonic_results.png", bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    run_benchmark_v2()
