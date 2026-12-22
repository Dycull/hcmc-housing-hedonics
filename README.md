# Đơn giá nhà ở TP.HCM và tiện ích đô thị

**Moso × OpenStreetMap** · Python · pandas · BallTree · Hedonic Pricing

Với hai căn nhà có diện tích, loại hình và khu vực tương tự, đơn giá rao bán chênh lệch bao nhiêu khi khoảng cách đến trường học, bệnh viện, chợ hoặc công viên khác nhau?

Dự án đã ghép **11.716 tin rao** với thông tin từ **1.930 địa điểm** và kiểm tra lại toàn bộ **19 cột** của bảng Final. Sau khi lọc địa bàn, **11.510 tin** còn lại trong mẫu nghiên cứu. Bước tiếp theo là xử lý dữ liệu thiếu và ước lượng mô hình Hedonic.

[Cấu trúc project](#4-cấu-trúc-project) · [Ví dụ trên notebook](#12-ví-dụ-trên-notebook) · [Kết quả xử lý](#20-kết-quả-tiền-xử-lý-và-tổng-hợp-dữ-liệu) · [Báo cáo chất lượng](reports/data_quality.md)

## Mục lục

| Tổng quan và thu thập | Dữ liệu và kết quả |
| --- | --- |
| [1. Mục tiêu nghiên cứu](#1-mục-tiêu-nghiên-cứu) | [11. Cấu hình trong notebook](#11-cấu-hình-trong-notebook) |
| [2. Tiến độ dự án](#2-tiến-độ-dự-án) | [12. Ví dụ trên notebook](#12-ví-dụ-trên-notebook) |
| [3. Phạm vi và nguồn dữ liệu](#3-phạm-vi-và-nguồn-dữ-liệu) | [13. Cấu trúc thư mục dữ liệu đầu ra](#13-cấu-trúc-thư-mục-dữ-liệu-đầu-ra) |
| [4. Cấu trúc project](#4-cấu-trúc-project) | [14. Schema bảng Properties](#14-schema-bảng-properties) |
| [5. Môi trường xử lý](#5-môi-trường-xử-lý) | [15. Schema bảng Amenities](#15-schema-bảng-amenities) · [15.1. Schema tổng hợp Final](#151-schema-tổng-hợp-final) |
| [6. Thứ tự làm việc với notebook](#6-thứ-tự-làm-việc-với-notebook) | [16. Quan hệ giữa Properties và Amenities](#16-quan-hệ-giữa-properties-và-amenities) |
| [7. API Moso và cách crawl tin rao](#7-thu-thập-tin-rao-từ-moso) | [17. Ví dụ dữ liệu đầu vào và đầu ra](#17-ví-dụ-dữ-liệu-đầu-vào-và-đầu-ra) |
| [8. Làm sạch địa chỉ và tọa độ](#8-làm-sạch-địa-chỉ-và-tọa-độ) | [18. Nhật ký xử lý và kết quả đối chiếu](#18-nhật-ký-xử-lý-và-kết-quả-đối-chiếu) |
| [9. Tính đơn giá và xử lý tin trùng](#9-tính-đơn-giá-và-xử-lý-tin-trùng) | [19. Lưu ý khi thu thập và sử dụng dữ liệu](#19-lưu-ý-khi-thu-thập-và-sử-dụng-dữ-liệu) |
| [10. Thu thập tiện ích từ OpenStreetMap](#10-thu-thập-tiện-ích-từ-openstreetmap) | [20. Kết quả tiền xử lý và tổng hợp dữ liệu](#20-kết-quả-tiền-xử-lý-và-tổng-hợp-dữ-liệu) |

---

## 1. Mục tiêu nghiên cứu

Dự án dùng **đơn giá rao bán theo m²** để so sánh nhà có diện tích khác nhau. Mỗi dòng đại diện cho một tin. Một căn nhà có thể xuất hiện trong nhiều tin, và giá người bán đưa ra có thể khác giá giao dịch.

- **Đặc điểm nhà** gồm loại hình, diện tích, số phòng ngủ, số phòng tắm và số tầng.
- **Đặc điểm khu vực** được xác định từ địa chỉ và tọa độ.
- **Khả năng tiếp cận tiện ích** được đo bằng khoảng cách đến điểm gần nhất và số điểm trong 500 m. Đo trực tiếp trên bản đồ giúp giảm phụ thuộc vào các tiện ích người bán chọn nêu trong quảng cáo.

Biến mục tiêu là `Tien_m2 (trieu/m2)`. Mô hình Hedonic dự kiến so sánh đơn giá sau khi kiểm soát các đặc điểm nhà và khu vực. Hiện tại các kết quả chỉ mô tả dữ liệu.

## 2. Tiến độ dự án

| Giai đoạn | Phần đã thực hiện | Kết quả kiểm chứng |
| --- | --- | --- |
| 01 · Moso | Thu thập tin bán, chuẩn hóa địa chỉ, tọa độ, giá và mã tin | Bảng có mã và bảng gọn cùng 11.716 dòng, khớp cả 11 cột chung |
| 02 · OpenStreetMap | Nhóm địa điểm và tính đặc trưng bằng BallTree | 4 nhóm tiện ích, 8 cột mới, 0 giá trị khuyết trong 8 cột |
| 03 · Kiểm tra dữ liệu | Đối chiếu từng ô trong Final với kết quả tính lại từ cache, lọc địa bàn | Khớp 11.716 × 19. Mẫu nghiên cứu còn 11.510 × 19 |
| Nhánh kiểm tra link | Viết chức năng đọc trạng thái tin và so giá trên web | Đã có code. Chưa xác minh toàn bộ link trên web |
| Phân tích Hedonic | Đã xác định biến mục tiêu và nhóm biến giải thích | Chưa huấn luyện mô hình hoặc ước lượng hệ số |

## 3. Phạm vi và nguồn dữ liệu

| Nguồn | Một dòng đại diện cho | Dữ liệu dùng trong phân tích |
| --- | --- | --- |
| [Moso](https://moso.vn/) | Một tin rao bán nhà ở | Vị trí, loại hình, giá, diện tích, số phòng và số tầng |
| © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) | Một địa điểm tiện ích, gọi tắt là POI | Tên, nhóm và tọa độ điểm đại diện |

Dự án sử dụng nhãn quận/huyện theo địa chỉ cũ. Hàm `chuan_hoa_quan()` quy Quận 2 và Quận 9 về Thủ Đức. Từ 22 nhãn trong cấu hình, phạm vi nghiên cứu giữ **19 nhãn** sau khi loại Hóc Môn, Củ Chi và Cần Giờ.

Bốn CSV hiện có được giữ nguyên để đối chiếu. Code thu thập trong repo áp dụng phạm vi hẹp hơn ngay khi nhận tin mới. Với các file đã có, [bước audit](src/audit.py) lọc địa bàn trong bộ nhớ sau khi kiểm tra Final.

## 4. Cấu trúc project

```text
hcmc-housing-hedonics/
├── data/                              # Dữ liệu đi kèm repo
│   ├── sample/
│   │   ├── properties.csv             # 4 tin nhà ở giả lập
│   │   └── amenities.csv              # 5 điểm tiện ích giả lập
│   └── README.md                      # Vị trí CSV thật trên máy
├── notebooks/                         # Mở trong VS Code hoặc Jupyter
│   ├── 01_moso.ipynb                  # Đọc tin và tính đơn giá
│   ├── 02_spatial.ipynb               # Đo khoảng cách và đếm POI
│   ├── 03_audit.ipynb                 # Đối chiếu Final và lọc địa bàn
│   └── optional_check_links.ipynb     # Đối chiếu link khi cần
├── src/                               # Hàm Python dùng trong notebook
│   ├── __init__.py                    # Khởi tạo package
│   ├── moso.py                        # Thu thập và chuẩn hóa tin
│   ├── spatial.py                     # Đọc cache OSM và tính BallTree
│   ├── audit.py                       # Kiểm tra mã, giá và schema
│   ├── check_links.py                 # Đọc trạng thái tin và so giá
│   └── demo.py                        # Xử lý hai bảng mẫu
├── reports/
│   ├── data_quality.md                # Báo cáo trên dữ liệu thật
│   ├── property-amenity-erd.svg       # Quan hệ giữa tin và tiện ích
│   └── spatial-join.svg               # Sơ đồ ghép theo tọa độ
├── tests/
│   └── test_pipeline.py               # Các tình huống dữ liệu giả lập
├── .gitignore                         # Loại file riêng tư khỏi Git
└── README.md                          # Tổng quan và kết quả dự án
```

[Notebook](notebooks/) · [Mã nguồn](src/) · [Dữ liệu mẫu](data/sample/) · [Báo cáo](reports/data_quality.md)

Bốn CSV thật nằm ở thư mục dữ liệu riêng trên máy. [Mục 13](#13-cấu-trúc-thư-mục-dữ-liệu-đầu-ra) chỉ rõ vị trí và kích thước từng bảng.

## 5. Môi trường xử lý

Dự án dùng Python 3.13 cùng các thư viện sau.

| Thư viện | Phiên bản | Công việc |
| --- | --- | --- |
| `requests` | 2.34.2 | Gửi yêu cầu đến Moso và Overpass khi bật thu thập |
| `pandas` | 3.0.5 | Đọc CSV, lọc tin, phát hiện trùng và đối chiếu bảng |
| `numpy` | 2.5.3 | Đổi tọa độ sang radian và xử lý mảng số |
| `scikit-learn` | 1.9.1 | Tìm điểm gần nhất và đếm điểm trong bán kính bằng BallTree |

## 6. Thứ tự làm việc với notebook

Mở thư mục `hcmc-housing-hedonics` trong VS Code hoặc Jupyter. Chọn môi trường Python có các thư viện ở mục 5. Dùng **Shift + Enter** để chạy từng ô. Các ví dụ mặc định dùng dữ liệu giả lập và có thể chạy độc lập.

| Thứ tự | Notebook | Việc cần quan sát |
| --- | --- | --- |
| 01 | [01_moso.ipynb](notebooks/01_moso.ipynb) | Từ JSON sang một dòng có vị trí và đơn giá |
| 02 | [02_spatial.ipynb](notebooks/02_spatial.ipynb) | Từ 11 cột nhà ở sang 19 cột sau khi đo tiện ích |
| 03 | [03_audit.ipynb](notebooks/03_audit.ipynb) | Xác nhận bảng tính lại khớp file đã lưu và xác định mẫu nghiên cứu |
| Tùy chọn | [optional_check_links.ipynb](notebooks/optional_check_links.ipynb) | So sánh giá và trạng thái tin với trang web |

Nếu đã có đủ bốn CSV, có thể vào thẳng notebook 03 theo [ví dụ 12.3](#123-đối-chiếu-bốn-csv-trên-máy).

## 7. Thu thập tin rao từ Moso

### 7.1. Dự án dùng API nào?

Crawler dùng **API nội bộ của website Moso** tại `POST https://moso.vn/api`. Trong [src/moso.py](src/moso.py), Python gửi điều kiện tìm tin dưới dạng JSON và nhận về danh sách tin cùng khóa để lấy trang kế tiếp. Chỉ [bước kiểm tra link](notebooks/optional_check_links.ipynb) mới đọc HTML từng trang tin.

| Thành phần | Giá trị trong code | Ý nghĩa |
| --- | --- | --- |
| Endpoint | `https://moso.vn/api` | Địa chỉ nhận request |
| HTTP method | `POST` | Gửi bộ lọc trong phần thân request |
| `action` | `find` | Tìm danh sách bản ghi |
| `modelName` | `Transaction` | Tên đối tượng Moso dùng cho truy vấn. Dữ liệu dự án là giá rao bán |
| `filter` | Điều kiện tin và loại nhà | Giới hạn các tin cần lấy |
| `options` | `limit`, `fields`, `refFields`, `sort`, `pageKey` | Chọn trường, sắp xếp và phân trang |

Để đối chiếu với request của website, mở **DevTools → Network → Fetch/XHR**, chọn một loại nhà trên Moso rồi tìm request đến `/api`. Xem **Headers** để biết URL và phương thức, **Payload** để đọc điều kiện tìm kiếm, **Response** để xem JSON trả về. Trên cùng endpoint có thể có nhiều thao tác. Đối chiếu cả `action` và `modelName` để nhận đúng request.

### 7.2. Chọn loại nhà và tạo payload

[Hàm `tao_filter()`](src/moso.py#L422) nhận danh sách loại nhà từ `CATEGORY_CONFIG`. Crawler lần lượt xử lý ba nhóm.

| Loại hình | Tiền tố mã | Giá trị `pTypeLvl0` | Số tin trong bảng đã lưu |
| --- | --- | --- | ---: |
| Nhà mặt tiền | `NMT` | `frontage` | 5.273 |
| Nhà hẻm | `NH` | `detached_house`, `alley` | 6.251 |
| Nhà chung cư | `NCC` | `apartment` | 192 |
| **Tổng** | | | **11.716** |

Ví dụ dưới đây là **payload trang đầu cho nhà hẻm**, tạo bằng [`tao_payload()`](src/moso.py#L433). Payload là phần dữ liệu Python gửi cho API.

```json
{
  "action": "find",
  "modelName": "Transaction",
  "filter": {
    "listingStatus": "published",
    "pTypeLvl0": {"$in": ["detached_house", "alley"]},
    "deleted": {"$ne": true},
    "sourceType": {"$ne": "crawler"},
    "status": {"$in": ["open"]},
    "type": "sale"
  },
  "options": {
    "limit": 30,
    "refFields": ["@page"],
    "sort": {"_publishedAt": -1, "_id": -1},
    "fields": [
      "_id", "code", "slug", "page",
      "price", "pAddress", "publicAddress", "pLocation",
      "pArea", "pLandArea", "pGrossFloorArea", "pNumberOfBedrooms",
      "pNumberOfBathrooms", "pNumberOfFloors", "_publishedAt"
    ]
  }
}
```

- `$in` nghĩa là giá trị thuộc một trong các lựa chọn. Nhóm nhà hẻm nhận cả `detached_house` và `alley`.
- `$ne` nghĩa là khác giá trị chỉ định. Crawler bỏ tin đã đánh dấu xóa và tin mang nhãn nguồn `crawler`.
- `listingStatus`, `status` và `type` chọn tin đã công bố, còn mở và thuộc nhóm bán.
- `sort` ưu tiên thời điểm đăng mới nhất. Khi hai tin trùng thời điểm, `_id` quyết định thứ tự. `fields` chọn thuộc tính cần lấy. `refFields` yêu cầu thêm `@page` để lấy đường dẫn tin.

**TP.HCM được lọc ở đâu?** Payload hiện tại không gửi `provinceId`. Sau khi nhận từng trang, Python kiểm tra địa chỉ, quận/huyện và tọa độ theo [mục 8](#8-làm-sạch-địa-chỉ-và-tọa-độ). Vì vậy, một trang trả về 30 tin có thể chỉ giữ được một phần.

### 7.3. Gửi request bằng Python

Mở [notebook 01](notebooks/01_moso.ipynb) và chạy ô thiết lập đường dẫn trước. Đoạn sau dùng chính các hàm của dự án. Mặc định chỉ in payload. Nếu được phép truy cập và cần đọc một trang, đổi `DOC_MOT_TRANG` thành `True`. Ví dụ này không ghi CSV. Giữ nguyên `RUN_CRAWL = False` ở ô cuối của notebook để tránh thu thập toàn bộ ba nhóm.

```python
import json
from src.moso import CATEGORY_CONFIG, tao_payload, tao_session, goi_api

nhom = CATEGORY_CONFIG["Nhà hẻm"]["api_types"]
payload = tao_payload(nhom)
print(json.dumps(payload, ensure_ascii=False, indent=2))

DOC_MOT_TRANG = False
if DOC_MOT_TRANG:
    with tao_session() as session:
        data = goi_api(session, payload)
    print("Số tin nhận được", len(data["models"]))
    print("Có trang tiếp theo", bool((data.get("meta") or {}).get("nextPageKey")))
```

[`tao_session()`](src/moso.py#L579) tạo một `requests.Session` để dùng lại kết nối, đặt `Accept` là `application/json`, `Origin` là `https://moso.vn` và `User-Agent` của dự án. [`goi_api()`](src/moso.py#L465) gửi `session.post(URL_API, json=payload, timeout=(7, 25))`, chờ tối đa 7 giây khi kết nối và 25 giây giữa các lần nhận dữ liệu. Hàm kiểm tra trạng thái HTTP và đọc JSON bằng `resp.json()`.

### 7.4. Đọc response và lấy trang kế tiếp

Ví dụ **JSON giả lập đã rút gọn** bên dưới chỉ giữ một tin để minh họa hai phần quan trọng của response.

```json
{
  "models": [
    {
      "_id": "demo-1",
      "price": 6000000000,
      "pArea": 60,
      "pLocation": {"coordinates": [106.69, 10.77]},
      "pAddress": {"streetNumber": "1", "streetName": "Đường Mẫu", "ward": "1", "district": "1"}
    }
  ],
  "meta": {"nextPageKey": "trang-mau-2"}
}
```

`models` chứa các tin của trang hiện tại. `meta.nextPageKey` là **cursor**, tức khóa Moso trả về để lấy tiếp từ vị trí vừa đọc. Crawler chuyển khóa này sang `options.pageKey` của request sau.

| Lần gọi | Request gửi đi | Response nhận về | Crawler làm gì? |
| --- | --- | --- | --- |
| Trang 1 | Chưa có `pageKey` | Có `nextPageKey` | Xử lý tin, lưu khóa và nghỉ 0,4 giây |
| Trang 2 | `pageKey` bằng khóa của trang 1 | Ít hơn 30 tin, không còn khóa | Xử lý các tin cuối rồi kết thúc nhóm |
| Nhóm nhà tiếp theo | Bắt đầu lại không có khóa | Danh sách thuộc nhóm mới | Lặp lại quy trình |

[`scrape_category_api()`](src/moso.py#L507) cũng kết thúc nhóm khi `models` rỗng. Nếu trang đủ 30 tin nhưng thiếu khóa, khóa lặp hoặc trang không có ID mới, code báo lỗi và đánh dấu phiên chưa hoàn tất. [Mục 19](#19-lưu-ý-khi-thu-thập-và-sử-dụng-dữ-liệu) giải thích cách xử lý rate limit.

### 7.5. Từ một tin JSON đến hai bảng CSV

| Trường trong JSON | Xử lý trong Python | Kết quả với tin mẫu |
| --- | --- | --- |
| `_id` | Dùng phát hiện tin trùng | `Ma_goc = demo-1` |
| `pLocation.coordinates` | Đảo từ kinh độ, vĩ độ sang vĩ độ, kinh độ | `Vi_do = 10.77`, `Kinh_do = 106.69` |
| `price` | Chia cho 1.000.000 | `Tong_gia (trieu) = 6000` |
| `pArea` | Lấy diện tích theo m² | `Diện tích = 60` |
| `price` và diện tích | Chia 6.000 triệu đồng cho 60 m² | `Tien_m2 (trieu/m2) = 100` |

Crawler ghi các trường nguồn đã chọn theo từng trang vào JSONL. Sau khi lọc và xử lý trùng, [`crawl()`](src/moso.py#L615) chỉ xuất hai CSV nếu cả ba nhóm hoàn tất và còn tin hợp lệ. Bản `BĐS_HCM_CoMa.csv` giữ 14 cột để truy vết. Bản `BĐS_HCM.csv` bỏ `Link`, `Ma_moso` và `Ma_goc`, còn 11 cột cho bước OSM.

> [!NOTE]
> Đây là cách phiên bản code trong repo sử dụng API nội bộ. Moso có thể thay đổi cấu trúc request hoặc response. Ví dụ hai trang trong notebook dùng dữ liệu giả lập, chạy được khi không có mạng.

## 8. Làm sạch địa chỉ và tọa độ

| Bước | Cách xử lý trong crawler | Lý do |
| --- | --- | --- |
| Ghép địa chỉ | Ghép số nhà, tên đường, phường, quận và thành phố. Bỏ phần trong ngoặc và các giá trị lỗi như `True`, `None` | Giảm khác biệt do định dạng |
| Đọc GeoJSON | Tách `[kinh độ, vĩ độ]` và lưu theo thứ tự `Vi_do`, `Kinh_do` | BallTree nhận vĩ độ trước |
| Kiểm tra tọa độ | Giữ vĩ độ 10,35–11,16 và kinh độ 106,35–107,02. Kiểm tra thêm khoảng cách tới tâm quận theo cấu hình | Phát hiện tọa độ bất thường hoặc lệch xa địa chỉ |
| Kiểm tra địa bàn | Đọc tỉnh và quận/huyện từ nguồn, đối chiếu danh sách cho phép | Hậu tố thành phố được chuẩn hóa tự động nên chưa đủ để xác định địa bàn |
| Chọn nhà ở | Loại địa chỉ bắt đầu bằng “Thửa”. Nhà mặt tiền và nhà hẻm cần số nhà hợp lệ | Chung cư có thể dùng địa chỉ chung của tòa nhà |

Khoảng cách tới tâm quận chỉ hỗ trợ phát hiện điểm bất thường. Dự án chưa đối chiếu từng tin với đường ranh giới hành chính.

## 9. Tính đơn giá và xử lý tin trùng

### 9.1. Giá và diện tích

Chuyển giá từ đồng sang triệu đồng rồi chia cho diện tích. Ví dụ lấy từ notebook 01.

```python
gia_dong = 6_000_000_000
dien_tich = 60
tong_gia_trieu = gia_dong / 1_000_000
tien_m2 = round(tong_gia_trieu / dien_tich, 2)  # 100 triệu đồng/m²
```

Diện tích lấy theo thứ tự ưu tiên `pArea` → `pLandArea` → `pGrossFloorArea`. Cần phân biệt diện tích đất với tổng diện tích sàn khi diễn giải đơn giá.

| Điều kiện trong code | Nhà mặt tiền và nhà hẻm | Chung cư |
| --- | ---: | ---: |
| Diện tích chấp nhận | 10–3.000 m² | 15–500 m² |
| Đơn giá chấp nhận | 5–2.500 triệu đồng/m² | 5–2.500 triệu đồng/m² |

Đây là ngưỡng sàng lọc của dự án. Các tin sát ngưỡng vẫn cần được rà soát.

### 9.2. Hai bước xử lý trùng

1. **Theo mã nguồn.** Bỏ tin thiếu `_id` hoặc có `_id` đã gặp trong cùng phiên. Lưu ID vào `Ma_goc` để tra cứu qua các phiên.
2. **Theo đặc điểm nhà mặt đất.** Giữ tin mới nhất nếu cùng loại hình, địa chỉ chuẩn hóa, tọa độ làm tròn 5 chữ số, diện tích, tổng giá, số phòng ngủ, số phòng tắm và số tầng. Căn hộ khác ID cùng tòa vẫn được giữ.

Bộ dữ liệu có 11.716 mã nguồn riêng biệt. Hai tin có mã khác nhau vẫn có thể cùng rao một căn nhà.

## 10. Thu thập tiện ích từ OpenStreetMap

[spatial.py](src/spatial.py) ưu tiên đọc `osm_amenities_hcm.csv` đã lưu trên máy. Khi cần tải mới, một truy vấn Overpass lấy các đối tượng trong khung `10.35,106.35,11.15,107.05` theo thứ tự nam, tây, bắc, đông. Code đọc tọa độ điểm hoặc tâm hình học do Overpass trả về và giữ địa điểm có `name` hoặc `name:vi`.

| Nhóm | Điều kiện trong truy vấn | Số POI trong cache |
| --- | --- | ---: |
| Trường học | `amenity=school` | 1.109 |
| Bệnh viện | `amenity=hospital` | 137 |
| Chợ, siêu thị và trung tâm thương mại | `amenity=marketplace`, `shop=supermarket` hoặc `shop=mall` | 479 |
| Công viên | `leisure=park` | 205 |
| **Tổng** | **4 nhóm** | **1.930** |

Nhóm mua sắm gồm 201 chợ, 233 siêu thị và 45 trung tâm thương mại theo cột `Loai_OSM` của cache đã kiểm tra.

## 11. Cấu hình trong notebook

Các biến sau ở ô code cuối của từng notebook. Giá trị mặc định đều là `False`.

| Notebook | Biến | Khi đổi thành `True` |
| --- | --- | --- |
| 01 | `RUN_CRAWL` | Thu thập các trang tin từ Moso |
| 02 | `RUN_LOCAL` | Đọc bảng nhà ở và tính đặc trưng tiện ích trong bộ nhớ |
| 02 | `ALLOW_OVERPASS` | Cho phép tải POI khi thiếu cache và đã bật `RUN_LOCAL` |
| 02 | `SAVE_FINAL` | Ghi file Final mới khi đã bật `RUN_LOCAL`. Dừng nếu file đã có |
| 03 | `RUN_LOCAL` | Kiểm tra bốn CSV thật rồi trả về bảng `study` |
| Tùy chọn | `RUN_CHECK` | Truy cập trang tin để kiểm tra link và giá |

---

## 12. Ví dụ trên notebook

### 12.1. Đọc một tin rao

Trong [notebook 01](notebooks/01_moso.ipynb), giữ `RUN_CRAWL = False` và chạy các ô từ trên xuống. Tin giả lập có giá 6 tỷ đồng, diện tích 60 m² và tọa độ GeoJSON `[106.69, 10.77]`.

| Ma_BDS | Vi_do | Kinh_do | Diện tích | Tien_m2 (trieu/m2) |
| --- | ---: | ---: | ---: | ---: |
| NH_0001 | 10,77 | 106,69 | 60 | 100 |

Ví dụ này độc lập với hai CSV ở mục 17. Mã `NH_0001` chỉ có ý nghĩa trong từng lần tạo dữ liệu.

### 12.2. Tìm trường học gần một căn nhà

Chạy [notebook 02](notebooks/02_spatial.ipynb) với thiết lập mặc định. Hàm `demo()` đọc hai CSV mẫu. Có thể thêm ô sau bên dưới ô tạo `sample` để xem riêng tin đầu tiên.

```python
cot = ["Ma_BDS", "min_dist_school_m", "count_school_500m"]
sample.loc[sample["Ma_BDS"] == "NMT_0001", cot]
```

Kết quả là **111,2 m** đến trường gần nhất và **2 trường** trong vòng 500 m. Cả bốn tin vẫn có mặt trong bảng kết quả.

### 12.3. Đối chiếu bốn CSV trên máy

Khi thư mục `data/` chứa dữ liệu thật nằm cạnh repo như [mục 13](#13-cấu-trúc-thư-mục-dữ-liệu-đầu-ra), mở [notebook 03](notebooks/03_audit.ipynb).

1. Trong ô code đầu tiên, thay dòng gán `DATA` bằng `DATA = ROOT.parent / "data"`. Chạy lại ô này để cập nhật đường dẫn.
2. Trong ô cuối, đổi `RUN_LOCAL = False` thành `RUN_LOCAL = True`. Chạy các ô theo thứ tự. Phần đầu minh họa bộ lọc bằng dữ liệu mẫu, phần cuối đọc bốn CSV thật.
3. Sau khi ô cuối chạy thành công, thêm một ô để xem số dòng, số cột và trung vị đơn giá theo loại hình.

```python
print(study.shape)
study.groupby("Loại hình")["Tien_m2 (trieu/m2)"].agg(["size", "median"]).round(2)
```

Kết quả trên bộ dữ liệu đã đối chiếu là `(11510, 19)`. Notebook tính lại từ cache, giữ nguyên bốn CSV và không gọi Moso hay Overpass.

## 13. Cấu trúc thư mục dữ liệu đầu ra

Trên máy đang lưu dự án, repo GitHub và thư mục chứa dữ liệu thật nằm cùng cấp.

```text
Project_BĐS/
├── hcmc-housing-hedonics/             # Repo GitHub ở mục 4
│   └── data/sample/                   # Dữ liệu minh họa
└── data/                              # Bốn CSV thật trên máy
    ├── properties/
    │   ├── BĐS_HCM_CoMa.csv           # Bảng truy vết tin
    │   └── BĐS_HCM.csv                # Bảng gọn cho bước OSM
    ├── amenities/
    │   └── osm_amenities_hcm.csv      # Cache dùng lại khi tính khoảng cách
    └── Final/
        └── BĐS_HCM_Final.csv          # Bảng đã ghép đặc trưng
```

| File hoặc biến | Dòng | Cột | Dùng để làm gì? |
| --- | ---: | ---: | --- |
| `BĐS_HCM_CoMa.csv` | 11.716 | 14 | Kiểm tra mã nguồn, mã ngắn và link |
| `BĐS_HCM.csv` | 11.716 | 11 | Tính đặc trưng từ vị trí nhà |
| `osm_amenities_hcm.csv` | 1.930 | 8 | Tra cứu vị trí tiện ích theo nhóm |
| `BĐS_HCM_Final.csv` | 11.716 | 19 | Lưu 11 cột nhà ở và 8 cột không gian |
| `study` | 11.510 | 19 | DataFrame trong bộ nhớ sau khi lọc địa bàn |

**File phát sinh theo phiên.** Crawler hiện có thể ghi `moso_<phiên>_raw.jsonl` chứa từng tin với các trường đã chọn và `summary_moso_<phiên>.json` chứa thống kê. Nhánh kiểm tra link có thể ghi `BĐS_HCM_KiemLink_<mã>.csv` và `BĐS_HCM_DaLoc.csv`. Các file phát sinh này không có trong bộ CSV đang đối chiếu.

## 14. Schema bảng Properties

Bảng `BĐS_HCM.csv` gồm **11.716 tin và 11 cột**. Mỗi dòng là một tin rao đã chuẩn hóa. `Ma_BDS` là khóa chính trong một phiên thu thập. Bảng dưới ghi kiểu dữ liệu khi pandas đọc CSV và số ô trống của từng cột.

| Tên cột | Kiểu | Ô trống | Ý nghĩa và cách tạo |
| --- | --- | ---: | --- |
| `Ma_BDS` | `str` | 0 | Mã theo phiên, gồm tiền tố loại nhà và số thứ tự |
| `Dia_chi` | `str` | 0 | Địa chỉ đã chuẩn hóa để kiểm tra địa bàn |
| `Vi_do` | `float64` | 0 | Vĩ độ theo độ thập phân |
| `Kinh_do` | `float64` | 0 | Kinh độ theo độ thập phân |
| `Tong_gia (trieu)` | `float64` | 0 | Giá rao quy đổi sang triệu đồng |
| `Tien_m2 (trieu/m2)` | `float64` | 0 | **Biến mục tiêu** bằng tổng giá triệu đồng chia cho diện tích |
| `Loại hình` | `str` | 0 | Nhà mặt tiền, nhà hẻm hoặc nhà chung cư |
| `Số phòng ngủ` | `float64` | 4.895 | Số phòng ngủ lấy từ `pNumberOfBedrooms` |
| `Số phòng tắm` | `float64` | 5.055 | Số phòng tắm lấy từ `pNumberOfBathrooms` |
| `Số tầng` | `float64` | 3.687 | Lấy từ `pNumberOfFloors`. Code gán 1 cho căn hộ thiếu số tầng hoặc ghi 0 |
| `Diện tích` | `float64` | 0 | Diện tích tính bằng m² dùng làm mẫu số |

Ô trống ở số phòng hoặc số tầng biểu thị thiếu thông tin. Điền 0 có thể khiến mô hình hiểu nhầm rằng căn nhà không có phòng hoặc tầng đó. `Ngay_dang` được dùng khi chọn tin mới nhất rồi bỏ trước khi ghi CSV.

## 15. Schema bảng Amenities

Mỗi dòng trong `osm_amenities_hcm.csv` biểu diễn một đối tượng bản đồ. Cả 8 cột của cache hiện tại đều đủ giá trị trên 1.930 dòng.

| Tên cột | Kiểu | Vai trò | Ví dụ hoặc phân bố |
| --- | --- | --- | --- |
| `OSM_ID` | `int64` | Mã đối tượng từ OpenStreetMap | Số nguyên |
| `Loai` | `str` | Nhóm dùng để tạo BallTree | `school`, `hospital`, `market_supermarket`, `park` |
| `Ten` | `str` | Tên hiển thị của địa điểm | `Trường mẫu A` trong file minh họa |
| `Vi_do` | `float64` | Vĩ độ của điểm đại diện | 10,771 trong file mẫu |
| `Kinh_do` | `float64` | Kinh độ của điểm đại diện | 106,690 trong file mẫu |
| `Kieu_hinh_hoc` | `str` | Dạng hình học trong cache | 503 `point` và 1.427 `polygon` |
| `Loai_OSM` | `str` | Loại gốc trước khi gộp nhóm | `marketplace`, `supermarket`, `mall` |
| `Quan_huyen_cu` | `str` | Nhãn địa bàn của POI | Quận 1, TP Thủ Đức… |

**Lưu ý về schema.** Code tải OSM hiện tại ghi 5 cột đầu. Ba cột cuối có sẵn trong cache đã kiểm tra. Hàm đọc chấp nhận cả hai dạng. Khi tính khoảng cách, BallTree dùng `Loai`, `Vi_do` và `Kinh_do`.

### 15.1. Schema tổng hợp Final

`BĐS_HCM_Final.csv` có **11.716 dòng × 19 cột**. Mỗi `Ma_BDS` xuất hiện đúng một lần. Pipeline giữ nguyên 11 cột của [Properties](#14-schema-bảng-properties) và tính thêm 8 cột từ tọa độ nhà và [Amenities](#15-schema-bảng-amenities).

Với mỗi nhóm tiện ích, `min_dist_*_m` đo khoảng cách đến điểm gần nhất trong toàn bộ dữ liệu OSM đã tải. `count_*_500m` chỉ đếm các điểm cách nhà **tối đa 500 m**. Vì vậy, một căn nhà có thể có 0 trường trong bán kính nhưng vẫn biết trường gần nhất cách bao xa.

| Tên cột trong Final | Kiểu | Ô trống | Ý nghĩa |
| --- | --- | ---: | --- |
| `Ma_BDS` | `str` | 0 | Mã tin duy nhất trong phiên, dùng để đối chiếu với Properties |
| `Dia_chi` | `str` | 0 | Địa chỉ đã chuẩn hóa |
| `Vi_do` | `float64` | 0 | Vĩ độ của nhà |
| `Kinh_do` | `float64` | 0 | Kinh độ của nhà |
| `Tong_gia (trieu)` | `float64` | 0 | Tổng giá rao, triệu đồng |
| `Tien_m2 (trieu/m2)` | `float64` | 0 | Đơn giá rao, triệu đồng/m² (biến mục tiêu) |
| `Loại hình` | `str` | 0 | Nhà mặt tiền, nhà hẻm hoặc chung cư |
| `Số phòng ngủ` | `float64` | 4.895 | Số phòng ngủ |
| `Số phòng tắm` | `float64` | 5.055 | Số phòng tắm |
| `Số tầng` | `float64` | 3.687 | Số tầng |
| `Diện tích` | `float64` | 0 | Diện tích tính đơn giá, m² |
| `min_dist_school_m` | `float64` | 0 | Khoảng cách đến trường gần nhất (m) |
| `count_school_500m` | `int64` | 0 | Số trường trong 500 m |
| `min_dist_hospital_m` | `float64` | 0 | Khoảng cách đến bệnh viện gần nhất (m) |
| `count_hospital_500m` | `int64` | 0 | Số bệnh viện trong 500 m |
| `min_dist_market_supermarket_m` | `float64` | 0 | Khoảng cách đến điểm mua sắm gần nhất (m) |
| `count_market_supermarket_500m` | `int64` | 0 | Số chợ, siêu thị và trung tâm thương mại trong 500 m |
| `min_dist_park_m` | `float64` | 0 | Khoảng cách đến công viên gần nhất (m) |
| `count_park_500m` | `int64` | 0 | Số công viên trong 500 m |

**Ví dụ từ [dữ liệu mẫu](#173-sau-khi-chạy-balltree)** — Tin `NMT_0001` gần hai trường, cách 111,2 m và 333,6 m. Final ghi một dòng với `min_dist_school_m = 111.2` và `count_school_500m = 2`.

## 16. Quan hệ giữa Properties và Amenities

Một tin có thể gần nhiều tiện ích và một tiện ích có thể gần nhiều tin. Đây là quan hệ **nhiều–nhiều (N–N)**. Bảng Amenities không có `Ma_BDS`. Để xác định các cặp, ta dùng tọa độ của hai bên và chọn các điểm có khoảng cách Haversine **≤ 500 m**.

[![Sơ đồ gồm 11 cột Properties, 8 cột Amenities và 20 cột chi tiết của mỗi cặp trong 500 m](reports/property-amenity-erd.svg)](reports/property-amenity-erd.svg)

[Mở sơ đồ ở kích thước đầy đủ](reports/property-amenity-erd.svg)

### 16.1. Schema chi tiết của từng cặp nhà và tiện ích

`PROPERTY_AMENITY_500M` trong sơ đồ là **bảng chi tiết minh họa**. Mỗi dòng trả lời câu hỏi “Tin nào gần tiện ích nào, cách bao nhiêu mét?”. Bảng có 20 cột khi lấy đủ thông tin từ hai nguồn.

| Nguồn | Số cột | Các cột trong bảng chi tiết |
| --- | ---: | --- |
| Properties · định danh và vị trí | 4 | `Ma_BDS`, `Dia_chi`, `Vi_do_BDS`, `Kinh_do_BDS` |
| Properties · giá và đặc điểm nhà | 7 | `Tong_gia (trieu)`, `Tien_m2 (trieu/m2)`, `Loại hình`, `Số phòng ngủ`, `Số phòng tắm`, `Số tầng`, `Diện tích` |
| Amenities · địa điểm | 5 | `OSM_ID`, `Loai`, `Ten`, `Vi_do_POI`, `Kinh_do_POI` |
| Amenities · thông tin bổ sung trong cache | 3 | `Kieu_hinh_hoc`, `Loai_OSM`, `Quan_huyen_cu` |
| Tính từ hai cặp tọa độ | 1 | `Khoang_cach_m` (`float64`), khoảng cách theo mét trước khi làm tròn |

Hậu tố `_BDS` và `_POI` phân biệt tọa độ nhà với tọa độ tiện ích trong bảng chi tiết. Tên cột trong hai CSV nguồn vẫn là `Vi_do` và `Kinh_do`.

- **Khóa chính (PK)** của mỗi cặp là bộ (`Ma_BDS`, `OSM_ID`). Mỗi cặp chỉ xuất hiện một lần trong phiên đang xét.
- **Khóa ngoại (FK)** gồm `Ma_BDS` tham chiếu Properties và `OSM_ID` tham chiếu Amenities. Mỗi tin hoặc tiện ích có thể tham gia từ 0 đến nhiều cặp.
- **Nếu lưu trong SQL**, bảng liên kết chỉ cần hai mã và `Khoang_cach_m`. Có thể dùng `JOIN` để lấy đủ 20 cột khi cần tra cứu, tránh lưu lặp địa chỉ, giá và tên tiện ích.

> [!NOTE]
> Pipeline hiện tính [Final](#151-schema-tổng-hợp-final) trực tiếp bằng BallTree. Bảng chi tiết chỉ mô tả quan hệ, chưa được ghi thành CSV hay bảng SQL. `OSM_ID` duy nhất trong cache hiện tại. Khi mở rộng nguồn OSM, cần giữ thêm loại đối tượng (`node`, `way`, `relation`) để tránh trùng ID giữa các loại.

### 16.2. Ví dụ từ hai CSV mẫu

Trích bốn cột để theo dõi từng cặp trong [dữ liệu mẫu](data/sample/).

| Ma_BDS | OSM_ID | Tên tiện ích | Khoảng cách (m) |
| --- | ---: | --- | ---: |
| NMT_0001 | 1 | Trường mẫu A | 111,2 |
| NMT_0001 | 2 | Trường mẫu B | 333,6 |
| NH_0001 | 5 | Công viên mẫu | 0,0 |
| NCC_0001 | 4 | Siêu thị mẫu | 109,2 |
| NCC_0002 | 4 | Siêu thị mẫu | 109,2 |

Đọc theo cột đầu, tin `NMT_0001` gần hai trường. Đọc theo cột thứ hai, siêu thị có `OSM_ID = 4` gần cả hai căn hộ. Đây là hai chiều của quan hệ nhiều–nhiều. Nếu lưu một dòng cho mỗi cặp thì quan hệ từ tin rao đến các dòng chi tiết là **1–N**.

Trên **11.716 tin** và **1.930 POI** thật, truy vấn trong 500 m cho ra **80.672 cặp**. Có 10.184 tin gần ít nhất hai POI và 1.580 POI gần ít nhất hai tin. Cả 791 tin không có POI trong bán kính vẫn được giữ trong Final.

### 16.3. Từ nhiều cặp về một dòng cho mỗi tin

**Dùng [Final](#151-schema-tổng-hợp-final) để phân tích đơn giá.** Nếu tính trung bình giá trên bảng chi tiết, một tin gần 10 tiện ích sẽ được tính 10 lần, còn tin không gần tiện ích nào sẽ bị bỏ sót.

[Hàm tính trong spatial.py](src/spatial.py#L141) tổng hợp trực tiếp bằng BallTree. Final giữ 11.716 dòng, mỗi dòng có 11 cột nhà ở và 8 cột tiện ích. [Xem sơ đồ xử lý](reports/spatial-join.svg).

**Bán kính 500 m chỉ dùng để đếm.** Khoảng cách gần nhất được tìm trên toàn bộ nhóm tiện ích trong cache. Ví dụ, trường gần nhất cách 1.341,3 m thì số trường trong 500 m bằng 0, nhưng khoảng cách vẫn là 1.341,3 m.

1. Chuyển vĩ độ và kinh độ từ độ sang radian. Dựng một cây tìm kiếm cho từng nhóm tiện ích.
2. Dùng `query(k=1)` tìm điểm gần nhất. Nhân khoảng cách góc với 6.371.000 m rồi làm tròn đến 0,1 m.
3. Dùng `query_radius` với bán kính `500 / 6_371_000` radian để đếm điểm. Phép đếm sử dụng khoảng cách trước khi làm tròn và có thể tính cả POI ở quận bên cạnh.

| Nhóm | Khoảng cách gần nhất, mét · `float64` | Số địa điểm trong 500 m · `int64` |
| --- | --- | --- |
| Trường học | `min_dist_school_m` | `count_school_500m` |
| Bệnh viện | `min_dist_hospital_m` | `count_hospital_500m` |
| Chợ, siêu thị và trung tâm thương mại | `min_dist_market_supermarket_m` | `count_market_supermarket_500m` |
| Công viên | `min_dist_park_m` | `count_park_500m` |

Chỉ dùng `Ma_BDS` để đối chiếu các bảng **trong cùng phiên** vì số thứ tự có thể thay đổi giữa các lần thu thập.

## 17. Ví dụ dữ liệu đầu vào và đầu ra

Các bảng dưới dùng dữ liệu giả lập trong [data/sample](data/sample/). Chỉ hiển thị những cột cần để kiểm tra phép tính.

### 17.1. Tin nhà ở

| Ma_BDS | Loại hình | Vi_do | Kinh_do | Diện tích (m²) | Tổng giá (triệu) | Đơn giá (triệu/m²) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| NMT_0001 | Nhà mặt tiền | 10,770 | 106,690 | 60 | 15.000 | 250 |
| NH_0001 | Nhà hẻm | 10,780 | 106,680 | 40 | 4.800 | 120 |
| NCC_0001 | Nhà chung cư | 10,760 | 106,700 | 70 | 4.200 | 60 |
| NCC_0002 | Nhà chung cư | 10,760 | 106,700 | 85 | 5.100 | 60 |

### 17.2. Điểm tiện ích

| OSM_ID | Loai | Ten | Vi_do | Kinh_do |
| ---: | --- | --- | ---: | ---: |
| 1 | school | Trường mẫu A | 10,771 | 106,690 |
| 2 | school | Trường mẫu B | 10,773 | 106,690 |
| 3 | hospital | Bệnh viện mẫu | 10,786 | 106,680 |
| 4 | market_supermarket | Siêu thị mẫu | 10,760 | 106,701 |
| 5 | park | Công viên mẫu | 10,780 | 106,680 |

### 17.3. Sau khi chạy BallTree

| Ma_BDS | Trường gần nhất (m) | Trường trong 500 m | Điểm mua sắm gần nhất (m) | Điểm mua sắm trong 500 m |
| --- | ---: | ---: | ---: | ---: |
| NMT_0001 | 111,2 | 2 | 1.637,2 | 0 |
| NH_0001 | 1.341,3 | 0 | 3.195,0 | 0 |
| NCC_0001 | 1.639,9 | 0 | 109,2 | 1 |
| NCC_0002 | 1.639,9 | 0 | 109,2 | 1 |

Hai căn hộ có cùng tọa độ nên nhận cùng kết quả về tiện ích. Chúng vẫn là hai dòng riêng với diện tích và tổng giá khác nhau. Riêng `NMT_0001` có điểm mua sắm gần nhất cách 1.637,2 m nên số điểm mua sắm trong 500 m bằng 0.

## 18. Nhật ký xử lý và kết quả đối chiếu

### 18.1. Kết quả chạy trên bốn CSV

Trích các dòng do [audit.py](src/audit.py) và [spatial.py](src/spatial.py) in ra ngày 20/12/2026 khi dùng lại cache trên máy.

```text
Ma_BDS: thiếu 0, trùng 0
Ma_goc: thiếu 0, trùng 0
Link: thiếu 0, trùng 0
Bảng có mã và bản gọn khớp trên 11 cột.
Tọa độ thiếu/ngoài khung: 0. Địa chỉ thửa đất trong khung: 0.
♻️ Dùng 1930/1930 tiện ích từ osm_amenities_hcm.csv (bỏ 0 dòng ngoài danh mục).
BallTree: 11716 → 11716 dòng, 19 cột.
Final khớp hoàn toàn với kết quả tính lại: 11,716 × 19.
Phạm vi nghiên cứu: 11716 → 11510 tin. Ngoài phạm vi: {'hóc môn': 154, 'củ chi': 48, 'cần giờ': 4}
```

Dòng `Link: thiếu 0, trùng 0` chỉ xác nhận cột link đầy đủ và duy nhất trong file. Trạng thái tin trên website cần kiểm tra riêng.

### 18.2. Cách đọc báo cáo của một phiên thu thập

Khi chạy crawler, mỗi loại nhà có nhật ký ở trang đầu, mỗi 20 trang và khi hết trang. Báo cáo tổng hợp có các trường sau.

| Trường | Cách đọc |
| --- | --- |
| `hoan_tat` | Cả ba nhóm đã duyệt xong hay còn nhóm dừng giữa chừng |
| `nhom` | Số trang, số tin đã tải, số tin giữ trước khi gộp và lỗi của từng nhóm |
| `loai_theo_ly_do` | Số tin bị loại theo từng nguyên nhân, chẳng hạn thiếu ID, sai giá hoặc trùng |
| `so_dong_sach` | Số tin còn lại sau khi áp dụng các quy tắc lọc |
| `giu_theo_loai`, `giu_theo_quan_huyen` | Phân bố dữ liệu sau xử lý |
| `phan_tram_khuyet` | Tỷ lệ thiếu của từng cột |
| `thoi_gian_giay` | Thời gian chạy của phiên |

Bộ file hiện có bắt đầu từ hai bảng tin đã chuẩn hóa. Thiếu nhật ký của phiên thu thập ban đầu nên chưa xác định được tổng số tin API trả về trước lọc hoặc số tin mất ở từng quy tắc.

## 19. Lưu ý khi thu thập và sử dụng dữ liệu

> [!WARNING]
> Chỉ chạy thu thập khi có quyền truy cập nguồn. Để kiểm tra lại bộ dữ liệu hiện có, dùng notebook 03 và cache trên máy. Không cần tải lại hơn 11.000 tin.

| Tình huống | Cách xử lý hiện tại |
| --- | --- |
| Moso giới hạn tần suất hoặc gặp lỗi tạm thời | Nghỉ 0,4 giây giữa các trang. Tối đa 4 lần gọi cho một trang, tăng thời gian chờ và đọc `Retry-After`. Dừng khi máy chủ yêu cầu chờ hơn 60 giây. |
| Phiên thu thập gián đoạn | Chỉ xuất hai CSV khi cả ba nhóm đã hoàn tất và còn dòng hợp lệ. File JSONL và báo cáo giúp tra cứu tiến độ. |
| Đã có dữ liệu trên máy | Crawler mặc định chặn ghi đè hai bảng tin. Bước OSM dùng lại cache và dừng nếu được yêu cầu ghi Final vào file đã tồn tại. |
| Overpass trả HTTP 429 | Dừng tải. Khi thiếu cache và chưa bật tải, notebook báo thiếu file. |
| Cần kiểm tra link | [check_links.py](src/check_links.py) đợi 0,5 giây giữa các link, lưu theo lô tối đa 100 tin và gắn tiến độ với nội dung CSV đầu vào. |

**Giới hạn của bước kiểm tra link.** Khi được bật, notebook lấy mẫu 10 tin và gọi hai link hiệu chuẩn nếu có tin cần kiểm tra. Giá được xem là khớp khi có một mức giá trên trang lệch không quá mức lớn hơn giữa 50 triệu đồng và 0,5% tổng giá. Một trang có thể hiển thị nhiều mức giá nên cần xem lại các trường hợp nghi vấn. Bước 02 vẫn dùng `BĐS_HCM.csv`.

**Giới hạn của OSM.** Địa điểm thiếu tên có thể bị bỏ qua. Với công viên hoặc khuôn viên bệnh viện, khoảng cách đến tâm có thể khác khoảng cách đến cổng. Đường chim bay cũng chưa phản ánh thời gian di chuyển.

**Bảo vệ dữ liệu.** Bảng phân tích không chứa thông tin chủ nhà. Địa chỉ, tọa độ, link thật, phản hồi API và cache nằm trên máy. GitHub chỉ lưu hai CSV giả lập và các thống kê tổng hợp.

## 20. Kết quả tiền xử lý và tổng hợp dữ liệu

### 20.1. Số dòng qua từng bước

| Thao tác | Trước | Sau | Kết quả |
| --- | ---: | ---: | --- |
| Tạo bản gọn từ bảng có mã | 11.716 × 14 | 11.716 × 11 | Bỏ `Link`, `Ma_moso` và `Ma_goc` khỏi bản gọn, vẫn giữ tại bảng có mã |
| Kiểm tra tọa độ và tiền tố địa chỉ | 11.716 × 11 | 11.716 × 11 | Không có dòng bị loại thêm |
| Chọn POI thuộc bốn nhóm | 1.930 × 8 | 1.930 × 8 | Dùng toàn bộ cache hiện tại |
| Tính đặc trưng không gian | 11.716 × 11 | 11.716 × 19 | Thêm 4 khoảng cách và 4 số đếm |
| Đối chiếu với Final đã lưu | 11.716 × 19 | 11.716 × 19 | Khớp thứ tự, giá trị và vị trí ô trống |
| Chọn địa bàn nghiên cứu | 11.716 × 19 | **11.510 × 19** | Loại 154 tin Hóc Môn, 48 tin Củ Chi và 4 tin Cần Giờ trong bộ nhớ |

### 20.2. Cơ cấu và đơn giá trong mẫu nghiên cứu

| Loại hình | Final | Ngoài phạm vi | Còn lại | Tỷ trọng | Trung vị đơn giá (triệu đồng/m²) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Nhà hẻm | 6.251 | 126 | 6.125 | 53,21% | 141,41 |
| Nhà mặt tiền | 5.273 | 80 | 5.193 | 45,12% | 279,50 |
| Nhà chung cư | 192 | 0 | 192 | 1,67% | 58,51 |
| **Tổng** | **11.716** | **206** | **11.510** | **100%** | — |

Hai nhóm nhà mặt đất chiếm 98,33% mẫu. Chỉ có 192 tin chung cư nên cần xem riêng kết quả của nhóm này khi đánh giá mô hình. Các trung vị chưa điều chỉnh theo vị trí, diện tích và đặc điểm nhà.

### 20.3. Tiện ích quanh 11.510 tin sau lọc

| Nhóm | Trung vị khoảng cách gần nhất | Tin có ít nhất 1 POI trong 500 m | Tỷ lệ |
| --- | ---: | ---: | ---: |
| Trường học | 225,40 m | 10.123 | 87,95% |
| Chợ, siêu thị và trung tâm thương mại | 337,70 m | 8.549 | 74,27% |
| Bệnh viện | 653,65 m | 4.284 | 37,22% |
| Công viên | 640,00 m | 3.972 | 34,51% |

Một nhà có thể gần nhiều nhóm tiện ích. Các tỷ lệ trên dùng 11.510 tin sau lọc. [Báo cáo chất lượng](reports/data_quality.md) dùng đủ 11.716 tin cho bảng tiện ích để đối chiếu trực tiếp với file Final.

### 20.4. Dữ liệu còn thiếu

| Trường | Thiếu trên 11.716 tin | Thiếu trên 11.510 tin | Tỷ lệ thiếu sau lọc |
| --- | ---: | ---: | ---: |
| Số phòng ngủ | 4.895 | 4.892 | 42,50% |
| Số phòng tắm | 5.055 | 5.051 | 43,88% |
| Số tầng | 3.687 | 3.684 | 32,01% |

**Nếu bỏ mọi dòng thiếu ít nhất một trong ba trường trên, mẫu chỉ còn 6.439 tin.** Khi đó mất 5.071 tin, tương đương 44,06% mẫu. Các nhóm thiếu có giao nhau nên không thể cộng thẳng số ô trống để tính số tin bị mất.

### 20.5. Công việc tiếp theo

1. **Rà soát dữ liệu đầu vào.** Kiểm tra việc gộp `detached_house` và `alley` vào nhóm nhà hẻm, nguồn diện tích và các mức đơn giá sát ngưỡng.
2. **Xử lý thiếu dữ liệu.** So sánh tỷ lệ thiếu theo loại nhà và địa bàn. Khi chia dữ liệu, chỉ học quy tắc điền khuyết trên tập huấn luyện.
3. **Ước lượng mô hình Hedonic.** So sánh mô hình dùng đặc điểm nhà và khu vực với mô hình có thêm 8 đặc trưng tiện ích trên cùng mẫu dữ liệu. Loại tổng giá khỏi biến đầu vào vì tổng giá và diện tích xác định trực tiếp đơn giá.
4. **Đánh giá theo không gian.** Giữ các tin cùng tòa hoặc cùng vị trí trong một tập khi chia dữ liệu. Báo cáo sai số theo từng loại hình trước khi diễn giải mối liên hệ giữa tiện ích và giá.

[Quay lại mục lục](#mục-lục)
