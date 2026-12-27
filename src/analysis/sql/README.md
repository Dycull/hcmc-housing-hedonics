# Truy vấn SQL của Data Analyst (DA)

Thư mục này chứa các truy vấn `SELECT` phục vụ EDA và tổng hợp đặc trưng cho mô hình Hedonic Pricing, tách biệt hoàn toàn với `src/sql/` (DDL/pipeline của DE).

## Nguyên tắc viết query
- Mọi bảng đầu ra cho thống kê giá hoặc mô hình phải có đơn vị quan sát là **1 dòng / `property_id`**.
- Tổng hợp bảng `property_amenity_distances` + `amenities` trước trong CTE, sau đó `LEFT JOIN` về `properties`.
- Không thay `NULL` ở khoảng cách gần nhất (`MIN(khoang_cach_m)`) bằng `0`.
