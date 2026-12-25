# Giá rao bán nhà ở và tiện ích đô thị tại TP.HCM

**10.661 tin rao · 2.861 địa điểm · 6.854.037 cặp tin–tiện ích · Phạm vi 5 km**

Với những căn nhà có diện tích, loại hình và vị trí tương tự, đơn giá rao bán thay đổi thế nào theo khoảng cách đến trường học, công viên hay bệnh viện?

Dự án kết hợp tin rao MOSO với dữ liệu OpenStreetMap để phân tích câu hỏi này bằng mô hình Hedonic Pricing. Nhóm đã nạp và kiểm tra dữ liệu trên Neon PostgreSQL ngày **25/12/2026**. Các số liệu bên dưới mô tả mẫu nghiên cứu. Nhóm chưa công bố hệ số hồi quy hay kết luận nhân quả.

[Pipeline](#pipeline) · [Chất lượng dữ liệu](#quality) · [Sơ đồ quan hệ](#erd) · [Từ điển dữ liệu](#schema) · [Truy vấn mẫu](#sql) · [Chạy demo](#demo)

| Bạn muốn làm gì? | Điểm bắt đầu |
| --- | --- |
| Xem cách xử lý dữ liệu khi chưa có quyền truy cập Neon | [Notebook mẫu](#demo) chạy trên dữ liệu giả lập |
| Phân tích giá theo từng tin | `public.properties` có một dòng cho mỗi mã tin được giữ lại |
| Xem các tiện ích quanh một tin | `public.v_property_amenity_details` đã JOIN ba bảng |
| Tạo biến cho mô hình | [Ví dụ SQL](#sql) đếm trường trong 500 m và tìm trường gần nhất trong 5 km |

> **Phạm vi mã nguồn** · Repo công khai chứa notebook minh họa phiên bản BallTree và hai CSV giả lập. Các notebook vận hành trên máy của nhóm, dữ liệu thật, backup và thông tin đăng nhập Neon được lưu riêng. Chạy demo sẽ không tạo lại toàn bộ database đã bàn giao.

<a id="pipeline"></a>

## 1. Từ nguồn dữ liệu đến PostgreSQL

```mermaid
flowchart LR
    M[MOSO API] --> R[Raw JSONL] --> P[properties]
    O[OpenStreetMap] --> A[Overpass API] --> T[amenities]
    P --> D["property_amenity_distances<br/>Haversine ≤ 5.000 m"]
    T --> D
    D --> V[v_property_amenity_details]
    P --> V
    T --> V
```

<a id="7-thu-thập-tin-rao-từ-moso"></a>

### Tin rao MOSO

[Module thu thập](src/moso.py) gửi JSON qua `POST https://moso.vn/api`. Payload sử dụng `action = find`, `modelName = Transaction`, `filter` để chọn loại nhà và `options` để chọn trường, sắp xếp và phân trang bằng `pageKey`. Giá thu được là **giá rao bán**. Tên đối tượng API không xác nhận giao dịch đã hoàn tất.

Trong lần chạy dùng để bàn giao, nhóm lưu phản hồi thô để có thể chạy lại bước làm sạch mà không gọi lại API. Mã nguồn tin được đối chiếu với bảng tra cứu trước khi chọn tin đại diện.

| Bước | Số tin còn lại | Cách xử lý |
| --- | ---: | --- |
| Thu thập | 19.666 | Tổng lượt tin từ ba loại hình |
| Kiểm tra đầu vào | 12.846 | Giữ tin đạt điều kiện, lưu mã nguồn để truy vết |
| Kiểm tra địa chỉ | 12.768 | Loại 70 tin che số nhà, 4 tin chỉ có khu vực, 2 tin chỉ có số hẻm và 2 tin không xác minh được số nhà |
| Chọn tin đại diện | **10.661** | Loại 2.107 tin cũ hơn trong 1.384 nhóm địa chỉ đủ điều kiện |

Địa chỉ được chuẩn hóa Unicode, khoảng trắng và cách viết địa giới trước khi so sánh. Với nhóm đủ điều kiện, giữ tin có `_publishedAt` mới nhất theo UTC, kể cả khi giá rao thay đổi. Giữ riêng địa chỉ dạng khoảng số và căn hộ chưa có mã căn để phân biệt các căn cùng tòa nhà.

### Tiện ích OpenStreetMap

Nhóm thu thập các điểm có tên qua Overpass API. Vùng truy vấn mở rộng ra ngoài ranh giới TP.HCM cũ để bao phủ bán kính 5 km quanh tin ở sát biên. Một địa điểm ngoài địa bàn vẫn có thể nằm gần nhà. Trường `quan_huyen_cu` có thể để trống khi chưa xác định được địa bàn.

Nguồn bản đồ © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), giấy phép ODbL. Mức độ bao phủ phụ thuộc vào dữ liệu được đóng góp và quy tắc lọc địa điểm.

### Nạp và đồng bộ

Nhóm nạp dữ liệu vào PostgreSQL local trên Docker, tính khoảng cách đường chim bay theo Haversine và giữ các cặp cách nhau tối đa 5.000 m. Khi giảm từ 12.811 xuống 10.661 tin, nhóm xóa 1.707.504 cặp liên quan trước khi xóa 2.150 tin. Tọa độ của các tin giữ lại và toàn bộ 2.861 tiện ích đều giữ nguyên nên có thể tái sử dụng khoảng cách cũ.

Nhóm chuyển database lên Neon bằng `pg_dump` và Restore trong pgAdmin 4. Bản trên Neon phản ánh thời điểm khôi phục. Thay đổi ở local cần được đồng bộ riêng.

<a id="quality"></a>

## 2. Đọc đúng mẫu nghiên cứu

| Loại hình | Trước lọc địa chỉ | Sau lọc |
| --- | ---: | ---: |
| Nhà hẻm | 6.746 | 5.743 |
| Nhà mặt tiền | 5.891 | 4.709 |
| Nhà chung cư | 209 | 209 |
| **Tổng** | **12.846** | **10.661** |

Mẫu còn dữ liệu ở **22 địa bàn** theo địa giới TP.HCM cũ. Khi diễn giải kết quả cần lưu ý ba điểm.

- **Đơn vị quan sát.** Một mã tin đại diện chưa đủ để xác nhận một căn nhà duy nhất. Trong 1.384 nhóm đã gộp, 888 nhóm có dấu hiệu cần lưu ý như chênh diện tích, số tầng hoặc vị trí. Vẫn còn 12 nhóm trùng cả 10 thuộc tính ngoài mã tin ở các địa chỉ dạng khoảng số.
- **Sai lệch chọn mẫu.** Trung vị đơn giá giảm từ 185,50 xuống 172,58 triệu đồng/m² sau lọc. Cần kiểm tra độ nhạy của mô hình theo địa bàn và loại nhà trước khi suy rộng kết quả.
- **Độ chính xác vị trí.** 1.195 tin dùng chung tọa độ với địa chỉ khác theo quy tắc chuẩn hóa của nhóm. Các ngưỡng 50–100 m đặc biệt nhạy với sai số định vị. Khoảng cách đường chim bay không phản ánh thời gian đi bộ.

<a id="erd"></a>

## 3. Quan hệ giữa tin rao và tiện ích

```mermaid
erDiagram
    PROPERTIES ||--o{ PROPERTY_AMENITY_DISTANCES : "property_id"
    AMENITIES ||--o{ PROPERTY_AMENITY_DISTANCES : "amenity_id"
    PROPERTIES {
        text property_id PK
        text dia_chi
        numeric tien_m2
    }
    PROPERTY_AMENITY_DISTANCES {
        text property_id PK,FK
        bigint amenity_id PK,FK
        float khoang_cach_m
    }
    AMENITIES {
        bigint amenity_id PK
        text loai
        text ten
    }
```

Một tin có thể gần nhiều tiện ích và một tiện ích có thể gần nhiều tin. Khóa chính ghép bảo đảm mỗi cặp xuất hiện tối đa một lần. Nếu một tin có 200 tiện ích trong 5 km, View sẽ trả về 200 dòng cho tin đó. **Hãy tổng hợp theo `property_id` trước khi tính giá trung bình hoặc huấn luyện mô hình** để tránh cho tin có nhiều tiện ích trọng số lớn hơn.

<a id="schema"></a>

## 4. Từ điển dữ liệu PostgreSQL

Các bảng nằm trong schema `public`. Sơ đồ trên rút gọn các cột để làm rõ khóa liên kết. Các bảng dưới đây liệt kê đầy đủ kiểu dữ liệu và điều kiện NULL.

### 4.1. Tin rao · `properties`

| Cột | PostgreSQL | Cho phép NULL | Ý nghĩa |
| --- | --- | :---: | --- |
| `property_id` | text | Không | Khóa chính, ánh xạ từ `Ma_BDS`, ví dụ `NCC_0001` |
| `dia_chi` | text | Không | Địa chỉ của tin rao |
| `vi_do` | double precision | Không | Vĩ độ theo độ thập phân |
| `kinh_do` | double precision | Không | Kinh độ theo độ thập phân |
| `tong_gia` | numeric | Không | Tổng giá rao, triệu đồng, lớn hơn 0 |
| `tien_m2` | numeric | Không | Đơn giá rao, triệu đồng/m², lớn hơn 0 |
| `loai_hinh` | text | Không | Nhà hẻm, nhà mặt tiền hoặc nhà chung cư |
| `so_phong_ngu` | integer | Có | Số phòng ngủ |
| `so_phong_tam` | integer | Có | Số phòng tắm |
| `so_tang` | integer | Có | Số tầng theo tin đăng |
| `dien_tich` | numeric | Không | Diện tích theo tin đăng, m², lớn hơn 0 |

Khi dự báo `tien_m2`, loại `tong_gia` khỏi tập biến giải thích nếu đơn giá được tính từ tổng giá và diện tích. Dùng cả hai có thể làm rò rỉ biến mục tiêu. Giữ NULL cho thông tin phòng và tầng chưa biết.

### 4.2. Địa điểm · `amenities`

| Cột | PostgreSQL | Cho phép NULL | Ý nghĩa |
| --- | --- | :---: | --- |
| `amenity_id` | bigint | Không | Khóa chính do PostgreSQL sinh bằng identity |
| `osm_id` | bigint | Không | Mã đối tượng tại nguồn OSM |
| `osm_type` | text | Có | Loại đối tượng OSM khi có thông tin, ví dụ node, way, relation |
| `loai` | text | Không | Nhóm phân tích do dự án quy định |
| `ten` | text | Có | Tên địa điểm |
| `vi_do` | double precision | Không | Vĩ độ của điểm đại diện |
| `kinh_do` | double precision | Không | Kinh độ của điểm đại diện |
| `kieu_hinh_hoc` | text | Có | Dạng hình học, ví dụ `point` |
| `loai_osm` | text | Có | Nhãn nguồn, ví dụ `kindergarten` |
| `quan_huyen_cu` | text | Có | Địa bàn theo địa giới cũ nếu xác định được |

Dùng `amenity_id` để JOIN. Ràng buộc `UNIQUE NULLS NOT DISTINCT (osm_type, osm_id)` kiểm soát trùng khóa nguồn, kể cả khi thiếu loại đối tượng. Tên giống nhau có thể thuộc các chi nhánh khác nhau.

| Giá trị `loai` | Nhóm phân tích | Số địa điểm |
| --- | --- | ---: |
| `school` | Trường học, gồm cả mầm non | 1.529 |
| `market_supermarket` | Chợ, siêu thị, trung tâm thương mại và cửa hàng tiện lợi | 797 |
| `park` | Công viên | 182 |
| `hospital` | Bệnh viện | 119 |
| `health_station` | Trạm y tế | 87 |
| `tourism_heritage` | Du lịch, di tích và khu tưởng niệm | 65 |
| `cultural_center` | Trung tâm văn hóa | 44 |
| `vocational_school` | Trường và trung tâm dạy nghề | 38 |
| **Tổng** | | **2.861** |

### 4.3. Khoảng cách · `property_amenity_distances`

| Cột | PostgreSQL | Cho phép NULL | Ý nghĩa |
| --- | --- | :---: | --- |
| `property_id` | text | Không | Khóa ngoại đến `properties.property_id` |
| `amenity_id` | bigint | Không | Khóa ngoại đến `amenities.amenity_id` |
| `khoang_cach_m` | double precision | Không | Khoảng cách theo mét, từ 0 đến 5.000, gồm hai biên |

**Kiểm tra khi bàn giao** · Ba bảng có lần lượt 10.661, 2.861 và 6.854.037 dòng. View có 6.854.037 dòng. Khoảng cách quan sát từ khoảng 1,28 đến 4.999,999 m. Nhóm đã kiểm tra số dòng và metadata trước và sau thử quyền trên Neon. Phép kiểm tra này chưa đối chiếu từng giá trị giữa local và cloud.

<a id="sql"></a>

## 5. Truy vấn dành cho Data Analyst

Các ví dụ chạy trên PostgreSQL đã nạp dữ liệu. Mở **Query Tool** trong pgAdmin 4 bằng tài khoản riêng của dự án. Hai truy vấn dưới đây chỉ đọc dữ liệu.

### Kiểm tra một tin

```sql
SELECT a.ten, a.loai, d.khoang_cach_m
FROM public.property_amenity_distances AS d
JOIN public.amenities AS a USING (amenity_id)
WHERE d.property_id = 'NCC_0001'
  AND d.khoang_cach_m <= 500
ORDER BY d.khoang_cach_m;
```

| Tiện ích trong lần kiểm tra | Nhóm | Khoảng cách |
| --- | --- | ---: |
| Trường Tiểu học An Phú | school | 218,29 m |
| Australian International School | school | 323,52 m |

### Tạo biến theo từng tin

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

Với `NCC_0001`, kết quả mong đợi là **2 trường trong 500 m**, trường gần nhất cách khoảng **218,29 m**. `LEFT JOIN` giữ cả những tin không có trường trong phạm vi khảo sát. Khi đó số trường là 0 và khoảng cách gần nhất là NULL. Thay NULL bằng 0 m sẽ làm mô hình hiểu sai rằng trường nằm ngay tại nhà.

Bỏ `LIMIT 10` khi cần toàn bộ mẫu. Để so sánh các bán kính 50, 100, 200, 500, 1.000, 2.000 và 5.000 m, hãy thống nhất cách đếm trước khi chạy mô hình. Ví dụ, trường cách 218 m được tính vào cả ngưỡng 500 và 1.000 m khi đếm tích lũy, nhưng chỉ thuộc khoảng (200, 500] khi chia vành đai.

### Làm việc trên database chung

- Dùng View để đọc dữ liệu đã JOIN. Muốn chỉnh sửa, thao tác trên bảng nguồn tương ứng sau khi thống nhất với nhóm.
- Khi tạo bảng hoặc View dùng chung, chạy `SET ROLE bds_team` trước khi tạo và `RESET ROLE` sau khi hoàn tất trong cùng phiên.
- Nếu thay đổi tọa độ, tính lại các cặp liên quan, kể cả những cặp đi vào hoặc ra khỏi bán kính 5 km. Khóa ngoại chỉ kiểm tra mã tham chiếu.
- Giữ thông tin kết nối, mật khẩu và bản sao database ngoài Git. Thử thay đổi cấu trúc trên dữ liệu mẫu trước khi áp dụng cho bảng dùng chung.

<a id="demo"></a>

## 6. Chạy demo trên dữ liệu giả lập

Mở repo bằng VS Code hoặc Jupyter. Chọn kernel Python 3.13 có `pandas`, `requests`, `numpy` và `scikit-learn`. Giữ cấu hình mặc định và chạy lần lượt các ô trong từng notebook. Hai [CSV mẫu](data/README.md) gồm 4 tin và 5 địa điểm.

| Notebook | Nội dung cần quan sát |
| --- | --- |
| [01 · MOSO](notebooks/01_moso.ipynb) | Chuyển một tin JSON giả lập sang các trường dữ liệu nhà ở |
| [02 · Khoảng cách](notebooks/02_spatial.ipynb) | Dùng BallTree tính khoảng cách gần nhất và số điểm trong 500 m cho bốn nhóm mẫu |
| [03 · Kiểm tra](notebooks/03_audit.ipynb) | Đối chiếu đơn giá và đặc trưng không gian |
| [Tùy chọn · Kiểm tra link](notebooks/optional_check_links.ipynb) | Đối chiếu link tin rao khi có dữ liệu nguồn phù hợp |

Mã Python nằm trong [src](src/), các tình huống kiểm thử nằm trong [tests](tests/). [Báo cáo ngày 20/12](reports/data_quality.md) lưu kết quả thử nghiệm BallTree trước khi chuyển sang bảng khoảng cách. Xem [quy ước đầu vào](data/README.md) để phân biệt các phiên bản.
