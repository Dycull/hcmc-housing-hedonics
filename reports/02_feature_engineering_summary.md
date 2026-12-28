# Báo cáo Feature Engineering & Lọc Không Gian 3 Màng Cứng (Bước 2)

- **Nhánh Git:** `da/feature-engineering`
- **Nguồn dữ liệu:** Neon PostgreSQL (`read_only=True`, truy vấn [03_feature_mart_10661.sql](../src/analysis/sql/03_feature_mart_10661.sql)) kết hợp bản đồ lịch sử **Attic OSM `2024-12-01`** (`22` Quận/Huyện, `273` Phường/Xã) và mạng lưới **`66.826` đường có tên OSM** qua biến môi trường cục bộ `OSM_SNAPSHOT_DIR` ([spatial_filter.py](../src/analysis/utils/spatial_filter.py)).
- **Notebook tái lập:** [02_feature_engineering.ipynb](../src/analysis/notebooks/02_feature_engineering.ipynb)
- **Cam kết phạm vi:** Giữ nguyên 100% bảng gốc của DE; mọi bước lọc thực hiện phi phá hủy bằng hệ thống cờ (`flag`) trên bảng đặc trưng phẳng đúng **`10.661` dòng (1 dòng / `property_id`) × `169` cột** (bao gồm cả 8 loại gốc lẫn **6 nhóm chức năng chuẩn hóa**: `school`, `market`, `park`, `healthcare` = `hospital + health_station`, `culture_tourism` = `tourism_heritage + cultural_center`, `vocational`).

---

## 1. Kết quả áp dụng 3 màng lọc không gian trên 10.661 tin

| Trạng thái không gian (`spatial_status`) | Số tin | Tỷ trọng | Ý nghĩa |
| --- | ---: | ---: | --- |
| **`pass_all_3_filters`** | **`7.413`** | **`69,53%`** | Đạt đồng thời Màng 1 (`d(Pin, Polyline)`), Màng 2 (`Point-in-Polygon` Phường/Quận + `50 m`) và Màng 3 (không trùng ghim khác địa chỉ, `max_dec > 4`). |
| **`unmatched_street_pass_f2_f3`** | `318` | `2,98%` | Đạt ranh giới Phường/Quận và Màng 3, nhưng tên đường/KDC chưa có trên OSM (tập trung ở Q.12 `68`, Hóc Môn `43`). Giữ riêng để kiểm tra độ nhạy. |
| **`fail_hard_filter`** | **`2.930`** | **`27,48%`** | Vi phạm ít nhất một màng lọc cứng (xem chi tiết [07_spatial_fail_reasons_breakdown.csv](tables/07_spatial_fail_reasons_breakdown.csv)). |

### Chi tiết các lỗi ghim nghiêm trọng đã bắt được
- **Rơi ngoài ranh giới Phường/Quận khai báo (Màng 2):** `1.473` tin (`1.438` `fail_ward_polygon` + `35` `fail_district_polygon`), trong đó **`272` tin (`2,55%`) có ghim GPS rơi hẳn sang một Quận/Huyện khác**.
  - **Phát hiện nguyên nhân gốc (Geocoder trùng tên đường liên quận):** Nhiều địa chỉ bị hệ thống định vị chấm nhầm sang con đường cùng tên ở quận khác — VD: `4-6 Phó Đức Chính, Bình Thạnh` chấm sang `Quận 1` (`NMT_1336`, `NMT_2310`); `65/6B Nguyễn Đình Chiểu, Phú Nhuận` chấm sang `Quận 3` (`NH_0190`); `165/76-78 Nguyễn Thái Bình, Q.1` chấm sang `Tân Bình` (`NH_0339`); `5A Trường Sơn, Q.10` chấm sang `Tân Bình` (`NH_0472`); `25/17/8 Cửu Long, Tân Bình` chấm sang `Quận 10` (`NH_0303`).
- **Lệch quá ngưỡng đường gấp khúc OSM (Màng 1):** `949` tin (`> 80 m` mặt tiền, `> 250 m` hẻm ≤ 1 xẹt / chung cư, `> 400 m` hẻm ≥ 2 xẹt).
- **Trùng khít tọa độ với tin khác địa chỉ (Màng 3a):** `1.215` tin *(tách bạch với `214` tin trùng tọa độ cùng địa chỉ như các căn cùng tòa nhà/khoảng số)*.
- **Làm tròn tọa độ thô `max_dec <= 4` (Màng 3b):** `98` tin.
- Danh sách **`338` tin** có bằng chứng lỗi rõ ràng (`272` sai quận GPS + `1` ca `NH_2925 = 127` tầng + `64` tin nghi lẫn DT đất/sàn) đã xuất riêng tại [08_de_feedback_anomalies_and_pin_mismatches.csv](tables/08_de_feedback_anomalies_and_pin_mismatches.csv) để trao đổi với DE.

---

## 2. Kiểm tra thiên lệch chọn mẫu (Selection Bias) & 3 kịch bản độ nhạy

- **Theo 22 địa bàn** ([05_spatial_filter_summary_by_district.csv](tables/05_spatial_filter_summary_by_district.csv), [06_spatial_filter_pass_rates.png](figures/06_spatial_filter_pass_rates.png)):
  - Các quận nội thành có tỷ lệ đạt cao (`72% – 82%`: Quận 3 `81,5%`, Quận 1 `76,3%`, Phú Nhuận `75,8%`, Bình Thạnh `74,3%`, Quận 5 `74,2%`, Tân Bình `73,9%`).
  - Trong từng quận nội thành, trung vị đơn giá của nhóm Đạt so với Toàn tập chỉ lệch nhẹ **`0% – 5%`** (Bình Thạnh `+0,6%`, Phú Nhuận `+0,8%`, Tân Phú `0,0%`, Gò Vấp `+2,8%`), cho thấy lọc không gian **không làm méo mặt bằng giá bên trong từng quận**.
- **Theo loại hình** ([06_spatial_filter_summary_by_type.csv](tables/06_spatial_filter_summary_by_type.csv), [07_spatial_selection_bias_check.png](figures/07_spatial_selection_bias_check.png)):
  - `Nhà mặt tiền`: **`71,4%`** đạt (`3.364/4.709`); `Nhà hẻm`: **`69,5%`** đạt (`3.991/5.743`).
  - `Nhà chung cư`: chỉ **`27,8%`** đạt (`58/209`) do nhiều căn hộ dùng chung tọa độ tòa nhà hoặc ghi địa chỉ phức hợp — càng củng cố quyết định tách riêng nhà đất cho mô hình Hedonic chính.
- **Độ nhạy 3 kịch bản `[Count_Lower, Count_Pin, Count_Upper]` ở bán kính `1.000 m`** ($e_1 = 223\text{ m}, e_2 = 273\text{ m}$) trên **6 nhóm chức năng**:
  - Trên tập cốt lõi, **`98,8%`** tin đổi số đếm `school`, **`96,9%`** đổi `market`, **`74,0%`** đổi `healthcare`, **`72,4%`** đổi `park`, **`55,3%`** đổi `culture_tourism` và **`32,8%`** đổi `vocational` giữa `R - e` và `R + e`. Việc chạy mô hình trên cả 3 kịch bản ở Bước 3 sẽ chứng minh hệ số nào thật sự bền vững trước sai số trượt dọc còn sót.

---

## 3. Các tập mẫu chuẩn & Đầu ra cục bộ cho Hedonic và Power BI

| Tập mẫu (cờ trong bảng phẳng) | Số tin | Trung vị `tien_m2` | Mục đích sử dụng ở Bước 3 |
| --- | ---: | ---: | --- |
| Toàn tập bảng phẳng (`10.661` dòng) | `10.661` | `172,58` | Tầng dữ liệu gốc cho Power BI (người dùng có thể bật/tắt bộ lọc chất lượng). |
| `in_hedonic_all_landed_unfiltered` | `10.371` | `175,30` | Đối chứng **trước lọc không gian** (đo mức độ cải thiện $R^2$ và giảm nhiễu suy giảm hệ số). |
| **`in_hedonic_core_landed`** *(chính)* | **`7.295`** | **`183,21`** | **Tập chính mô hình Hedonic:** Nhà mặt tiền + Nhà hẻm đạt cả 3 màng lọc không gian, đã khử 13 dòng trùng 10 cột & 64 tin lẫn DT đất/sàn. |
| `in_hedonic_urban17_strict` | `6.978` | `186,16` | **Kiểm tra độ nhạy chặt:** Loại thêm 5 huyện ngoại thành độ phủ OSM thấp, 88 BĐS thương mại (> 30 phòng ngủ) và ngoại lai giá P1–P99. |

### Tệp đầu ra cục bộ (`src/analysis/.processed/` — đã được `.gitignore` chặn)
- `hcmc_hedonic_features_10661.parquet` (`3,67 MB`, `10.661 × 169` cột): Đầu vào trực tiếp cho Bước 3 (`03_statistical_tests.ipynb` và `04_hedonic_modeling.ipynb`).
- `powerbi_properties_10661.csv` (`5,86 MB`, `10.661 × 57` cột, UTF-8-SIG): Nạp thẳng vào **Power BI** (1 dòng/`property_id`, không nhân bản giá, có đủ 6 nhóm tiện ích).
- `powerbi_amenities_2861.csv` (`0,40 MB`, `2.861 × 11` cột, UTF-8-SIG): Bảng địa điểm tiện ích cho bản đồ Power BI (kèm cột ánh xạ `nhom_chuc_nang` & `ten_nhom_chuc_nang` theo đúng 6 nhóm chức năng).
