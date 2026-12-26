<a id="top"></a>

<div align="center">

# Giá nhà ở và tiện ích đô thị tại TP.HCM

**HCMC Housing Hedonics** · MOSO × OpenStreetMap

[Chạy thử](#demo) · [Sơ đồ dữ liệu](#erd) · [Truy vấn mẫu](#examples) · [Chất lượng dữ liệu](#quality)

</div>

| Tin rao | Địa điểm | Nhóm tiện ích | Cặp trong 5 km |
| ---: | ---: | ---: | ---: |
| **10.661** | **2.861** | **8** | **6.854.037** |

> **Bản dữ liệu ngày 25/12/2026** · Nhóm đã bàn giao dữ liệu trên Neon PostgreSQL. Bạn có thể chạy thử trên hai CSV giả lập trong repo mà không cần tài khoản cloud.

<a id="toc"></a>

## Mục lục

| Tổng quan và thiết lập | Thu thập và xử lý | Đầu ra và schema |
| --- | --- | --- |
| [1. Giới thiệu dự án](#overview) | [7. API tin rao MOSO](#moso) | [13. Cấu trúc thư mục đầu ra](#outputs) |
| [2. Mục tiêu và lộ trình](#roadmap) | [8. Overpass API và OpenStreetMap](#osm) | [14. Mô tả dataset Properties](#properties) |
| [3. Phạm vi nghiên cứu](#scope) | [9. Làm sạch và lọc trùng](#cleaning) | [15. Mô tả dataset Amenities](#amenities) |
| [4. Cấu trúc project](#project) | [10. Tính khoảng cách Haversine](#distance) | [16. Quan hệ giữa Properties và Amenities](#erd) |
| [5. Kiến trúc dữ liệu](#pipeline) | [11. Nạp dữ liệu vào PostgreSQL](#postgres) | [17. Ví dụ dữ liệu và kết quả JOIN](#examples) |
| [6. Thiết lập môi trường](#demo) | [12. Kiểm tra chất lượng dữ liệu](#quality) | [↑ Đầu trang](#top) |

---

<a id="overview"></a>

## 1. Giới thiệu dự án

Hai căn nhà cùng khu vực, loại hình và diện tích có đơn giá rao bán chênh lệch bao nhiêu khi một căn gần trường học hoặc công viên hơn?

Dự án ghép tin rao **MOSO** với địa điểm **OpenStreetMap** bằng tọa độ. Nhóm lưu từng cặp tin và tiện ích để có thể thay đổi bán kính phân tích mà không cần thu thập lại dữ liệu. Biến mục tiêu của mô hình Hedonic Pricing là **đơn giá rao bán theo m²**.

---

<a id="roadmap"></a>

## 2. Mục tiêu và lộ trình

| Giai đoạn | Kết quả cần đạt | Trạng thái |
| --- | --- | --- |
| 01 · Thu thập | Lấy tin rao, tọa độ và tám nhóm tiện ích | Hoàn thành |
| 02 · Chuẩn hóa | Kiểm tra địa chỉ, giữ tin đại diện, bảo toàn mã | Hoàn thành |
| 03 · Lưu trữ | Tạo ba bảng PostgreSQL, tính khoảng cách và kiểm tra khóa | Hoàn thành |
| 04 · Bàn giao | Restore lên Neon, thử tài khoản DA và View dùng chung | Hoàn thành |
| 05 · Phân tích | So sánh các bán kính, ước lượng mô hình và kiểm tra độ nhạy | Tiếp theo |

<a id="next"></a>

---

<a id="scope"></a>

## 3. Phạm vi nghiên cứu

| Tiêu chí | Phạm vi |
| --- | --- |
| Địa bàn | 22 khu vực theo địa giới TP.HCM cũ. Tiện ích sát biên có thể nằm ngoài địa bàn |
| Loại hình | 5.743 nhà hẻm · 4.709 nhà mặt tiền · 209 căn hộ chung cư |
| Đơn vị | Tổng giá theo triệu đồng, đơn giá theo triệu đồng/m², diện tích theo m², khoảng cách theo mét |
| Bán kính dự kiến | 50, 100, 200, 500, 1.000, 2.000 và 5.000 m |
| Giới hạn | Giá rao có thể khác giá giao dịch. Khoảng cách đường chim bay có thể khác quãng đường đi bộ |

---

<a id="project"></a>

## 4. Cấu trúc project

```text
hcmc-housing-hedonics/
├── .gitignore
├── README.md
├── notebooks/
│   ├── 01_moso_extraction.ipynb
│   ├── 02_osm_extraction.ipynb
│   └── 03_postgresql_ingestion.ipynb
├── sql/
│   ├── 01_create_tables.sql
│   ├── 02_calculate_distances.sql
│   ├── 03_create_views.sql
│   └── 04_data_validation.sql
└── data/
    └── sample/
        ├── properties.csv
        └── amenities.csv
```

[Notebook](notebooks/) chứa các bước xử lý bằng Python. [SQL](sql/) định nghĩa cấu trúc lưu trữ và các truy vấn kiểm tra. [Thư mục đầu ra](#outputs) mô tả riêng những file phát sinh khi chạy với nguồn thật.

---

<a id="pipeline"></a>

## 5. Kiến trúc dữ liệu

```mermaid
flowchart LR
    M[MOSO API] --> R[Raw JSONL] --> P[properties]
    O[Overpass API] --> A[amenities]
    P --> D[Khoảng cách đến 5 km]
    A --> D
    D --> V[View phân tích]
    P --> V
    A --> V
```

Dữ liệu nhà và địa điểm được chuẩn hóa riêng. PostgreSQL liên kết hai nguồn qua bảng khoảng cách. View cho phép xem tên tiện ích cạnh giá và diện tích của từng tin.

---

<a id="demo"></a>

## 6. Thiết lập môi trường

Dùng Python 3.13 và một kernel riêng. Trên macOS hoặc Linux, chạy từ thư mục gốc của repo.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install pandas numpy requests "psycopg[binary]" ipykernel jupyterlab
python -m jupyterlab
```

Chọn kernel của môi trường vừa tạo. Mở từng notebook và chạy **Restart Kernel → Run All** từ thư mục gốc hoặc `notebooks/`. Giữ cấu hình mặc định để chạy không cần mạng, Docker hoặc tài khoản database.

| Thứ tự | Kiểm tra khi clone mới | Khi có nguồn riêng |
| --- | --- | --- |
| [01 · MOSO](notebooks/01_moso_extraction.ipynb) | Đọc GeoJSON giả lập và kiểm tra đơn giá. Bật `RUN_EXTENDED_TESTS` để thử thêm tình huống địa chỉ | Đọc raw và đối chiếu CoMa. Không tự tải bù khi thiếu raw |
| [02 · OSM](notebooks/02_osm_extraction.ipynb) | Kiểm tra lề vùng, tám nhóm và bán kính của mẫu | Dùng `USE_SAMPLE = False`. Chỉ bật `ALLOW_OVERPASS` khi cần tải mới |
| [03 · PostgreSQL](notebooks/03_postgresql_ingestion.ipynb) | Kiểm tra hai CSV, ánh xạ và thử Haversine trong bộ nhớ | Duyệt đích và chính sách ghi trước khi kết nối |

**Kết quả mẫu** · 6 tin × 10 địa điểm tạo 60 tổ hợp. Có 6 cặp trong 500 m, 39 cặp trên 500 m đến 5 km và 15 cặp ngoài phạm vi. PostgreSQL chỉ lưu 45 cặp đầu.

---

<a id="7-thu-thập-tin-rao-từ-moso"></a>
<a id="moso"></a>

## 7. API tin rao MOSO

[Notebook 01](notebooks/01_moso_extraction.ipynb) gửi JSON đến `POST https://moso.vn/api`. Đây là endpoint mà website sử dụng để hiển thị danh sách tin.

### Tìm đúng request trên trình duyệt

1. Mở trang tìm nhà trên MOSO, vào **DevTools → Network → Fetch/XHR** và xóa log cũ.
2. Đổi bộ lọc từ nhà mặt tiền sang chung cư. Chọn request `/api` và kiểm tra phương thức trong **Headers**.
3. Đọc **Payload** để tìm `action = find`, `modelName = Transaction` và điều kiện `pTypeLvl0`. Request `count` chỉ trả số lượng.
4. Đối chiếu một tin trong **Response** với giá, diện tích và địa chỉ trên trang. So sánh khóa phân trang khi tải thêm tin.

| Loại hình | Giá trị truyền vào `tao_payload()` | Tiền tố mã |
| --- | --- | --- |
| Nhà mặt tiền | `["frontage"]` | `NMT` |
| Nhà hẻm | `["detached_house", "alley"]` | `NH` |
| Nhà chung cư | `["apartment"]` | `NCC` |

### Xem payload mà không gọi mạng

```python
# Chạy sau ô định nghĩa hàm trong notebook 01
payload = tao_payload(["apartment"])
print(payload["filter"]["pTypeLvl0"])
print(payload["options"]["limit"])  # 30
```

Notebook sắp xếp giảm dần theo `_publishedAt` và `_id`, chuyển `meta.nextPageKey` sang `options.pageKey` của trang sau và nghỉ 0,4 giây giữa các request. Khi gặp HTTP 429, kiểm tra `Retry-After`. Nếu phiên tải dở, giữ nguyên bộ dữ liệu hoàn chỉnh trước đó.

Giữ `USE_EXISTING_RAW = True` để xử lý lại dữ liệu đã lưu. Chỉ chuyển sang `False` khi được phép tải mới. `DRY_RUN` kiểm soát việc ghi file, vì vậy cần kiểm tra riêng cờ gọi mạng.

---

<a id="osm"></a>

## 8. Overpass API và OpenStreetMap

[Notebook 02](notebooks/02_osm_extraction.ipynb) gửi truy vấn Overpass QL qua tham số `data` đến `https://overpass-api.de/api/interpreter`. Ví dụ dưới đây minh họa riêng nhóm trường học ở một vùng nhỏ.

```text
[out:json][timeout:25];
nwr["amenity"="school"](10.76,106.68,10.78,106.70);
out center;
```

1. **Khoanh vùng.** Thứ tự tọa độ là Nam, Tây, Bắc, Đông. Phiên bàn giao dùng khung `(10.30, 106.30, 11.21, 107.07)` để bao phủ cả nhà sát biên.
2. **Đọc kết quả.** Duyệt `elements`, lấy tọa độ node hoặc điểm đại diện của way và relation. Ưu tiên tên tiếng Việt và đối chiếu tag với tên cơ sở.
3. **Lọc và gộp.** Loại sân tập lái bị nhận nhầm là trường học. Kiểm tra địa chỉ và đường bao để tránh đếm từng nhà lồng như một chợ riêng. Giữ các chi nhánh khác vị trí.
4. **Kiểm tra khoảng cách.** Khi thu thập, chỉ giữ địa điểm hợp lệ trong 5 km của ít nhất một tin. Thiếu quận cũ chưa đủ để loại một điểm sát biên.

Nguồn bản đồ © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), giấy phép ODbL. Mức độ bao phủ phụ thuộc vào dữ liệu được đóng góp và quy tắc lọc địa điểm.

---

<a id="cleaning"></a>

## 9. Làm sạch và lọc trùng

| Bước | Số tin còn lại | Cách xử lý |
| --- | ---: | --- |
| Thu thập | 19.666 | Tổng lượt tin từ ba loại hình |
| Kiểm tra đầu vào | 12.846 | Giữ tin đạt điều kiện, lưu mã nguồn để truy vết |
| Kiểm tra địa chỉ | 12.768 | Loại 70 tin che số nhà, 4 tin chỉ có khu vực, 2 tin chỉ có số hẻm và 2 tin không xác minh được số nhà |
| Chọn tin đại diện | **10.661** | Loại 2.107 tin cũ hơn trong 1.384 nhóm địa chỉ đủ điều kiện |

Địa chỉ được chuẩn hóa Unicode, khoảng trắng và cách viết địa giới trước khi so sánh. Với nhóm đủ điều kiện, giữ tin có `_publishedAt` mới nhất theo UTC, kể cả khi giá rao thay đổi. Giữ riêng địa chỉ dạng khoảng số và căn hộ chưa có mã căn để phân biệt các căn cùng tòa nhà.

| Loại hình | Trước lọc địa chỉ | Sau lọc |
| --- | ---: | ---: |
| Nhà hẻm | 6.746 | 5.743 |
| Nhà mặt tiền | 5.891 | 4.709 |
| Nhà chung cư | 209 | 209 |
| **Tổng** | **12.846** | **10.661** |

---

<a id="distance"></a>

## 10. Tính khoảng cách Haversine

[SQL tính khoảng cách](sql/02_calculate_distances.sql) lọc sơ bộ các cặp theo chênh lệch tọa độ, sau đó dùng Haversine với bán kính Trái Đất 6.371.000 m. Điều kiện **≤ 5.000 m** áp dụng trước khi làm tròn.

Ví dụ, trường cách nhà 218 m thuộc cả ngưỡng 500 m và 1.000 m nếu đếm tích lũy. Nếu chia thành các vành đai rời nhau, trường này chỉ thuộc khoảng (200, 500] m. Bảng khoảng cách cho phép thử cả hai cách mà không thêm cột vào bảng nhà.

---

<a id="postgres"></a>

## 11. Nạp dữ liệu vào PostgreSQL

### Khởi tạo database thử nghiệm

Dùng PostgreSQL 15 trở lên để hỗ trợ `UNIQUE NULLS NOT DISTINCT`. Có thể dùng PostgreSQL trong Docker và mở Query Tool bằng pgAdmin 4. Chỉ dùng database thử nghiệm biệt lập.

1. Chạy [01_create_tables.sql](sql/01_create_tables.sql) một lần trên database trống.
2. Nạp hai CSV mẫu theo [thứ tự cột](#mapping). Bỏ qua `amenity_id` và `osm_type` khi nhập tiện ích.
3. Chạy [02_calculate_distances.sql](sql/02_calculate_distances.sql) để tạo cặp trong 5 km. Chạy lại trên cùng nguồn sẽ bỏ qua cặp có sẵn. Khi GPS đổi, phải xử lý các cặp cũ liên quan trước khi tính lại.
4. Chạy [03_create_views.sql](sql/03_create_views.sql) rồi [04_data_validation.sql](sql/04_data_validation.sql). Với dữ liệu mẫu, kết quả Haversine đối chiếu bằng Python là 45 cặp, trong đó 6 cặp nằm trong 500 m.

### Triển khai trên Neon

Nhóm chuyển database lên Neon bằng `pg_dump` và Restore trong pgAdmin 4. Bản trên Neon phản ánh thời điểm khôi phục. Thay đổi ở local cần được đồng bộ riêng.

<details>
<summary><strong>Đồng bộ dữ liệu thật và các khóa an toàn của notebook 03</strong></summary>

[Notebook ingestion](notebooks/03_postgresql_ingestion.ipynb) đối chiếu schema, kiểu dữ liệu, khóa và số dòng. Nhóm nạp dữ liệu vào PostgreSQL local trên Docker, tính khoảng cách đường chim bay theo Haversine và giữ các cặp cách nhau tối đa 5.000 m. Khi giảm từ 12.811 xuống 10.661 tin, nhóm xóa 1.707.504 cặp liên quan trước khi xóa 2.150 tin. Tọa độ của các tin giữ lại và toàn bộ 2.861 tiện ích đều giữ nguyên nên có thể tái sử dụng khoảng cách cũ.

Incremental chỉ hỗ trợ đợt giảm mã đã duyệt. Notebook dùng `COPY` vào staging tạm, so 11 cột theo mã và dừng nếu có tin mới, đổi GPS hoặc thuộc tính. Trong transaction, các cặp phụ thuộc được xử lý trước tin. Lỗi trước `COMMIT` dẫn đến `ROLLBACK`. Sau khi ghi, một kết nối mới đối chiếu lại dữ liệu. Chạy lại với cùng tập mã không xóa thêm dòng nào.

**Chế độ ghi của notebook 03**

Notebook mặc định đặt `LOAD_MODE = "incremental"`, `DRY_RUN = True` và khóa cả hai quyền ghi. Chế độ mẫu luôn chặn kết nối. Dùng các biến môi trường `PGHOST`, `PGPORT`, `PGDATABASE` và `PGUSER` trong kernel cho đích local đã duyệt. Ví dụ giá trị tương ứng là `127.0.0.1`, `5433`, `bds_project` và `db_user`. Đối chiếu với `DICH_LOCAL`. Nhập mật khẩu bằng `getpass` khi được hỏi.

- **Incremental** dùng `DOT` làm mốc an toàn riêng cho đợt đã duyệt. Với nguồn riêng, bật `ALLOW_INCREMENTAL_SYNC` và giữ `DRY_RUN` để so sánh trong transaction rồi rollback. Chỉ cân nhắc ghi sau khi xác minh các mốc.
- **Full Refresh** có thao tác `TRUNCATE` và tính lại cặp. Chế độ này yêu cầu View, dữ liệu test cũ khớp `BDS_TEST` và `OSM_TEST`, cùng khóa riêng `ALLOW_FULL_REFRESH`. Không dùng để khởi tạo database rỗng.
- Chỉ cho phép ghi khi đã tắt `DRY_RUN` và mở đúng một khóa trên nguồn riêng. Mốc snapshot không phải quy mô bắt buộc của những lần thu thập sau.

**Làm việc trên database chung**

- Dùng View để đọc dữ liệu đã JOIN. Muốn chỉnh sửa, thao tác trên bảng nguồn tương ứng sau khi thống nhất với nhóm.
- Khi tạo bảng hoặc View dùng chung, chạy `SET ROLE project_team` (tên minh họa, cần quyền tương ứng) trước khi tạo và `RESET ROLE` sau khi hoàn tất trong cùng phiên.
- Nếu thay đổi tọa độ, tính lại các cặp liên quan, kể cả những cặp đi vào hoặc ra khỏi bán kính 5 km. Khóa ngoại chỉ kiểm tra mã tham chiếu.
- Giữ thông tin kết nối, mật khẩu và bản sao database ngoài Git. Thử thay đổi cấu trúc trên dữ liệu mẫu trước khi áp dụng cho bảng dùng chung.

</details>

---

<a id="quality"></a>

## 12. Kiểm tra chất lượng dữ liệu

**Kiểm tra khi bàn giao** · Ba bảng có lần lượt 10.661, 2.861 và 6.854.037 dòng. View có 6.854.037 dòng. Khoảng cách quan sát từ khoảng 1,28 đến 4.999,999 m. Nhóm đã kiểm tra số dòng và metadata trước và sau thử quyền trên Neon. Phép kiểm tra này chưa đối chiếu từng giá trị giữa local và cloud.

Mẫu còn dữ liệu ở **22 địa bàn** theo địa giới TP.HCM cũ. Khi diễn giải kết quả cần lưu ý ba điểm.

- **Đơn vị quan sát.** Một mã tin đại diện chưa đủ để xác nhận một căn nhà duy nhất. Trong 1.384 nhóm đã gộp, 888 nhóm có dấu hiệu cần lưu ý như chênh diện tích, số tầng hoặc vị trí. Vẫn còn 12 nhóm trùng cả 10 thuộc tính ngoài mã tin ở các địa chỉ dạng khoảng số, tương ứng 13 dòng dư nếu chỉ xét 10 cột. Tổng cộng 1.045 tin dạng khoảng số được bảo toàn.
- **Sai lệch chọn mẫu.** Trung vị đơn giá giảm từ 185,50 xuống 172,58 triệu đồng/m² sau lọc. Cần kiểm tra độ nhạy của mô hình theo địa bàn và loại nhà trước khi suy rộng kết quả.
- **Độ chính xác vị trí.** 1.195 tin dùng chung tọa độ với địa chỉ khác theo quy tắc chuẩn hóa của nhóm. Các ngưỡng 50–100 m đặc biệt nhạy với sai số định vị. Khoảng cách đường chim bay không phản ánh thời gian đi bộ.

[↑ Mục lục](#toc)

---

<a id="outputs"></a>

## 13. Cấu trúc thư mục đầu ra

Hai thư mục dưới đây nằm trong `data/` khi chạy với nguồn riêng. Bản clone công khai chỉ có [CSV giả lập](data/sample/) và [hướng dẫn ánh xạ cột](#mapping).

```text
data/
├── properties/
│   ├── moso_<phiên>_raw.jsonl       # Phản hồi từng tin theo loại hình
│   ├── summary_moso_<phiên>.json    # Nhật ký và mã cần bảo toàn
│   ├── BĐS_HCM_CoMa.csv             # 12.846 tin × 14 cột để truy vết
│   └── BĐS_HCM.csv                  # 10.661 tin × 11 cột để nạp
└── amenities/
    └── osm_amenities_hcm.csv        # 2.861 địa điểm × 8 cột
```

<a id="mapping"></a>

<details>
<summary><strong>Ánh xạ cột CSV sang PostgreSQL</strong></summary>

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

</details>

CoMa có thêm `Link`, `Ma_moso` và `Ma_goc`. Chỉ hai CSV chính đi vào PostgreSQL. Khoảng cách được tính sau khi nạp và lưu trong bảng trung gian. Giữ raw và summary cùng phiên để chạy lại bước lọc.

[↑ Mục lục](#toc)

---

<a id="schema"></a>
<a id="properties"></a>

## 14. Mô tả dataset Properties

**Một dòng = một tin được giữ lại.** [properties.csv](data/sample/properties.csv) có 11 cột. Khi nạp vào `public.properties`, mã `Ma_BDS` trở thành khóa chính `property_id`. Ví dụ dưới đây dùng dòng đầu của CSV giả lập.

| Cột | PostgreSQL | Cho phép NULL | Ý nghĩa | Ví dụ |
| --- | --- | :---: | --- | --- |
| `property_id` | text | Không | Khóa chính, ánh xạ từ `Ma_BDS` | `NMT_900001` |
| `dia_chi` | text | Không | Địa chỉ của tin rao | `11 Đường Mẫu A, Phường Mẫu` |
| `vi_do` | double precision | Không | Vĩ độ theo độ thập phân | `10.7700` |
| `kinh_do` | double precision | Không | Kinh độ theo độ thập phân | `106.6900` |
| `tong_gia` | numeric | Không | Tổng giá rao, triệu đồng, lớn hơn 0 | `15000` |
| `tien_m2` | numeric | Không | Đơn giá rao, triệu đồng/m², lớn hơn 0 | `250` |
| `loai_hinh` | text | Không | Nhà hẻm, nhà mặt tiền hoặc nhà chung cư | `Nhà mặt tiền` |
| `so_phong_ngu` | integer | Có | Số phòng ngủ | `3` |
| `so_phong_tam` | integer | Có | Số phòng tắm | `2` |
| `so_tang` | integer | Có | Số tầng theo tin đăng | `3` |
| `dien_tich` | numeric | Không | Diện tích theo tin đăng, m², lớn hơn 0 | `60` |

**Đọc một tin.** Nhà 60 m² có giá rao 15.000 triệu đồng, tương đương 15 tỷ đồng. Đơn giá bằng 15.000 ÷ 60 = **250 triệu đồng/m²**. Nếu dự báo đơn giá, đưa cả tổng giá và diện tích vào mô hình sẽ làm lộ cách tính biến mục tiêu.

[Ánh xạ CSV → SQL](#mapping) · [Định nghĩa bảng](sql/01_create_tables.sql) · [↑ Mục lục](#toc)

---

<a id="amenities"></a>

## 15. Mô tả dataset Amenities

**Một dòng = một địa điểm.** [amenities.csv](data/sample/amenities.csv) có 8 cột. Bảng `public.amenities` có 10 cột vì PostgreSQL sinh `amenity_id` và schema dự phòng `osm_type` cho loại đối tượng nguồn. Các ID nội bộ trong ví dụ giả định nạp vào bảng mới theo thứ tự file.

| Cột | PostgreSQL | Cho phép NULL | Ý nghĩa | Ví dụ |
| --- | --- | :---: | --- | --- |
| `amenity_id` | bigint | Không | Khóa chính do PostgreSQL sinh bằng identity | `1` |
| `osm_id` | bigint | Không | Mã đối tượng tại nguồn OSM | `900001` |
| `osm_type` | text | Có | Loại đối tượng OSM khi có thông tin, ví dụ node, way, relation | `NULL` |
| `loai` | text | Không | Nhóm phân tích do dự án quy định | `school` |
| `ten` | text | Có | Tên địa điểm | `Trường Tiểu học mẫu A` |
| `vi_do` | double precision | Không | Vĩ độ của điểm đại diện | `10.7710` |
| `kinh_do` | double precision | Không | Kinh độ của điểm đại diện | `106.6900` |
| `kieu_hinh_hoc` | text | Có | Dạng hình học, ví dụ `point` | `point` |
| `loai_osm` | text | Có | Nhãn nguồn, ví dụ `kindergarten` | `school` |
| `quan_huyen_cu` | text | Có | Địa bàn theo địa giới cũ nếu xác định được | `Quận Mẫu` |

Dùng `amenity_id` để JOIN. Ràng buộc `UNIQUE NULLS NOT DISTINCT (osm_type, osm_id)` kiểm soát trùng khóa nguồn, kể cả khi thiếu loại đối tượng. Tên giống nhau có thể thuộc các chi nhánh khác nhau.

### Tám nhóm tiện ích trong bản bàn giao

| Giá trị `loai` | Nhóm phân tích | Số địa điểm |
| --- | --- | ---: |
| `school` | Trường học, gồm cả mầm non | 1.529 |
| `market_supermarket` | Chợ, siêu thị và trung tâm thương mại | 797 |
| `park` | Công viên | 182 |
| `hospital` | Bệnh viện | 119 |
| `health_station` | Trạm y tế | 87 |
| `tourism_heritage` | Du lịch, di tích và khu tưởng niệm | 65 |
| `cultural_center` | Trung tâm văn hóa | 44 |
| `vocational_school` | Trường và trung tâm dạy nghề | 38 |
| **Tổng** | | **2.861** |

[↑ Mục lục](#toc)

---

<a id="erd"></a>

## 16. Quan hệ giữa Properties và Amenities

Một căn nhà có thể gần nhiều trường. Một trường cũng có thể gần nhiều căn nhà. Bảng **`property_amenity_distances`** lưu quan hệ nhiều–nhiều này bằng hai khóa ngoại. Khoảng cách phụ thuộc vào cả hai đầu của cặp.

```mermaid
erDiagram
    properties ||--o{ property_amenity_distances : "property_id"
    amenities ||--o{ property_amenity_distances : "amenity_id"
    properties {
        text property_id PK
        text dia_chi
        float8 vi_do
        float8 kinh_do
        numeric tong_gia
        numeric tien_m2
        text loai_hinh
        integer so_phong_ngu
        integer so_phong_tam
        integer so_tang
        numeric dien_tich
    }

    amenities {
        bigint amenity_id PK "IDENTITY"
        bigint osm_id
        text osm_type
        text loai
        text ten
        float8 vi_do
        float8 kinh_do
        text kieu_hinh_hoc
        text loai_osm
        text quan_huyen_cu
    }

    property_amenity_distances {
        text property_id PK, FK "properties.property_id"
        bigint amenity_id PK, FK "amenities.amenity_id"
        float8 khoang_cach_m
    }
```

**Chú thích** · `PK` là khóa chính, `FK` là khóa ngoại. Hai cột mang cả `PK, FK` cùng tạo thành một khóa chính ghép. `float8` là tên tương đương của `double precision` trong PostgreSQL.

### 16.1. Khóa liên kết

| Bảng nguồn | Bảng đích | Cột JOIN | Quan hệ |
| --- | --- | --- | --- |
| `properties` | `property_amenity_distances` | `property_id` | Một tin → 0 đến nhiều cặp |
| `amenities` | `property_amenity_distances` | `amenity_id` | Một địa điểm → 0 đến nhiều cặp |
| `properties` | `amenities` | Qua cả hai khóa trên | Nhiều–nhiều |

### 16.2. Schema bảng khoảng cách

| Tên cột | Kiểu dữ liệu | Ràng buộc | Ví dụ |
| --- | --- | --- | --- |
| `property_id` | text | PK ghép, FK → `properties.property_id` | `NMT_900001` |
| `amenity_id` | bigint | PK ghép, FK → `amenities.amenity_id` | `1` |
| `khoang_cach_m` | double precision | Bắt buộc, từ 0 đến 5.000 m | `111.19` |

Khóa chính ghép **`(property_id, amenity_id)`** ngăn một cặp xuất hiện hai lần. Một mã tin lặp lại với hai mã tiện ích khác nhau là hợp lệ. Kiểu lưu trữ và ràng buộc đầy đủ nằm trong [DDL](sql/01_create_tables.sql).

### 16.3. View tổng hợp

[View `v_property_amenity_details`](sql/03_create_views.sql) trả **22 cột** cho mỗi cặp. Hai bộ tọa độ được đặt tên riêng để tránh nhầm khi vẽ bản đồ.

| Nguồn | Số cột | Cột tiêu biểu trong View |
| --- | ---: | --- |
| Tin rao | 11 | `property_id`, `vi_do_bds`, `kinh_do_bds`, `tien_m2` |
| Tiện ích | 10 | `amenity_id`, `loai_tien_ich`, `ten_tien_ich`, `vi_do_tien_ich`, `kinh_do_tien_ich` |
| Bảng liên kết | 1 | `khoang_cach_m` |

> [!IMPORTANT]
> View dùng INNER JOIN nên tin không có tiện ích trong 5 km sẽ vắng mặt. Nếu tính trung bình giá trực tiếp trên View, tin có nhiều tiện ích sẽ được đếm nhiều lần. Hãy tổng hợp theo mã tin rồi LEFT JOIN về bảng nhà.

[↑ Mục lục](#toc)

---

<a id="examples"></a>

## 17. Ví dụ dữ liệu và kết quả JOIN

Ví dụ dùng dữ liệu giả lập trong repo. Sau khi [nạp mẫu](#postgres), bạn có thể chạy truy vấn dưới đây để đối chiếu.

### 17.1. Tin rao đầu vào

| Ma_BDS | Loại hình | Diện tích | Vĩ độ | Kinh độ |
| --- | --- | ---: | ---: | ---: |
| NMT_900001 | Nhà mặt tiền | 60 m² | 10.7700 | 106.6900 |

### 17.2. Hai địa điểm gần nhà

| OSM_ID | Tên | Loại | Vĩ độ | Kinh độ |
| --- | --- | --- | ---: | ---: |
| 900001 | Trường Tiểu học mẫu A | school | 10.7710 | 106.6900 |
| 900002 | Trường THCS mẫu B | school | 10.7730 | 106.6900 |

<a id="sql"></a>

### 17.3. Tìm trường học trong 500 m

```sql
SELECT property_id, osm_id, ten_tien_ich,
       ROUND(khoang_cach_m::numeric, 2) AS cach_nha_m
FROM public.v_property_amenity_details
WHERE property_id = 'NMT_900001'
  AND loai_tien_ich = 'school'
  AND khoang_cach_m <= 500
ORDER BY khoang_cach_m;
```

| property_id | osm_id | ten_tien_ich | cach_nha_m |
| --- | ---: | --- | ---: |
| NMT_900001 | 900001 | Trường Tiểu học mẫu A | 111.19 |
| NMT_900001 | 900002 | Trường THCS mẫu B | 333.58 |

### 17.4. Từ hai cặp về một dòng cho mô hình

```sql
WITH truong AS (
    SELECT d.property_id,
           COUNT(*) FILTER (WHERE d.khoang_cach_m <= 500) AS so_truong_500m,
           MIN(d.khoang_cach_m) AS gan_nhat_trong_5km_m
    FROM public.property_amenity_distances AS d
    JOIN public.amenities AS a USING (amenity_id)
    WHERE a.loai = 'school'
    GROUP BY d.property_id
)
SELECT p.property_id, p.tien_m2,
       COALESCE(t.so_truong_500m, 0) AS so_truong_500m,
       t.gan_nhat_trong_5km_m
FROM public.properties AS p
LEFT JOIN truong AS t USING (property_id)
ORDER BY p.property_id
LIMIT 10;
```

`LEFT JOIN` giữ cả những tin không có trường trong phạm vi khảo sát. Khi đó số trường là 0 và khoảng cách gần nhất là NULL. Thay NULL bằng 0 m sẽ làm mô hình hiểu sai rằng trường nằm ngay tại nhà.

| property_id | tien_m2 | so_truong_500m | gan_nhat_trong_5km_m (làm tròn) |
| --- | ---: | ---: | ---: |
| NMT_900001 | 250 | 2 | 111.19 |

[↑ Mục lục](#toc) · [Xem hai CSV mẫu](data/sample/) · [Xem kết quả kiểm tra](#quality)
