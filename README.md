# Đơn giá nhà ở TP.HCM và tiện ích đô thị

**Moso × OpenStreetMap** · Python 3.13 · pandas · scikit-learn · Jupyter

Những căn nhà có đặc điểm và vị trí tương đồng nhưng ở gần trường học, bệnh viện, chợ hoặc công viên khác nhau có **đơn giá rao bán** chênh lệch bao nhiêu? Dự án xây dựng dữ liệu cho mô hình Hedonic Pricing để trả lời câu hỏi này.

Mỗi dòng là một tin rao. Biến mục tiêu là `Tien_m2 (trieu/m2)`, tính bằng triệu đồng/m². Dự án đo tiện ích từ tọa độ OpenStreetMap (OSM) để giảm phụ thuộc vào những địa điểm được người đăng tin chọn nêu trong quảng cáo.

[Chạy thử](#chạy-thử-offline) · [Báo cáo dữ liệu](reports/data_quality.md) · [Data dictionary](docs/data_dictionary.md) · [Lộ trình](docs/roadmap.md)

## Đã làm được gì?

| Bước | Kết quả kiểm tra trên dữ liệu local |
| --- | --- |
| Thu thập và chuẩn hóa | 11.716 tin thuộc 3 loại hình. `Ma_goc` đầy đủ và không trùng trong snapshot. |
| Đo tiện ích | 1.930 điểm từ 4 nhóm. BallTree tạo 8 feature cho từng tin. |
| Đối chiếu | Bảng Final tính lại từ cache khớp cả 11.716 dòng × 19 cột. |
| Chọn mẫu nghiên cứu | 11.510 tin sau khi loại 206 tin ngoài phạm vi trong RAM. CSV gốc giữ nguyên. |

**Trạng thái** — Đã kiểm tra pipeline dữ liệu. Bước tiếp theo là xử lý thiếu dữ liệu, kiểm tra phân nhóm nhà hẻm và ước lượng mô hình Hedonic. Chưa có kết luận về mức tăng hay giảm giá do từng tiện ích.

## Dòng dữ liệu

```mermaid
flowchart TD
    A["Tin bán Moso"] --> B["Lọc địa lý, chuẩn hóa giá, khử trùng"]
    B --> C["Bảng có mã và link"]
    B --> D["Bảng gọn · 11 cột"]
    C -.-> E["Kiểm tra link tùy chọn"]
    F["OpenStreetMap"] --> G["Cache POI · 4 nhóm"]
    G --> H["BallTree · Haversine"]
    D --> H
    H --> I["Final · 19 cột"]
    C --> J["Kiểm tra ID, giá, schema và phạm vi"]
    I --> J
    J --> K["Mẫu phân tích"]
```

## Chạy thử offline

Từ thư mục gốc của repo, dùng Python 3.13. Bước cài thư viện cần kết nối mạng nếu máy chưa có các gói. Demo và test dùng dữ liệu giả lập, không gọi API.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m src.demo
python -m unittest discover -s tests -v
```

Kết quả mong đợi là **4 dòng × 19 cột** và **10 test đạt**. Tin mẫu `NMT_0001` có hai trường trong vòng 500 m. Trường gần nhất cách 111,2 m. Cả hai căn hộ cùng tọa độ vẫn được giữ.

## Đọc code theo thứ tự nào?

Trong VS Code hoặc Jupyter, chọn kernel của môi trường đã cài các thư viện trên. Nếu dùng môi trường mới, cài thêm `ipykernel` để chạy notebook. Mỗi notebook có ví dụ độc lập, mặc định tắt các thao tác mạng và ghi dữ liệu thật.

| Thứ tự | Notebook | Code xử lý | Đầu ra |
| --- | --- | --- | --- |
| 01 | [Tin rao Moso](notebooks/01_moso.ipynb) | [moso.py](src/moso.py) | Bảng có mã và bản gọn |
| 02 | [Tiện ích OSM](notebooks/02_spatial.ipynb) | [spatial.py](src/spatial.py) | Khoảng cách gần nhất và số POI trong 500 m |
| 03 | [Kiểm tra dữ liệu](notebooks/03_audit.ipynb) | [audit.py](src/audit.py) | Đối chiếu Final và chọn mẫu nghiên cứu |
| Tùy chọn | [Kiểm tra link](notebooks/optional_check_links.ipynb) | [check_links.py](src/check_links.py) | Trạng thái và giá trên trang, tách riêng khỏi bước 02 |

Đã có dữ liệu thật? Xem [vị trí bốn CSV và lệnh kiểm tra](data/README.md). Muốn sửa logic? Chỉnh module trong [src](src/) rồi chạy [test](tests/test_pipeline.py). Các notebook dùng chung code này.

## Nguồn và giới hạn

- [Moso](https://moso.vn/) cung cấp tin rao. Giá chào bán có thể khác giá giao dịch. API nội bộ có thể thay đổi. Chỉ truy cập khi có quyền và tuân thủ giới hạn của nguồn.
- Dữ liệu địa lý © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), truy vấn qua Overpass. Khoảng cách đo theo đường chim bay, chưa phản ánh lộ trình đi bộ.
- GitHub chỉ chứa [hai bảng giả lập](data/sample/) và thống kê tổng hợp. Dữ liệu cấp từng tin, địa chỉ thật, liên kết tin, cache và phản hồi API được giữ ở máy.
- Tham khảo cách chia giai đoạn, tách dữ liệu mẫu và hướng dẫn chạy từ [TruongHaiTrieu/real-estate-amenities-price-analysis](https://github.com/TruongHaiTrieu/real-estate-amenities-price-analysis). Dự án này dùng tọa độ OSM độc lập và ưu tiên giải thích đơn giá bằng mô hình Hedonic.
