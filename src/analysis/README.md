# Không gian làm việc Data Analyst (DA)

Thư mục này chứa toàn bộ mã nguồn phân tích khám phá (EDA), truy vấn tổng hợp, tạo đặc trưng (feature engineering) và mô hình hóa Hedonic Pricing, tách biệt hoàn toàn với phần Data Engineering (`src/code_crawl/`, `src/sql/`).

## Cấu trúc

- `notebooks/`: Các Jupyter notebook theo từng giai đoạn phân tích (`01_eda.ipynb`, `02_feature_engineering.ipynb`, `03_statistical_tests.ipynb`, `04_hedonic_modeling.ipynb`).
- `sql/`: Các truy vấn SQL dùng để tổng hợp dữ liệu từ Neon PostgreSQL về đúng **1 dòng / `property_id`**.
- `utils/`: Các module Python dùng chung (kết nối Neon read-only qua `.env`, xử lý đặc trưng, biểu đồ).
- `requirements.txt`: Danh sách thư viện Python cho phần DA.

## Thiết lập môi trường (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r src/analysis/requirements.txt
```

Sao chép `.env.example` thành `.env` ở thư mục gốc và điền thông tin kết nối Neon PostgreSQL (`.env` luôn bị `.gitignore` chặn).

## Quy tắc phân tích bắt buộc

1. **Đơn vị quan sát:** Luôn tổng hợp tiện ích về đúng **1 dòng / `property_id`** rồi `LEFT JOIN` về `properties` trước khi thống kê giá hoặc chạy mô hình. Giữ `NULL` cho khoảng cách gần nhất nếu không có tiện ích trong bán kính 5 km.
2. **Tránh rò rỉ dữ liệu (target leakage):** `tien_m2 = tong_gia / dien_tich` — không đưa đồng thời `tong_gia` và `dien_tich` làm biến đầu vào khi dự báo `tien_m2` (loại `tong_gia` khỏi tập đặc trưng).
3. **Bảo vệ cơ sở dữ liệu dùng chung:** Kết nối qua `src/analysis/utils/db.py` mặc định chạy ở chế độ chỉ đọc (`read_only=True`). Không sửa/xóa bảng gốc của DE khi chưa trao đổi.
