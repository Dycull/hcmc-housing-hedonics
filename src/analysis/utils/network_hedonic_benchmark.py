"""Đối chứng kinh tế lượng giữa Khoảng cách đường chim bay (Haversine) và Đường di chuyển thực tế (Network Distance / Travel Time).

Tái lập chính xác Baseline M2_Haversine (`04_hedonic_modeling.ipynb`), thực hiện:
- 5-Fold Cross-Validation với Strict Featurization Ordering (impute trung vị kết cấu bên trong từng tập train).
- Paired Bootstrap 95% CI (1.000 lần) cho Delta CV R² và Delta CV RMSE so với M2_Hav.
- Kiểm định bao trùm (Encompassing Wald test / Davidson-MacKinnon J-test) cho từng nhóm tiện ích.
- Phân tích lát cắt: Quận ven sông/kênh chia cắt mạnh vs Quận bàn cờ nội thành; Nhà mặt tiền vs Nhà hẻm.
- Xuất 3 bảng CSV (15, 16, 17) vào `reports/tables/` và 2 biểu đồ PNG (12, 13) vào `reports/figures/`.

Chạy trực tiếp:
    .\\.venv\\Scripts\\python.exe -m src.analysis.utils.network_hedonic_benchmark
"""

from __future__ import annotations

import json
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

warnings.filterwarnings("ignore", category=FutureWarning)

PROJECT_ROOT = Path(__file__).resolve().parents[3]
PROC_DIR = PROJECT_ROOT / "src" / "analysis" / ".processed"
FIG_DIR = PROJECT_ROOT / "reports" / "figures"
TAB_DIR = PROJECT_ROOT / "reports" / "tables"

FEATURES_IN = PROC_DIR / "hcmc_hedonic_features_10661.parquet"
NET_FEATURES_IN = PROC_DIR / "hcmc_network_features_10661.parquet"
NET_META_IN = PROC_DIR / "network_routing_meta.json"
BENCH_SUMMARY_JSON = PROC_DIR / "network_benchmark_summary.json"

AMENITIES = [
    ("school", "Trường học"),
    ("market", "Chợ / Siêu thị"),
    ("park", "Công viên"),
    ("healthcare", "Y tế (BV + TYT)"),
    ("culture_tourism", "Văn hóa – Du lịch"),
    ("vocational", "Trường dạy nghề"),
]
SLUGS = [s for s, _ in AMENITIES]
VN_LABELS = dict(AMENITIES)

RIVER_DISTRICTS = {
    "Quận 4",
    "TP Thủ Đức",
    "Quận 7",
    "Quận 8",
    "Quận Bình Thạnh",
    "Huyện Nhà Bè",
}
GRID_DISTRICTS = {
    "Quận 1",
    "Quận 3",
    "Quận 5",
    "Quận 10",
    "Quận 11",
    "Quận Phú Nhuận",
    "Quận Tân Bình",
}

F_STRUCT_COLS = "so_tang_imp + so_tang_miss_int + ln1p_so_pn_imp + so_pn_miss_int"


def load_merged_data() -> pd.DataFrame:
    df_base = pd.read_parquet(FEATURES_IN)
    df_net = pd.read_parquet(NET_FEATURES_IN)
    assert len(df_base) == 10_661 and len(df_net) == 10_661
    df = df_base.merge(df_net, on="property_id", how="inner", validate="one_to_one")
    assert len(df) == 10_661 and df["property_id"].is_unique

    # Cụm phường cho Clustered SE
    df["ward_cluster"] = df["quan_huyen"].astype(str) + " | " + df["ward_parsed"].fillna("NA").astype(str)

    # Nhóm lát cắt địa hình sông/kênh vs bàn cờ
    df["slice_geography"] = np.where(
        df["quan_huyen"].isin(RIVER_DISTRICTS),
        "Ven sông/kênh",
        np.where(df["quan_huyen"].isin(GRID_DISTRICTS), "Bàn cờ nội thành", "Khu vực khác"),
    )

    # Các biến log khoảng cách/thời gian tới CBD (chặn dưới > 0 để tránh log(0))
    df["ln_net_cbd_km"] = np.log(np.maximum(df["net_cbd_roundtrip_m"] / 1000.0, 1e-3))
    df["ln_net_cbd_fwd_km"] = np.log(np.maximum(df["net_cbd_fwd_m"] / 1000.0, 1e-3))
    df["ln_time_cbd_min"] = np.log(np.maximum(df["time_cbd_roundtrip_min"], 1e-2))
    df["ln_walk_cbd_km"] = np.log(np.maximum(df["walk_cbd_m"] / 1000.0, 1e-3))
    df["mc_speed_cbd_kmh"] = (df["net_cbd_roundtrip_m"] / 1000.0) / np.maximum(
        df["time_cbd_roundtrip_min"] / 60.0, 1e-3
    )

    # Các biến log1p mật độ tiện ích
    for s in SLUGS:
        df[f"ln1p_net_{s}_500m"] = np.log1p(df[f"net_cnt_{s}_500m"])
        df[f"ln1p_net_{s}_1000m"] = np.log1p(df[f"net_cnt_{s}_1000m"])
        df[f"ln1p_net_fwd_{s}_1000m"] = np.log1p(df[f"net_fwd_cnt_{s}_1000m"])
        df[f"ln1p_iso_{s}_3min"] = np.log1p(df[f"iso_cnt_{s}_3min"])
        df[f"ln1p_iso_{s}_5min"] = np.log1p(df[f"iso_cnt_{s}_5min"])
        df[f"ln1p_walk_{s}_1000m"] = np.log1p(df[f"walk_cnt_{s}_1000m"])

    # Biến thiếu kết cấu (dùng cho mô hình full-sample; CV sẽ impute lại strict trong từng fold)
    core_mask = df["in_hedonic_core_landed"]
    med_tang = float(df.loc[core_mask, "so_tang_clean"].median())
    med_pn = float(df.loc[core_mask, "so_phong_ngu_clean"].median())
    df["so_tang_imp"] = df["so_tang_clean"].fillna(med_tang)
    df["ln1p_so_pn_imp"] = np.log1p(df["so_phong_ngu_clean"].fillna(med_pn))
    df["so_tang_miss_int"] = df["so_tang_missing_flag"].astype(int)
    df["so_pn_miss_int"] = df["so_phong_ngu_missing_flag"].astype(int)
    return df


def fit_hc3(formula: str, data: pd.DataFrame):
    return smf.ols(formula, data=data).fit(cov_type="HC3")


def fit_cluster(formula: str, data: pd.DataFrame):
    return smf.ols(formula, data=data).fit(cov_type="cluster", cov_kwds={"groups": data["ward_cluster"]})


def cv5_oof_strict(formula: str, data: pd.DataFrame, seed: int = 42) -> tuple[np.ndarray, np.ndarray, pd.Index, float, float, float]:
    """5-Fold CV với Strict Featurization Ordering: impute trung vị kết cấu bên trong từng tập train."""
    vc = data["quan_huyen"].value_counts()
    sub = data[data["quan_huyen"].isin(vc[vc >= 5].index)].copy()
    sub = sub.reset_index(drop=True)
    kf = KFold(n_splits=5, shuffle=True, random_state=seed)

    y_true = np.empty(len(sub), dtype=np.float64)
    y_pred = np.empty(len(sub), dtype=np.float64)

    for tr_idx, va_idx in kf.split(sub):
        tr = sub.iloc[tr_idx].copy()
        va = sub.iloc[va_idx].copy()
        # Impute strict chỉ từ train fold
        med_tang_tr = float(tr["so_tang_clean"].median())
        med_pn_tr = float(tr["so_phong_ngu_clean"].median())
        for part in (tr, va):
            part["so_tang_imp"] = part["so_tang_clean"].fillna(med_tang_tr)
            part["ln1p_so_pn_imp"] = np.log1p(part["so_phong_ngu_clean"].fillna(med_pn_tr))
        m = smf.ols(formula, data=tr).fit()
        y_true[va_idx] = va["ln_tien_m2"].to_numpy(dtype=np.float64)
        y_pred[va_idx] = m.predict(va).to_numpy(dtype=np.float64)

    r2 = 1.0 - float(np.sum((y_true - y_pred) ** 2) / np.sum((y_true - y_true.mean()) ** 2))
    rmse = float(np.sqrt(np.mean((y_true - y_pred) ** 2)))
    mdape = float(np.median(np.abs(np.exp(y_pred) - np.exp(y_true)) / np.exp(y_true)) * 100.0)
    return y_true, y_pred, sub.index, r2, rmse, mdape


def paired_bootstrap_delta(
    y_true: np.ndarray,
    y_pred_base: np.ndarray,
    y_pred_cand: np.ndarray,
    n_boot: int = 1000,
    seed: int = 42,
) -> dict[str, float]:
    """Paired bootstrap 95% CI cho Delta CV RMSE (cand - base) và Delta CV R² (cand - base)."""
    rng = np.random.default_rng(seed)
    n = len(y_true)
    e_base2 = (y_true - y_pred_base) ** 2
    e_cand2 = (y_true - y_pred_cand) ** 2
    y_mean = float(y_true.mean())
    tot_y = (y_true - y_mean) ** 2

    # Dùng chunking nhẹ để chạy 1000 bootstrap cực nhanh
    d_rmse = np.empty(n_boot, dtype=np.float64)
    d_r2 = np.empty(n_boot, dtype=np.float64)
    for b in range(n_boot):
        idx = rng.integers(0, n, size=n)
        mb = float(np.mean(e_base2[idx]))
        mc = float(np.mean(e_cand2[idx]))
        mt = float(np.mean(tot_y[idx]))
        d_rmse[b] = np.sqrt(mc) - np.sqrt(mb)
        d_r2[b] = (1.0 - mc / mt) - (1.0 - mb / mt)

    return {
        "delta_cv_rmse_pt": float(np.sqrt(np.mean(e_cand2)) - np.sqrt(np.mean(e_base2))),
        "delta_cv_rmse_lo": float(np.percentile(d_rmse, 2.5)),
        "delta_cv_rmse_hi": float(np.percentile(d_rmse, 97.5)),
        "delta_cv_r2_pt": float(
            (1.0 - np.mean(e_cand2) / np.mean(tot_y)) - (1.0 - np.mean(e_base2) / np.mean(tot_y))
        ),
        "delta_cv_r2_lo": float(np.percentile(d_r2, 2.5)),
        "delta_cv_r2_hi": float(np.percentile(d_r2, 97.5)),
    }


def build_circuity_table(core: pd.DataFrame, meta: dict[str, Any]) -> pd.DataFrame:
    """Xuất bảng 15: Thống kê circuity, bất đối xứng 1 chiều & mức co hẹp số tiện ích theo Quận và Nhóm tiện ích."""
    rows: list[dict[str, Any]] = []
    # Phần A: Theo 22 địa bàn (khoảng cách tới CBD Quận 1)
    for d_name, grp in core.groupby("quan_huyen"):
        fin = grp[np.isfinite(grp["net_cbd_roundtrip_m"]) & (grp["dist_cbd_q1_m"] > 0)]
        rows.append(
            {
                "cap_thong_ke": "Dia_ban_CBD",
                "ten_nhom": d_name,
                "n_quan_sat": int(len(fin)),
                "nhom_dia_hinh": str(grp["slice_geography"].iloc[0]),
                "hav_median_m": round(float(fin["dist_cbd_q1_m"].median()), 1),
                "net_mc_rt_median_m": round(float(fin["net_cbd_roundtrip_m"].median()), 1),
                "walk_median_m": round(float(fin["walk_cbd_m"].median()), 1),
                "time_mc_rt_median_min": round(float(fin["time_cbd_roundtrip_min"].median()), 2),
                "circuity_median": round(float(fin["net_cbd_circuity"].median()), 3),
                "circuity_p90": round(float(fin["net_cbd_circuity"].quantile(0.90)), 3),
                "asym_median_m": round(float(fin["net_cbd_asym_m"].median()), 1),
                "asym_p90_m": round(float(fin["net_cbd_asym_m"].quantile(0.90)), 1),
                "pct_asym_gt_200m": round(float(100.0 * (fin["net_cbd_asym_m"] > 200.0).mean()), 1),
                "cnt_hav_1km_mean": np.nan,
                "cnt_walk_1km_mean": np.nan,
                "cnt_mc_rt_1km_mean": np.nan,
                "pct_co_hep_mc_vs_hav": np.nan,
            }
        )

    # Phần B: Theo 6 nhóm tiện ích (trong vòng 1.000 m)
    pair_sum = meta.get("amenity_pair_summary_core_1km_hav", {})
    for s, vn in AMENITIES:
        ps = pair_sum.get(s, {})
        hav_m = float(core[f"cnt_{s}_1000m"].mean())
        walk_m = float(core[f"walk_cnt_{s}_1000m"].mean())
        mc_m = float(core[f"net_cnt_{s}_1000m"].mean())
        shrink_pct = (mc_m - hav_m) / hav_m * 100.0 if hav_m > 0 else np.nan
        rows.append(
            {
                "cap_thong_ke": "Nhom_tien_ich_1km",
                "ten_nhom": vn,
                "n_quan_sat": int(ps.get("n_pairs_core_1km", 0)),
                "nhom_dia_hinh": s,
                "hav_median_m": round(float(core[f"min_dist_{s}_m"].median()), 1),
                "net_mc_rt_median_m": round(float(core[f"net_min_dist_{s}_m"].median()), 1),
                "walk_median_m": round(float(core[f"walk_min_dist_{s}_m"].median()), 1),
                "time_mc_rt_median_min": round(float(core[f"time_min_{s}_min"].median()), 2),
                "circuity_median": ps.get("median_circuity", np.nan),
                "circuity_p90": ps.get("p90_circuity", np.nan),
                "asym_median_m": ps.get("median_asym_m", np.nan),
                "asym_p90_m": ps.get("p90_asym_m", np.nan),
                "pct_asym_gt_200m": ps.get("pct_pairs_asym_gt_200m", np.nan),
                "cnt_hav_1km_mean": round(hav_m, 3),
                "cnt_walk_1km_mean": round(walk_m, 3),
                "cnt_mc_rt_1km_mean": round(mc_m, 3),
                "pct_co_hep_mc_vs_hav": round(shrink_pct, 1),
            }
        )

    out_df = pd.DataFrame(rows)
    out_df.to_csv(TAB_DIR / "15_network_vs_haversine_circuity.csv", index=False, encoding="utf-8-sig")
    return out_df


def run_benchmark() -> dict[str, Any]:
    df = load_merged_data()
    meta = json.loads(NET_META_IN.read_text(encoding="utf-8")) if NET_META_IN.exists() else {}

    core = df[df["in_hedonic_core_landed"]].copy()
    frontage = core[core["loai_hinh"] == "Nhà mặt tiền"].copy()
    alley = core[core["loai_hinh"] == "Nhà hẻm"].copy()
    strict = df[df["in_hedonic_urban17_strict"]].copy()

    # Kiểm tra chắc chắn không còn inf ở biến CBD trên core (hoặc lọc hữu hạn nếu Cần Giờ cô lập)
    n_core_all = len(core)
    n_core_fin = int(np.isfinite(core["net_cbd_roundtrip_m"]).sum())
    assert n_core_fin == n_core_all, f"Phát hiện {n_core_all - n_core_fin} căn core có net_cbd_roundtrip_m = inf!"
    assert (core["net_cbd_circuity"] >= 1.0 - 1e-4).all(), "Phát hiện vi phạm bất đẳng thức tam giác!"

    # Xuất bảng 15 (circuity & asymmetry)
    circ_df = build_circuity_table(core, meta)

    # Định nghĩa các công thức Hedonic (cùng biến kiểm soát Quận, Loại hình, ln_dien_tich & Kết cấu nhà)
    ctrl_hav = f"ln_tien_m2 ~ C(loai_hinh) + ln_dien_tich + ln_dist_cbd_q1_km + C(quan_huyen) + {F_STRUCT_COLS}"
    ctrl_net = f"ln_tien_m2 ~ C(loai_hinh) + ln_dien_tich + ln_net_cbd_km + C(quan_huyen) + {F_STRUCT_COLS}"
    ctrl_net_fwd = f"ln_tien_m2 ~ C(loai_hinh) + ln_dien_tich + ln_net_cbd_fwd_km + C(quan_huyen) + {F_STRUCT_COLS}"
    ctrl_time = f"ln_tien_m2 ~ C(loai_hinh) + ln_dien_tich + ln_time_cbd_min + C(quan_huyen) + {F_STRUCT_COLS}"
    ctrl_net_spd = f"ln_tien_m2 ~ C(loai_hinh) + ln_dien_tich + ln_net_cbd_km + mc_speed_cbd_kmh + C(quan_huyen) + {F_STRUCT_COLS}"

    amen_hav = " + ".join([f"ln1p_cnt_{s}_1000m" for s in SLUGS])
    amen_net_rt = " + ".join([f"ln1p_net_{s}_1000m" for s in SLUGS])
    amen_net_fwd = " + ".join([f"ln1p_net_fwd_{s}_1000m" for s in SLUGS])
    amen_iso3 = " + ".join([f"ln1p_iso_{s}_3min" for s in SLUGS])
    amen_iso5 = " + ".join([f"ln1p_iso_{s}_5min" for s in SLUGS])
    amen_walk = " + ".join([f"ln1p_walk_{s}_1000m" for s in SLUGS])
    # Hybrid theo cơ chế kinh tế: đường thực tế cho tiếp cận điểm đến, chim bay cho ngoại tác tiếng ồn/mùi/kẹt xe
    amen_hybrid = " + ".join(
        [
            "ln1p_net_school_1000m",
            "ln1p_net_park_1000m",
            "ln1p_net_culture_tourism_1000m",
            "ln1p_net_vocational_1000m",
            "ln1p_cnt_healthcare_1000m",
            "ln1p_cnt_market_1000m",
        ]
    )

    specs = [
        ("M2_Hav", "Haversine 1 km (Baseline hiện tại)", ctrl_hav + " + " + amen_hav, "hav"),
        ("M2_NetCBD_Only", "Chỉ nâng cấp CBD sang Xe máy khứ hồi", ctrl_net + " + " + amen_hav, "hav_netcbd"),
        ("M2_Net1km_MC_RT", "Xe máy khứ hồi 1 km (full network)", ctrl_net + " + " + amen_net_rt, "net_rt"),
        ("M2_Net1km_MC_Fwd", "Xe máy 1 chiều đi 1 km (Nhà -> Đích)", ctrl_net_fwd + " + " + amen_net_fwd, "net_fwd"),
        ("M2_Iso3m_MC", "Đẳng thời 3 phút xe máy (khứ hồi)", ctrl_time + " + " + amen_iso3, "iso3"),
        ("M2_Iso5m_MC", "Đẳng thời 5 phút xe máy (khứ hồi)", ctrl_time + " + " + amen_iso5, "iso5"),
        ("M2_Walk1km", "Đi bộ vỉa hè 1 km (2 chiều)", ctrl_net + " + " + amen_walk, "walk"),
        ("M2_Hybrid_Mechanism", "Kết hợp (Đường đi + Ngoại tác chim bay)", ctrl_net + " + " + amen_hybrid, "hybrid"),
        ("M2_NetCBD_Speed", "CBD xe máy + Tốc độ tuyến (km/h)", ctrl_net_spd + " + " + amen_hav, "net_spd"),
    ]

    # Xác nhận tái lập chính xác M2_Hav từ báo cáo 03
    m_hav_check = fit_hc3(specs[0][2], core)
    print(
        f"[Check-Baseline] M2_Hav: R²={m_hav_check.rsquared:.4f} (báo cáo: 0.6501), "
        f"Adj R²={m_hav_check.rsquared_adj:.4f} (báo cáo: 0.6485), AIC={m_hav_check.aic:.1f} (báo cáo: 10962.0)"
    )

    # Chuẩn bị lát cắt quận trên tập con CV (quận có >= 5 mẫu)
    vc = core["quan_huyen"].value_counts()
    sub_cv_df = core[core["quan_huyen"].isin(vc[vc >= 5].index)].reset_index(drop=True)
    river_mask = (sub_cv_df["slice_geography"] == "Ven sông/kênh").to_numpy()
    grid_mask = (sub_cv_df["slice_geography"] == "Bàn cờ nội thành").to_numpy()

    fitted_hc3: dict[str, Any] = {}
    fitted_cl: dict[str, Any] = {}
    oof_preds: dict[str, np.ndarray] = {}
    y_true_cv: np.ndarray | None = None
    model_rows: list[dict[str, Any]] = []

    for code, label, formula, _ in specs:
        mod = fit_hc3(formula, core)
        mod_cl = fit_cluster(formula, core)
        fitted_hc3[code] = mod
        fitted_cl[code] = mod_cl

        yt, yp, _, cv_r2, cv_rmse, cv_mdape = cv5_oof_strict(formula, core, seed=42)
        if y_true_cv is None:
            y_true_cv = yt
        oof_preds[code] = yp

        rmse_river = float(np.sqrt(np.mean((yt[river_mask] - yp[river_mask]) ** 2)))
        rmse_grid = float(np.sqrt(np.mean((yt[grid_mask] - yp[grid_mask]) ** 2)))

        if code == "M2_Hav":
            boot = {
                "delta_cv_rmse_pt": 0.0,
                "delta_cv_rmse_lo": 0.0,
                "delta_cv_rmse_hi": 0.0,
                "delta_cv_r2_pt": 0.0,
                "delta_cv_r2_lo": 0.0,
                "delta_cv_r2_hi": 0.0,
            }
        else:
            boot = paired_bootstrap_delta(y_true_cv, oof_preds["M2_Hav"], yp, n_boot=1000, seed=42)

        model_rows.append(
            {
                "ma_mo_hinh": code,
                "mo_ta": label,
                "n_obs": int(mod.nobs),
                "r2": round(float(mod.rsquared), 4),
                "adj_r2": round(float(mod.rsquared_adj), 4),
                "aic": round(float(mod.aic), 1),
                "bic": round(float(mod.bic), 1),
                "delta_aic_vs_hav": round(float(mod.aic - fitted_hc3["M2_Hav"].aic), 1),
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

    # Kiểm định bao trùm (Encompassing / Davidson-MacKinnon J-test): M2_Hav vs M2_Net1km_MC_RT
    core_j = core.copy()
    core_j["yhat_hav"] = fitted_hc3["M2_Hav"].fittedvalues
    core_j["yhat_net"] = fitted_hc3["M2_Net1km_MC_RT"].fittedvalues
    j_hav_adds_net = fit_hc3(specs[0][2] + " + yhat_net", core_j)
    j_net_adds_hav = fit_hc3(specs[2][2] + " + yhat_hav", core_j)
    j_test_summary = {
        "hav_add_yhat_net_coef": round(float(j_hav_adds_net.params["yhat_net"]), 4),
        "hav_add_yhat_net_p": float(j_hav_adds_net.pvalues["yhat_net"]),
        "net_add_yhat_hav_coef": round(float(j_net_adds_hav.params["yhat_hav"]), 4),
        "net_add_yhat_hav_p": float(j_net_adds_hav.pvalues["yhat_hav"]),
    }
    print(f"[J-Test] Encompassing Hav vs Net1km_MC_RT: {j_test_summary}")

    # Kiểm định bao trùm cho RIÊNG cặp CBD (Haversine vs Network vs Time) và từng nhóm tiện ích
    cbd_enc_mod = fit_hc3(
        f"ln_tien_m2 ~ C(loai_hinh) + ln_dien_tich + ln_dist_cbd_q1_km + ln_net_cbd_km + ln_time_cbd_min + C(quan_huyen) + {F_STRUCT_COLS} + {amen_hav}",
        core,
    )
    cbd_enc_summary = {}
    for k in ("ln_dist_cbd_q1_km", "ln_net_cbd_km", "ln_time_cbd_min"):
        cbd_enc_summary[k] = {
            "beta": round(float(cbd_enc_mod.params[k]), 4),
            "p_hc3": round(float(cbd_enc_mod.pvalues[k]), 4),
        }
    print(f"[CBD-Encompassing] {cbd_enc_summary}")

    # Kiểm định song song từng nhóm tiện ích (Haversine + Network cùng trong 1 mô hình)
    both_terms = " + ".join([f"ln1p_cnt_{s}_1000m + ln1p_net_{s}_1000m" for s in SLUGS])
    enc_amen_mod = fit_hc3(ctrl_net + " + " + both_terms, core)
    amen_enc_summary = {}
    for s in SLUGS:
        kh = f"ln1p_cnt_{s}_1000m"
        kn = f"ln1p_net_{s}_1000m"
        amen_enc_summary[s] = {
            "beta_hav": round(float(enc_amen_mod.params[kh]), 4),
            "p_hav": round(float(enc_amen_mod.pvalues[kh]), 4),
            "beta_net": round(float(enc_amen_mod.params[kn]), 4),
            "p_net": round(float(enc_amen_mod.pvalues[kn]), 4),
        }
    print("[Amenity-Encompassing] (đặt đồng thời Haversine & Network 1 km):")
    for s, v in amen_enc_summary.items():
        print(f"  {s:16s}: Hav={v['beta_hav']:+.4f} (p={v['p_hav']:.4f}) | Net={v['beta_net']:+.4f} (p={v['p_net']:.4f})")

    # Mô hình so sánh trên phân khúc Mặt tiền & Hẻm (Baseline Hav vs Net1km_MC_RT)
    seg_rows = []
    for seg_name, seg_df in [("Nhà mặt tiền", frontage), ("Nhà hẻm", alley), ("Urban17 Strict", strict)]:
        f_h = (
            f"ln_tien_m2 ~ ln_dien_tich + ln_dist_cbd_q1_km + C(quan_huyen) + {F_STRUCT_COLS} + {amen_hav}"
            if seg_name != "Urban17 Strict"
            else specs[0][2]
        )
        f_n = (
            f"ln_tien_m2 ~ ln_dien_tich + ln_net_cbd_km + C(quan_huyen) + {F_STRUCT_COLS} + {amen_net_rt}"
            if seg_name != "Urban17 Strict"
            else specs[2][2]
        )
        mh = fit_hc3(f_h, seg_df)
        mn = fit_hc3(f_n, seg_df)
        _, _, _, cvr_h, cvrmse_h, _ = cv5_oof_strict(f_h, seg_df)
        _, _, _, cvr_n, cvrmse_n, _ = cv5_oof_strict(f_n, seg_df)
        seg_rows.append(
            {
                "phan_khuc": seg_name,
                "n_obs": int(len(seg_df)),
                "hav_r2": round(float(mh.rsquared), 4),
                "net_r2": round(float(mn.rsquared), 4),
                "delta_aic": round(float(mn.aic - mh.aic), 1),
                "hav_cv5_r2": round(cvr_h, 4),
                "net_cv5_r2": round(cvr_n, 4),
                "hav_cv5_rmse": round(cvrmse_h, 4),
                "net_cv5_rmse": round(cvrmse_n, 4),
            }
        )

    models_df = pd.DataFrame(model_rows)
    models_df.to_csv(TAB_DIR / "16_hedonic_haversine_vs_network_models.csv", index=False, encoding="utf-8-sig")

    # Xuất bảng 17: So sánh hệ số chi tiết qua các mô hình
    model_var_maps = {
        "M2_Hav": ("ln_dist_cbd_q1_km", {s: f"ln1p_cnt_{s}_1000m" for s in SLUGS}),
        "M2_NetCBD_Only": ("ln_net_cbd_km", {s: f"ln1p_cnt_{s}_1000m" for s in SLUGS}),
        "M2_Net1km_MC_RT": ("ln_net_cbd_km", {s: f"ln1p_net_{s}_1000m" for s in SLUGS}),
        "M2_Net1km_MC_Fwd": ("ln_net_cbd_fwd_km", {s: f"ln1p_net_fwd_{s}_1000m" for s in SLUGS}),
        "M2_Iso5m_MC": ("ln_time_cbd_min", {s: f"ln1p_iso_{s}_5min" for s in SLUGS}),
        "M2_Walk1km": ("ln_net_cbd_km", {s: f"ln1p_walk_{s}_1000m" for s in SLUGS}),
    }
    coef_rows: list[dict[str, Any]] = []
    for m_code, (cbd_col, amap) in model_var_maps.items():
        mh = fitted_hc3[m_code]
        mc = fitted_cl[m_code]
        vif_cols = ["ln_dien_tich", cbd_col] + list(amap.values())
        X_v = core[vif_cols].copy()
        X_v["const"] = 1.0
        vif_d = {col: round(float(variance_inflation_factor(X_v.values, i)), 2) for i, col in enumerate(X_v.columns) if col != "const"}

        # Thêm dòng CBD
        b = float(mh.params[cbd_col])
        se = float(mh.bse[cbd_col])
        coef_rows.append(
            {
                "ma_mo_hinh": m_code,
                "bien": "cbd_q1",
                "ten_tieng_viet": "Khoảng cách/TG tới CBD Q.1",
                "ten_cot": cbd_col,
                "beta": round(b, 4),
                "se_hc3": round(se, 4),
                "se_ward_cluster": round(float(mc.bse[cbd_col]), 4),
                "p_hc3": round(float(mh.pvalues[cbd_col]), 6),
                "p_ward_cluster": round(float(mc.pvalues[cbd_col]), 6),
                "pct_when_double": round((2.0 ** b - 1.0) * 100.0, 2),
                "pct_ci95_low": round((2.0 ** (b - 1.96 * se) - 1.0) * 100.0, 2),
                "pct_ci95_high": round((2.0 ** (b + 1.96 * se) - 1.0) * 100.0, 2),
                "vif": vif_d[cbd_col],
            }
        )
        # Thêm 6 nhóm tiện ích
        for s, vn in AMENITIES:
            col = amap[s]
            b = float(mh.params[col])
            se = float(mh.bse[col])
            coef_rows.append(
                {
                    "ma_mo_hinh": m_code,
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
                }
            )

    coef_df = pd.DataFrame(coef_rows)
    coef_df.to_csv(TAB_DIR / "17_hedonic_haversine_vs_network_coefficients.csv", index=False, encoding="utf-8-sig")

    # Vẽ 2 biểu đồ PNG chất lượng cao
    _plot_figure_12(core, circ_df)
    _plot_figure_13(models_df, coef_df)

    # Lưu tóm tắt JSON cho Notebook 05 & Báo cáo 04
    summary = {
        "n_core": n_core_all,
        "j_test_hav_vs_net1km": j_test_summary,
        "cbd_encompassing": cbd_enc_summary,
        "amenity_encompassing": amen_enc_summary,
        "segment_comparison": seg_rows,
    }
    BENCH_SUMMARY_JSON.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n=== TỔNG HỢP HIỆU NĂNG MÔ HÌNH ===")
    print(models_df[["ma_mo_hinh", "r2", "adj_r2", "aic", "delta_aic_vs_hav", "cv5_r2", "cv5_rmse_ln", "boot95_drmse_lo", "boot95_drmse_hi", "cv_rmse_river_districts"]].to_string(index=False))
    print("\n=== SO SÁNH PHÂN KHÚC ===")
    print(pd.DataFrame(seg_rows).to_string(index=False))
    return summary


def _plot_figure_12(core: pd.DataFrame, circ_df: pd.DataFrame) -> None:
    sns.set_theme(style="whitegrid", context="notebook")
    plt.rcParams["figure.dpi"] = 150
    fig, axes = plt.subplots(2, 2, figsize=(15, 11.2))

    # (a) Hệ số vòng vèo (Circuity = d_net / d_hav) về CBD Quận 1 theo 22 địa bàn
    cbd_dist = circ_df[circ_df["cap_thong_ke"] == "Dia_ban_CBD"].sort_values("circuity_median", ascending=True)
    colors_a = [
        "#d95f02" if g == "Ven sông/kênh" else ("#1b9e77" if g == "Bàn cờ nội thành" else "#7570b3")
        for g in cbd_dist["nhom_dia_hinh"]
    ]
    axes[0, 0].barh(cbd_dist["ten_nhom"], cbd_dist["circuity_median"], color=colors_a, alpha=0.9)
    axes[0, 0].axvline(1.0, color="#333333", linestyle="--", linewidth=1.0)
    for y_i, val in enumerate(cbd_dist["circuity_median"]):
        axes[0, 0].text(val + 0.015, y_i, f"{val:.2f}×", va="center", fontsize=8.0)
    axes[0, 0].set_xlim(0.95, max(cbd_dist["circuity_median"].max() + 0.25, 1.85))
    axes[0, 0].set_xlabel("Trung vị hệ số vòng vèo (d_xe máy khứ hồi / d_chim bay)")
    axes[0, 0].set_title("(a) Hệ số đường vòng về CBD Q.1 theo địa bàn (n = 7.295)", fontweight="bold", fontsize=11)
    # Chú giải màu
    from matplotlib.patches import Patch
    axes[0, 0].legend(
        handles=[
            Patch(color="#d95f02", label="Ven sông/kênh"),
            Patch(color="#1b9e77", label="Bàn cờ nội thành"),
            Patch(color="#7570b3", label="Khu vực khác"),
        ],
        loc="lower right",
        fontsize=8.5,
        frameon=True,
    )

    # (b) Scatter Haversine vs Đường xe máy thực tế tới CBD Q.1
    sub_b = core[core["dist_cbd_q1_m"] <= 20_000].copy()
    for lbl, col, alpha in [
        ("Khu vực khác", "#7570b3", 0.16),
        ("Bàn cờ nội thành", "#1b9e77", 0.24),
        ("Ven sông/kênh", "#d95f02", 0.26),
    ]:
        s = sub_b[sub_b["slice_geography"] == lbl]
        axes[0, 1].scatter(s["dist_cbd_q1_m"] / 1000.0, s["net_cbd_roundtrip_m"] / 1000.0, s=10, alpha=alpha, color=col, label=lbl)
    mx = 20.0
    axes[0, 1].plot([0, mx], [0, mx], "k--", linewidth=1.2, label="Đường 1:1 (chim bay)")
    axes[0, 1].plot([0, mx], [0, mx * 1.4], color="#555555", linestyle=":", linewidth=1.2, label="1,4× chim bay")
    axes[0, 1].set_xlim(0, 19.5)
    axes[0, 1].set_ylim(0, 26.5)
    axes[0, 1].set_xlabel("Khoảng cách đường chim bay Haversine (km)")
    axes[0, 1].set_ylabel("Khoảng cách xe máy khứ hồi thực tế (km)")
    axes[0, 1].set_title("(b) Haversine vs Đường thực tế về CBD Q.1 (≤ 20 km)", fontweight="bold", fontsize=11)
    axes[0, 1].legend(loc="upper left", fontsize=8.5, frameon=True)

    # (c) Phân phối chênh lệch 1 chiều |d(Nhà->CBD) - d(CBD->Nhà)|
    asym_vals = np.clip(core["net_cbd_asym_m"].to_numpy(), 0, 3000)
    med_asym = float(core["net_cbd_asym_m"].median())
    p90_asym = float(core["net_cbd_asym_m"].quantile(0.90))
    pct_gt200 = float(100.0 * (core["net_cbd_asym_m"] > 200.0).mean())
    axes[1, 0].hist(asym_vals, bins=45, color="#3182bd", alpha=0.82, edgecolor="white")
    axes[1, 0].axvline(med_asym, color="#d62728", linestyle="--", linewidth=1.5, label=f"Trung vị: {med_asym:.0f} m")
    axes[1, 0].axvline(p90_asym, color="#ff7f0e", linestyle="-.", linewidth=1.5, label=f"P90: {p90_asym:.0f} m")
    axes[1, 0].set_xlabel("Chênh lệch lượt đi vs lượt về |d(Nhà→CBD) − d(CBD→Nhà)| (m, cắt ở 3.000 m)")
    axes[1, 0].set_ylabel("Số lượng bất động sản")
    axes[1, 0].set_title(
        f"(c) Bất đối xứng 1 chiều / con lươn / cấm rẽ ({pct_gt200:.1f}% nhà lệch > 200 m)",
        fontweight="bold",
        fontsize=11,
    )
    axes[1, 0].legend(loc="upper right", fontsize=9, frameon=True)

    # (d) So sánh trung bình số lượng 6 nhóm tiện ích trong 1.000 m: Chim bay vs Đi bộ vs Xe máy khứ hồi
    am_df = circ_df[circ_df["cap_thong_ke"] == "Nhom_tien_ich_1km"].copy()
    x = np.arange(len(am_df))
    w = 0.26
    axes[1, 1].bar(x - w, am_df["cnt_hav_1km_mean"], width=w, color="#969696", label="Chim bay 1.000 m")
    axes[1, 1].bar(x, am_df["cnt_walk_1km_mean"], width=w, color="#41ab5d", label="Đi bộ vỉa hè 1.000 m")
    axes[1, 1].bar(x + w, am_df["cnt_mc_rt_1km_mean"], width=w, color="#2171b5", label="Xe máy khứ hồi 1.000 m")
    for xi, hav_v, mc_v, pct in zip(x, am_df["cnt_hav_1km_mean"], am_df["cnt_mc_rt_1km_mean"], am_df["pct_co_hep_mc_vs_hav"]):
        axes[1, 1].text(xi + w, mc_v + max(0.08, hav_v * 0.02), f"{pct:+.0f}%", ha="center", va="bottom", fontsize=7.5, color="#08306b", fontweight="bold")
    axes[1, 1].set_xticks(x)
    axes[1, 1].set_xticklabels(am_df["ten_nhom"], rotation=18, ha="right", fontsize=9)
    axes[1, 1].set_ylabel("Số lượng tiện ích trung bình / căn nhà")
    axes[1, 1].set_title("(d) Độ co hẹp số tiện ích 1.000 m khi tính đường thực tế", fontweight="bold", fontsize=11)
    axes[1, 1].legend(loc="upper right", fontsize=8.8, frameon=True)

    fig.suptitle(
        "Đối chiếu khoảng cách đường chim bay (Haversine) và mạng lưới đường thực tế OSM Attic 2024-12-01 tại TP.HCM",
        fontsize=13.5,
        fontweight="bold",
        y=0.995,
    )
    plt.tight_layout(rect=[0, 0, 1, 0.975])
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG_DIR / "12_network_circuity_and_oneway_asymmetry.png", bbox_inches="tight")
    plt.close(fig)


def _plot_figure_13(models_df: pd.DataFrame, coef_df: pd.DataFrame) -> None:
    sns.set_theme(style="whitegrid", context="notebook")
    plt.rcParams["figure.dpi"] = 150
    fig, axes = plt.subplots(1, 2, figsize=(15.5, 6.2), gridspec_kw={"width_ratios": [1.15, 1.0]})

    # (a) Forest Plot hệ số 6 nhóm tiện ích qua 4 thước đo khoảng cách
    order_vn = [vn for _, vn in AMENITIES][::-1]
    y_base = np.arange(len(order_vn))
    plot_specs = [
        ("M2_Hav", +0.24, "#525252", "o", "Haversine 1 km (Baseline)"),
        ("M2_Walk1km", +0.08, "#238b45", "s", "Đi bộ vỉa hè 1 km"),
        ("M2_Net1km_MC_RT", -0.08, "#2171b5", "^", "Xe máy khứ hồi 1 km"),
        ("M2_Iso5m_MC", -0.24, "#d94801", "D", "Đẳng thời 5 phút xe máy"),
    ]
    for m_code, dy, col, mk, lbl in plot_specs:
        sub = coef_df[(coef_df["ma_mo_hinh"] == m_code) & (coef_df["bien"] != "cbd_q1")].set_index("ten_tieng_viet").loc[order_vn]
        xv = sub["pct_when_double"].to_numpy()
        xlo = sub["pct_ci95_low"].to_numpy()
        xhi = sub["pct_ci95_high"].to_numpy()
        axes[0].errorbar(
            xv,
            y_base + dy,
            xerr=[xv - xlo, xhi - xv],
            fmt=mk,
            color=col,
            ecolor=col,
            elinewidth=1.4,
            capsize=2.6,
            markersize=5.6,
            label=lbl,
            alpha=0.92,
        )
    axes[0].axvline(0, color="#222222", linestyle="--", linewidth=1.1)
    axes[0].set_yticks(y_base)
    axes[0].set_yticklabels(order_vn, fontsize=10)
    axes[0].set_xlabel("% thay đổi đơn giá khi (1 + số tiện ích) tăng gấp đôi (KTC 95% HC3)")
    axes[0].set_title("(a) Tác động ròng 6 nhóm tiện ích qua các thước đo", fontweight="bold", fontsize=11.5)
    axes[0].legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.17),
        ncol=2,
        fontsize=8.8,
        frameon=True,
    )

    # (b) Delta CV RMSE (kèm Bootstrap 95% CI) và nhãn Delta AIC so với M2_Hav
    comp = models_df[models_df["ma_mo_hinh"] != "M2_Hav"].copy().reset_index(drop=True)
    comp = comp.sort_values("delta_cv_rmse_vs_hav", ascending=False).reset_index(drop=True)
    y_m = np.arange(len(comp))
    dx = comp["delta_cv_rmse_vs_hav"].to_numpy() * 1000.0  # x10^-3 ln unit
    dlo = comp["boot95_drmse_lo"].to_numpy() * 1000.0
    dhi = comp["boot95_drmse_hi"].to_numpy() * 1000.0
    cols_b = ["#1b7837" if v < 0 else "#b2182b" for v in dx]

    axes[1].axvline(0, color="#222222", linestyle="--", linewidth=1.2)
    for i in range(len(comp)):
        axes[1].errorbar(
            dx[i],
            y_m[i],
            xerr=[[dx[i] - dlo[i]], [dhi[i] - dx[i]]],
            fmt="o",
            color=cols_b[i],
            ecolor=cols_b[i],
            elinewidth=2.0,
            capsize=3.5,
            markersize=7,
        )
        daic = comp.loc[i, "delta_aic_vs_hav"]
        x_txt = max(dhi[i], dx[i]) + 0.16
        axes[1].text(x_txt, y_m[i], f"ΔAIC {daic:+.1f}", va="center", ha="left", fontsize=8.1, color="#333333")

    axes[1].set_yticks(y_m)
    axes[1].set_yticklabels(comp["mo_ta"], fontsize=9.2)
    axes[1].set_xlim(min(dlo.min(), -1.5) - 0.9, max(dhi.max(), 1.5) + 2.3)
    axes[1].set_xlabel(r"$\Delta$ CV RMSE ($\times 10^{-3}$ đơn vị ln, âm = tốt hơn Baseline Haversine)" + "\nKTC Paired Bootstrap 95% (1.000 lần)")
    axes[1].set_title("(b) So sánh sai số dự báo 5-Fold CV & ΔAIC vs Haversine", fontweight="bold", fontsize=11.5)

    fig.suptitle(
        "Đối chứng mô hình Hedonic Pricing: Đường chim bay vs Đường di chuyển thực tế (n = 7.295 nhà đất sạch)",
        fontsize=13.2,
        fontweight="bold",
        y=1.01,
    )
    plt.tight_layout(rect=[0, 0.04, 1, 0.98])
    fig.savefig(FIG_DIR / "13_hedonic_haversine_vs_network_comparison.png", bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    run_benchmark()


if __name__ == "__main__":
    main()
