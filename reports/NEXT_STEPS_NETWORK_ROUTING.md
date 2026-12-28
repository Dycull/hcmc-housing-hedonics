# Ghi chú Kế hoạch Phiên Tiếp Theo: Nâng cấp Khoảng cách Đường đi Thực tế (Hybrid Network Routing)

- **Ngày ghi nhận:** 2026-12-27 (Cập nhật hoàn tất: 2026-12-28)
- **Trạng thái:** **ĐÃ HOÀN TẤT VÒNG 2 (BẢN CHỐT 6 NHÓM CHUẨN WALD & KHÍ HẬU TP.HCM)** — Xem báo cáo tổng hợp chính thức tại [FINAL_REPORT_HYBRID_HEDONIC_HCMC.md](FINAL_REPORT_HYBRID_HEDONIC_HCMC.md) và chi tiết kỹ thuật tại [05_hybrid_network_routing_v2_report.md](05_hybrid_network_routing_v2_report.md). Mô hình chính thức **`M_Hybrid_HCMC_Main`** (`n = 7.114`, giữ `97,52%` mẫu, đủ `305.873` đường/hẻm OSM `2025-01-01`, gộp Giáo dục `5p` xe máy, tách Chợ truyền thống `-10,20%` vs Bán lẻ hiện đại `+0,39%`, Công viên đi bộ `<= 400 m` `+9,62%`, Y tế chim bay `-5,38%`) đạt `R² = 0,6570`, `CV5 R² = 0,6523`, `ΔAIC = -34,6` vs Haversine 6G (`-81,2` vs chưa tách Chợ/ST); bản mở rộng Y tế 3 vành đai **`M_Hybrid_HCMC_3RingHC`** đạt `R² = 0,6589`, `ΔAIC = -70,1`, vượt Haversine 95% ngoài mẫu (`Bootstrap CI [-4,89 ; -0,19] × 10⁻³`). Bước kế tiếp là dựng Dashboard Power BI V2 & trang trình bày `github.io`.

---

## 1. Quyết định phương pháp luận đã chốt

Không giữ thuần **đường chim bay (Haversine)** cho toàn bộ mô hình, nhưng cũng **không** thay đồng loạt bằng mét đường xe máy `1 km` thuần túy. Thay vào đó, chuyển sang **chiến lược kết hợp theo đúng cơ chế không gian** của từng nhóm biến:

| Nhóm biến | Thước đo mục tiêu | Lý do kinh tế & thực nghiệm |
| --- | --- | --- |
| **CBD / Trung tâm việc làm** | **Thời gian di chuyển (phút)** hoặc **Đường thực tế + Tốc độ tuyến (`M2_NetCBD_Speed`)** | Tránh nghịch lý đường 1 chiều lõi Quận 1 nén thang `ln(dist_cbd)`; nắm bắt giá trị kết nối hạ tầng trục đường lớn (đã chứng minh vượt Haversine với $\Delta\text{AIC} = -7{,}1$). |
| **Chợ / Siêu thị (`market`)** | **Đường đi thực tế (xe máy / đi bộ)** | Ngoại tác kẹt xe, giao hàng lan theo mạng đường (đã bắt tín hiệu sắc nét hơn hẳn Haversine: `-4,06%`, $p_{\text{cluster}} = 0{,}0011$). |
| **Trường học (`school`), Công viên (`park`), Văn hóa – Du lịch (`culture_tourism`), Dạy nghề (`vocational`)** | **Vùng đẳng thời xe máy (3–5 phút)** hoặc **Đường đi bộ thực tế (`500 m – 1 km`)** | Phản ánh đúng hành vi đưa đón con đi học, đi dạo và tiếp cận thực tế của cư dân. |
| **Y tế (`healthcare`)** | **Giữ đường chim bay** (có thể kết hợp song song thời gian tiếp cận) | Ngoại tác tiếng còi cứu thương và tâm lý né cụm bệnh viện lan **tỏa tròn**, không phụ thuộc đường 1 chiều. |

---

## 2. Ba nút thắt bắt buộc cần xử lý trước khi thay thế chính thức

1. **Làm sạch & chuẩn hóa tọa độ BĐS sát số nhà:**
   - Hiện tại tập lõi `7.295` căn vẫn còn sai số trượt dọc đường/hẻm `e₁ = 223 m` (mặt tiền) và `e₂ = 273 m` (hẻm), gây rủi ro *edge-snapping* nhầm làn 1 chiều hoặc bên kia con lươn ở cự ly `< 1 km`.
   - *Hướng làm:* Đối chiếu / re-geocode theo số nhà (từ `osm_housenumbers_urban.json` trong `OSM_SNAPSHOT_DIR` hoặc dịch vụ geocoding chuẩn VN) để siết sai số tọa độ trước khi snap lên đồ thị đường.
2. **Bổ sung đầy đủ mạng lưới hẻm nhỏ không tên TP.HCM:**
   - Snapshot cục bộ hiện tại (`72.741` ways) còn thiếu `~145.812` nhánh `residential` / `living_street` không tên (hẻm thông, hẻm cụt), làm hệ số đường vòng ở bán kính `1 km` bị phồng (`1,5–1,6×`) và làm co hẹp `-54%` đến `-67%` số tiện ích đếm được.
   - *Hướng làm:* Tải file `.osm.pbf` TP.HCM đầy đủ (hoặc trích xuất từ Geofabrik Vietnam `.osm.pbf` cắt theo bbox TP.HCM) để nạp toàn bộ đường + hẻm vào pipeline định tuyến (chạy tiếp trên `scipy.sparse.csgraph.dijkstra` hoặc dùng **Valhalla / OSRM** với profile `motorcycle` & `foot`).
3. **Chạy lại vòng đối chứng & cập nhật Feature Mart + Power BI:**
   - Sau khi có tọa độ chuẩn số nhà và mạng hẻm đầy đủ, chạy lại đối chứng toàn bộ mô hình Hedonic (so sánh Haversine vs Hybrid mới bằng 5-Fold CV, Paired Bootstrap 95% CI, HC3 & Ward-Clustered SE).
   - Cập nhật bảng đặc trưng cuối cùng cho mô hình chính, Power BI và trang báo cáo.

---

## 3. Tài nguyên hiện có để kế thừa ngay ở phiên sau

- **Code định tuyến (đã có oneway, con lươn, vòng xoay, phà, turn restrictions, street-aware snapping):**
  - `src/analysis/utils/network_routing.py`
  - `src/analysis/utils/network_hedonic_benchmark.py`
- **Báo cáo & Notebook đối chứng vòng 1:**
  - `reports/04_network_vs_haversine_report.md`
  - `src/analysis/notebooks/05_network_distance_comparison.ipynb`
- **Bảng & Biểu đồ vòng 1:**
  - `reports/tables/15_network_vs_haversine_circuity.csv`
  - `reports/tables/16_hedonic_haversine_vs_network_models.csv`
  - `reports/tables/17_hedonic_haversine_vs_network_coefficients.csv`
  - `reports/figures/12_network_circuity_and_oneway_asymmetry.png`
  - `reports/figures/13_hedonic_haversine_vs_network_comparison.png`
- **Lưu ý quy tắc dự án:** Giữ nguyên các file của DE (`src/code_crawl/`, `src/sql/`, `data/`) và chỉ đọc Neon PostgreSQL (`read_only=True`).
