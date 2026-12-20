# Dữ liệu nhà ở và tiện ích

## Dữ liệu trong repo

| File mẫu | Nội dung | Dùng ở đâu? |
| --- | --- | --- |
| [properties.csv](sample/properties.csv) | 4 tin giả lập, 11 cột | [Notebook 02](../notebooks/02_spatial.ipynb) và [notebook 03](../notebooks/03_audit.ipynb) |
| [amenities.csv](sample/amenities.csv) | 5 địa điểm giả lập, 5 cột | [Notebook 02](../notebooks/02_spatial.ipynb) |

Giữ nguyên cấu hình mặc định trong notebook để xem kết quả trên dữ liệu mẫu. Hai căn hộ cùng tọa độ trong ví dụ giúp minh họa cách bảo toàn các căn khác nhau trong cùng tòa nhà.

## Bốn CSV trên máy

| Đường dẫn tương đối từ thư mục dữ liệu | Vai trò | Kích thước đã đối chiếu |
| --- | --- | ---: |
| `properties/BĐS_HCM_CoMa.csv` | Tra cứu mã tin và link | 11.716 × 14 |
| `properties/BĐS_HCM.csv` | Đặc điểm nhà và tọa độ | 11.716 × 11 |
| `amenities/osm_amenities_hcm.csv` | Cache tiện ích OSM | 1.930 × 8 |
| `Final/BĐS_HCM_Final.csv` | Bảng đã thêm 8 đặc trưng không gian | 11.716 × 19 |

## Mở đúng thư mục trong notebook

Biến `ROOT` trỏ tới thư mục gốc của repo. Đặt biến `DATA` ở ô code đầu tiên theo nơi lưu bốn CSV trên máy.

| Vị trí thực tế | Dòng cần dùng |
| --- | --- |
| `data/` nằm cạnh `hcmc-housing-hedonics/` như trên máy phát triển | `DATA = ROOT.parent / "data"` |
| `data/` nằm bên trong repo và đã có đủ bốn CSV thật | `DATA = ROOT / "data"` |

Mở [notebook 03](../notebooks/03_audit.ipynb), chọn đường dẫn phù hợp rồi đặt `RUN_LOCAL = True` ở ô cuối. Chạy các ô từ trên xuống. Hàm `audit(DATA)` đối chiếu từng bảng và trả về `study` trong bộ nhớ. Bộ dữ liệu hiện tại cho ra 11.510 dòng và 19 cột. Nếu thiếu cache, sai schema hoặc kết quả không khớp, hàm báo lỗi để kiểm tra lại đầu vào.

Để tính riêng đặc trưng khi đã có bảng gọn và cache, dùng [notebook 02](../notebooks/02_spatial.ipynb) với `RUN_LOCAL = True`, `ALLOW_OVERPASS = False` và `SAVE_FINAL = False`. Cách này giữ nguyên file đã lưu.

Địa chỉ, vị trí, mã tin, link thật và dữ liệu trả về từ API được giữ trên máy. Chỉ dùng dữ liệu giả lập trong thư mục `sample/`.

[Schema Properties](../README.md#14-schema-bảng-properties) · [Schema Amenities](../README.md#15-schema-bảng-amenities) · [Kết quả xử lý](../README.md#20-kết-quả-tiền-xử-lý-và-tổng-hợp-dữ-liệu)
