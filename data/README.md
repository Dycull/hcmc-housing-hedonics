# Dữ liệu và cách chạy

## Chạy thử với dữ liệu tự tạo

[properties.csv](sample/properties.csv) có bốn tin giả lập. [amenities.csv](sample/amenities.csv) có năm POI giả lập. Mã, địa chỉ, tọa độ, tên và giá chỉ dùng để kiểm thử. Từ thư mục gốc chạy `python -m src.demo`.

## Khi đã có dữ liệu trên máy

Truyền đường dẫn tới thư mục chứa ba thư mục con dưới đây. Bốn file phải thuộc cùng một phiên dữ liệu.

| Đường dẫn tính từ thư mục dữ liệu | Vai trò | Số cột trong snapshot |
| --- | --- | ---: |
| `properties/BĐS_HCM_CoMa.csv` | Tra cứu mã gốc và kiểm tra link | 14 |
| `properties/BĐS_HCM.csv` | Bảng gọn đầu vào của BallTree | 11 |
| `amenities/osm_amenities_hcm.csv` | Cache dùng chung cho các tin | 8 |
| `Final/BĐS_HCM_Final.csv` | Bảng đã bổ sung feature để đối chiếu | 19 |

Từ thư mục gốc repo, nếu dữ liệu nằm ở `data/` bên trong repo, chạy lệnh sau.

```bash
python -m src.audit --data-dir data
```

Nếu thư mục repo nằm cạnh thư mục dữ liệu ban đầu, dùng `python -m src.audit --data-dir ../data`. Trong notebook, đổi `DATA` thành `ROOT.parent / "data"` ở cell đầu để dùng cùng đường dẫn. Không cần chép CSV vào repo.

Để lấy mẫu nghiên cứu vào một DataFrame, dùng cùng hàm với lệnh trên.

```python
from src.audit import audit

study = audit("../data")
print(study.shape)
```

Audit đọc lại các bảng, kiểm tra ID, đối chiếu đơn giá, thứ tự dòng và giá trị từng cột. Hàm dừng nếu thiếu cache hoặc có sai lệch. Khi mọi kiểm tra đều đạt, hàm trả về các tin thuộc phạm vi nghiên cứu trong RAM.

## Khi cần tạo snapshot mới

1. Trong [01_moso.ipynb](../notebooks/01_moso.ipynb), chọn thư mục dữ liệu dành cho phiên mới. Chỉ bật `RUN_CRAWL` khi có quyền thu thập. Crawler lấy 30 tin mỗi trang, dùng `nextPageKey`, đợi 0,4 giây giữa các trang và xử lý `Retry-After`. Phiên chưa hoàn tất chỉ giữ dữ liệu trung gian và báo cáo.
2. Trong [02_spatial.ipynb](../notebooks/02_spatial.ipynb), đặt cùng thư mục dữ liệu. Ưu tiên cache sẵn có. Bật `RUN_LOCAL` để tính trong RAM. Nếu chưa có cache và được phép tải, bật thêm `ALLOW_OVERPASS`. Để ghi Final mới, bật `SAVE_FINAL`. Hàm dừng khi file đích đã tồn tại.
3. Chạy [03_audit.ipynb](../notebooks/03_audit.ipynb) với `RUN_LOCAL = True` hoặc dùng CLI bên trên. Kết quả thay đổi theo nguồn và thời điểm thu thập.

Bước [check link](../notebooks/optional_check_links.ipynb) lấy mẫu 10 tin và hai request hiệu chuẩn khi có link cần kiểm tra. Tiến độ chỉ áp dụng với đúng nội dung bảng đầu vào. Khi kiểm tra toàn bộ, bước này ghi riêng `BĐS_HCM_DaLoc.csv`. Bước 02 vẫn đọc bảng gọn.

## Quy tắc lưu trữ

File có mã, link, địa chỉ, tọa độ, cache, JSONL, báo cáo từng phiên và kết quả kiểm tra link chỉ lưu local. Không ghi trường chủ nhà vào bảng phân tích. Không thay hai bảng mẫu bằng dữ liệu thật. Xóa output notebook có dữ liệu thật trước khi commit và kiểm tra `git diff --cached`.
