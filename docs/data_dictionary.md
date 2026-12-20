# Data dictionary

Một dòng ứng với một tin rao đã qua lọc. Tên cột giữ nguyên để tương thích với bảng phân tích hiện có. File CSV dùng UTF-8, có thể có BOM.

## 1. Bảng gọn và bảng có mã

| Cột | Kiểu logic | Ý nghĩa |
| --- | --- | --- |
| `Ma_BDS` | string | Mã nội bộ theo phiên. NMT là nhà mặt tiền, NH là nhà hẻm, NCC là nhà chung cư. |
| `Dia_chi` | string | Địa chỉ chuẩn hóa. Audit đọc đơn vị hành chính ngay trước thành phố. |
| `Vi_do`, `Kinh_do` | float | Vĩ độ và kinh độ theo độ thập phân. Đảo thứ tự từ GeoJSON `[lon, lat]`. |
| `Tong_gia (trieu)` | float | Giá rao bằng đồng chia cho một triệu. Dùng đối chiếu đơn vị. |
| `Tien_m2 (trieu/m2)` | float | **Target**. Tổng giá tính bằng triệu đồng chia cho diện tích, làm tròn hai chữ số. |
| `Loại hình` | category | Nhà mặt tiền, nhà hẻm hoặc nhà chung cư. |
| `Số phòng ngủ`, `Số phòng tắm` | numeric, nullable | Số phòng theo tin. Thiếu có thể do người đăng bỏ trống. |
| `Số tầng` | numeric, nullable | Crawler gán 1 cho căn hộ nếu nguồn thiếu số tầng. Cần lưu ý khi diễn giải. |
| `Diện tích` | float | m². Ưu tiên `pArea`, sau đó `pLandArea`, cuối cùng `pGrossFloorArea`. Các khái niệm diện tích này có thể khác nhau. |

Bản có mã thêm ba trường sau.

| Cột | Mục đích |
| --- | --- |
| `Link` | Đối chiếu tin, có thể hết hiệu lực. |
| `Ma_moso` | Mã ngắn để tra cứu. Có thể trống. |
| `Ma_goc` | ID nguồn từ `_id`, dùng phát hiện cùng tin qua nhiều phiên. |

**Khử trùng** — Loại ID nguồn đã gặp. Với nhà mặt đất, chọn tin mới nhất khi loại hình, địa chỉ chuẩn hóa, tọa độ làm tròn 5 chữ số, diện tích, giá, số phòng và số tầng cùng khớp. Giữ các căn hộ khác ID cùng tòa. `Ngay_dang` chỉ phục vụ sắp xếp trước khi xuất. Hai tin khác ID vẫn có thể cùng quảng cáo một căn nhà.

## 2. Cache OpenStreetMap

Năm cột cần thiết là `OSM_ID`, `Loai`, `Ten`, `Vi_do`, `Kinh_do`. Cache dùng cho báo cáo có thêm `Kieu_hinh_hoc`, `Loai_OSM`, `Quan_huyen_cu`. Code tải mới chỉ xuất năm cột cần thiết. Truy vấn dùng điểm hoặc tâm của đối tượng và giữ POI có tên.

| Giá trị `Loai` | Điều kiện OSM | Khoảng cách gần nhất, m | Số POI trong 500 m |
| --- | --- | --- | --- |
| `school` | `amenity=school` | `min_dist_school_m` | `count_school_500m` |
| `hospital` | `amenity=hospital` | `min_dist_hospital_m` | `count_hospital_500m` |
| `market_supermarket` | `amenity=marketplace`, `shop=supermarket` hoặc `shop=mall` | `min_dist_market_supermarket_m` | `count_market_supermarket_500m` |
| `park` | `leisure=park` | `min_dist_park_m` | `count_park_500m` |

## 3. Bảng Final và cách đọc feature

BallTree nhận cặp vĩ độ, kinh độ đã đổi sang radian. Khoảng cách Haversine nhân với bán kính Trái Đất 6.371.000 m, làm tròn đến 0,1 m. Truy vấn đếm dùng bán kính 500 m trước khi làm tròn. Các điểm được tìm xuyên ranh giới quận.

- `count_park_500m = 0` và `min_dist_park_m = 730` nghĩa là công viên gần nhất trong cache cách 730 m.
- Nếu cả nhóm POI vắng trong cache, hàm tính trả khoảng cách `NaN` và số đếm 0. Bước audit chặn trường hợp này để tránh diễn giải sai.
- Khoảng cách đến tâm một công viên lớn có thể khác đáng kể khoảng cách đến cổng. POI bị thiếu tên hoặc nằm ngoài khung truy vấn cũng có thể làm sai số tăng.

Final gồm 11 cột bảng gọn và 8 cột trong bảng trên. Khi cần truy vết, nối với bảng có mã bằng `Ma_BDS` trong **cùng phiên**, kiểm tra quan hệ một-một.
