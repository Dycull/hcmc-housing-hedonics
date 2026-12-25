# Dữ liệu nhà ở và tiện ích

## Chạy thử không cần database

| CSV giả lập | Kích thước | Tình huống cần kiểm tra |
| --- | ---: | --- |
| [properties.csv](sample/properties.csv) | 6 × 11 | Ba loại hình, phòng và tầng bị thiếu, hai căn hộ cùng tọa độ |
| [amenities.csv](sample/amenities.csv) | 10 × 8 | Tám nhóm, có điểm trong 500 m, giữa 500 m và 5 km và ngoài 5 km |

Các mã, địa chỉ, giá và địa điểm đều do nhóm dựng để kiểm thử. Hai file không phải mẫu rút từ tin rao. [Notebook 01](../notebooks/01_moso_extraction.ipynb) có JSON giả trong bộ nhớ. [Notebook 02](../notebooks/02_osm_extraction.ipynb) và [03](../notebooks/03_postgresql_ingestion.ipynb) đọc hai CSV trên với `USE_SAMPLE = True`. Giữ các khóa ghi mặc định.

Một điểm nằm ngoài 5 km của tất cả nhà. Một tin không có cặp nào trong 5 km. Hãy dùng `LEFT JOIN` từ bảng nhà nếu cần bảo toàn cả tin đó.

<a id="mapping"></a>

## Ánh xạ CSV sang PostgreSQL

Mỗi hàng dưới đây tương ứng một vị trí cột theo thứ tự nạp. CSV có header, dấu phẩy phân cách, chuỗi có dấu phẩy nằm trong ngoặc kép. Đọc bằng UTF-8-SIG để chấp nhận cả tệp có và không có BOM. Ô trống ở trường tùy chọn chuyển thành SQL NULL.

| Header BĐS | `properties` | Header tiện ích | `amenities` |
| --- | --- | --- | --- |
| Ma_BDS | property_id | OSM_ID | osm_id |
| Dia_chi | dia_chi | Loai | loai |
| Vi_do | vi_do | Ten | ten |
| Kinh_do | kinh_do | Vi_do | vi_do |
| Tong_gia (trieu) | tong_gia | Kinh_do | kinh_do |
| Tien_m2 (trieu/m2) | tien_m2 | Kieu_hinh_hoc | kieu_hinh_hoc |
| Loại hình | loai_hinh | Loai_OSM | loai_osm |
| Số phòng ngủ | so_phong_ngu | Quan_huyen_cu | quan_huyen_cu |
| Số phòng tắm | so_phong_tam | | |
| Số tầng | so_tang | | |
| Diện tích | dien_tich | | |

PostgreSQL tự sinh `amenity_id`. CSV chưa chứa `osm_type` nên cột này nhận NULL. `Loai_OSM` là giá trị tag, không xác định node, way hay relation. Notebook dừng nếu có mã OSM trùng giữa các loại đối tượng mà CSV không phân biệt được.

### Thử với psql trên database trống, biệt lập

Sau khi [tạo bảng](../sql/01_create_tables.sql), mở psql từ thư mục gốc repo, chọn đúng database thử nghiệm và chạy từng dòng sau. Lệnh `\copy` thuộc psql. Trong pgAdmin, có thể dùng Import/Export Data, bật Header và chọn đúng các cột cùng thứ tự.

```text
\copy public.properties (property_id,dia_chi,vi_do,kinh_do,tong_gia,tien_m2,loai_hinh,so_phong_ngu,so_phong_tam,so_tang,dien_tich) FROM 'data/sample/properties.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
\copy public.amenities (osm_id,loai,ten,vi_do,kinh_do,kieu_hinh_hoc,loai_osm,quan_huyen_cu) FROM 'data/sample/amenities.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
```

Tiếp tục với [các bước SQL](../README.md#demo). Không dùng Full Refresh để nạp mẫu.

## Dữ liệu vận hành ngày 25/12/2026

| File nội bộ | Dòng × cột | Cách sử dụng |
| --- | ---: | --- |
| `properties/BĐS_HCM_CoMa.csv` | 12.846 × 14 | Tra cứu mã và link trước khi lọc địa chỉ |
| `properties/BĐS_HCM.csv` | 10.661 × 11 | Nạp vào `public.properties` |
| `amenities/osm_amenities_hcm.csv` | 2.861 × 8 | Nguồn của `public.amenities` |

Hai CSV chính dùng UTF-8-SIG. Tệp raw JSONL lưu dữ liệu nguồn và thời điểm đăng. Summary JSON lưu thông tin phiên chạy và mã cần bảo toàn. PostgreSQL sinh `amenity_id` và lưu khoảng cách ở bảng liên kết. Xem [từ điển dữ liệu](../README.md#schema).

## Chuẩn bị dữ liệu riêng

Đường dẫn trong bảng trên tính từ `data/` của repo. Chỉ đặt nguồn đã được phép sử dụng trong thư mục riêng tương ứng và giữ ngoài Git.

- MOSO cần cả hai CSV BĐS, `properties/summary_moso_<phiên>.json` và `properties/moso_<phiên>_raw.jsonl` cùng phiên. Giữ các summary lịch sử để bảo toàn mã vắng mặt. Mỗi dòng raw có `loai_hinh` và `tin`. CoMa bổ sung `Link`, `Ma_moso` và `Ma_goc` vào cuối 11 cột. Đọc lại raw lấy thời điểm từ `_publishedAt`.
- OSM cần CSV chính và CSV tiện ích trước đó để đối chiếu. Ghi mới chỉ sau khi tải đủ vùng và kiểm tra nguồn.
- Ingestion dùng CSV chính trong incremental và cả hai CSV nguồn trong full. Chỉ đối chiếu ở quy mô đã duyệt khi bật kết nối. Xem [báo cáo snapshot](../reports/data_quality.md) trước khi diễn giải số liệu.

Bản clone thiếu dữ liệu riêng và lịch sử định danh nên không thể tái tạo chính xác snapshot bằng hai file mẫu.
