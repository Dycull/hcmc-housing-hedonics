# Hướng dẫn Thiết lập Chi tiết Dashboard Power BI V2 (Mô hình Quan hệ 5 Bảng + Thư viện DAX + Bố cục 4 Trang)

> **Đồng bộ 100%** với mô hình chốt chính thức **`M_Hybrid_HCMC_Main`** (6 nhóm tiện ích chuẩn Wald & khí hậu TP.HCM, tập sạch `n = 7.114`, Duan's smearing `1,1401`) và báo cáo [FINAL_REPORT_HYBRID_HEDONIC_HCMC.md](FINAL_REPORT_HYBRID_HEDONIC_HCMC.md).

---

## 1. Chuẩn bị & Nạp đúng 5 Bảng CSV vào Power BI Desktop

Mở **Power BI Desktop** → **Get Data → Text/CSV** → Chọn **File Origin: `65001: Unicode (UTF-8)`** (để hiển thị chuẩn dấu tiếng Việt) và nạp lần lượt 5 bảng sau (đặt lại tên bảng gọn đẹp trong Power Query):

| Tên bảng trong Power BI | Đường dẫn tệp nguồn trong dự án | Số dòng × Cột | Vai trò trong mô hình |
| --- | --- | ---: | --- |
| **`Fact_Properties`** | `src/analysis/.processed/powerbi_properties_v2_10661.csv` | `10.661 × 76` | Bảng sự kiện chính (**1 dòng / `property_id`** — tuyệt đối không nhân bản đơn giá). |
| **`Fact_Predictions`** | `src/analysis/.processed/powerbi_hedonic_predictions_v2_7114.csv` | `7.114 × 23` | Giá chào thực tế vs Giá ước tính `M_Hybrid_HCMC_Main` & `% chênh lệch giá chào`. |
| **`Dim_District`** | `reports/tables/23_final_district_summary_v2.csv` | `22 × 18` | Bảng chiều 22 Quận/Huyện (khóa nối trung tâm) kèm KPI tổng hợp sẵn theo quận. |
| **`Dim_Amenities`** | `src/analysis/.processed/powerbi_amenities_v2_2861.csv` | `2.861 × 11` | Lớp bản đồ tiện ích OSM (đã chuẩn hóa cột `quan_huyen` & `ten_nhom_chuc_nang` khớp 6 nhóm chuẩn Wald). |
| **`Tbl_Hedonic_Insights`** *(nhóm bảng phân tích)* | Nạp thêm 2 bảng gọn (để độc lập, không cần nối quan hệ):<br>• `Tbl_Simpson`: `reports/tables/22_final_simpsons_paradox_hybrid_v2.csv` (`6` dòng)<br>• `Tbl_Nonlinear`: `reports/tables/24_final_nonlinear_distance_curves.csv` (`24` dòng) | `6` / `24` | Nguồn dữ liệu sạch để vẽ biểu đồ Nghịch lý Simpson, Mặt tiền vs Hẻm & Đường cong phi tuyến ở Trang 3. |

### Kiểm tra kiểu dữ liệu (Data Types) trong Power Query trước khi nhấn *Close & Apply*
1. **Định dạng số thập phân:** Đảm bảo Power BI nhận dấu chấm `.` làm dấu thập phân (Locale: `English (United States)` nếu máy Windows đang để định dạng Việt Nam dấu phẩy `,`).
2. **Định dạng Địa lý (Data Category) trong Model View** để bản đồ Azure Map / Map vẽ đúng ngay lập tức:
   - `Fact_Properties[vi_do_clean]` & `Fact_Predictions[vi_do_clean]` & `Dim_Amenities[Vi_do]` → **Latitude** *(Summarization: Don't summarize)*.
   - `Fact_Properties[kinh_do_clean]` & `Fact_Predictions[kinh_do_clean]` & `Dim_Amenities[Kinh_do]` → **Longitude** *(Summarization: Don't summarize)*.
3. **Cột Boolean / Flag:** Đảm bảo `in_hedonic_core_v2`, `in_hedonic_core_landed`, `in_hedonic_urban17_strict_v2`, `coord_reanchored`, `mc_dual_carriageway`, `mc_parity_resolved` có kiểu **True/False**; `has_park_w400` có kiểu **Whole Number (`0`/`1`)**.

---

## 2. Mô hình Quan hệ 5 Bảng (Star Schema — Chống lỗi nhân bản giá 100%)

Vào **Model View** trong Power BI Desktop, tắt **Auto-detect relationships** rồi tự kéo đúng **3 đường quan hệ** sau:

```mermaid
erDiagram
    Dim_District ||--o{ Fact_Properties : "quan_huyen (1:* Single)"
    Dim_District ||--o{ Dim_Amenities : "quan_huyen (1:* Single)"
    Fact_Properties ||--o| Fact_Predictions : "property_id (1:1 Both)"
```

| Bảng nguồn (One / Left) | Bảng đích (Many / Right) | Cột khóa nối | Cardinality | Cross-filter direction | Giải thích thiết kế |
| --- | --- | --- | --- | --- | --- |
| **`Dim_District`** | **`Fact_Properties`** | `quan_huyen` → `quan_huyen` | `1 : *` | **Single** (`Dim_District` lọc `Fact_Properties`) | Slicer Quận/Huyện luôn kéo từ `Dim_District[quan_huyen]` để đồng bộ cả BĐS lẫn Tiện ích. |
| **`Dim_District`** | **`Dim_Amenities`** | `quan_huyen` → `quan_huyen` | `1 : *` | **Single** (`Dim_District` lọc `Dim_Amenities`) | **KHÔNG bao giờ nối trực tiếp `Fact_Properties` với `Dim_Amenities`** để tránh tích Đề-các nhân bản giá BĐS! *(Lưu ý: `313/2.861` tiện ích ở vùng đệm giáp ranh ngoài 22 quận có `quan_huyen = Blank` — hoàn toàn bình thường).* |
| **`Fact_Properties`** | **`Fact_Predictions`** | `property_id` → `property_id` | `1 : 1` | **Both** *(hoặc Single từ `Fact_Properties`)* | Mỗi tin sạch `in_hedonic_core_v2 = TRUE` có đúng 1 dòng dự báo giá ở `Fact_Predictions`. |
| **`Tbl_Simpson`** & **`Tbl_Nonlinear`** | *(Độc lập)* | *(Không nối)* | — | — | Bảng kết quả hồi quy toàn cục, đứng độc lập để không bị bộ lọc cấp quận làm sai lệch hệ số mô hình. |

---

## 3. Thư viện Công thức DAX Chuẩn (Tạo bảng `_Measures`)

Tạo một bảng rỗng **Enter Data → đặt tên `_Measures`**, rồi copy-paste nguyên văn các Measure dưới đây (chia theo 4 nhóm hiển thị):

### Nhóm A — KPI Quy mô & Mặt bằng Giá (dùng cho Trang 1 & Trang 2)
```dax
// 1. Tổng số tin rao trong bối cảnh lọc hiện tại
Tong Tin Rao = COUNTROWS(Fact_Properties)

// 2. Số căn đạt chuẩn lõi V2 (mặc định toàn TP.HCM = 7.114)
So Can Core V2 =
CALCULATE(
    COUNTROWS(Fact_Properties),
    Fact_Properties[in_hedonic_core_v2] = TRUE()
)

// 3. Tỷ lệ giữ mẫu V2 so với lõi V1 (7.295)
Ty Le Giu Mau V2 vs V1 =
VAR nV1 = CALCULATE(COUNTROWS(Fact_Properties), Fact_Properties[in_hedonic_core_landed] = TRUE())
RETURN DIVIDE([So Can Core V2], nV1)

// 4. Đơn giá trung vị thực tế trên tập sạch V2 (triệu/m²) — LUÔN dùng MEDIAN, không dùng AVERAGE
Gia Trung Vi V2 =
CALCULATE(
    MEDIAN(Fact_Properties[tien_m2]),
    Fact_Properties[in_hedonic_core_v2] = TRUE()
)

// 5. Đơn giá trung vị Nhà mặt tiền & Nhà hẻm + Tỷ số chênh lệch
Gia Trung Vi Mat Tien =
CALCULATE(
    MEDIAN(Fact_Properties[tien_m2]),
    Fact_Properties[in_hedonic_core_v2] = TRUE(),
    Fact_Properties[loai_hinh] = "Nhà mặt tiền"
)

Gia Trung Vi Nha Hem =
CALCULATE(
    MEDIAN(Fact_Properties[tien_m2]),
    Fact_Properties[in_hedonic_core_v2] = TRUE(),
    Fact_Properties[loai_hinh] = "Nhà hẻm"
)

Ty So Gia Mat Tien vs Hem =
DIVIDE([Gia Trung Vi Mat Tien], [Gia Trung Vi Nha Hem])
```

### Nhóm B — Hạ tầng Giao thông & Tiện ích 6 Nhóm Chuẩn Wald (Trang 1 & Trang 2)
```dax
// 6. Thời gian & Tốc độ trung vị về CBD Quận 1 (tập sạch V2)
TG Ve CBD Trung Vi (phut) =
CALCULATE(
    MEDIAN(Fact_Properties[time_cbd_roundtrip_min]),
    Fact_Properties[in_hedonic_core_v2] = TRUE()
)

Toc Do Tuyen CBD Trung Vi (kmh) =
CALCULATE(
    MEDIAN(Fact_Properties[mc_speed_cbd_kmh]),
    Fact_Properties[in_hedonic_core_v2] = TRUE()
)

He So Duong Vong CBD =
CALCULATE(
    MEDIAN(Fact_Properties[net_cbd_circuity]),
    Fact_Properties[in_hedonic_core_v2] = TRUE()
)

Bat Doi Xung 1 Chieu CBD (m) =
CALCULATE(
    MEDIAN(Fact_Properties[net_cbd_asym_m]),
    Fact_Properties[in_hedonic_core_v2] = TRUE()
)

// 7. % căn nhà có Công viên trong ngưỡng đi bộ nhiệt đới <= 400 m
Ty Le Gan Cong Vien 400m =
CALCULATE(
    AVERAGE(Fact_Properties[has_park_w400]),
    Fact_Properties[in_hedonic_core_v2] = TRUE()
)

// 8. Mật độ tiện ích trung bình (6 nhóm chuẩn Wald)
TB Giao Duc 5p Xe May =
CALCULATE(AVERAGE(Fact_Properties[iso_cnt_education_5min]), Fact_Properties[in_hedonic_core_v2] = TRUE())

TB Cho Truyen Thong 1km =
CALCULATE(AVERAGE(Fact_Properties[net_cnt_traditional_market_1000m]), Fact_Properties[in_hedonic_core_v2] = TRUE())

TB Ban Le Hien Dai 1km =
CALCULATE(AVERAGE(Fact_Properties[net_cnt_modern_retail_1000m]), Fact_Properties[in_hedonic_core_v2] = TRUE())

TB Y Te Chim Bay 1km =
CALCULATE(AVERAGE(Fact_Properties[hav_cnt_healthcare_1000m_clean]), Fact_Properties[in_hedonic_core_v2] = TRUE())

// 9. Tổng số tiện ích OSM trong vùng quận đang chọn
So Diem Tien Ich OSM = COUNTROWS(Dim_Amenities)
```

### Nhóm C — Định giá Hedonic & Sàng lọc Chênh lệch Giá chào (Trang 4)
```dax
// 10. Đơn giá ước tính trung vị từ mô hình chính thức M_Hybrid_HCMC_Main (triệu/m²)
Gia Uoc Tinh Trung Vi = MEDIAN(Fact_Predictions[pred_tien_m2_hybrid_v2])

// 11. Trung vị % chênh lệch (Giá chào thực tế - Giá ước tính) / Giá ước tính
Chenh Lech Gia Chao Trung Vi (%) = MEDIAN(Fact_Predictions[pct_chenh_lech_gia_chao]) / 100

// 12. Sai số tuyệt đối tương đối trung vị (MdAPE)
MdAPE (%) =
MEDIANX(
    Fact_Predictions,
    DIVIDE(
        ABS(Fact_Predictions[tien_m2] - Fact_Predictions[pred_tien_m2_hybrid_v2]),
        Fact_Predictions[tien_m2]
    )
)

// 13. Phân loại nhanh tin chào "Giá tốt" (chào thấp hơn ước tính từ 15% trở lên)
So Can Chao Thap Hon Uoc Tinh 15pct =
CALCULATE(
    COUNTROWS(Fact_Predictions),
    Fact_Predictions[pct_chenh_lech_gia_chao] <= -15
)

// 14. Màu động cho Conditional Formatting cột % chênh lệch (Xanh = rẻ hơn ước tính, Đỏ = đắt hơn)
Mau Chenh Lech Gia =
VAR diff = SELECTEDVALUE(Fact_Predictions[pct_chenh_lech_gia_chao])
RETURN
SWITCH(
    TRUE(),
    diff <= -15, "#0f766e",   // Xanh đậm: chào mềm hơn ước tính >= 15%
    diff >= 20,  "#b91c1c",   // Đỏ đậm: chào cao hơn ước tính >= 20%
    "#475569"                 // Xám: sát mặt bằng định giá
)
```

### Nhóm D — Tiêu đề động & Nhãn định dạng (UX nâng cao)
```dax
Tieu De Dong Trang =
VAR q = SELECTEDVALUE(Dim_District[quan_huyen], "Toàn TP.HCM (22 Quận/Huyện)")
VAR lh = SELECTEDVALUE(Fact_Properties[loai_hinh], "Mặt tiền & Nhà hẻm")
RETURN "Phân tích Giá Nhà đất · " & q & " · " & lh
```

---

## 4. Bố cục Chi tiết 4 Trang Dashboard Power BI V2 (`16:9`, nền `#F8F9FB`)

### Bảng màu thống nhất (Theme JSON gợi ý)
- **Primary (Chính):** `#0B4F8A` · **Tích cực (Dương):** `#0F766E` · **Tiêu cực (Âm):** `#B91C1C` · **Mặt tiền / Nhấn:** `#C2410C` · **Trung tính:** `#64748B`.

---

### Trang 1: Bức tranh Thị trường & Kết nối Hạ tầng TP.HCM
- **Thanh Slicer trên cùng (Horizontal / Dropdown):**
  1. `Dim_District[quan_huyen]` (Quận/Huyện)
  2. `Fact_Properties[loai_hinh]` (Nhà mặt tiền / Nhà hẻm)
  3. `Fact_Properties[dien_tich]` (Between Slider)
  4. `Fact_Properties[has_park_w400]` (Gần công viên ≤ 400 m: 0/1)
- **Hàng 1 — 5 Thẻ KPI (Card New Visual):**
  - `[So Can Core V2]` · `[Gia Trung Vi V2]` · `[Ty So Gia Mat Tien vs Hem]` (`1,62×`) · `[TG Ve CBD Trung Vi (phut)]` · `[Toc Do Tuyen CBD Trung Vi (kmh)]`.
- **Hàng 2 — Trái (55%): Bản đồ Azure Map (hoặc Map)**
  - **Latitude:** `Fact_Properties[vi_do_clean]` · **Longitude:** `Fact_Properties[kinh_do_clean]`
  - **Page Filter:** `Fact_Properties[in_hedonic_core_v2] = TRUE`
  - **Legend / Color:** `Fact_Properties[loai_hinh]` *(hoặc tô màu gradient theo `tien_m2`)* · **Tooltips:** `dia_chi`, `tien_m2`, `dien_tich`, `time_cbd_roundtrip_min`, `mc_speed_cbd_kmh`.
- **Hàng 2 — Phải (45%): Clustered Bar Chart — Xếp hạng 22 Quận/Huyện**
  - **Y-axis:** `Dim_District[quan_huyen]` · **X-axis:** `[Gia Trung Vi Mat Tien]` & `[Gia Trung Vi Nha Hem]` (sắp xếp giảm dần).
- **Hàng 3 (Full width): Scatter Chart — Giá nhà theo Thời gian về CBD Q.1**
  - **Values:** `Dim_District[quan_huyen]` · **X-axis:** `[TG Ve CBD Trung Vi (phut)]` · **Y-axis:** `[Gia Trung Vi V2]` · **Size:** `[So Can Core V2]` · **Color:** `[Toc Do Tuyen CBD Trung Vi (kmh)]`.

---

### Trang 2: Chất lượng Không gian & Mạng lưới `305.873` Đường / Hẻm
- **Hàng 1 — 4 Thẻ KPI:** `[Tong Tin Rao]` (`10.661`) · `[So Can Core V2]` (`7.114`) · `[Ty Le Giu Mau V2 vs V1]` (`97,5%`) · `[He So Duong Vong CBD]` (`1,21×`) / `[Bat Doi Xung 1 Chieu CBD (m)]` (`152 m`).
- **Hàng 2 — Trái (40%): Stacked Bar / Funnel — Cơ cấu chất lượng dữ liệu**
  - **Category:** `Fact_Properties[spatial_status]` · **Values:** `[Tong Tin Rao]` (làm nổi bật 27,5% lỗi ghim đã chặn + 181 ca loại ở Tầng 1).
- **Hàng 2 — Phải (60%): Clustered Bar Chart — Hệ số đường vòng & Bất đối xứng 1 chiều theo 22 Quận**
  - **Y-axis:** `Dim_District[quan_huyen]` · **X-axis:** `[He So Duong Vong CBD]` (đặt Constant Line tại `1,0`) · **Tooltip:** `[Bat Doi Xung 1 Chieu CBD (m)]`, `mc_dual_carriageway`.
- **Hàng 3 — Bản đồ 2 lớp Tiện ích OSM (`Dim_Amenities`)**
  - **Slicer riêng:** `Dim_Amenities[ten_nhom_chuc_nang]` (6 nhóm chuẩn Wald: *Giáo dục, Chợ truyền thống, Bán lẻ hiện đại, Công viên, Y tế, Văn hóa – Du lịch*).
  - **Map:** `Dim_Amenities[Vi_do]`, `Dim_Amenities[Kinh_do]`, **Legend:** `ten_nhom_chuc_nang`, **Tooltip:** `Ten`, `Loai_OSM`, `quan_huyen`.

---

### Trang 3: Nghịch lý Simpson, Đường cong Phi tuyến & Mặt tiền vs Hẻm
*(Tắt Edit Interactions từ Slicer Quận tới 3 biểu đồ dưới vì đây là hệ số hồi quy toàn TP.HCM!)*
- **Hàng 1 — Trái (50%): Clustered Bar Chart — Nghịch lý Simpson (Thô vs Ròng)**
  - Nguồn: `Tbl_Simpson`
  - **Y-axis:** `ten_tieng_viet` · **X-axis:** `hybrid_toan_loi_pct` (Conditional Formatting: xanh `#0F766E` nếu `> 0`, đỏ `#B91C1C` nếu `< 0`, xám nếu `p_hc3 >= 0,05`) · **Tooltip:** `spearman_tho`, `thuoc_do_hybrid`, `hybrid_ci95_lo`, `hybrid_ci95_hi`, `p_ward_cluster`.
- **Hàng 1 — Phải (50%): Clustered Bar Chart — Kiểm định Tương tác Mặt tiền vs Hẻm**
  - Nguồn: `Tbl_Simpson`
  - **Y-axis:** `ten_tieng_viet` · **X-axis:** `hybrid_mat_tien_pct` (cam `#C2410C`) và `hybrid_nha_hem_pct` (xanh lá `#0F766E`) · **Tooltip:** `p_interaction_mt_vs_hem_hc3`, `p_interaction_mt_vs_hem_cluster`.
- **Hàng 2 (Full width): Line Chart — Đường cong Phi tuyến theo Khoảng cách**
  - Nguồn: `Tbl_Nonlinear` + **Slicer** trên `Tbl_Nonlinear[ten_nhom]` (cho phép bấm chọn xem từng đường hoặc so sánh trực diện *Chợ truyền thống* vs *Bán lẻ hiện đại*!).
  - **X-axis:** `vanh_dai` *(Sort by Column: `thu_tu`!)* · **Y-axis:** `pct_effect` · **Legend:** `ten_nhom` · **Constant Line:** `0%`.

---

### Trang 4: Tra cứu Định giá & Sàng lọc Cơ hội (`7.114` căn sạch)
- **Thanh Slicer:** `Dim_District[quan_huyen]`, `Fact_Properties[loai_hinh]`, `Fact_Predictions[pct_chenh_lech_gia_chao]` (Slider từ `-50` đến `+50`), `Fact_Properties[has_park_w400]`.
- **Hàng 1 — 4 Thẻ KPI:** `[Gia Trung Vi V2]` · `[Gia Uoc Tinh Trung Vi]` · `[Chenh Lech Gia Chao Trung Vi (%)]` · `[So Can Chao Thap Hon Uoc Tinh 15pct]`.
- **Hàng 2 — Trái (42%): Scatter Chart — Giá chào thực tế vs Giá ước tính Hybrid**
  - **Values:** `Fact_Predictions[property_id]` · **X-axis:** `pred_tien_m2_hybrid_v2` · **Y-axis:** `tien_m2` (bật thang Log ở cả 2 trục!) · **Legend:** `loai_hinh`.
- **Hàng 2 — Phải (58%): Table Visual — Bảng tra cứu chi tiết từng căn**
  - **Cột hiển thị:** `dia_chi`, `loai_hinh`, `dien_tich`, `tien_m2` (Giá chào), `pred_tien_m2_hybrid_v2` (Giá ước tính), `pct_chenh_lech_gia_chao` *(bật Conditional Formatting Font Color theo Measure `[Mau Chenh Lech Gia]`)*, `time_cbd_roundtrip_min`, `mc_speed_cbd_kmh`, `has_park_w400`, `net_cnt_traditional_market_1000m`.
  - Sắp xếp mặc định theo `pct_chenh_lech_gia_chao` tăng dần để thấy ngay các căn đang chào thấp hơn mức ước tính Hedonic.

---

## 5. Cách kích hoạt trang Web `github.io` trong 30 giây

Trang web trình bày tương tác đã được dựng hoàn chỉnh tại thư mục **`docs/`** (`docs/index.html`, `docs/assets/css/style.css`, `docs/assets/js/app.js`, `docs/assets/data/site_data.js`, `docs/assets/figures/*.png`):
1. Push nhánh có thư mục `docs/` lên GitHub (hoặc merge `da/hedonic-modeling` vào `main`).
2. Vào **GitHub Repository → Settings → Pages**.
3. Mục **Build and deployment → Source:** chọn **Deploy from a branch** → chọn nhánh (`main` hoặc `da/hedonic-modeling`) và thư mục **`/docs`** → nhấn **Save**.
4. Sau ~1 phút, trang web sẽ hoạt động trực tiếp tại `https://<tên-tài-khoản>.github.io/hcmc-housing-hedonics/` (không cần build server, chạy 100% tĩnh).
