# Báo cáo Phát hiện EDA (Bước 1)

- **Nguồn dữ liệu:** Neon PostgreSQL (`bao_da@neondb`, truy vấn chỉ đọc `read_only=True`).
- **Đơn vị quan sát:** Toàn bộ thống kê giá và độ phủ tiện ích được tổng hợp về đúng **1 dòng / `property_id`** (`10.661` tin đại diện) bằng `LEFT JOIN` về `public.properties`, không tính trung bình trên view 6,85 triệu dòng.
- **Notebook tái lập:** [01_eda.ipynb](../src/analysis/notebooks/01_eda.ipynb) · **SQL:** [01_eda_amenity_coverage.sql](../src/analysis/sql/01_eda_amenity_coverage.sql), [02_eda_property_level_snapshot.sql](../src/analysis/sql/02_eda_property_level_snapshot.sql).

---

## 1. Các phát hiện chính

### 1.1. Phân bố giá & chênh lệch theo loại hình
- **Đơn giá rao (`tien_m2`) lệch phải mạnh:** Trung vị `172,58` triệu/m², trung bình `232,43` triệu/m² (độ lệch chuẩn `232,42`; phân vị P1–P99 là `26,4 – 1.210,8` triệu/m²). Khi chuyển sang `ln(tien_m2)`, phân bố cân đối hơn rõ rệt — phù hợp làm biến phụ thuộc cho mô hình Hedonic Pricing (semi-log / log-log).
- **Chênh lệch rất lớn giữa 3 loại hình** ([01_eda_summary_by_type.csv](tables/01_eda_summary_by_type.csv)):
  - **Nhà mặt tiền** (`4.709` tin · `44,2%`): trung vị **`266,67`** triệu/m², diện tích trung vị `120,0 m²`.
  - **Nhà hẻm** (`5.743` tin · `53,9%`): trung vị **`129,45`** triệu/m², diện tích trung vị `86,3 m²`. Đặc biệt, `ln(tien_m2)` của nhà hẻm có **hai đỉnh (bimodal)** tương ứng hai mặt bằng giá nội thành (~200 tr/m²) và mở rộng/ngoại thành (~60 tr/m²).
  - **Nhà chung cư** (`209` tin · `2,0%`): trung vị **`57,02`** triệu/m², diện tích trung vị `69,0 m²`. Quy mô mẫu nhỏ và cơ chế định giá khác nhà đất nên cần kiểm tra riêng ở bước mô hình hóa.

### 1.2. Phân bố không gian theo 22 địa bàn TP.HCM
- Module [cleaning.py](../src/analysis/utils/cleaning.py) ánh xạ thành công **100% (`10.661/10.661`)** địa chỉ `properties.dia_chi` về đúng **22 địa bàn chuẩn** khớp với `amenities.quan_huyen_cu` (gộp `Quận 2`, `Quận 9`, `Quận 9 cũ`, `Thủ Đức` → `TP Thủ Đức`, chuẩn hóa các cách viết tắt `Q. 1`, `Gò Vấp`, `Thị trấn Nhà Bè`...).
- **Chênh lệch đơn giá giữa các địa bàn lên tới ~23 lần** ([02_eda_summary_by_district.csv](tables/02_eda_summary_by_district.csv)): từ **Quận 1** (`459,3` tr/m²), **Quận 3** (`325,0`), **Quận 5** (`319,4`) giảm xuống **Quận 12** (`48,5`), **Huyện Nhà Bè** (`44,8`) và **Huyện Củ Chi** (`20,2`).
- **TP Thủ Đức** có khoảng IQR cực rộng (`80,7 – 356,4` tr/m², trung vị `203,8`) do gộp cả khu vực giá cao (Q.2 cũ) và khu vực giá mềm hơn (Q.9 / Thủ Đức cũ). Ở bước Feature Engineering nên bổ sung biến **khoảng cách tới trung tâm (CBD Quận 1)** hoặc phân khu sâu hơn để kiểm soát sự không đồng nhất bên trong TP Thủ Đức.
- **Lưu ý quy mô mẫu nhỏ ở ngoại thành:** Huyện Cần Giờ chỉ có **4 tin** (100% nhà mặt tiền) khiến trung vị `63,1` tr/m² trông cao hơn cả Bình Tân (`58,1`) và Bình Chánh (`54,9`). Trên Power BI bắt buộc hiển thị số lượng tin (`n`) kèm đơn giá trung vị.

### 1.3. Độ phủ 8 nhóm tiện ích theo bán kính
Theo [03_eda_amenity_coverage.csv](tables/03_eda_amenity_coverage.csv) và [04_amenity_coverage_heatmap.png](figures/04_amenity_coverage_heatmap.png):
- **Nhóm dày đặc** (`school`, `market_supermarket`): `85–90%` nhà đã có ít nhất 1 địa điểm trong `500 m` (trung vị gần nhất `214–260 m`). Do đó biến nhị phân "có trong 500m/1km" gần như không phân biệt được nhà — cần dùng **số lượng (count)** trong `500m`/`1000m` hoặc **khoảng cách gần nhất / vành đai ≤ 200 m**.
- **Nhóm trung bình** (`park`, `hospital`): `28–30%` trong `500 m` và `58–71%` trong `1.000 m` (trung vị `726–810 m`). Rất lý tưởng cho cả biến đếm và ngưỡng `500m` / `1.000m`.
- **Nhóm thưa** (`health_station`, `tourism_heritage`, `vocational_school`, `cultural_center`): trung vị gần nhất > `1.000 m`. Nên tập trung ở ngưỡng `1.000m` / `2.000m` hoặc khoảng cách gần nhất (giữ cờ vắng mặt khi `NULL` > 5 km).

### 1.4. Bằng chứng nhiễu vị trí (Confounding)
Biểu đồ [05_price_vs_amenity_proximity.png](figures/05_price_vs_amenity_proximity.png) cho thấy:
- Nếu nhìn toàn TP.HCM chưa kiểm soát khu vực, nhà cách công viên/bệnh viện `≤ 500 m` đắt gấp **3–4 lần** nhà cách `> 2.000 m`.
- Nhưng khi cố định **cùng loại hình (Nhà hẻm) trong cùng một quận** (Bình Thạnh, Tân Bình, Gò Vấp), đường đơn giá trở nên phẳng hơn nhiều (thậm chí đổi chiều nhẹ ở một số vành đai).
- **Kết luận:** Tuyệt đối không diễn giải biểu đồ EDA đơn biến thành tác động nhân quả của tiện ích. Cần mô hình **Hedonic Pricing** kiểm soát đồng thời địa bàn, loại hình, diện tích và khoảng cách trung tâm.

---

## 2. Vấn đề chất lượng dữ liệu cần lưu ý (DA xử lý & trao đổi với DE)

Chi tiết định lượng nằm tại [04_eda_data_anomalies.csv](tables/04_eda_data_anomalies.csv):

| Hạng mục phát hiện | Quy mô | Ý nghĩa & Hướng xử lý |
| --- | ---: | --- |
| **Target leakage xác nhận 100%** | `10.661` tin | `abs(tien_m2 - tong_gia / dien_tich) <= 0.005` trên mọi dòng → **Tuyệt đối loại `tong_gia`** khỏi biến đầu vào khi dự báo `tien_m2` / `ln(tien_m2)`. |
| **Thiếu `so_phong_ngu`, `so_phong_tam`, `so_tang`** | `26% – 37%` (tới `46,8%` ở nhà mặt tiền) | Nếu dropna toàn bộ sẽ mất gần một nửa dữ liệu nhà mặt tiền. Mô hình chính nên chạy cấu hình không phụ thuộc biến thiếu (loại hình + địa bàn + diện tích + tiện ích), và chạy mô hình mở rộng có thêm phòng/tầng trên tập con hoặc kèm biến chỉ báo missing. |
| **Ngoại lai số tầng: `NH_2925` có `so_tang = 127`** | `1` tin | Lỗi nhập liệu rõ ràng (nhà hẻm Q.1 không thể 127 tầng). Đưa về `NULL` trong pipeline DA và **báo DE kiểm tra**. |
| **Khác nghĩa `so_tang` ở chung cư (`22/209` tin có `so_tang > 1`)** | `22` tin | Đa số chung cư ghi `1` (1 tầng căn hộ), số ít ghi số tầng của tòa nhà (VD: tầng 29, 34). Không gộp chung ý nghĩa `so_tang` giữa chung cư và nhà đất. |
| **Nghi lẫn diện tích đất và diện tích sàn ở cùng địa chỉ khoảng số** | `64` tin | VD: `180-182-184 Nguyễn Trãi, Q.1` hay `122-124 Trần Văn Dư, Tân Bình` có cùng tổng giá nhưng một tin ghi DT đất (`240 m²` → `208 tr/m²`), tin khác ghi DT sàn (`1.319 m²` → `38 tr/m²`). **Báo DE tham khảo** và kiểm tra độ nhạy ở mô hình DA. |
| **BĐS quy mô thương mại (`so_phong_ngu > 30`)** | `88` tin | Khách sạn / CHDV lớn (tới 321 phòng ngủ). Cần kiểm tra độ nhạy tách riêng với nhà ở dân dụng. |
| **Dùng chung tọa độ GPS (`1.429` tin) & trùng 10 cột (`25` tin)** | `13,4%` & `0,23%` | Khớp cảnh báo trong README của DE. Không rút kết luận chính ở ngưỡng quá hẹp `50–100 m`; kiểm tra độ bền mô hình khi loại 13 dòng dư và dùng sai số chuẩn vững (robust / clustered SE). |
| **Tọa độ làm tròn thô (`max_dec <= 4`)** | `98` tin (`0,92%`) | Độ phân giải lưới ~111 m. Ghi nhận ca điển hình: 3 tin khác địa chỉ ở Quận 11 (`NMT_0316`, `NMT_0370`, `NMT_0372`) cùng bị chấm tại `(10.7945, 106.6880)` nằm tận Quận Phú Nhuận (lệch `5,46 km`). Gắn cờ loại ở bước lọc không gian. |
| **Ghim GPS nhảy sai quận `5 – 9 km` (kiểm tra chéo `dia_chi` vs GPS)** | `159` tin nội thành `> 5 km` tâm quận | Phát hiện các ca ghim rơi sang quận khác rõ rệt (VD: `NMT_1314` Q.5 lệch `8,90 km`, `NMT_0337` Q.8 lệch `8,86 km`, `NMT_1089` Q.6 lệch `8,04 km`, `NMT_1909` Bình Thạnh lệch `5,16 km`). Cần áp dụng **3 màng lọc không gian OSM (Attic `2024-12-01` + Polyline đường)** và **3 kịch bản độ nhạy `[Count_Lower, Count_Pin, Count_Upper]`** ở Bước 2 để tránh thiên lệch suy giảm (*attenuation bias*) và **gửi danh sách ca lỗi cho DE tham khảo**. |

---

## 3. Hàm ý trực tiếp cho Power BI & Trang GitHub Pages (`github.io`)

1. **Cho bước Feature Engineering tiếp theo (`da/feature-engineering`):**
   - Tạo 1 bảng đặc trưng phẳng đúng **`10.661` dòng** (1 dòng/`property_id`), đã chuẩn hóa `quan_huyen` (22 địa bàn), `vung_vi_mo`, `kc_den_cbd_q1_m` (khoảng cách Haversine tới trung tâm Q.1), cờ chất lượng dữ liệu (`is_outlier_p1_p99`, `is_suspected_floor_area`, ...), và bộ biến tiện ích hợp lý theo độ phủ vừa phát hiện.
2. **Cho Power BI Dashboard:**
   - Nạp bảng phẳng `10.661` dòng (và bảng `2.861` tiện ích + các bảng kết quả từ `reports/tables/`), **không** kéo trực tiếp view `6,85 triệu` dòng vào mô hình báo cáo để tránh chậm và tránh lỗi nhân bản khi tính KPI giá.
   - Bắt buộc hiển thị **Trung vị (Median)** thay vì Trung bình (Mean) cho `tien_m2` (vì phân bố lệch phải mạnh) và hiển thị kèm **Số lượng tin (`n`)** để tránh hiểu nhầm ở các huyện ngoại thành ít mẫu (như Cần Giờ).
3. **Cho trang trình bày GitHub Pages (`github.io`):**
   - Các biểu đồ từ EDA (đặc biệt là biểu đồ **Confounding** [05_price_vs_amenity_proximity.png](figures/05_price_vs_amenity_proximity.png)) cùng kết quả mô hình Hedonic ở bước sau sẽ tạo nên mạch kể chuyện liền mạch: *Bức tranh thị trường → Vì sao nhìn thô dễ bị nhiễu vị trí → Kết quả mô hình Hedonic → Khám phá tương tác trên Power BI*.
