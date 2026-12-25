# Dữ liệu nhà ở và tiện ích

## Dữ liệu trong repo

| File mẫu | Nội dung | Dùng ở đâu? |
| --- | --- | --- |
| [properties.csv](sample/properties.csv) | 4 tin giả lập, 11 cột | [Notebook 02](../notebooks/02_spatial.ipynb) và [notebook 03](../notebooks/03_audit.ipynb) |
| [amenities.csv](sample/amenities.csv) | 5 địa điểm giả lập, 5 cột | [Notebook 02](../notebooks/02_spatial.ipynb) |

Giữ nguyên cấu hình mặc định trong notebook để xem kết quả trên dữ liệu mẫu. Hai căn hộ cùng tọa độ trong ví dụ giúp minh họa cách bảo toàn các căn khác nhau trong cùng tòa nhà.

## Dữ liệu vận hành ngày 25/12/2026

| File nội bộ | Dòng × cột | Cách sử dụng |
| --- | ---: | --- |
| `properties/BĐS_HCM_CoMa.csv` | 12.846 × 14 | Tra cứu mã và link trước khi lọc địa chỉ |
| `properties/BĐS_HCM.csv` | 10.661 × 11 | Nạp vào `public.properties` |
| `amenities/osm_amenities_hcm.csv` | 2.861 × 8 | Nguồn của `public.amenities` |

Hai CSV chính dùng UTF-8-SIG. Tệp raw JSONL lưu dữ liệu nguồn và thời điểm đăng. Summary JSON lưu thông tin phiên chạy và mã cần bảo toàn. PostgreSQL sinh `amenity_id` và lưu khoảng cách ở bảng liên kết. Xem [từ điển dữ liệu](../README.md#schema).

## Phân biệt demo và dữ liệu vận hành

Bản demo chỉ có bốn nhóm tiện ích và dùng bảng Final để đối chiếu đặc trưng trong 500 m. Giữ `RUN_LOCAL = False` khi chạy trên mẫu. Nếu muốn tái hiện [báo cáo cũ](../reports/data_quality.md), cần đúng bốn CSV cùng phiên ngày 20/12, gồm hai CSV nhà ở, cache tiện ích và Final. Không ghép Final cũ với dữ liệu đã lọc ngày 25/12.

Trong notebook, `ROOT` là thư mục gốc repo. Khi chạy với bộ cũ, chọn `DATA = ROOT / "data"` nếu dữ liệu nằm trong repo hoặc `DATA = ROOT.parent / "data"` nếu nằm cạnh repo. Giữ `ALLOW_OVERPASS = False` và `SAVE_FINAL = False` để sử dụng cache và tránh ghi kết quả ra đĩa.
