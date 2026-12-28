"""Tạo bộ bảng tổng hợp cuối cùng (22–24) và 5 biểu đồ trình bày chính thức (16–20)
đồng bộ 100% theo mô hình chốt chính thức `M_Hybrid_HCMC_Main` (6 nhóm chuẩn Wald,
Công viên đi bộ <= 400 m, Kiểm định tương tác Mặt tiền vs Hẻm trung thực, Đường cong phi tuyến),
sẵn sàng đưa thẳng vào Power BI và `github.io`.

Chạy trực tiếp:
    .\\.venv\\Scripts\\python.exe -m src.analysis.utils.generate_final_presentation_assets
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import statsmodels.formula.api as smf
from scipy.stats import spearmanr

PROJECT_ROOT = Path(__file__).resolve().parents[3]
PROC_DIR = PROJECT_ROOT / "src" / "analysis" / ".processed"
FIG_DIR = PROJECT_ROOT / "reports" / "figures"
TAB_DIR = PROJECT_ROOT / "reports" / "tables"

FINAL_MART = PROC_DIR / "hcmc_final_hybrid_features_10661.parquet"
PBI_PREDS_V2 = PROC_DIR / "powerbi_hedonic_predictions_v2_7114.csv"
BENCH_V2_JSON = PROC_DIR / "network_benchmark_v2_summary.json"
COEF_V2_CSV = TAB_DIR / "21_v2_hybrid_coefficients_and_segments.csv"

MAIN_CODE = "M_Hybrid_HCMC_Main"
F_STRUCT_COLS = "so_tang_imp + so_tang_miss_int + ln1p_so_pn_imp + so_pn_miss_int"

HYBRID_AMENITIES = [
    ("park", "Công viên", "walk_cnt_park_400m", "Đi bộ ≤ 400 m"),
    ("education", "Giáo dục", "iso_cnt_education_5min", "5 phút xe máy"),
    ("culture_tourism", "Văn hóa – Du lịch", "net_cnt_culture_tourism_1000m", "Xe máy 1 km"),
    ("modern_retail", "Bán lẻ hiện đại (ST & TTTM)", "net_cnt_modern_retail_1000m", "Xe máy 1 km"),
    ("healthcare", "Y tế (BV + TYT)", "hav_cnt_healthcare_1000m_clean", "Chim bay 1 km"),
    ("traditional_market", "Chợ truyền thống", "net_cnt_traditional_market_1000m", "Xe máy 1 km"),
]


def build_final_tables(
    df: pd.DataFrame,
    core: pd.DataFrame,
    preds: pd.DataFrame,
    coefs: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    # Bảng 22: Nghịch lý Simpson & Kết quả 6 nhóm chuẩn Wald
    hyb_all = coefs[(coefs["ma_mo_hinh"] == MAIN_CODE) & (coefs["phan_khuc"] == "Toàn lõi V2 (n=7.114)")].set_index("bien")
    hyb_mt = coefs[(coefs["ma_mo_hinh"] == MAIN_CODE) & (coefs["phan_khuc"] == "Nhà mặt tiền (n=3,191)")].set_index("bien")
    hyb_hm = coefs[(coefs["ma_mo_hinh"] == MAIN_CODE) & (coefs["phan_khuc"] == "Nhà hẻm (n=3,923)")].set_index("bien")

    core_w = core.copy()
    core_w["_grp"] = core_w["quan_huyen"].astype(str) + "|" + core_w["loai_hinh"].astype(str)
    y_within = core_w["ln_tien_m2"] - core_w.groupby("_grp")["ln_tien_m2"].transform("mean")

    simp_rows = []
    for slug, vn, cnt_col, metric_lbl in HYBRID_AMENITIES:
        x_raw = core_w[cnt_col].to_numpy(dtype=float)
        rho_raw, _ = spearmanr(x_raw, core_w["tien_m2"].to_numpy(dtype=float))
        x_ln = np.log1p(x_raw)
        x_within = x_ln - pd.Series(x_ln).groupby(core_w["_grp"].values).transform("mean").to_numpy()
        rho_within, _ = spearmanr(x_within, y_within.to_numpy())

        simp_rows.append(
            {
                "bien": slug,
                "ten_tieng_viet": vn,
                "thuoc_do_hybrid": metric_lbl,
                "spearman_tho": round(float(rho_raw), 4),
                "spearman_noi_nhom_quan_loaihinh": round(float(rho_within), 4),
                "hybrid_toan_loi_pct": float(hyb_all.loc[slug, "pct_when_double"]),
                "hybrid_ci95_lo": float(hyb_all.loc[slug, "pct_ci95_low"]),
                "hybrid_ci95_hi": float(hyb_all.loc[slug, "pct_ci95_high"]),
                "p_hc3": float(hyb_all.loc[slug, "p_hc3"]),
                "p_ward_cluster": float(hyb_all.loc[slug, "p_ward_cluster"]),
                "hybrid_mat_tien_pct": float(hyb_mt.loc[slug, "pct_when_double"]),
                "hybrid_nha_hem_pct": float(hyb_hm.loc[slug, "pct_when_double"]),
                "p_interaction_mt_vs_hem_hc3": float(hyb_all.loc[slug, "p_interaction_mt_vs_hem_hc3"]),
                "p_interaction_mt_vs_hem_cluster": float(hyb_all.loc[slug, "p_interaction_mt_vs_hem_cluster"]),
            }
        )
    simp_df = pd.DataFrame(simp_rows)
    simp_df.to_csv(TAB_DIR / "22_final_simpsons_paradox_hybrid_v2.csv", index=False, encoding="utf-8-sig")

    # Bảng 23: Tổng hợp 22 Quận/Huyện (V2 chuẩn 6 nhóm)
    c_pred = core.merge(preds[["property_id", "pred_tien_m2_hybrid_v2", "pct_chenh_lech_gia_chao"]], on="property_id", how="left")
    dist_rows = []
    for qh, g_all in df.groupby("quan_huyen"):
        g_v2 = c_pred[c_pred["quan_huyen"] == qh]
        g_mt = g_v2[g_v2["loai_hinh"] == "Nhà mặt tiền"]
        g_hm = g_v2[g_v2["loai_hinh"] == "Nhà hẻm"]
        dist_rows.append(
            {
                "quan_huyen": qh,
                "n_tong_10661": int(len(g_all)),
                "n_core_v2": int(len(g_v2)),
                "n_mat_tien_v2": int(len(g_mt)),
                "n_nha_hem_v2": int(len(g_hm)),
                "gia_trung_vi_thuc_te_tr_m2": round(float(g_v2["tien_m2"].median()), 1) if len(g_v2) else np.nan,
                "gia_trung_vi_uoc_tinh_tr_m2": round(float(g_v2["pred_tien_m2_hybrid_v2"].median()), 1) if len(g_v2) else np.nan,
                "gia_mat_tien_trung_vi_tr_m2": round(float(g_mt["tien_m2"].median()), 1) if len(g_mt) else np.nan,
                "gia_nha_hem_trung_vi_tr_m2": round(float(g_hm["tien_m2"].median()), 1) if len(g_hm) else np.nan,
                "cbd_xe_may_trung_vi_km": round(float(g_v2["net_cbd_roundtrip_m"].median() / 1000.0), 2) if len(g_v2) else np.nan,
                "cbd_thoi_gian_trung_vi_phut": round(float(g_v2["time_cbd_roundtrip_min"].median()), 1) if len(g_v2) else np.nan,
                "cbd_toc_do_trung_vi_kmh": round(float(g_v2["mc_speed_cbd_kmh"].median()), 1) if len(g_v2) else np.nan,
                "cbd_circuity_trung_vi": round(float(g_v2["net_cbd_circuity"].median()), 3) if len(g_v2) else np.nan,
                "tb_giao_duc_5p_xe_may": round(float(g_v2["iso_cnt_education_5min"].mean()), 1) if len(g_v2) else np.nan,
                "tb_cho_truyen_thong_1km": round(float(g_v2["net_cnt_traditional_market_1000m"].mean()), 2) if len(g_v2) else np.nan,
                "tb_ban_le_hien_dai_1km": round(float(g_v2["net_cnt_modern_retail_1000m"].mean()), 2) if len(g_v2) else np.nan,
                "pct_nha_co_cong_vien_400m": round(float(100.0 * g_v2["has_park_w400"].mean()), 1) if len(g_v2) else np.nan,
                "tb_y_te_chim_bay_1km": round(float(g_v2["hav_cnt_healthcare_1000m_clean"].mean()), 2) if len(g_v2) else np.nan,
            }
        )
    dist_df = pd.DataFrame(dist_rows).sort_values("gia_trung_vi_thuc_te_tr_m2", ascending=False).reset_index(drop=True)
    dist_df.to_csv(TAB_DIR / "23_final_district_summary_v2.csv", index=False, encoding="utf-8-sig")

    # Bảng 24: Đường cong khoảng cách phi tuyến (Distance-Decay & Inverted-U Curves)
    base_ctrl = f"C(loai_hinh) + ln_dien_tich + ln_net_cbd_km + mc_speed_cbd_kmh + C(quan_huyen) + {F_STRUCT_COLS}"
    band_specs = [
        (
            "traditional_market", "Chợ truyền thống (xe máy)", "net_min_dist_traditional_market_m",
            [0, 250, 500, 800, 1200, 2000, 1e9],
            ["0-250m", "250-500m", "500-800m", "800-1200m", "1200-2000m", ">2000m"],
            "1200-2000m",
            "ln1p_iso_education_5min + ln1p_net_modern_retail_1000m + ln1p_walk_park_400m + ln1p_hav_healthcare_1000m + ln1p_net_culture_tourism_1000m",
        ),
        (
            "modern_retail", "Bán lẻ hiện đại — ST & TTTM (xe máy)", "net_min_dist_modern_retail_m",
            [0, 250, 500, 800, 1200, 2000, 1e9],
            ["0-250m", "250-500m", "500-800m", "800-1200m", "1200-2000m", ">2000m"],
            "1200-2000m",
            "ln1p_iso_education_5min + ln1p_net_traditional_market_1000m + ln1p_walk_park_400m + ln1p_hav_healthcare_1000m + ln1p_net_culture_tourism_1000m",
        ),
        (
            "park", "Công viên (đi bộ thực tế)", "walk_min_dist_park_m",
            [0, 200, 400, 600, 1000, 1500, 1e9],
            ["0-200m", "200-400m", "400-600m", "600-1000m", "1000-1500m", ">1500m"],
            ">1500m",
            "ln1p_iso_education_5min + ln1p_net_traditional_market_1000m + ln1p_net_modern_retail_1000m + ln1p_hav_healthcare_1000m + ln1p_net_culture_tourism_1000m",
        ),
        (
            "education", "Giáo dục (đi bộ thực tế)", "walk_min_dist_education_m",
            [0, 150, 300, 500, 800, 1500, 1e9],
            ["0-150m", "150-300m", "300-500m", "500-800m", "800-1500m", ">1500m"],
            ">1500m",
            "ln1p_net_traditional_market_1000m + ln1p_net_modern_retail_1000m + ln1p_walk_park_400m + ln1p_hav_healthcare_1000m + ln1p_net_culture_tourism_1000m",
        ),
    ]

    nl_rows = []
    for slug, vn, col_d, bins, labels, ref_lbl, other_rhs in band_specs:
        tmp = core.copy()
        d_val = tmp[col_d].fillna(1e9).clip(lower=1.0)
        tmp["band"] = pd.cut(d_val, bins=bins, labels=labels, include_lowest=True)
        f = f"ln_tien_m2 ~ {base_ctrl} + {other_rhs} + C(band, Treatment(reference='{ref_lbl}'))"
        mh = smf.ols(f, data=tmp).fit(cov_type="HC3")
        mc = smf.ols(f, data=tmp).fit(cov_type="cluster", cov_kwds={"groups": tmp["ward_cluster"]})
        vc_b = tmp["band"].value_counts()
        for ord_i, lbl in enumerate(labels):
            if lbl == ref_lbl:
                nl_rows.append({
                    "nhom": slug, "ten_nhom": vn, "thu_tu": ord_i, "vanh_dai": lbl, "n_obs": int(vc_b.get(lbl, 0)),
                    "pct_effect": 0.0, "ci95_lo": 0.0, "ci95_hi": 0.0, "p_hc3": 1.0, "p_ward_cluster": 1.0, "la_moc_so_sanh": True,
                })
            else:
                k = f"C(band, Treatment(reference='{ref_lbl}'))[T.{lbl}]"
                b, se = float(mh.params[k]), float(mh.bse[k])
                nl_rows.append({
                    "nhom": slug, "ten_nhom": vn, "thu_tu": ord_i, "vanh_dai": lbl, "n_obs": int(vc_b.get(lbl, 0)),
                    "pct_effect": round((np.exp(b) - 1.0) * 100.0, 2),
                    "ci95_lo": round((np.exp(b - 1.96 * se) - 1.0) * 100.0, 2),
                    "ci95_hi": round((np.exp(b + 1.96 * se) - 1.0) * 100.0, 2),
                    "p_hc3": round(float(mh.pvalues[k]), 5),
                    "p_ward_cluster": round(float(mc.pvalues[k]), 5),
                    "la_moc_so_sanh": False,
                })
    nl_df = pd.DataFrame(nl_rows)
    nl_df.to_csv(TAB_DIR / "24_final_nonlinear_distance_curves.csv", index=False, encoding="utf-8-sig")
    return simp_df, dist_df, nl_df


def plot_fig16_funnel_and_hybrid_architecture(bench: dict[str, Any], coefs: pd.DataFrame) -> None:
    sns.set_theme(style="white", context="notebook")
    plt.rcParams["figure.dpi"] = 160
    fig, axes = plt.subplots(1, 2, figsize=(16.4, 7.0), gridspec_kw={"width_ratios": [1.0, 1.28]})

    ax = axes[0]
    stages = [
        "1. Toàn bộ dữ liệu gốc\n(100% tin rao MOSO)",
        "2. Tách riêng nhà đất\n(Mặt tiền + Hẻm, khử trùng)",
        "3. Lọc 3 màng không gian\n(Phường/Quận + Đường + Ghim)",
        "4. Làm sạch Tầng 1 (V2)\n(Siết MT ≤ 50m + khử nhảy cóc)",
    ]
    counts = [10661, 10371, 7295, 7114]
    colors = ["#9ecae1", "#6baed6", "#3182bd", "#08519c"]
    y = np.arange(len(stages))[::-1]
    ax.barh(y, counts, height=0.56, color=colors, edgecolor="white", linewidth=1.2)
    notes = [
        "10.661 tin",
        "10.371 tin  (loại 209 chung cư + 77 trùng/lẫn DT)",
        "7.295 tin  (loại 27,5% lỗi ghim / 272 sai quận)",
        "7.114 tin  (giữ 97,5% lõi · đủ 22/22 quận · MT P90=50m)",
    ]
    for yi, cnt, note in zip(y, counts, notes):
        ax.text(cnt + 180, yi, note, va="center", ha="left", fontsize=9.1, fontweight="bold" if yi == 0 else "normal", color="#08306b" if yi == 0 else "#222222")
    ax.set_yticks(y)
    ax.set_yticklabels(stages, fontsize=9.6)
    ax.set_xlim(0, 20800)
    ax.set_xlabel("Số lượng tin rao bất động sản")
    ax.set_title("(a) Phễu kiểm soát chất lượng không gian (bảo toàn 22/22 địa bàn)", fontweight="bold", fontsize=11.4, pad=10)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="x", linestyle=":", alpha=0.5)

    c_all = coefs[(coefs["ma_mo_hinh"] == MAIN_CODE) & (coefs["phan_khuc"] == "Toàn lõi V2 (n=7.114)")].set_index("bien")
    ax2 = axes[1]
    ax2.axis("off")
    ax2.set_xlim(0, 10)
    ax2.set_ylim(0, 10.4)
    ax2.set_title("(b) Kiến trúc Hybrid HCMC (6 Nhóm Chuẩn Wald & Khí hậu Nhiệt đới)", fontweight="bold", fontsize=11.4, pad=10)

    cards = [
        (
            8.0, "#e8f1fa", "#08519c",
            "1. KẾT NỐI TRUNG TÂM CBD Q.1  →  Khoảng cách xe máy + Tốc độ tuyến (km/h)",
            f"Lưới 285.801 đường/hẻm (13.731 đường 1 chiều, 145 nút cấm rẽ, giải làn con lươn).\nTách độ gần ({c_all.loc['ln_net_cbd_km','pct_when_double']:+.1f}%/gấp đôi km) và tốc độ đại lộ ({c_all.loc['mc_speed_cbd_kmh','pct_when_double']:+.2f}% mỗi +1 km/h).",
        ),
        (
            5.5, "#e8f6ef", "#1b7837",
            "2. CÔNG VIÊN (182 điểm)  →  Đi bộ thực tế ngắn ≤ 400 m (Ngưỡng nhiệt đới TP.HCM)",
            f"Do nắng nóng TP.HCM, người dân chỉ đi bộ thực tế ≤ 400 m (tác động {c_all.loc['park','pct_when_double']:+.2f}%, p_cl={c_all.loc['park','p_ward_cluster']:.4f}).\nQuá 400 m hiệu ứng giảm một nửa; nhà hẻm bắt thẳng lên hẻm trước cửa (trung vị 6,8 m).",
        ),
        (
            3.0, "#fff3e0", "#d95f02",
            "3. GIÁO DỤC (5p xe máy) & THƯƠNG MẠI + VĂN HÓA (Xe máy 1 km, tách đôi theo Wald)",
            f"• Giáo dục gộp (1.567 điểm, 5p xe máy): {c_all.loc['education','pct_when_double']:+.2f}% · Văn hóa–DL (109, 1km): {c_all.loc['culture_tourism','pct_when_double']:+.2f}%.\n• Tách Chợ truyền thống (216): {c_all.loc['traditional_market','pct_when_double']:+.2f}% vs Bán lẻ hiện đại ST/TTTM (581): {c_all.loc['modern_retail','pct_when_double']:+.2f}% (Wald p<0,00001).",
        ),
        (
            0.5, "#fdecea", "#b2182b",
            "4. Y TẾ (206 điểm = BV + Trạm y tế)  →  Đường chim bay 1 km (Haversine tỏa tròn)",
            f"Ngoại tác tiếng còi cứu thương & cụm bệnh viện lan tỏa tròn: {c_all.loc['healthcare','pct_when_double']:+.2f}% (p_cl={c_all.loc['healthcare','p_ward_cluster']:.4f}).\nTách 3 vành đai đồng tâm (0–500–1000–2000 m) nâng R² lên 0,658+ (tập trung âm mạnh ở vành 500–1000 m).",
        ),
    ]
    for y0, bg, edge, title, body in cards:
        rect = mpatches.FancyBboxPatch((0.15, y0), 9.7, 2.08, boxstyle="round,pad=0.14,rounding_size=0.22", facecolor=bg, edgecolor=edge, linewidth=1.8)
        ax2.add_patch(rect)
        ax2.text(0.4, y0 + 1.54, title, fontsize=9.4, fontweight="bold", color=edge, va="center")
        ax2.text(0.4, y0 + 0.68, body, fontsize=8.3, color="#222222", va="center", linespacing=1.35)

    fig.suptitle(
        "Phương pháp luận Chính thức & Phễu dữ liệu sạch — Mô hình Hedonic Hybrid TP.HCM (n = 7.114)",
        fontsize=13.4, fontweight="bold", y=0.99,
    )
    plt.tight_layout(rect=[0, 0, 1, 0.955])
    fig.savefig(FIG_DIR / "16_final_hybrid_methodology_and_data_funnel.png", bbox_inches="tight")
    plt.close(fig)


def plot_fig17_simpsons_paradox_v2(simp_df: pd.DataFrame) -> None:
    sns.set_theme(style="whitegrid", context="notebook")
    plt.rcParams["figure.dpi"] = 160
    fig, axes = plt.subplots(1, 2, figsize=(16.4, 6.4), gridspec_kw={"width_ratios": [0.95, 1.25]})

    order = simp_df.sort_values("hybrid_toan_loi_pct", ascending=True).reset_index(drop=True)
    y = np.arange(len(order))

    ax0 = axes[0]
    w = 0.36
    ax0.barh(y + w / 2, order["spearman_tho"], height=w, color="#969696", label="Tương quan thô toàn TP.HCM (nhiễu Quận)")
    ax0.barh(y - w / 2, order["spearman_noi_nhom_quan_loaihinh"], height=w, color="#3182bd", label="Sau khi loại trung bình Quận × Loại hình")
    ax0.axvline(0, color="#222222", linewidth=1.1, linestyle="--")
    for yi, r_raw, r_in in zip(y, order["spearman_tho"], order["spearman_noi_nhom_quan_loaihinh"]):
        ax0.text(r_raw + 0.012, yi + w / 2, f"{r_raw:+.2f}", va="center", ha="left", fontsize=8.5, color="#444444", fontweight="bold")
        x_in = r_in + (0.012 if r_in >= 0 else -0.012)
        ha_in = "left" if r_in >= 0 else "right"
        ax0.text(x_in, yi - w / 2, f"{r_in:+.2f}", va="center", ha=ha_in, fontsize=8.5, color="#08519c", fontweight="bold")
    ax0.set_yticks(y)
    ax0.set_yticklabels(order["ten_tieng_viet"], fontsize=9.8, fontweight="bold")
    ax0.set_xlim(-0.18, 0.62)
    ax0.set_xlabel("Hệ số tương quan hạng Spearman (ρ)")
    ax0.set_title("(a) Ảo giác dữ liệu thô: Cả 6 nhóm đều có vẻ đẩy giá", fontweight="bold", fontsize=11.2, pad=10)
    ax0.legend(loc="lower right", fontsize=8.3, frameon=True)

    ax1 = axes[1]
    vals = order["hybrid_toan_loi_pct"].to_numpy()
    los = order["hybrid_ci95_lo"].to_numpy()
    his = order["hybrid_ci95_hi"].to_numpy()
    cols = ["#1b7837" if v > 0 else "#cb181d" for v in vals]
    ax1.barh(y, vals, height=0.52, color=cols, alpha=0.88)
    ax1.errorbar(vals, y, xerr=[vals - los, his - vals], fmt="none", ecolor="#222222", elinewidth=1.6, capsize=3.5)
    ax1.axvline(0, color="#222222", linewidth=1.2, linestyle="--")

    for yi, v, lo, hi, p_cl, p_hc, met in zip(y, vals, los, his, order["p_ward_cluster"], order["p_hc3"], order["thuoc_do_hybrid"]):
        badge = " [vững]" if p_cl <= 0.05 else (" (ns)" if p_hc >= 0.05 else "")
        if v >= 0:
            ax1.text(hi + 0.30, yi, f"{v:+.2f}%{badge} · {met}", va="center", ha="left", fontsize=8.6, fontweight="bold" if p_hc < 0.05 else "normal", color="#005a32")
        else:
            ax1.text(lo - 0.30, yi, f"{v:+.2f}%{badge} · {met}", va="center", ha="right", fontsize=8.6, fontweight="bold", color="#99000d")

    ax1.set_yticks(y)
    ax1.set_yticklabels([""] * len(order))
    ax1.set_xlim(-26.5, 30.0)
    ax1.set_xlabel("% thay đổi đơn giá khi (1 + số tiện ích) tăng gấp đôi (KTC 95% HC3)\n[vững] = Vững ngay cả dưới sai số chuẩn cluster theo Phường (p ≤ 0,05)")
    ax1.set_title("(b) Tác động RÒNG thực sự (6 nhóm chuẩn Wald · Hybrid HCMC)", fontweight="bold", fontsize=11.2, pad=10)

    fig.suptitle(
        "Nghịch lý Simpson & Giải oan Siêu thị/TTTM: Chợ truyền thống (-10,2%) vs Bán lẻ hiện đại (+0,4%) (n = 7.114)",
        fontsize=12.8, fontweight="bold", y=0.995,
    )
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(FIG_DIR / "17_final_simpsons_paradox_hybrid_v2.png", bbox_inches="tight")
    plt.close(fig)


def plot_fig18_frontage_vs_alley_interaction(coefs: pd.DataFrame) -> None:
    """Biểu đồ 18: So sánh Nhà mặt tiền vs Nhà hẻm DỰA TRÊN KIỂM ĐỊNH TƯƠNG TÁC CHÍNH THỨC (không suy diễn động cơ!)."""
    sns.set_theme(style="whitegrid", context="notebook")
    plt.rcParams["figure.dpi"] = 160
    fig, ax = plt.subplots(figsize=(14.6, 7.2))

    items = [
        ("ln_net_cbd_km", "Khoảng cách CBD Q.1\n(gấp đôi km xe máy)"),
        ("mc_speed_cbd_kmh", "Tốc độ tuyến CBD Q.1\n(+1 km/h)"),
        ("park", "Công viên\n(Đi bộ ≤ 400 m)"),
        ("education", "Giáo dục\n(5 phút xe máy)"),
        ("culture_tourism", "Văn hóa – Du lịch\n(Xe máy 1 km)"),
        ("modern_retail", "Bán lẻ hiện đại (ST & TTTM)\n(Xe máy 1 km)"),
        ("healthcare", "Y tế (BV + TYT)\n(Chim bay 1 km)"),
        ("traditional_market", "Chợ truyền thống\n(Xe máy 1 km)"),
    ][::-1]

    all_c = coefs[(coefs["ma_mo_hinh"] == MAIN_CODE) & (coefs["phan_khuc"] == "Toàn lõi V2 (n=7.114)")].set_index("bien")
    mt = coefs[(coefs["ma_mo_hinh"] == MAIN_CODE) & (coefs["phan_khuc"] == "Nhà mặt tiền (n=3,191)")].set_index("bien")
    hm = coefs[(coefs["ma_mo_hinh"] == MAIN_CODE) & (coefs["phan_khuc"] == "Nhà hẻm (n=3,923)")].set_index("bien")

    y = np.arange(len(items))
    w = 0.35
    mt_v = [float(mt.loc[b, "pct_when_double"]) for b, _ in items]
    mt_lo = [float(mt.loc[b, "pct_ci95_low"]) for b, _ in items]
    mt_hi = [float(mt.loc[b, "pct_ci95_high"]) for b, _ in items]

    hm_v = [float(hm.loc[b, "pct_when_double"]) for b, _ in items]
    hm_lo = [float(hm.loc[b, "pct_ci95_low"]) for b, _ in items]
    hm_hi = [float(hm.loc[b, "pct_ci95_high"]) for b, _ in items]

    p_int_cl = [float(all_c.loc[b, "p_interaction_mt_vs_hem_cluster"]) for b, _ in items]
    p_int_hc = [float(all_c.loc[b, "p_interaction_mt_vs_hem_hc3"]) for b, _ in items]

    ax.barh(y + w / 2, mt_v, height=w, color="#e6550d", alpha=0.88, label="Nhà mặt tiền (n = 3.191 · trung vị 277,8 tr/m², 117 m²)")
    ax.errorbar(mt_v, y + w / 2, xerr=[np.array(mt_v) - np.array(mt_lo), np.array(mt_hi) - np.array(mt_v)], fmt="none", ecolor="#7f2704", elinewidth=1.4, capsize=3)

    ax.barh(y - w / 2, hm_v, height=w, color="#238b45", alpha=0.88, label="Nhà hẻm (n = 3.923 · trung vị 136,5 tr/m², 84,8 m²)")
    ax.errorbar(hm_v, y - w / 2, xerr=[np.array(hm_v) - np.array(hm_lo), np.array(hm_hi) - np.array(hm_v)], fmt="none", ecolor="#00441b", elinewidth=1.4, capsize=3)

    ax.axvline(0, color="#222222", linewidth=1.2, linestyle="--")

    # Đánh nền nổi bật cho các biến CÓ KHÁC BIỆT CÓ Ý NGHĨA THỐNG KÊ qua kiểm định tương tác!
    for yi, phc, pcl, mv, mlo, mhi, hv, hlo, hhi in zip(y, p_int_hc, p_int_cl, mt_v, mt_lo, mt_hi, hm_v, hm_lo, hm_hi):
        if phc < 0.05:
            ax.axhspan(yi - 0.44, yi + 0.44, color="#fff7bc", alpha=0.45, zorder=0)
            tag = f"KHÁC BIỆT CÓ Ý NGHĨA (p_int={phc:.3f}, p_cl={pcl:.3f})"
            t_col = "#8c2d04"
        else:
            tag = f"Tương đồng (p_int={phc:.2f})"
            t_col = "#666666"
        ax.text(21.2, yi, tag, va="center", ha="left", fontsize=8.3, fontweight="bold" if phc < 0.05 else "normal", color=t_col)

        # Nhãn giá trị
        if mv >= 0:
            ax.text(mhi + 0.4, yi + w / 2, f"{mv:+.1f}%", va="center", ha="left", fontsize=8.4, color="#a63603", fontweight="bold")
        else:
            ax.text(mlo - 0.4, yi + w / 2, f"{mv:+.1f}%", va="center", ha="right", fontsize=8.4, color="#a63603", fontweight="bold")
        if hv >= 0:
            ax.text(hhi + 0.4, yi - w / 2, f"{hv:+.1f}%", va="center", ha="left", fontsize=8.4, color="#005a32", fontweight="bold")
        else:
            ax.text(hlo - 0.4, yi - w / 2, f"{hv:+.1f}%", va="center", ha="right", fontsize=8.4, color="#005a32", fontweight="bold")

    ax.set_yticks(y)
    ax.set_yticklabels([lbl for _, lbl in items], fontsize=9.4, fontweight="bold")
    ax.set_xlim(-47.0, 42.0)
    ax.set_xlabel("% thay đổi đơn giá (KTC 95% HC3)  |  Nền vàng = Kiểm định tương tác (is_frontage × X) có ý nghĩa ở mức 5%")
    ax.set_title(
        "Kiểm định tương tác chính thức Nhà mặt tiền vs Nhà hẻm (Hybrid HCMC · n = 7.114)\nKhác biệt vững nhất là Khoảng cách CBD Q.1 (p_cl=0,0004); các tiện ích cơ bản cùng chiều ở cả hai phân khúc",
        fontweight="bold", fontsize=11.6, pad=12,
    )
    ax.legend(loc="lower left", fontsize=8.9, frameon=True)
    plt.tight_layout()
    fig.savefig(FIG_DIR / "18_final_frontage_vs_alley_hybrid_v2.png", bbox_inches="tight")
    plt.close(fig)


def plot_fig19_valuation_and_spatial_map(core: pd.DataFrame, preds: pd.DataFrame, models_df: pd.DataFrame) -> None:
    sns.set_theme(style="whitegrid", context="notebook")
    plt.rcParams["figure.dpi"] = 160
    merged = core.merge(preds[["property_id", "pred_tien_m2_hybrid_v2", "pct_chenh_lech_gia_chao"]], on="property_id", how="inner")
    m_row = models_df[models_df["ma_mo_hinh"] == MAIN_CODE].iloc[0]

    fig, axes = plt.subplots(1, 2, figsize=(15.8, 6.4), gridspec_kw={"width_ratios": [1.0, 1.08]})

    ax0 = axes[0]
    for lh, col, alpha in [("Nhà hẻm", "#238b45", 0.24), ("Nhà mặt tiền", "#e6550d", 0.24)]:
        s = merged[merged["loai_hinh"] == lh]
        ax0.scatter(s["pred_tien_m2_hybrid_v2"], s["tien_m2"], s=11, alpha=alpha, color=col, label=f"{lh} (n={len(s):,})")
    lo_p, hi_p = 15, 1600
    ax0.plot([lo_p, hi_p], [lo_p, hi_p], "k--", linewidth=1.3, label="Đường khớp chuẩn 1:1")
    ax0.set_xscale("log")
    ax0.set_yscale("log")
    ax0.set_xlim(lo_p, hi_p)
    ax0.set_ylim(lo_p, hi_p)
    ticks = [20, 50, 100, 200, 500, 1000]
    ax0.set_xticks(ticks); ax0.set_xticklabels([str(t) for t in ticks])
    ax0.set_yticks(ticks); ax0.set_yticklabels([str(t) for t in ticks])
    ax0.set_xlabel("Đơn giá ước tính từ Hybrid HCMC Chính (triệu/m², thang log)")
    ax0.set_ylabel("Đơn giá chào bán thực tế (triệu/m², thang log)")
    ax0.set_title(f"(a) Giá chào thực tế vs Giá ước tính (R² = {m_row['r2']:.4f} · CV5 R² = {m_row['cv5_r2']:.4f})", fontweight="bold", fontsize=11.0, pad=10)
    ax0.legend(loc="upper left", fontsize=8.8, frameon=True)

    ax1 = axes[1]
    sub_map = merged[(merged["vi_do_clean"].between(10.67, 10.90)) & (merged["kinh_do_clean"].between(106.56, 106.82))].copy()
    sc = ax1.scatter(
        sub_map["kinh_do_clean"], sub_map["vi_do_clean"],
        c=np.clip(sub_map["pred_tien_m2_hybrid_v2"], 40, 600),
        cmap="YlOrRd", s=9, alpha=0.68,
        norm=plt.matplotlib.colors.LogNorm(vmin=40, vmax=600),
    )
    ax1.scatter([106.6980], [10.7725], marker="*", s=220, color="#08306b", edgecolor="white", linewidth=1.0, zorder=5, label="CBD Quận 1 (Chợ Bến Thành)")
    cbar = fig.colorbar(sc, ax=ax1, shrink=0.86, pad=0.02)
    cbar.set_label("Đơn giá ước tính Hybrid HCMC (triệu/m²)", fontsize=9.2)
    cbar.minorticks_off()
    cbar.set_ticks([50, 100, 200, 400, 600])
    cbar.set_ticklabels(["50", "100", "200", "400", "600+"])
    ax1.set_xlabel("Kinh độ (tọa độ sạch V2)")
    ax1.set_ylabel("Vĩ độ (tọa độ sạch V2)")
    ax1.set_title(f"(b) Phân bố mặt bằng định giá khu vực nội thành ({len(sub_map):,} căn)", fontweight="bold", fontsize=11.0, pad=10)
    ax1.legend(loc="lower right", fontsize=8.8, frameon=True)

    fig.suptitle(
        "Hiệu năng dự báo & Bản đồ mặt bằng định giá nhà đất TP.HCM — Mô hình Hybrid HCMC Chính thức (n = 7.114)",
        fontsize=13.0, fontweight="bold", y=0.995,
    )
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(FIG_DIR / "19_final_model_performance_and_valuation_map.png", bbox_inches="tight")
    plt.close(fig)


def plot_fig20_nonlinear_distance_curves(nl_df: pd.DataFrame, bench: dict[str, Any]) -> None:
    """Biểu đồ 20 (MỚI): Đường cong phi tuyến theo cột mốc khoảng cách (Inverted-U, 400m cliff, Step, 3-Ring HC)."""
    sns.set_theme(style="whitegrid", context="notebook")
    plt.rcParams["figure.dpi"] = 160
    fig, axes = plt.subplots(2, 2, figsize=(15.6, 10.6))

    # (a) Chợ truyền thống vs Bán lẻ hiện đại (Inverted-U vs Positive!)
    ax = axes[0, 0]
    for slug, col, mk, lbl in [
        ("traditional_market", "#cb181d", "o", "Chợ truyền thống (216 điểm — xe máy)"),
        ("modern_retail", "#2171b5", "s", "Bán lẻ hiện đại: Siêu thị & TTTM (581 điểm — xe máy)"),
    ]:
        s = nl_df[nl_df["nhom"] == slug].sort_values("thu_tu")
        x = np.arange(len(s))
        off = -0.08 if slug == "traditional_market" else +0.08
        yv, lo, hi = s["pct_effect"].to_numpy(), s["ci95_lo"].to_numpy(), s["ci95_hi"].to_numpy()
        ax.errorbar(x + off, yv, yerr=[yv - lo, hi - yv], fmt=f"-{mk}", color=col, linewidth=2.0, capsize=3.5, markersize=6.5, label=lbl)
    ax.axhline(0, color="#333333", linestyle="--", linewidth=1.0)
    s_ref = nl_df[nl_df["nhom"] == "traditional_market"].sort_values("thu_tu")
    ax.set_xticks(np.arange(len(s_ref)))
    ax.set_xticklabels(s_ref["vanh_dai"], fontsize=8.9)
    ax.set_ylabel("% thay đổi đơn giá (so với mốc 1,2–2 km)")
    ax.set_title("(a) Thương mại: Chợ truyền thống bị kéo giảm sát cổng, Bán lẻ hiện đại ổn định", fontweight="bold", fontsize=10.6)
    ax.legend(loc="lower left", fontsize=8.3, frameon=True)

    # (b) Công viên: Đường gãy đúng tại mốc 400 m đi bộ nhiệt đới TP.HCM!
    ax = axes[0, 1]
    sp = nl_df[nl_df["nhom"] == "park"].sort_values("thu_tu")
    xp = np.arange(len(sp))
    yv, lo, hi = sp["pct_effect"].to_numpy(), sp["ci95_lo"].to_numpy(), sp["ci95_hi"].to_numpy()
    ax.axvspan(-0.4, 1.45, color="#e5f5e0", alpha=0.65, label="Vùng đi bộ nhiệt đới ≤ 400 m (+16,5% → +24,1%)")
    ax.errorbar(xp, yv, yerr=[yv - lo, hi - yv], fmt="-D", color="#006d2c", linewidth=2.2, capsize=4, markersize=7)
    for xi, v in zip(xp, yv):
        ax.text(xi, hi[xi] + 1.2 if v != 0 else 1.2, f"{v:+.1f}%", ha="center", va="bottom", fontsize=8.6, fontweight="bold", color="#00441b")
    ax.axhline(0, color="#333333", linestyle="--", linewidth=1.0)
    ax.set_xticks(xp)
    ax.set_xticklabels(sp["vanh_dai"], fontsize=9.0)
    ax.set_ylim(-4, max(hi) + 6)
    ax.set_ylabel("% thay đổi đơn giá (so với mốc > 1,5 km)")
    ax.set_title("(b) Công viên (đi bộ): Rớt hơn một nửa ngay sau mốc 400 m", fontweight="bold", fontsize=10.6)
    ax.legend(loc="upper right", fontsize=8.4, frameon=True)

    # (c) Giáo dục: Hiệu ứng bậc thang (bán kính đủ gần <= 1,5 km)
    ax = axes[1, 0]
    se = nl_df[nl_df["nhom"] == "education"].sort_values("thu_tu")
    xe = np.arange(len(se))
    yv, lo, hi = se["pct_effect"].to_numpy(), se["ci95_lo"].to_numpy(), se["ci95_hi"].to_numpy()
    ax.errorbar(xe, yv, yerr=[yv - lo, hi - yv], fmt="-o", color="#2b8cbe", linewidth=2.2, capsize=4, markersize=7)
    for xi, v in zip(xe, yv):
        ax.text(xi, hi[xi] + 1.2 if v != 0 else 1.2, f"{v:+.1f}%", ha="center", va="bottom", fontsize=8.5, fontweight="bold", color="#045a8d")
    ax.axhline(0, color="#333333", linestyle="--", linewidth=1.0)
    ax.set_xticks(xe)
    ax.set_xticklabels(se["vanh_dai"], fontsize=9.0)
    ax.set_ylim(-5, max(hi) + 7)
    ax.set_ylabel("% thay đổi đơn giá (so với vùng trắng > 1,5 km)")
    ax.set_title("(c) Giáo dục (đã gộp dạy nghề): Hiệu ứng bậc thang đều trong ≤ 1,5 km", fontweight="bold", fontsize=10.6)

    # (d) Y tế 3 vành đai đồng tâm (0-500m vs 500-1000m vs 1000-2000m)
    ax = axes[1, 1]
    hc_r = bench.get("healthcare_3ring_summary", {})
    r_keys = ["ln1p_hc_ring_0_500", "ln1p_hc_ring_500_1000", "ln1p_hc_ring_1000_2000"]
    r_lbls = ["Vành sát nhà\n0 – 500 m", "Vành cận kề\n500 – 1.000 m", "Vành mở rộng\n1.000 – 2.000 m"]
    r_vals = [hc_r.get(k, {}).get("pct_when_double", 0.0) for k in r_keys]
    r_pcl = [hc_r.get(k, {}).get("p_ward_cluster", 1.0) for k in r_keys]
    r_phc = [hc_r.get(k, {}).get("p_hc3", 1.0) for k in r_keys]
    r_cols = ["#969696" if p_h > 0.05 else ("#cb181d" if p_c <= 0.05 else "#fb6a4a") for p_h, p_c in zip(r_phc, r_pcl)]
    xr = np.arange(len(r_keys))
    ax.bar(xr, r_vals, width=0.48, color=r_cols, alpha=0.88)
    ax.axhline(0, color="#222222", linewidth=1.1, linestyle="--")
    for xi, v, p_h, p_c in zip(xr, r_vals, r_phc, r_pcl):
        if p_c <= 0.05:
            txt = f"{v:+.2f}%\n(p_cl={p_c:.4f})"
            tc = "#99000d"
        elif p_h <= 0.05:
            txt = f"{v:+.2f}%\n(p_HC3<0,001; p_cl={p_c:.3f})"
            tc = "#a50f15"
        else:
            txt = f"{v:+.2f}%\n(trung tính, p={p_c:.2f})"
            tc = "#444444"
        va = "bottom" if v >= 0 else "top"
        dy = 0.25 if v >= 0 else -0.35
        ax.text(xi, v + dy, txt, ha="center", va=va, fontsize=8.4, fontweight="bold" if p_h <= 0.05 else "normal", color=tc)
    ax.set_xticks(xr)
    ax.set_xticklabels(r_lbls, fontsize=9.6, fontweight="bold")
    ax.set_ylim(min(r_vals) - 2.6, max(r_vals) + 2.4)
    ax.set_ylabel("% thay đổi đơn giá khi mật độ Y tế trong vành đai tăng gấp đôi")
    ax.set_title("(d) Y tế 3 vành đai đồng tâm: Sát cổng trung tính, vành 500–1000 m âm mạnh nhất", fontweight="bold", fontsize=10.6)

    fig.suptitle(
        "Phân tích Đường cong Phi tuyến theo Khoảng cách & Vành đai Đồng tâm (n = 7.114 · Kiểm soát đủ Quận, CBD, DT, Kết cấu)",
        fontsize=13.0, fontweight="bold", y=0.995,
    )
    plt.tight_layout(rect=[0, 0, 1, 0.97])
    fig.savefig(FIG_DIR / "20_final_nonlinear_distance_curves.png", bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    df = pd.read_parquet(FINAL_MART)
    core = df[df["in_hedonic_core_v2"]].copy().reset_index(drop=True)
    preds = pd.read_csv(PBI_PREDS_V2)
    coefs = pd.read_csv(COEF_V2_CSV)
    models_df = pd.read_csv(TAB_DIR / "20_v2_hybrid_model_benchmark.csv")
    bench = json.loads(BENCH_V2_JSON.read_text(encoding="utf-8"))

    simp_df, dist_df, nl_df = build_final_tables(df, core, preds, coefs)
    plot_fig16_funnel_and_hybrid_architecture(bench, coefs)
    plot_fig17_simpsons_paradox_v2(simp_df)
    plot_fig18_frontage_vs_alley_interaction(coefs)
    plot_fig19_valuation_and_spatial_map(core, preds, models_df)
    plot_fig20_nonlinear_distance_curves(nl_df, bench)

    print("=== Bảng 22: Nghịch lý Simpson & 6 nhóm chuẩn Wald ===")
    print(simp_df[["ten_tieng_viet", "thuoc_do_hybrid", "spearman_tho", "hybrid_toan_loi_pct", "p_ward_cluster", "p_interaction_mt_vs_hem_hc3"]].to_string(index=False))
    print("\n=== Bảng 24: Đường cong khoảng cách phi tuyến (số dòng) ===", len(nl_df))
    print("[Done] Đã xuất trọn bộ bảng 22–24 và 5 biểu đồ trình bày chính thức 16–20.")


if __name__ == "__main__":
    main()
