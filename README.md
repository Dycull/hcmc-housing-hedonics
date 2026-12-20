# Đơn giá nhà ở TP.HCM và tiện ích đô thị

**Moso × OpenStreetMap** · Python 3.13 · pandas · scikit-learn · Jupyter

Những căn nhà có đặc điểm và vị trí tương đồng nhưng ở gần trường học, bệnh viện, chợ hoặc công viên khác nhau có **đơn giá rao bán** chênh lệch bao nhiêu? Dự án xây dựng dữ liệu cho mô hình Hedonic Pricing để trả lời câu hỏi này.

Mỗi dòng là một tin rao. Biến mục tiêu là `Tien_m2 (trieu/m2)`, tính bằng triệu đồng/m². Dự án đo tiện ích từ tọa độ OpenStreetMap (OSM) để giảm phụ thuộc vào những địa điểm được người đăng tin chọn nêu trong quảng cáo.

**Mới bắt đầu?** Mở [01_moso.ipynb](notebooks/01_moso.ipynb) trong VS Code để thử tính đơn giá một căn nhà. Nếu muốn xem luôn kết quả từ dữ liệu thật, đọc [báo cáo chất lượng dữ liệu](reports/data_quality.md).

## Mục lục

1. [Cấu trúc project](#cấu-trúc-project)
2. [Thứ tự chạy notebook](#thứ-tự-chạy-notebook)
3. [Tiến độ hiện tại](#tiến-độ-hiện-tại)
4. [Dòng dữ liệu](#dòng-dữ-liệu)
5. [Chạy thử bằng Terminal](#chạy-thử-bằng-terminal)
6. [Kiểm tra code bằng unittest](#kiểm-tra-code-bằng-unittest) · tùy chọn
7. [Nguồn và giới hạn](#nguồn-và-giới-hạn)

**Tài liệu chi tiết** · [Cách dùng CSV thật](data/README.md) · [Ý nghĩa từng cột](docs/data_dictionary.md) · [Báo cáo dữ liệu](reports/data_quality.md) · [Lộ trình Hedonic](docs/roadmap.md)

## Cấu trúc project

**[hcmc-housing-hedonics](./)** là thư mục gốc của repo. Mỗi tên bên dưới là một liên kết đến đúng thư mục hoặc file.

- [README.md](README.md) — trang hướng dẫn đang đọc.
- [notebooks/](notebooks/) — mở các file `.ipynb` để chạy từng ô code và xem kết quả.
  - [01_moso.ipynb](notebooks/01_moso.ipynb) — đọc tin rao và tính đơn giá.
  - [02_spatial.ipynb](notebooks/02_spatial.ipynb) — đo khoảng cách và đếm tiện ích.
  - [03_audit.ipynb](notebooks/03_audit.ipynb) — kiểm tra bảng kết quả và chọn mẫu nghiên cứu.
  - [optional_check_links.ipynb](notebooks/optional_check_links.ipynb) — đối chiếu link và giá trên trang khi cần.
- [src/](src/) — các file Python chứa hàm xử lý mà notebook gọi.
  - [moso.py](src/moso.py) — lấy tin, lọc địa chỉ, tính giá và xử lý trùng lặp.
  - [spatial.py](src/spatial.py) — đọc dữ liệu tiện ích và tính 8 cột bằng BallTree.
  - [audit.py](src/audit.py) — kiểm tra mã tin, đơn giá, tên cột và phạm vi địa lý.
  - [check_links.py](src/check_links.py) — kiểm tra trạng thái tin và giá trên website.
  - [demo.py](src/demo.py) — chạy ví dụ với 4 tin giả lập.
  - [`__init__.py`](src/__init__.py) — đánh dấu `src` là một Python package để dùng `import`.
- [data/](data/) — dữ liệu minh họa và hướng dẫn kết nối dữ liệu thật.
  - [README.md](data/README.md) — tên và vị trí của bốn CSV thật trên máy.
  - [sample/](data/sample/) — hai bảng tự tạo để chạy thử.
    - [properties.csv](data/sample/properties.csv) — 4 tin nhà ở.
    - [amenities.csv](data/sample/amenities.csv) — 5 địa điểm tiện ích.
- [docs/](docs/) — tài liệu dự án.
  - [data_dictionary.md](docs/data_dictionary.md) — ý nghĩa, kiểu dữ liệu và đơn vị của từng cột.
  - [roadmap.md](docs/roadmap.md) — các bước dự kiến để xây dựng mô hình Hedonic.
- [reports/](reports/) — kết quả tổng hợp.
  - [data_quality.md](reports/data_quality.md) — số lượng tin, tỷ lệ thiếu dữ liệu và kết quả đối chiếu.
- [tests/](tests/) — các bài kiểm tra tự động.
  - [test_pipeline.py](tests/test_pipeline.py) — 10 tình huống kiểm tra code bằng dữ liệu giả lập.
- [requirements.txt](requirements.txt) — danh sách thư viện Python và phiên bản đã dùng.
- [.gitignore](.gitignore) — quy tắc để Git bỏ qua dữ liệu thật, môi trường Python và file tạm.

## Thứ tự chạy notebook

Trong VS Code, mở thư mục gốc của repo. Mở notebook, bấm **Select Kernel** để chọn môi trường Python đã cài thư viện rồi bấm **Run All**. Muốn xem từng bước, chạy từng ô bằng **Shift + Enter**. Nếu dùng môi trường mới, xem [cách cài đặt](#chạy-thử-bằng-terminal).

| Bước | Mở file | Khi chạy ví dụ mặc định, bạn sẽ thấy gì? |
| --- | --- | --- |
| 01 | [01_moso.ipynb](notebooks/01_moso.ipynb) | Nhà 6 tỷ đồng, diện tích 60 m² có đơn giá 100 triệu đồng/m². |
| 02 | [02_spatial.ipynb](notebooks/02_spatial.ipynb) | Tin mẫu đầu tiên có 2 trường trong 500 m. Trường gần nhất cách 111,2 m. |
| 03 | [03_audit.ipynb](notebooks/03_audit.ipynb) | Ví dụ gắn 1 tin ngoài phạm vi để kiểm tra bộ lọc. Từ 4 tin còn 3 tin trong mẫu. |

Ba ví dụ chạy độc lập. Giữ nguyên các tùy chọn `False` để học bằng dữ liệu mẫu, không gọi API và không ghi đè CSV. Có thể bỏ qua [bước kiểm tra link](notebooks/optional_check_links.ipynb).

**Khi muốn sửa cách tính**, mở file tương ứng trong `src/`. Ví dụ, notebook 02 hiển thị kết quả đếm trường học, còn hàm tính nằm trong [spatial.py](src/spatial.py).

## Tiến độ hiện tại

| Bước | Kết quả kiểm tra trên dữ liệu local |
| --- | --- |
| Thu thập và chuẩn hóa | 11.716 tin thuộc 3 loại hình. `Ma_goc` đầy đủ và không trùng trong bộ dữ liệu đã kiểm tra. |
| Đo tiện ích | 1.930 địa điểm thuộc 4 nhóm. Mỗi nhóm tạo 2 cột, gồm khoảng cách gần nhất và số địa điểm trong 500 m. |
| Đối chiếu | Bảng Final tính lại từ cache khớp cả 11.716 dòng × 19 cột. |
| Chọn mẫu nghiên cứu | Loại 206 tin ngoài địa bàn nghiên cứu, còn 11.510 tin. CSV gốc giữ nguyên. |

**Trạng thái** — Đã kiểm tra pipeline dữ liệu. Bước tiếp theo là xử lý thiếu dữ liệu, kiểm tra phân nhóm nhà hẻm và ước lượng mô hình Hedonic. Chưa có kết luận về mức tăng hay giảm giá do từng tiện ích.

## Dòng dữ liệu

Moso cung cấp đặc điểm và giá rao của căn nhà. OpenStreetMap cung cấp các địa điểm tiện ích (POI). Code lưu một bản dữ liệu POI trên máy (cache) để dùng lại. BallTree giúp tìm nhanh những địa điểm gần từng căn nhà.

```mermaid
flowchart TD
    A["Tin bán Moso"] --> B["Lọc địa lý, chuẩn hóa giá, loại tin trùng"]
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

## Chạy thử bằng Terminal

Nếu đã chạy notebook thì có thể bỏ qua phần này. Các lệnh dưới đây dùng cho macOS hoặc Linux. Mở Terminal tại thư mục `hcmc-housing-hedonics`, nơi có `requirements.txt`.

**Đã có môi trường Python của project** — Nếu thư mục `venv/` nằm cạnh thư mục repo, chạy hai dòng dưới đây. Dòng đầu chọn môi trường Python có sẵn, dòng sau chạy ví dụ với dữ liệu giả lập.

```bash
source ../venv/bin/activate
python -m src.demo
```

**Kết quả mong đợi** là bảng 4 dòng × 19 cột. Terminal chỉ in một số cột cho dễ đọc. Hai căn hộ cùng tọa độ vẫn được giữ.

<details>
<summary>Cài đặt lần đầu trên máy mới với Python 3.13</summary>

Chỉ cần làm bước này nếu chưa có môi trường phù hợp. Ba dòng đầu tạo môi trường riêng, kích hoạt nó rồi cài thư viện. Dòng cuối chạy demo.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m src.demo
```

Nếu dùng notebook trong VS Code với môi trường vừa tạo, chạy thêm `python -m pip install ipykernel` rồi chọn `.venv` trong **Select Kernel**. Lần cài thư viện có thể cần Internet. Demo chạy offline.

</details>

## Kiểm tra code bằng unittest

**Bước tùy chọn sau khi sửa code.** Python chạy các ví dụ đã biết đáp án để phát hiện lỗi. Ví dụ, nhà 6 tỷ đồng, diện tích 60 m² phải cho ra 100 triệu đồng/m². Nếu code trả về 10, bài kiểm tra sẽ báo sai.

Chạy trong Terminal từ thư mục gốc của repo, sau khi kích hoạt môi trường Python.

```bash
python -m unittest discover -s tests -v
```

| Thành phần | Ý nghĩa |
| --- | --- |
| `python` | Gọi Python trong môi trường đang dùng. |
| `-m` | Chạy module có tên đứng ngay sau nó. |
| `unittest` | Bộ công cụ kiểm tra code có sẵn trong Python. |
| `discover` | Tự tìm các file kiểm tra, mặc định có tên dạng `test*.py`. |
| `-s tests` | Bắt đầu tìm trong thư mục [tests/](tests/). |
| `-v` | In tên và kết quả của từng bài kiểm tra. |

Nếu thấy `Ran 10 tests` và `OK`, cả 10 tình huống trong [test_pipeline.py](tests/test_pipeline.py) đã đạt. `FAIL` nghĩa là kết quả khác đáp án mong đợi. `ERROR` nghĩa là có lỗi trong lúc chạy.

Các bài kiểm tra dùng dữ liệu giả lập và chặn kết nối HTTP thật. Để kiểm tra 11.716 tin trên máy, xem [hướng dẫn đối chiếu bốn CSV](data/README.md).

## Nguồn và giới hạn

- [Moso](https://moso.vn/) cung cấp tin rao. Giá chào bán có thể khác giá giao dịch. API nội bộ có thể thay đổi. Chỉ truy cập khi có quyền và tuân thủ giới hạn của nguồn.
- Dữ liệu địa lý © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), truy vấn qua Overpass. Khoảng cách đo theo đường chim bay, chưa phản ánh lộ trình đi bộ.
- GitHub chỉ chứa [hai bảng giả lập](data/sample/) và thống kê tổng hợp. Dữ liệu cấp từng tin, địa chỉ thật, liên kết tin, cache và phản hồi API được giữ ở máy.
- Tham khảo cách chia giai đoạn, tách dữ liệu mẫu và hướng dẫn chạy từ [TruongHaiTrieu/real-estate-amenities-price-analysis](https://github.com/TruongHaiTrieu/real-estate-amenities-price-analysis). Dự án này dùng tọa độ OSM độc lập và ưu tiên giải thích đơn giá bằng mô hình Hedonic.
