<a id="top"></a>

# Giá rao bán nhà và tiện ích đô thị tại TP.HCM

**HCMC Housing Hedonics** · Python · PostgreSQL · OpenStreetMap

Trong bán kính 500 m quanh căn hộ `NCC_0001` có hai trường học. Trường gần nhất cách **218,29 m**. Dự án tính những khoảng cách như vậy cho từng tin rao để nghiên cứu mối liên hệ giữa tiện ích và **đơn giá rao bán theo m²**.

| [Tin rao MOSO](data/properties/BĐS_HCM.csv) | [Tiện ích OSM](data/amenities/osm_amenities_hcm.csv) | [Cặp trong 5 km](src/sql/02_calculate_distances.sql) |
| ---: | ---: | ---: |
| **10.661** | **2.861** | **6.854.037** |

Hai CSV đã có sẵn. [Kiểm tra offline](#demo) bằng Jupyter, [dựng database](#postgres) từ hai CSV hoặc [xem kết quả truy vấn](#examples) cho căn hộ trên.

<a id="toc"></a>

## Mục lục

| Nội dung | Các mục |
| --- | --- |
| Tổng quan | [1. Bài toán](#overview) · [2. Mục tiêu và lộ trình](#roadmap) · [3. Phạm vi](#scope) |
| Chạy dự án | [4. Cấu trúc](#project) · [5. Pipeline](#pipeline) · [6. Chạy offline](#demo) |
| Nguồn và xử lý | [7. MOSO](#moso) · [8. Overpass](#osm) · [9. Lọc tin](#cleaning) · [10. Haversine](#distance) |
| Lưu trữ | [11. PostgreSQL và Neon](#postgres) · [12. Chất lượng](#quality) · [13. Đầu ra](#outputs) |
| Tra cứu | [14. Properties](#properties) · [15. Amenities](#amenities) · [16. ERD và View](#erd) · [17. Ví dụ SQL](#examples) |

---

<a id="overview"></a>

## 1. Bài toán

Với hai tin cùng khu vực, loại hình và diện tích, đơn giá rao bán chênh lệch thế nào khi một nhà gần trường học hoặc công viên hơn?

Nhóm dùng tọa độ để ghép tin rao với từng tiện ích. Mỗi cặp lưu một khoảng cách theo mét. Nhờ đó, người phân tích có thể đổi ngưỡng từ 500 m sang 1 km bằng SQL mà không cần tải lại dữ liệu.

> **Đơn vị quan sát**
>
> Một dòng trong `properties` là một tin đại diện. Một dòng trong View là một cặp tin và tiện ích. Khi phân tích giá, cần tổng hợp về một dòng cho mỗi tin để nhà gần nhiều tiện ích không bị tính nhiều lần.

---

<a id="roadmap"></a>

## 2. Mục tiêu và lộ trình

| Giai đoạn | Kết quả đã bàn giao |
| --- | --- |
| Thu thập | 19.666 lượt tin từ MOSO và dữ liệu địa điểm từ Overpass |
| Làm sạch | Chọn 10.661 tin đại diện và phân loại 2.861 tiện ích thành tám nhóm |
| Lưu trữ | Ba bảng PostgreSQL, khóa liên kết và một View phục vụ phân tích |
| Chia sẻ | Khôi phục bản PostgreSQL local lên Neon, kiểm tra số dòng và quyền truy cập của Data Analyst |

Phần Data Engineering cung cấp dữ liệu cho mô hình Hedonic Pricing. Các số liệu trong repo mô tả dữ liệu đầu vào và kết quả kiểm tra pipeline. Nhóm chưa công bố hệ số ước lượng tác động của từng loại tiện ích.

---

<a id="scope"></a>

## 3. Phạm vi nghiên cứu

| Tiêu chí | Phạm vi |
| --- | --- |
| Địa bàn | 22 khu vực theo địa giới TP.HCM cũ. Tiện ích sát biên có thể nằm ngoài địa bàn |
| Loại hình | 5.743 nhà hẻm · 4.709 nhà mặt tiền · 209 căn hộ chung cư |
| Đơn vị | Tổng giá theo triệu đồng, đơn giá theo triệu đồng/m², diện tích theo m², khoảng cách theo mét |
| Bán kính | Lưu khoảng cách từ 0 đến 5.000 m. Có thể đếm theo ngưỡng 50, 100, 200, 500, 1.000, 2.000 hoặc 5.000 m |
| Giới hạn | Giá rao có thể khác giá giao dịch. Khoảng cách đường chim bay có thể khác quãng đường đi bộ |

---

<a id="project"></a>

## 4. Cấu trúc project

```text
hcmc-housing-hedonics/
├── README.md
├── .gitignore
├── data/
│   ├── properties/BĐS_HCM.csv
│   └── amenities/osm_amenities_hcm.csv
└── src/
    ├── code_crawl/
    │   ├── 01_moso_extraction.ipynb
    │   ├── 02_osm_extraction.ipynb
    │   └── 03_postgresql_ingestion.ipynb
    └── sql/
        ├── 01_create_tables.sql
        ├── 02_calculate_distances.sql
        ├── 03_create_views.sql
        └── 04_data_validation.sql
```

[`src/code_crawl/`](src/code_crawl/) chứa ba notebook Jupyter. Hai notebook đầu thu thập và làm sạch dữ liệu. Notebook thứ ba kiểm tra CSV và hỗ trợ đồng bộ PostgreSQL local. Bốn script trong [`src/sql/`](src/sql/) được đánh số theo thứ tự chạy trong pgAdmin.

---

<a id="pipeline"></a>

## 5. Kiến trúc dữ liệu

```mermaid
flowchart TD
    M[MOSO API] --> R[Kiểm tra địa chỉ và chọn tin mới nhất]
    O[Overpass API] --> F[Phân loại và lọc địa điểm]
    R --> P[CSV tin rao]
    F --> A[CSV tiện ích]
    P --> B[properties]
    A --> C[amenities]
    B --> D[Haversine đến 5 km]
    C --> D
    D --> E[property_amenity_distances]
    E --> V[v_property_amenity_details]
    B --> V
    C --> V
```

Có thể bắt đầu từ hai CSV sạch. PostgreSQL tính và lưu các cặp khoảng cách, còn View ghép thông tin nhà và tiện ích khi truy vấn.

---

<a id="demo"></a>

## 6. Kiểm tra offline với Jupyter

Dùng Python 3.13 và một kernel riêng. Trên macOS hoặc Linux, chạy từ thư mục gốc của repo.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install pandas numpy requests "psycopg[binary]" ipykernel jupyterlab
python -m jupyterlab
```

Trong JupyterLab hoặc VS Code, chọn kernel `.venv`. Mở từng notebook trong `src/code_crawl/`, chọn **Restart Kernel → Run All** và giữ cấu hình mặc định. Sau khi cài thư viện, các kiểm tra này chạy offline, không cần Docker hay tài khoản database.

| Notebook | Kết quả khi chạy với dữ liệu trên GitHub |
| --- | --- |
| [01 · MOSO](src/code_crawl/01_moso_extraction.ipynb) | Đọc 10.661 dòng × 11 cột, kiểm tra mã tin duy nhất. Thông báo thiếu raw hoặc CoMa là bình thường với bản công khai. |
| [02 · OpenStreetMap](src/code_crawl/02_osm_extraction.ipynb) | Đọc 2.861 địa điểm × 8 cột, kiểm tra phân nhóm và khoảng cách đến tin gần nhất. |
| [03 · PostgreSQL](src/code_crawl/03_postgresql_ingestion.ipynb) | Kiểm tra kiểu dữ liệu, giá trị trống và ánh xạ cột của hai CSV trong bộ nhớ. Kết nối database mặc định bị khóa. |

Bật `RUN_EXTENDED_TESTS` trong notebook 01 để thử các tình huống giả lập. Muốn tái tạo bảng khoảng cách, xem [mục 11](#postgres).

---

<a id="moso"></a>

## 7. API tin rao MOSO

[Notebook 01](src/code_crawl/01_moso_extraction.ipynb) gửi JSON đến `POST https://moso.vn/api`. Đây là endpoint mà website sử dụng để hiển thị danh sách tin.

<details>
<summary><strong>Cách xác định request trong DevTools và đọc payload</strong></summary>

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

</details>

Notebook sắp xếp giảm dần theo `_publishedAt` và `_id`, chuyển `meta.nextPageKey` sang `options.pageKey` của trang sau và nghỉ 0,4 giây giữa các request. Khi gặp HTTP 429, kiểm tra `Retry-After`. Nếu phiên tải dở, giữ nguyên bộ dữ liệu hoàn chỉnh trước đó.

Với `USE_EXISTING_RAW = True`, notebook có thể xử lý lại [bộ nguồn cùng phiên](#outputs). Để crawl mới, cần cả hai CSV bất động sản, lịch sử summary để bảo toàn mã và quyền sử dụng nguồn. Chỉ khi đó mới đặt `USE_EXISTING_RAW = False`. Cờ `DRY_RUN` kiểm soát việc ghi file riêng với việc gọi API.

---

<a id="osm"></a>

## 8. Overpass API và OpenStreetMap

[Notebook 02](src/code_crawl/02_osm_extraction.ipynb) gửi truy vấn Overpass QL qua tham số `data` đến `https://overpass-api.de/api/interpreter`. Ví dụ dưới đây minh họa riêng nhóm trường học ở một vùng nhỏ.

```text
[out:json][timeout:25];
nwr["amenity"="school"](10.76,106.68,10.78,106.70);
out center;
```

1. **Khoanh vùng.** Thứ tự tọa độ là Nam, Tây, Bắc, Đông. Phiên bàn giao dùng khung `(10.30, 106.30, 11.21, 107.07)` để bao phủ cả nhà sát biên.
2. **Đọc kết quả.** Duyệt `elements`, lấy tọa độ node hoặc điểm đại diện của way và relation. Ưu tiên tên tiếng Việt và đối chiếu tag với tên cơ sở.
3. **Lọc và gộp.** Loại sân tập lái bị nhận nhầm là trường học. Kiểm tra địa chỉ và đường bao để tránh đếm từng nhà lồng như một chợ riêng. Giữ các chi nhánh khác vị trí.
4. **Kiểm tra khoảng cách.** Khi thu thập, chỉ giữ địa điểm hợp lệ trong 5 km của ít nhất một tin. Thiếu quận cũ chưa đủ để loại một điểm sát biên.

Notebook 02 chỉ tải mới khi bật `ALLOW_OVERPASS`. Trong phiên tải, notebook sử dụng thêm ranh giới [geoBoundaries](https://www.geoboundaries.org/) để đối chiếu địa bàn. Giữ `DRY_RUN = True` để xem kết quả trước khi thay CSV.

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

[SQL tính khoảng cách](src/sql/02_calculate_distances.sql) lọc sơ bộ các cặp theo chênh lệch tọa độ, sau đó dùng Haversine với bán kính Trái Đất 6.371.000 m. Điều kiện **≤ 5.000 m** áp dụng trước khi làm tròn.

Ví dụ, trường cách nhà 218 m thuộc cả ngưỡng 500 m và 1.000 m nếu đếm tích lũy. Nếu chia thành các vành đai rời nhau, trường này chỉ thuộc khoảng (200, 500] m. Bảng khoảng cách cho phép thử cả hai cách mà không thêm cột vào bảng nhà.

---

<a id="postgres"></a>

## 11. Dựng PostgreSQL và bàn giao trên Neon

### Tạo database từ hai CSV bằng pgAdmin 4

Dùng **PostgreSQL 15 trở lên** để hỗ trợ `UNIQUE NULLS NOT DISTINCT`. Chọn một database local trống trong pgAdmin. Mở **Query Tool** và chạy [01_create_tables.sql](src/sql/01_create_tables.sql) một lần.

<details>
<summary><strong>Bước 1–3 · Nhập hai CSV bằng pgAdmin, xử lý số phòng và số tầng</strong></summary>

**Bước 1 · Chuẩn bị bảng nhập tin rao**

CSV lưu số phòng và số tầng ở dạng `2.0`, `12.0`. PostgreSQL sẽ báo lỗi nếu đọc trực tiếp các chuỗi này vào cột `integer`. Chạy đoạn sau để tạo bảng nhập trung gian trong database thử nghiệm. Bảng này dùng được cả khi pgAdmin mở kết nối riêng để import.

```sql
CREATE TABLE public.import_properties (LIKE public.properties);
ALTER TABLE public.import_properties
    ALTER COLUMN so_phong_ngu TYPE numeric,
    ALTER COLUMN so_phong_tam TYPE numeric,
    ALTER COLUMN so_tang TYPE numeric,
    ADD CHECK (so_phong_ngu = trunc(so_phong_ngu)),
    ADD CHECK (so_phong_tam = trunc(so_phong_tam)),
    ADD CHECK (so_tang = trunc(so_tang));
```

**Bước 2 · Nhập hai file**

Refresh mục **Tables**, nhấp phải vào từng bảng đích và chọn **Import/Export Data → Import**. Chọn CSV, UTF8, bật Header, dấu phân cách là dấu phẩy. Giữ ô trống thành NULL. Chọn cột theo [thứ tự CSV](#mapping).

| File | Bảng đích | Cột cần nhập |
| --- | --- | --- |
| [BĐS_HCM.csv](data/properties/BĐS_HCM.csv) | `public.import_properties` | Cả 11 cột |
| [osm_amenities_hcm.csv](data/amenities/osm_amenities_hcm.csv) | `public.amenities` | Bỏ chọn `amenity_id` và `osm_type`, giữ 8 cột còn lại |

**Bước 3 · Chuyển tin vào bảng chính**

Sau khi cả hai lần import thành công, chạy truy vấn dưới đây. Các ràng buộc ở bước 1 đã kiểm tra phần thập phân. PostgreSQL giữ nguyên NULL khi ép kiểu.

```sql
BEGIN;
INSERT INTO public.properties
SELECT property_id, dia_chi, vi_do, kinh_do, tong_gia, tien_m2,
       loai_hinh, so_phong_ngu::integer, so_phong_tam::integer,
       so_tang::integer, dien_tich
FROM public.import_properties;
DROP TABLE public.import_properties;
COMMIT;
```

</details>

**Bước 4 · Tính khoảng cách và kiểm tra sau khi nhập đủ hai CSV**

| Chạy theo thứ tự | Kết quả với hai CSV trong repo |
| --- | --- |
| [02_calculate_distances.sql](src/sql/02_calculate_distances.sql) | Tạo 6.854.037 cặp trong phạm vi 5 km |
| [03_create_views.sql](src/sql/03_create_views.sql) | Tạo View ghép 22 cột |
| [04_data_validation.sql](src/sql/04_data_validation.sql) | Đối chiếu số dòng, khóa, khoảng cách và phân bố. Các truy vấn tìm khóa trùng trả về tập rỗng. |

Chạy lại SQL 02 trên cùng dữ liệu sẽ bỏ qua cặp đã có. Nếu tọa độ đổi, phải tính lại các cặp liên quan, kể cả các cặp ra khỏi bán kính 5 km.

### Bản bàn giao trên Neon

Nhóm đã dùng `pg_dump` và **Restore** trong pgAdmin để chuyển database local lên Neon. Hai bản độc lập sau khi khôi phục. Nhóm đã kiểm tra quyền đọc View và thử thao tác ghi trên đối tượng thử nghiệm trong transaction rồi `ROLLBACK`.

<details>
<summary><strong>Notebook 03 đã đồng bộ bản cũ như thế nào?</strong></summary>

Đợt đồng bộ giảm từ 12.811 xuống 10.661 tin. Nhóm xóa 1.707.504 cặp khoảng cách trước khi xóa 2.150 mã tin. Các tin còn lại giữ nguyên tọa độ và cả 2.861 tiện ích giữ nguyên nên khoảng cách còn lại được bảo toàn. Số 2.107 ở [mục 9](#cleaning) tính trên tập 12.846 tin trước lọc địa chỉ, còn 2.150 tính trên bản PostgreSQL đã nạp.

- **Incremental** dùng `COPY` vào bảng tạm, so 11 cột theo mã và dừng khi gặp tin mới, thay đổi GPS hoặc thuộc tính. Các mốc trong `DOT` chỉ áp dụng cho đợt giảm mã đã duyệt.
- **Full Refresh** có `TRUNCATE` và chỉ dùng để thay bộ test cũ khớp `BDS_TEST`, `OSM_TEST` với View đã tồn tại. Database trống dùng các bước nhập ở trên.
- **Bảo vệ dữ liệu.** Notebook kiểm tra `PGHOST`, `PGPORT`, `PGDATABASE` với `DICH_LOCAL`, đọc `PGUSER` và hỏi mật khẩu qua `getpass`. Cấu hình mặc định là `DRY_RUN = True`, `ALLOW_INCREMENTAL_SYNC = False` và `ALLOW_FULL_REFRESH = False`. Sau khi ghi thành công, notebook đặt lại cờ an toàn và kiểm tra dữ liệu bằng kết nối mới.

</details>

---

<a id="quality"></a>

## 12. Kiểm tra chất lượng dữ liệu

**Kiểm tra khi bàn giao** · Ba bảng có lần lượt 10.661, 2.861 và 6.854.037 dòng. View có 6.854.037 dòng. Khoảng cách quan sát từ khoảng 1,28 đến 4.999,999 m. Nhóm đã kiểm tra số dòng và metadata trước và sau thử quyền trên Neon. Phép kiểm tra này chưa đối chiếu từng giá trị giữa local và cloud.

Dữ liệu bao phủ **22 địa bàn** theo địa giới TP.HCM cũ. Ba yếu tố sau ảnh hưởng đến cách diễn giải kết quả.

- **Tin đăng lại.** Một mã tin đại diện chưa đủ để xác nhận một căn nhà duy nhất. Trong 1.384 nhóm đã gộp, 888 nhóm có dấu hiệu cần lưu ý như chênh diện tích, số tầng hoặc vị trí. Vẫn còn 12 nhóm trùng cả 10 thuộc tính ngoài mã tin ở các địa chỉ dạng khoảng số, tương ứng 13 dòng dư nếu chỉ xét 10 cột. Tổng cộng 1.045 tin dạng khoảng số được bảo toàn.
- **Sai lệch chọn mẫu.** Trung vị đơn giá giảm từ 185,50 xuống 172,58 triệu đồng/m² sau lọc. Cần kiểm tra độ nhạy của mô hình theo địa bàn và loại nhà trước khi suy rộng kết quả.
- **Độ chính xác vị trí.** 1.195 tin dùng chung tọa độ với địa chỉ khác theo quy tắc chuẩn hóa của nhóm. Các ngưỡng 50–100 m đặc biệt nhạy với sai số định vị. Khoảng cách đường chim bay không phản ánh thời gian đi bộ.

[↑ Mục lục](#toc)

---

<a id="outputs"></a>

## 13. Cấu trúc thư mục đầu ra

Khi chạy với nguồn riêng, pipeline lưu các tệp sau trên máy. Trong `data/`, [quy tắc Git](.gitignore) chỉ cho phép thêm hai CSV sạch. Raw, summary và CoMa được giữ riêng để truy vết.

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

**Một dòng = một tin được giữ lại.** [BĐS_HCM.csv](data/properties/BĐS_HCM.csv) có 11 cột. Khi nạp vào `public.properties`, mã `Ma_BDS` trở thành khóa chính `property_id`. Ví dụ dưới đây dùng tin NCC_0001 trong CSV.

| Cột | PostgreSQL | Cho phép NULL | Ý nghĩa | Ví dụ |
| --- | --- | :---: | --- | --- |
| `property_id` | text | Không | Khóa chính, ánh xạ từ `Ma_BDS` | `NCC_0001` |
| `dia_chi` | text | Không | Địa chỉ của tin rao | `Chung cư The Sun Avenue, 28 Mai Chí Thọ, Phường An Phú, Thành phố Thủ Đức, Thành phố Hồ Chí Minh` |
| `vi_do` | double precision | Không | Vĩ độ theo độ thập phân | `10.7865` |
| `kinh_do` | double precision | Không | Kinh độ theo độ thập phân | `106.7505` |
| `tong_gia` | numeric | Không | Tổng giá rao, triệu đồng, lớn hơn 0 | `8590` |
| `tien_m2` | numeric | Không | Đơn giá rao, triệu đồng/m², lớn hơn 0 | `102.14` |
| `loai_hinh` | text | Không | Nhà hẻm, nhà mặt tiền hoặc nhà chung cư | `Nhà chung cư` |
| `so_phong_ngu` | integer | Có | Số phòng ngủ | `2` |
| `so_phong_tam` | integer | Có | Số phòng tắm | `2` |
| `so_tang` | integer | Có | Số tầng theo tin đăng | `1` |
| `dien_tich` | numeric | Không | Diện tích theo tin đăng, m², lớn hơn 0 | `84.1` |

**Đọc tin `NCC_0001`.** Căn hộ 84,1 m² có giá rao 8.590 triệu đồng, tương đương 8,59 tỷ đồng. Đơn giá làm tròn là 8.590 ÷ 84,1 ≈ **102,14 triệu đồng/m²**. Nếu dự báo đơn giá, đưa cả tổng giá và diện tích vào mô hình sẽ làm lộ cách tính biến mục tiêu.

[Ánh xạ CSV → SQL](#mapping) · [Định nghĩa bảng](src/sql/01_create_tables.sql) · [↑ Mục lục](#toc)

---

<a id="amenities"></a>

## 15. Mô tả dataset Amenities

**Một dòng = một địa điểm.** [osm_amenities_hcm.csv](data/amenities/osm_amenities_hcm.csv) có 8 cột. Bảng `public.amenities` có 10 cột vì PostgreSQL sinh `amenity_id` và schema dự phòng `osm_type` cho loại đối tượng nguồn. Các ID nội bộ trong ví dụ giả định nạp vào bảng mới theo thứ tự file.

| Cột | PostgreSQL | Cho phép NULL | Ý nghĩa | Ví dụ |
| --- | --- | :---: | --- | --- |
| `amenity_id` | bigint | Không | Khóa chính do PostgreSQL sinh bằng identity | `2389` |
| `osm_id` | bigint | Không | Mã đối tượng tại nguồn OSM | `1215596719` |
| `osm_type` | text | Có | Loại đối tượng OSM khi có thông tin, ví dụ node, way, relation | `NULL` |
| `loai` | text | Không | Nhóm phân tích do dự án quy định | `school` |
| `ten` | text | Có | Tên địa điểm | `Trường Tiểu học An Phú` |
| `vi_do` | double precision | Không | Vĩ độ của điểm đại diện | `10.7860816` |
| `kinh_do` | double precision | Không | Kinh độ của điểm đại diện | `106.7524525` |
| `kieu_hinh_hoc` | text | Có | Dạng hình học, ví dụ `point` | `polygon` |
| `loai_osm` | text | Có | Nhãn nguồn, ví dụ `kindergarten` | `school` |
| `quan_huyen_cu` | text | Có | Địa bàn theo địa giới cũ nếu xác định được | `TP Thủ Đức` |

Dùng `amenity_id` để JOIN. Ràng buộc `UNIQUE NULLS NOT DISTINCT (osm_type, osm_id)` kiểm soát trùng khóa nguồn, kể cả khi thiếu loại đối tượng. Tên giống nhau có thể thuộc các chi nhánh khác nhau.

### Tám nhóm tiện ích trong bản bàn giao

| Giá trị `loai` | Nhóm phân tích | Số địa điểm |
| --- | --- | ---: |
| `school` | Trường học, gồm cả mầm non | 1.529 |
| `market_supermarket` | Chợ, siêu thị, cửa hàng tiện lợi và trung tâm thương mại | 797 |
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
| `property_id` | text | PK ghép, FK → `properties.property_id` | `NCC_0001` |
| `amenity_id` | bigint | PK ghép, FK → `amenities.amenity_id` | `2389` |
| `khoang_cach_m` | double precision | Bắt buộc, từ 0 đến 5.000 m | `218.29` |

Khóa chính ghép **`(property_id, amenity_id)`** ngăn một cặp xuất hiện hai lần. Một mã tin lặp lại với hai mã tiện ích khác nhau là hợp lệ. Kiểu lưu trữ và ràng buộc đầy đủ nằm trong [DDL](src/sql/01_create_tables.sql).

### 16.3. View tổng hợp

[View `v_property_amenity_details`](src/sql/03_create_views.sql) trả **22 cột** cho mỗi cặp. Hai bộ tọa độ được đặt tên riêng để tránh nhầm khi vẽ bản đồ.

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

Sau khi [nạp hai CSV](#postgres), đối chiếu tin NCC_0001 với hai trường trong phạm vi 500 m.

### 17.1. Tin rao đầu vào

| Ma_BDS | Loại hình | Diện tích | Vĩ độ | Kinh độ |
| --- | --- | ---: | ---: | ---: |
| NCC_0001 | Nhà chung cư | 84,1 m² | 10.7865 | 106.7505 |

### 17.2. Hai địa điểm gần nhà

| OSM_ID | Tên | Loại | Vĩ độ | Kinh độ |
| --- | --- | --- | ---: | ---: |
| 1215596719 | Trường Tiểu học An Phú | school | 10.7860816 | 106.7524525 |
| 256791305 | Australian International School | school | 10.7893796 | 106.7500765 |

<a id="sql"></a>

### 17.3. Tìm trường học trong 500 m

```sql
SELECT property_id, osm_id, ten_tien_ich,
       ROUND(khoang_cach_m::numeric, 2) AS cach_nha_m
FROM public.v_property_amenity_details
WHERE property_id = 'NCC_0001'
  AND loai_tien_ich = 'school'
  AND khoang_cach_m <= 500
ORDER BY khoang_cach_m;
```

| property_id | osm_id | ten_tien_ich | cach_nha_m |
| --- | ---: | --- | ---: |
| NCC_0001 | 1215596719 | Trường Tiểu học An Phú | 218.29 |
| NCC_0001 | 256791305 | Australian International School | 323.52 |

### 17.4. Từ hai cặp về một dòng cho mô hình

```sql
WITH truong AS (
    SELECT d.property_id,
           COUNT(*) FILTER (WHERE d.khoang_cach_m <= 500) AS so_truong_500m,
           ROUND(MIN(d.khoang_cach_m)::numeric, 2) AS gan_nhat_trong_5km_m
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
WHERE p.property_id = 'NCC_0001';
```

Bỏ điều kiện `WHERE p.property_id = 'NCC_0001'` ở truy vấn ngoài để lấy một dòng cho mỗi tin. `LEFT JOIN` giữ cả những tin không có trường trong phạm vi khảo sát. Khi đó số trường là 0 và khoảng cách gần nhất là NULL. Thay NULL bằng 0 m sẽ làm mô hình hiểu sai rằng trường nằm ngay tại nhà.

| property_id | tien_m2 | so_truong_500m | gan_nhat_trong_5km_m (làm tròn) |
| --- | ---: | ---: | ---: |
| NCC_0001 | 102.14 | 2 | 218.29 |

[↑ Mục lục](#toc) · [Xem hai CSV](data/) · [Xem kết quả kiểm tra](#quality)
