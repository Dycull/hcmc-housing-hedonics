# Chất lượng dữ liệu nhà ở TP.HCM · 25/12/2026

Báo cáo dùng snapshot đã bàn giao và kết quả các đợt kiểm tra trước. Phần cuối tách riêng những gì được kiểm tra offline khi đồng bộ GitHub. Xem [pipeline và từ điển dữ liệu](../README.md#schema).

## 1. Tổng quan

| Đối tượng | Số dòng | Đơn vị quan sát |
| --- | ---: | --- |
| properties | 10.661 | Tin rao được giữ lại |
| amenities | 2.861 | Địa điểm đủ điều kiện |
| property_amenity_distances | 6.854.037 | Cặp tin và địa điểm trong 5 km |
| v_property_amenity_details | 6.854.037 | Một cặp kèm thuộc tính từ hai bảng nguồn |

## 2. Làm sạch nguồn MOSO

Từ 19.666 lượt tin, pipeline kiểm tra mã nguồn, địa bàn, GPS, giá và diện tích. Sau khi loại bản ghi không hợp lệ và kiểm soát trùng mã, CoMa có 12.846 tin. Tin rao phủ 22 địa bàn TP.HCM cũ. Đơn giá tính bằng triệu đồng/m².

## 3. Kiểm tra địa chỉ

| Lý do chính | Tin bị loại |
| --- | ---: |
| Che số nhà | 70 |
| Chỉ có thông tin khu vực | 4 |
| Chỉ có số hẻm | 2 |
| Số nhà chưa xác minh được | 2 |
| **Tổng** | **78** |

Mỗi tin bị loại chỉ tính một lần. Không suy đoán phần số nhà bị che. Giữ riêng 1.045 tin dạng khoảng số.

## 4. Chọn tin đại diện

Với nhà mặt đất đủ điều kiện, nhóm theo số nhà, đường và địa giới đã chuẩn hóa. Chọn thời điểm đăng mới nhất theo UTC, ưu tiên tin đầy đủ hơn khi cùng giờ rồi dùng thứ tự mã BĐS. Giữ riêng nhóm thiếu thời gian và các căn hộ chưa đủ căn cứ. Giá không quyết định khóa.

**12.846 = 78 địa chỉ không đạt + 2.107 tin cũ + 10.661 tin giữ lại.**

Trong 1.384 nhóm gộp, 888 nhóm có ít nhất một cờ rủi ro. Cờ gồm chênh diện tích trên 20%, GPS lệch trên 50 m, chênh từ hai tầng, khác loại hình, chênh giá trên 30% hoặc hơn năm tin. Vẫn có 12 nhóm trùng 10 thuộc tính ngoài mã, tương ứng 13 dòng dư nếu chỉ xét những thuộc tính này. Chưa thể xem 10.661 quan sát là 10.661 căn nhà riêng biệt.

## 5. Phân bố BĐS

| Loại hình | Số tin |
| --- | ---: |
| Nhà hẻm | 5.743 |
| Nhà mặt tiền | 4.709 |
| Nhà chung cư | 209 |
| **Tổng** | **10.661** |

## 6. Phân bố tiện ích

| Loại | Địa điểm |
| --- | ---: |
| school | 1.529 |
| market_supermarket | 797 |
| park | 182 |
| hospital | 119 |
| health_station | 87 |
| tourism_heritage | 65 |
| cultural_center | 44 |
| vocational_school | 38 |
| **Tổng** | **2.861** |

Nguồn © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), giấy phép ODbL. Lọc tên và chức năng có thể bỏ sót cơ sở thật. Không loại chi nhánh chỉ vì trùng tên. Chợ đầu mối Bình Điền được tính một lần.

## 7. Chất lượng GPS

Có 1.195 tin dùng chung GPS với địa chỉ chuẩn hóa khác. Cần kiểm tra độ nhạy ở bán kính nhỏ. Khung truy vấn có đệm cho khu vực sát biên, nhưng không chứng minh bản đồ đầy đủ. Tâm hộp bao của cơ sở lớn có thể cách xa lối vào.

## 8. Toàn vẹn tham chiếu

Phiên đồng bộ đã kiểm tra khóa ghép `(property_id, amenity_id)`, hai khóa ngoại và số dòng View. Không phát hiện cặp trùng hoặc mồ côi. Đã đối chiếu SHA-256 của các cặp giữ lại theo từng BĐS và so trực tiếp 16.434 cặp thuộc 25 BĐS trong lần đồng bộ local. Kiểm thử trên Neon qua pgAdmin 4 xác nhận tài khoản phân tích đọc được ba bảng và View. Số dòng khớp chưa chứng minh mọi giá trị local và cloud giống nhau.

## 9. Khoảng cách

Haversine dùng bán kính Trái Đất 6.371.000 m. Lọc trước khi làm tròn theo khoảng đóng 0–5.000 m. Phiên bàn giao không có khoảng cách NULL hoặc ngoài phạm vi. Nhỏ nhất khoảng 1,28 m, lớn nhất 4.999,999 m. Mỗi tin trong snapshot có ít nhất một cặp. Trong những lần thu thập khác, tin không có cặp vẫn có thể hợp lệ.

## 10. Incremental Sync

| Đối tượng | Trước | Đã loại | Sau |
| --- | ---: | ---: | ---: |
| Tin rao | 12.811 | 2.150 | 10.661 |
| Tiện ích | 2.861 | 0 | 2.861 |
| Khoảng cách | 8.561.541 | 1.707.504 | 6.854.037 |

Mốc 12.811 là dữ liệu đã nạp trước đồng bộ, khác mốc 12.846 của CoMa. Không có thay đổi GPS trên 10.661 tin còn lại. Tiện ích giữ nguyên nên không cần tính lại các cặp còn hiệu lực. Bước so sánh lặp lại không còn mã cần loại. Neon nhận bản khôi phục theo đợt, chưa đồng bộ liên tục.

## 11. Dung lượng PostgreSQL Local

Sau `VACUUM (FULL, ANALYZE)`, dung lượng local trên Docker từ 925,57 MB xuống 643,10 MB, giảm 30,52%. Các số này chỉ áp dụng cho database local.

## 12. Giới hạn khi phân tích

- Trung vị đơn giá giảm từ 185,50 xuống 172,58 triệu đồng/m². Cần đánh giá Selection Bias theo địa bàn và loại hình.
- Giá rao có thể khác giá giao dịch. Khoảng cách đường chim bay không đo thời gian di chuyển.
- Để hạn chế Data Leakage, tránh dùng tổng giá để dự đoán đơn giá suy ra từ chính tổng giá. Tổng hợp về một dòng mỗi tin trước khi chia tập và kiểm soát địa chỉ liên quan giữa các tập.
- Chưa có kết quả ước lượng để kết luận tác động của tiện ích.

## Phạm vi kiểm tra khi đồng bộ GitHub

Đã đối chiếu hai CSV nguồn, chạy lại bước xử lý raw có sẵn trong bộ nhớ và so kết quả 11 cột với CSV chính. Đã kiểm tra ba notebook offline và ngưỡng Haversine với [CSV giả lập](../data/README.md). Mẫu có 60 tổ hợp, gồm 6 cặp trong 500 m, 39 cặp trên 500 m đến 5 km và 15 cặp xa hơn. Đây là kết quả kiểm tra mẫu bằng Python.

Lần đồng bộ mã nguồn này không gọi lại API, không nạp database, không tính lại toàn bộ cặp thật và không đo lại dung lượng PostgreSQL.
