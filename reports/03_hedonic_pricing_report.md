# Báo cáo Kiểm định Thống kê & Mô hình Hedonic Pricing — Bộ 6 Nhóm Tiện Ích (Bước 3)

- **Nhánh Git:** `da/hedonic-modeling`
- **Notebooks tái lập:** [03_statistical_tests.ipynb](../src/analysis/notebooks/03_statistical_tests.ipynb) · [04_hedonic_modeling.ipynb](../src/analysis/notebooks/04_hedonic_modeling.ipynb)
- **Bộ 6 nhóm chức năng tiện ích chuẩn hóa (bảo toàn 100% `2.861` điểm OSM, không bỏ dữ liệu):**
  1. `school` — Trường học (`1.529` điểm)
  2. `market` — Chợ / Siêu thị (`797` điểm)
  3. `healthcare` — Y tế = gộp `hospital` (`119`) + `health_station` (`87`) (`206` điểm)
  4. `park` — Công viên (`182` điểm)
  5. `culture_tourism` — Văn hóa – Du lịch = gộp `tourism_heritage` (`65`) + `cultural_center` (`44`) (`109` điểm)
  6. `vocational` — Trường dạy nghề (`38` điểm)
- **Tập mẫu chính (`in_hedonic_core_landed`):** **`7.295`** căn nhà đất (`3.322` Nhà mặt tiền + `3.973` Nhà hẻm) đạt đồng thời cả **3 màng lọc không gian** (OSM Attic `2024-12-01` + `66.826` đường), đã khử trùng 10 cột và nhóm lẫn diện tích đất/sàn.
- **Chống target leakage:** Loại tuyệt đối `tong_gia` khỏi biến đầu vào. Biến phụ thuộc là $\ln(\text{tien\_m2})$.
- **Sai số chuẩn & đa cộng tuyến:** Sử dụng song song sai số chuẩn vững **HC3** và **Clustered SE theo Phường/Quận**; toàn bộ 8 biến liên tục đều có **VIF trong khoảng `1,03 – 4,08` (`< 5`)** → không bị đa cộng tuyến nghiêm trọng.
- **Đối chiếu 6 nhóm vs 8 nhóm gốc (Model 2):** Gộp thành 6 nhóm chức năng gần như giữ nguyên hoàn toàn độ phù hợp ($R^2 = 0{,}6501$ so với $0{,}6505$ của 8 nhóm), thậm chí **cải thiện nhẹ 5-Fold CV $R^2$ (`0,6459` vs `0,6457`) và CV RMSE (`0,5135` vs `0,5137`)**, đồng thời giảm đa cộng tuyến và làm kết quả diễn giải sắc nét hơn.

---

## 1. Tóm tắt hiệu năng mô hình & Giá trị của bước Lọc Không gian

Chi tiết đầy đủ tại [11_hedonic_model_summary.csv](tables/11_hedonic_model_summary.csv):

| Mô hình | Số mẫu ($n$) | $R^2$ | Adj $R^2$ | 5-Fold CV $R^2$ | CV MdAPE | Ý nghĩa |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| **M5 · Đối chứng chưa lọc ghim** | `10.371` | `0,5982` | `0,5971` | `0,5954` | `32,0%` | Bị pha nhiễu từ `27,5%` tin sai tọa độ/quận. |
| **M0 · Nền (chỉ Vị trí + Loại hình + DT + CBD)** | `7.295` | `0,6029` | `0,6016` | `0,5997` | `31,6%` | Chỉ lọc ghim đã nâng $R^2$ cao hơn cả M5 có thêm tiện ích. |
| **M1 · Chính 1 km (Pin, core)** | `7.295` | `0,6075` | `0,6059` | `0,6035` | `31,2%` | Khối 6 tiện ích có ý nghĩa thống kê rất cao (**Joint Wald $F = 82{,}63$, $p = 1{,}02 \times 10^{-15}$**). |
| **M2 · Chính 1 km + Kết cấu nhà** *(ưu tiên)* | **`7.295`** | **`0,6501`** | **`0,6485`** | **`0,6459`** | `32,2%` | Bổ sung `so_tang` & `so_phong_ngu` (kèm biến chỉ báo thiếu) nâng $R^2$ lên **`65,0%`** (**Joint Wald $F = 75{,}82$, $p = 2{,}60 \times 10^{-14}$**). |
| **M7 / M8 · Kịch bản `Lower` / `Upper`** | `7.295` | `0,6074 / 0,6074` | `0,6058 / 0,6057` | `0,6036 / 0,6034` | `31,4% / 31,6%` | Độ phù hợp ổn định bất chấp bán kính bất định $e_1 = 223\text{ m}, e_2 = 273\text{ m}$. |
| **M9 / M10 · Riêng Mặt tiền / Hẻm (+ kết cấu)** | `3.322 / 3.973` | `0,6013 / 0,5917` | `0,5973 / 0,5884` | `0,5882 / 0,5846` | `32,8% / 30,0%` | Lộ ra sự khác biệt sâu sắc giữa động cơ mua để **kinh doanh** vs **để ở**. |

**Kết luận trung thực về cấu trúc định giá:** Tại TP.HCM, **vị trí vĩ mô (Quận, khoảng cách CBD Quận 1), loại hình (Mặt tiền vs Hẻm), diện tích và kết cấu nhà** là các yếu tố chi phối chính (`~65%` phương sai log đơn giá). Tiện ích đô thị lân cận không thay thế vị trí, nhưng tạo ra **tác động biên ròng có ý nghĩa thống kê rõ ràng (`-5,7%` đến `+4,2%`)** sau khi đã kiểm soát tất cả các yếu tố trên.

---

## 2. Phát hiện cốt lõi: Nghịch lý Simpson & Tác động ròng của 6 nhóm tiện ích

### 2.1. Nghịch lý Simpson (Kiểm định phi tham số → Hồi quy đa biến)
Theo [10_stat_tests_amenity_proximity.csv](tables/10_stat_tests_amenity_proximity.csv) và [08_simpsons_paradox_raw_vs_adjusted.png](figures/08_simpsons_paradox_raw_vs_adjusted.png):
- Khi nhìn dữ liệu **thô toàn TP.HCM**, cả 6 nhóm tiện ích đều có tương quan dương rất mạnh với giá (`Spearman ρ = +0,13` đến `+0,49`, $p \approx 0$) do tiện ích tập trung dày ở các quận trung tâm đắt đỏ.
- Sau khi loại trừ trung bình từng nhóm **Quận × Loại hình**, tương quan Spearman lập tức co mạnh về quanh `0` (`-0,015` đến `+0,106`), và khi đưa vào hồi quy đa biến kiểm soát đồng thời **Quận + Khoảng cách CBD + Loại hình + Diện tích + Kết cấu nhà (Model 2)**, **Y tế (`healthcare`) và Chợ/Siêu thị (`market`) đảo hẳn sang âm có ý nghĩa thống kê** ([12_hedonic_coefficients_main.csv](tables/12_hedonic_coefficients_main.csv), [09_hedonic_forest_plot_main.png](figures/09_hedonic_forest_plot_main.png)):

| Nhóm tiện ích (bán kính `1.000 m`) | $\beta$ (Model 2) | % thay đổi đơn giá khi `(1 + count)` tăng gấp đôi *(KTC 95% HC3)* | $p$ (HC3) | $p$ (Cluster Phường) | VIF | Đánh giá độ bền qua 5 cấu hình (`Lower/Pin/Upper/Strict/Struct`) |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| **Trường dạy nghề** (`vocational`) | `+0,0593` | **`+4,20%`** *(+1,64% → +6,82%)* | `0,0012` | `0,0994` | `1,15` | **Khá bền (+)** *(đồng dấu cả 5, nhạy ở ngưỡng `Upper` $p = 0,075$; mẫu OSM thưa `38` điểm)* |
| **Văn hóa – Du lịch** (`culture_tourism`) | `+0,0556` | **`+3,93%`** *(+1,64% → +6,27%)* | `0,0007` | `0,0523` | `2,50` | **Bền vững cao (+)** *(vững cả 5 cấu hình 1 km và đạt luôn ở `500 m`: $\beta = +0,0699, p = 0,0026$)* |
| **Trường học** (`school`) | `+0,0455` | **`+3,20%`** *(+0,74% → +5,73%)* | `0,0106` | `0,1442` | `3,05` | **Khá bền (+)** *(đồng dấu cả 5, nhạy ở ngưỡng `Lower` $p = 0,125$ & không rõ ở `500 m`)* |
| **Công viên** (`park`) | `+0,0447` | **`+3,15%`** *(+1,30% → +5,02%)* | `0,0008` | `0,0245` | `1,48` | **Bền vững cao (+)** *(vững cả khi cluster Phường và đạt luôn ở `500 m`: $\beta = +0,0637, p = 0,0005$)* |
| **Chợ / Siêu thị** (`market`) | `-0,0396` | **`-2,71%`** *(-4,73% → -0,65%)* | `0,0102` | `0,1654` | `2,24` | **Bền vững cao (-)** *(theo HC3 cả 5 cấu hình & `500 m`: $\beta = -0,0273, p = 0,034$; giảm ý nghĩa khi cluster Phường)* |
| **Y tế — BV + TYT** (`healthcare`) | `-0,0841` | **`-5,66%`** *(-7,30% → -3,99%)* | `<0,0001` | `0,0004` | `2,36` | **Bền vững cao (-)** *(tín hiệu mạnh và vững nhất: $p < 0,0004$ cả khi cluster theo Phường)* |

### 2.2. Khác biệt sâu sắc giữa Nhà mặt tiền và Nhà hẻm (Heterogeneity)
Phân tích tách riêng `Nhà mặt tiền` (`n = 3.322`) và `Nhà hẻm` (`n = 3.973`) trong [14_hedonic_frontage_vs_alley.csv](tables/14_hedonic_frontage_vs_alley.csv) và [10_hedonic_frontage_vs_alley.png](figures/10_hedonic_frontage_vs_alley.png) cho thấy rõ sự phân hóa hành vi người mua:

- **Y tế (`healthcare`):** Âm mạnh và có ý nghĩa cao ở **cả hai phân khúc** (Mặt tiền **`-5,17%`**, $p = 0,0004$; Hẻm **`-5,66%`**, $p < 0,0001$) — phản ánh ngoại tác kẹt xe, tiếng còi cứu thương và tâm lý tránh ở cận kề cụm bệnh viện/cơ sở y tế.
- **Trường học (`school`):** Dương rất rõ ở **Nhà hẻm (`+5,08%`, $p = 0,0007$)** nhưng gần như bằng `0` ở **Nhà mặt tiền (`+0,78%`, $p = 0,72$)** → Nhu cầu gần trường học tập trung ở hộ gia đình mua nhà hẻm **để ở**.
- **Chợ / Siêu thị (`market`):** Âm có ý nghĩa ở **Nhà hẻm (`-2,73%`, $p = 0,0359$)** do ngoại tác ồn ào, kẹt xe, mùi chợ, nhưng **trung tính ở Nhà mặt tiền (`-0,52%`, $p = 0,77$)** vì lưu lượng khách kinh doanh bù trừ cho bất tiện.
- **Công viên (`park`):** Dương mạnh ở **Nhà mặt tiền (`+4,47%`, $p = 0,0034$)** (hưởng trực tiếp không gian thoáng/tầm nhìn trục công viên), còn ở **Nhà hẻm (`+0,38%`, $p = 0,74$)** không rõ rệt.
- **Văn hóa – Du lịch (`culture_tourism`):** Dương rõ ở **Nhà hẻm (`+4,91%`, $p = 0,0014$)** và dương nhẹ không đạt ngưỡng 5% ở Mặt tiền (`+1,92%`, $p = 0,27$), phản ánh chất lượng vi vị trí tại các khu dân cư lõi văn hóa/lịch sử của từng quận.
- **Trường dạy nghề (`vocational`):** Dương mạnh ở **Nhà mặt tiền (`+7,14%`, $p = 0,0003$)** nhưng bằng `0` ở **Nhà hẻm (`-0,10%`, $p = 0,95$)** — cần diễn giải thận trọng vì số điểm OSM nhóm này chỉ có `38` cơ sở, thường nằm trên các trục đường lớn nội đô.

---

## 3. Kế hoạch nạp dữ liệu vào Power BI & Trình bày GitHub Pages (`github.io`)

### 3.1. Mô hình dữ liệu cho Power BI (tối ưu hiệu năng, không lỗi nhân bản)
Nạp trực tiếp **4 nhóm bảng phẳng gọn nhẹ** (tuyệt đối không kéo view 6,85 triệu dòng):
1. `src/analysis/.processed/powerbi_properties_10661.csv` (`10.661 × 57` cột — **1 dòng/`property_id`**, đã đủ 6 nhóm tiện ích cho KPI Trung vị giá, bản đồ BĐS, bộ lọc 22 quận / loại hình / bật-tắt 3 màng lọc không gian).
2. `src/analysis/.processed/powerbi_amenities_2861.csv` (`2.861 × 11` cột — bản đồ tiện ích kèm cột `nhom_chuc_nang` & `ten_nhom_chuc_nang` khớp 1-1 với 6 nhóm chức năng).
3. `src/analysis/.processed/powerbi_hedonic_predictions_7295.csv` (`7.295` dòng — giá chào thực tế vs giá ước tính Hedonic theo Duan's smearing factor `1,1433` & `% chênh lệch`, kèm mật độ 6 nhóm tiện ích 1 km).
4. Các bảng kết quả sạch từ `reports/tables/` (`12_hedonic_coefficients_main.csv`, `13_hedonic_sensitivity_scenarios.csv`, `14_hedonic_frontage_vs_alley.csv`) để vẽ trang **Tác động ròng Hedonic (6 nhóm) & So sánh Mặt tiền vs Hẻm**.

### 3.2. Mạch kể chuyện cho trang trình bày `github.io`
1. **Trang/Mục 1 — Bức tranh thị trường TP.HCM:** Quy mô `10.661` tin × `2.861` tiện ích (chuẩn hóa về 6 nhóm chức năng), chênh lệch giá 23× giữa 22 địa bàn, 3 loại hình.
2. **Trang/Mục 2 — Đảm bảo chất lượng dữ liệu không gian:** Lọc 3 màng cứng Attic `2024-12-01` phát hiện `27,5%` lỗi ghim (`272` tin nhảy sai quận do trùng tên đường) và cơ chế 3 kịch bản `[Lower, Pin, Upper]`.
3. **Trang/Mục 3 — Nghịch lý Simpson & Kết quả Hedonic Pricing (6 nhóm):** So sánh tương quan thô vs tác động ròng (Văn hóa – Du lịch `+3,9%`, Công viên `+3,2%`, Trường học `+3,2%`, Trường dạy nghề `+4,2%` vs Chợ `-2,7%`, Y tế `-5,7%`) và phân hóa **Nhà mặt tiền vs Nhà hẻm**.
4. **Trang/Mục 4 — Khám phá tương tác trên Power BI:** Nhúng ảnh/liên kết Dashboard Power BI & ghi chú giới hạn phương pháp (giá chào vs giao dịch, Haversine, độ phủ OSM 5 huyện).
