# Báo cáo Tổng hợp Chính thức: Định giá Hedonic Nhà đất TP.HCM theo Chiến lược Hybrid HCMC (6 Nhóm Chuẩn Wald & Khí hậu Nhiệt đới)

> **Tài liệu chuẩn hóa cuối cùng để dựng Dashboard Power BI V2 & Trang trình bày `github.io`.**
> Toàn bộ số liệu, bảng biểu và đồ thị trong báo cáo này được đồng bộ 100% theo mô hình chốt chính thức **`M_Hybrid_HCMC_Main`** (và mô hình mở rộng phi tuyến Y tế **`M_Hybrid_HCMC_3RingHC`**) trên tập mẫu sạch **`n = 7.114` căn nhà đất** (bảo toàn 22/22 Quận/Huyện) và mạng lưới đầy đủ **`305.873` đường & hẻm OSM TP.HCM**.

---

## 1. Tóm tắt điều hành (Executive Summary)

1. **Dữ liệu gốc & Kiểm soát chất lượng không gian ([Biểu đồ 16](figures/16_final_hybrid_methodology_and_data_funnel.png)):**
   - Khởi đầu từ **`10.661` tin rao MOSO** và **`2.861` điểm tiện ích OSM** (bảo toàn 100%, không bỏ dữ liệu).
   - Qua **3 màng lọc không gian cứng** (`Attic OSM 2024-12-01`) phát hiện `27,5%` lỗi ghim GPS (gồm `272` tin nhảy sang quận khác do trùng tên đường) → tập lõi V1 `7.295` căn.
   - Qua **Tầng 1 làm sạch tọa độ bất đối xứng V2** (siết Nhà mặt tiền `<= 50 m`, khử `57` ghim tâm đường giả, khử `51` mâu thuẫn mốc số nhà OSM cùng Phường, neo chuẩn bảo thủ `49` mặt tiền khớp 1-1) → chốt tập mẫu chính thức **`7.114` căn (`3.191` Mặt tiền + `3.923` Hẻm)**, bảo toàn **`97,52%`** tập lõi và đủ **22/22 địa bàn** (quận giữ thấp nhất vẫn đạt `96,2%`). Sai số thực tế Nhà mặt tiền giảm còn trung vị **`12,5 m`**, trung bình **`21,5 m`**, **`P90 = 50,0 m`**.

2. **Chuẩn hóa 6 nhóm tiện ích theo Kiểm định Wald & Hành vi di chuyển đặc thù khí hậu TP.HCM:**
   - **Vì sao gộp Giáo dục & tách đôi Chợ truyền thống vs Bán lẻ hiện đại?**
     - Gộp `school` (`1.529`) + `vocational_school` (`38`) → **`Giáo dục` (`1.567` điểm)** để loại bỏ nhóm nhỏ thưa điểm, đồng thời tránh đa cộng tuyến nặng (`VIF > 5`) nếu chẻ nhỏ 5 cấp học vốn nằm cùng cụm trong mỗi phường.
     - **Bắt buộc tách đôi** nhóm Thương mại (`797` điểm) thành **`Chợ truyền thống` (`216` điểm)** và **`Bán lẻ hiện đại — Siêu thị & TTTM` (`581` điểm, gồm Co.opmart, WinMart+, Bách Hóa Xanh, Big C/GO!, AEON, Vincom, Lotte)** vì kiểm định Wald bác bỏ gộp chung ở mức **`p_HC3 = 1,41 × 10⁻¹⁴` (`p_cluster = 2,51 × 10⁻⁷`)**, cứu ngay **`-81,2` điểm AIC** và giải oan cho Siêu thị/TTTM!
     - Giữ gộp `Y tế` (`206` điểm), `Công viên` (`182` điểm) và `Văn hóa – Du lịch` (`109` điểm) vì kiểm định Wald và độ phủ chứng minh không nên chẻ nhỏ thêm.
   - **Thước đo khớp khí hậu nắng nóng & văn hóa xe máy TP.HCM** trên lưới đầy đủ **`305.873` đường & hẻm OSM `2025-01-01`** (`248.801` hẻm không tên, chiếu cạnh liên tục, giải làn con lươn Chẵn/Lẻ cho `580` mặt tiền, nhà hẻm bắt thẳng lên hẻm trước cửa trung vị `6,84 m`):
     - **CBD Quận 1:** Khoảng cách xe máy thực tế (`ln_net_cbd_km`) **+** Tốc độ tuyến (`mc_speed_cbd_kmh`) → tách độ gần trung tâm và chất lượng đại lộ kết nối.
     - **Công viên (`park`):** **Đi bộ thực tế ngắn `<= 400 m`** → khớp ngưỡng trần đi bộ nhiệt đới TP.HCM (~5 phút sáng/chiều mát; qua `400 m` hiệu ứng giá rớt hơn một nửa!).
     - **Giáo dục (`education`):** **Đẳng thời `5 phút xe máy`** → khớp hành vi đưa đón con đi học bằng xe máy tại TP.HCM.
     - **Chợ truyền thống (`traditional_market`), Bán lẻ hiện đại (`modern_retail`) & Văn hóa – Du lịch (`culture_tourism`):** **Đường xe máy thực tế `1 km`** có hướng (tính đủ đường 1 chiều, con lươn, cấm rẽ).
     - **Y tế (`healthcare`):** **Đường chim bay `1 km`** (tỏa tròn theo tiếng còi cấp cứu/cụm bệnh viện), kèm mô hình mở rộng **3 vành đai đồng tâm `0–500 / 500–1.000 / 1.000–2.000 m`**.

3. **Hiệu năng mô hình vượt trội ([Bảng 20](tables/20_v2_hybrid_model_benchmark.csv), [Biểu đồ 15](figures/15_v2_hybrid_hedonic_results.png)):**
   - **Mô hình chính gọn gàng (`M_Hybrid_HCMC_Main`):** **`R² = 0,6570`**, **`Adj R² = 0,6553`**, **`5-Fold CV R² = 0,6523`**, **`CV RMSE = 0,5081`**, giảm **`-34,6` điểm AIC** so với Baseline Haversine 6 nhóm (`10.531,9` vs `10.566,5`) và **`-81,2` điểm AIC** so với mô hình 5 nhóm chưa tách Chợ/Siêu thị (`10.613,1`). Riêng **Nhà hẻm (`3.923` căn)** giảm tới **`-50,8` điểm AIC** (`R²`: `0,5971 → 0,6025`).
   - **Mô hình mở rộng Y tế 3 vành đai (`M_Hybrid_HCMC_3RingHC`):** Đạt **`R² = 0,6589`**, **`Adj R² = 0,6571`**, **`5-Fold CV R² = 0,6541`**, **`CV RMSE = 0,5068`**, giảm **`-70,1` điểm AIC** (`10.496,4`) và **Paired Bootstrap 95% CI $\Delta$CV RMSE = `[-4,89 ; -0,19] × 10⁻³`** — vượt Haversine có ý nghĩa thống kê 95% ngoài mẫu (quận ven sông/kênh giảm mạnh CV RMSE xuống `0,5274`).

---

## 2. Công thức Mô hình Chính thức (`M_Hybrid_HCMC_Main`)

$$\begin{aligned}
\ln(\text{tien\_m2}_i) &= \alpha + \delta_1 \cdot \mathbb{I}(\text{Nhà mặt tiền}_i) + \delta_2 \cdot \ln(\text{dien\_tich}_i) + \gamma_{\text{Quận}(i)} + \mathbf{X}_{\text{kết cấu}, i}\boldsymbol{\theta} \\
&\quad + \beta_{\text{cbd}} \cdot \ln(\text{net\_cbd\_km}_i) + \beta_{\text{spd}} \cdot \text{mc\_speed\_cbd\_kmh}_i \\
&\quad + \beta_{\text{edu}} \cdot \ln(1 + \text{iso\_edu\_5min}_i) + \beta_{\text{park}} \cdot \ln(1 + \text{walk\_park\_400m}_i) \\
&\quad + \beta_{\text{cho}} \cdot \ln(1 + \text{net\_cho\_1km}_i) + \beta_{\text{st}} \cdot \ln(1 + \text{net\_modern\_retail\_1km}_i) \\
&\quad + \beta_{\text{health}} \cdot \ln(1 + \text{hav\_health\_1km}_i) + \beta_{\text{cult}} \cdot \ln(1 + \text{net\_culture\_1km}_i) + \varepsilon_i
\end{aligned}$$

- **Biến kiểm soát bắt buộc:** Loại hình (`Mặt tiền` vs `Hẻm`), `ln(diện tích)`, hiệu ứng cố định 22 Quận/Huyện (`C(quan_huyen)`), kết cấu nhà (`số tầng`, `ln(1 + số phòng ngủ)` kèm 2 cờ thiếu). **Tuyệt đối loại `tong_gia`** khỏi vế phải để chống target leakage. Toàn bộ biến liên tục có **`VIF = 1,06 – 2,75`** (không đa cộng tuyến).
- **Quy đổi đơn giá dự báo (triệu/m²):** $\widehat{\text{tien\_m2}}_i = \exp(\widehat{\ln y}_i) \times 1{,}1401$ *(hệ số Duan's smearing trên `n = 7.114`)*.

---

## 3. Các Phát hiện Cốt lõi & Bằng chứng Thực nghiệm

### 3.1. Nghịch lý Simpson & Giải oan cho Siêu thị / TTTM ([Biểu đồ 17](figures/17_final_simpsons_paradox_hybrid_v2.png), [Bảng 22](tables/22_final_simpsons_paradox_hybrid_v2.csv))
Nhìn dữ liệu thô toàn TP.HCM, cả 6 nhóm đều tương quan dương mạnh với đơn giá (`Spearman ρ = +0,16` đến `+0,50`) do tiện ích dồn ở các quận lõi. Khi kiểm soát đầy đủ Quận, Loại hình, Diện tích, Kết cấu và Kết nối CBD trong mô hình **`M_Hybrid_HCMC_Main`**, **5/6 nhóm tiện ích cùng cả 2 biến CBD đều đạt ý nghĩa thống kê vững ngay cả khi cluster sai số chuẩn theo Phường (`p_ward_cluster <= 0,024`)**:

| Yếu tố / Nhóm tiện ích (Thước đo Hybrid HCMC) | $\beta$ (Toàn lõi) | Tác động đơn giá *(KTC 95% HC3)* | $p_{\text{HC3}}$ | $p_{\text{Cluster Phường}}$ | VIF | Ý nghĩa thực tiễn |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| **Khoảng cách xe máy CBD Q.1** (`ln_net_cbd_km`) | `-0,6190` | **`-34,89%`** *(khi gấp đôi km)* | `<0,0001` | **`<0,0001`** | `2,68` | Trục định giá vị trí vĩ mô mạnh nhất TP.HCM. |
| **Tốc độ tuyến CBD Q.1** (`mc_speed_cbd_kmh`) | `+0,0521` | **`+5,35%`** *(mỗi `+1 km/h`)* | `<0,0001` | **`0,000008`** | `1,36` | Cùng cự ly về Q.1, nhà bám đại lộ chạy nhanh đáng giá hơn hẳn. |
| **Công viên** *(đi bộ `<= 400 m`)* | `+0,1325` | **`+9,62%`** *(+5,00% → +14,44%)* | `0,00003` | **`0,00021`** | `1,06` | Hiệu ứng dương mạnh nhất toàn mô hình — đúng ngưỡng đi bộ nhiệt đới. |
| **Giáo dục** *(`5 phút` xe máy, gộp dạy nghề)* | `+0,0846` | **`+6,04%`** *(+3,82% → +8,30%)* | `<0,0001` | **`0,0041`** | `2,75` | Tác động dương bền vững trên cả Mặt tiền (`+5,4%`) lẫn Hẻm (`+6,7%`). |
| **Văn hóa – Du lịch** *(xe máy `1 km`)* | `+0,0648` | **`+4,59%`** *(+1,96% → +7,29%)* | `0,00055` | **`0,0235`** | `1,52` | Phản ánh chất lượng vi vị trí ở các khu lõi văn hóa/lịch sử. |
| **Bán lẻ hiện đại — ST & TTTM** *(xe máy `1 km`)* | `+0,0057` | **`+0,39%`** *(-1,17% → +1,98%)* | `0,624` | `0,752` | `1,40` | **Giải oan hoàn toàn:** Siêu thị/AEON/Vincom KHÔNG làm giảm giá (và quá xa `> 2 km` làm giảm `-21,5%`). |
| **Y tế — BV + Trạm y tế** *(chim bay `1 km`)* | `-0,0798` | **`-5,38%`** *(-7,08% → -3,65%)* | `<0,0001` | **`0,00077`** | `2,60` | Ngoại tác cụm bệnh viện tập trung mạnh ở vành `500–1.000 m` (`-6,63%`). |
| **Chợ truyền thống** *(xe máy `1 km`)* | `-0,1552` | **`-10,20%`** *(-12,07% → -8,29%)* | `<0,0001` | **`<0,00001`** | `1,87` | Ngoại tác mạnh nhất: ồn ào sáng sớm, kẹt xe, mùi/rác quanh chợ truyền thống. |

### 3.2. Đường cong Phi tuyến theo Khoảng cách ([Biểu đồ 20](figures/20_final_nonlinear_distance_curves.png), [Bảng 24](tables/24_final_nonlinear_distance_curves.csv))
Tác động không giảm tuyến tính đơn giản mà phân thành 4 dạng rõ rệt:
1. **Chợ truyền thống vs Bán lẻ hiện đại (ngược chiều hoàn toàn):** Sát Chợ truyền thống (`0–500 m`) đơn giá bị kéo tụt **`-14,3%` đến `-14,7%`** so với mốc `1,2–2 km`, rồi giảm dần âm khi ra xa (`800–1.200 m`: `-2,7%`). Ngược lại, **Bán lẻ hiện đại (Siêu thị/TTTM)** giữ mức **cao `+7,6%` đến `+9,7%`** suốt dải `0–1.200 m` và hễ **quá xa `> 2.000 m`** đơn giá **rơi thẳng đứng `-21,2%`**!
2. **Công viên (đứt gãy ngay đúng mốc `400 m` đi bộ nhiệt đới):** `0–200 m` tăng **`+24,1%`**, `200–400 m` tăng **`+16,5%`**, vừa bước qua `400 m` (`400–600 m`) rớt hơn một nửa xuống chỉ còn **`+8,3%`** và `1–1,5 km` về mức không có ý nghĩa (`+3,9%`).
3. **Giáo dục (hiệu ứng bậc thang `<= 1,5 km`):** Mọi mức từ `0–150 m` đến `800–1.500 m` đều giữ ổn định **`+17,0%` đến `+21,0%`** so với vùng trắng trường học `> 1,5 km`.
4. **Y tế (3 vành đai đồng tâm):**
   - **Vành sát nhà `0–500 m` gần như trung tính (`+0,07%`, $p = 0,96$)** trên cả Mặt tiền (`-0,23%`) lẫn Hẻm (`+0,28%`), không phải vì "sát bệnh viện là tốt", mà do **hiệu ứng bù trừ hai chiều**: ngoại tác ồn/kẹt cổng viện bị cân bằng bởi (a) lợi thế vị trí trục đường huyết mạch/trung tâm hành chính phường nơi bệnh viện & trạm y tế thường tọa lạc, và (b) nhu cầu dịch vụ ăn theo cổng viện (nhà thuốc, phòng khám tư, lưu trú) + tiện ích cấp cứu tức thì (`56,2%` căn trong `0–500 m` có `0` cơ sở, trung bình `0,89`).
   - **Vành `500–1.000 m` (`-6,63%`, $p_{\text{cl}} < 0,0001$; riêng Bệnh viện `-6,45%`)** và **`1.000–2.000 m` (`-3,95%`, $p_{\text{HC3}} < 0,0001$):** Diện tích vành `500–1.000 m` lớn gấp 3 lần lõi `0–500 m` (`51,9%` nhà bị bao quanh bởi `2–17` cơ sở y tế) — nhà sâu trong khu dân cư quanh cụm bệnh viện không còn hưởng lợi thế trục cổng viện nhưng vẫn hứng trọn ngoại tác diện rộng (ùn tắc tuyến dẫn, tiếng còi cứu thương, tâm lý khu vực).
   - *(Ghi chú đọc biểu đồ mật độ 5 phút xe máy:* Do xe máy chạy `20–32 km/h`, trong `5 phút` đi được `~1,6–2,3 km` đường bộ — tương đương bán kính chim bay `~1,2–1,5 km`, diện tích quét gấp `~1,5×` vòng tròn `1 km` nên số tiện ích trong đẳng thời `5 phút` luôn cao hơn đường chim bay `1.000 m`.)*

### 3.3. Kiểm định Tương tác Chính thức Nhà mặt tiền vs Nhà hẻm ([Biểu đồ 18](figures/18_final_frontage_vs_alley_hybrid_v2.png))
Không sử dụng giả định suy diễn không quan sát được (*"mặt tiền = kinh doanh, hẻm = để ở"*), mà kiểm định trực tiếp hiệu số `(β_Mặt tiền − β_Hẻm)` trong mô hình tương tác gộp `is_frontage × X` ([Bảng 21](tables/21_v2_hybrid_coefficients_and_segments.csv)):
- **Yếu tố duy nhất khác biệt vững ở cả cấp Cluster Phường:** **Khoảng cách xe máy về CBD Q.1** (`p_int_HC3 < 0,0001`, **`p_int_cluster = 0,00036`**) — Nhà mặt tiền giảm giá dốc hơn nhiều khi rời xa trung tâm (`β = -0,680` vs `-0,500` ở Nhà hẻm), phản ánh độ dốc địa tô trục phố trung tâm (*bid-rent gradient*).
- **Các yếu tố tương đồng / cùng chiều giữa 2 phân khúc:** **Giáo dục (`+5,4%` MT vs `+6,7%` Hẻm, `p_int = 0,38`)**, **Công viên `<= 400 m` (`+10,6%` MT vs `+7,0%` Hẻm, `p_int = 0,24`)**, **Y tế (`-5,1%` ở cả hai, `p_int = 0,71`)**, **Văn hóa–DL (`+4,1%` vs `+3,6%`, `p_int = 0,41`)** và **Tốc độ CBD (`p_int = 0,20`)** đều không có sự khác biệt có ý nghĩa thống kê giữa Mặt tiền và Hẻm!
- **Chênh lệch nhẹ ở mức HC3 (chưa đạt 5% khi cluster Phường):** Chợ truyền thống kéo giảm sâu hơn ở Nhà hẻm (`-11,3%` vs `-8,2%` ở Mặt tiền, `p_int_HC3 = 0,037`, `p_cl = 0,093`).

---

## 4. Bộ 7 Biểu đồ Trình bày Chính thức (Sẵn sàng cho `github.io` & Báo cáo)

| STT | Tệp biểu đồ (`reports/figures/`) | Vai trò trong câu chuyện |
| --- | --- | --- |
| **1** | [16_final_hybrid_methodology_and_data_funnel.png](figures/16_final_hybrid_methodology_and_data_funnel.png) | Phễu lọc không gian (`10.661 → 7.114`) + Kiến trúc 6 nhóm chuẩn Wald & khí hậu TP.HCM. |
| **2** | [14_v2_coordinate_cleaning_and_alley_impact.png](figures/14_v2_coordinate_cleaning_and_alley_impact.png) | Bằng chứng Tầng 1–3: sai số mặt tiền `P90 = 50 m`, nhà hẻm bắt sát `6,8 m`, giảm đường vòng với `305.873` ways. |
| **3** | [15_v2_hybrid_hedonic_results.png](figures/15_v2_hybrid_hedonic_results.png) | Đối chứng 10 mô hình (Bootstrap 95% CI & $\Delta$AIC `-34,6` / `-70,1`) + Forest Plot 6 nhóm. |
| **4** | [17_final_simpsons_paradox_hybrid_v2.png](figures/17_final_simpsons_paradox_hybrid_v2.png) | **Nghịch lý Simpson & Giải oan Siêu thị/TTTM** (`Chợ truyền thống -10,2%` vs `Bán lẻ hiện đại +0,4%`). |
| **5** | [20_final_nonlinear_distance_curves.png](figures/20_final_nonlinear_distance_curves.png) | **Đường cong phi tuyến theo khoảng cách** (Chợ vs Siêu thị, đứt gãy Công viên `400 m`, Giáo dục bậc thang, Y tế 3 vành đai). |
| **6** | [18_final_frontage_vs_alley_hybrid_v2.png](figures/18_final_frontage_vs_alley_hybrid_v2.png) | **Kiểm định tương tác chính thức Mặt tiền vs Hẻm** (khác biệt vững nhất là Khoảng cách CBD Q.1). |
| **7** | [19_final_model_performance_and_valuation_map.png](figures/19_final_model_performance_and_valuation_map.png) | Giá chào thực tế vs Giá ước tính (`R² = 0,6570`) + Bản đồ mặt bằng định giá TP.HCM. |

---

## 5. Bộ Dữ liệu Nạp Thẳng vào Power BI V2 & `github.io` (Đã đồng bộ 100% 6 nhóm chuẩn Wald)

1. **`src/analysis/.processed/powerbi_properties_v2_10661.csv`** (`10.661` dòng — Fact Properties chính, 1 dòng/`property_id`, có `vi_do_clean`, `kinh_do_clean`, `in_hedonic_core_v2`, CBD km/phút/tốc độ, `has_park_w400` và đầy đủ 6 nhóm chuẩn Wald).
2. **`src/analysis/.processed/powerbi_hedonic_predictions_v2_7114.csv`** (`7.114` dòng — Giá thực tế vs Giá ước tính từ `M_Hybrid_HCMC_Main`, Duan smearing `1,1401` & `% chênh lệch giá chào`).
3. **`src/analysis/.processed/powerbi_amenities_v2_2861.csv`** (`2.861` dòng — Bản đồ tiện ích đã cập nhật cột `nhom_chuc_nang` & `ten_nhom_chuc_nang` khớp 1-1 với **6 nhóm chuẩn Wald**).
4. **Các bảng tổng hợp sạch trong `reports/tables/`:**
   - [18_coordinate_cleaning_audit.csv](tables/18_coordinate_cleaning_audit.csv) (bảo toàn mẫu 22 quận)
   - [20_v2_hybrid_model_benchmark.csv](tables/20_v2_hybrid_model_benchmark.csv) (đối chứng 10 mô hình)
   - [21_v2_hybrid_coefficients_and_segments.csv](tables/21_v2_hybrid_coefficients_and_segments.csv) (hệ số + kiểm định tương tác Mặt tiền vs Hẻm)
   - [22_final_simpsons_paradox_hybrid_v2.csv](tables/22_final_simpsons_paradox_hybrid_v2.csv) (Nghịch lý Simpson)
   - [23_final_district_summary_v2.csv](tables/23_final_district_summary_v2.csv) (KPI 22 Quận/Huyện)
   - [24_final_nonlinear_distance_curves.csv](tables/24_final_nonlinear_distance_curves.csv) (Đường cong khoảng cách phi tuyến).
