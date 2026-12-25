# Lưu trữ · Kiểm tra BallTree ngày 20/12/2026

> Số liệu dưới đây thuộc phiên bản thử nghiệm bốn nhóm tiện ích. Xem [bộ dữ liệu trên Neon](../README.md#quality) để phân tích phiên bản bàn giao ngày 25/12/2026.

**Đối chiếu ngày 20/12/2026** · Bốn CSV local · Tính lại bằng cache, không thu thập thêm tin.

## Phạm vi cần dùng khi phân tích

Bảng Final có 11.716 tin. Sau khi đọc nhãn quận/huyện trong địa chỉ đã chuẩn hóa, có 154 tin ở Hóc Môn, 48 ở Củ Chi và 4 ở Cần Giờ. Hàm [study_scope](../src/audit.py) tách 206 tin này trong RAM. Còn **11.510 tin** thuộc phạm vi nghiên cứu. Cách xác định dựa trên địa chỉ, chưa kiểm tra bằng polygon địa giới.

| Loại hình | Final ban đầu | Ngoài phạm vi | Mẫu nghiên cứu | Trung vị đơn giá trong mẫu, triệu đồng/m² |
| --- | ---: | ---: | ---: | ---: |
| Nhà hẻm | 6.251 | 126 | 6.125 | 141,41 |
| Nhà mặt tiền | 5.273 | 80 | 5.193 | 279,50 |
| Nhà chung cư | 192 | 0 | 192 | 58,51 |
| **Tổng** | **11.716** | **206** | **11.510** | |

Chung cư chỉ chiếm khoảng 1,67% mẫu nghiên cứu. Báo cáo sai số riêng cho từng loại hình để tránh che khuất kết quả của nhóm nhỏ này. Các trung vị trên chưa kiểm soát vị trí, diện tích hay tình trạng nhà.

## Kiểm tra nguồn và kết quả tính lại

| Phép kiểm tra | Kết quả trên snapshot ban đầu |
| --- | --- |
| `Ma_goc`, `Ma_BDS`, `Link` | Mỗi cột có 0 ô trống và 0 giá trị trùng. Chưa xác minh hiệu lực link trên web. |
| Bảng có mã so với bản gọn | Khớp 11 cột chung, cùng thứ tự dòng. |
| Tổng giá, diện tích và đơn giá | Không thiếu. Không có dòng lệch quá 0,005001 triệu đồng/m² so với phép chia. |
| Tọa độ và địa chỉ bắt đầu bằng “Thửa” | Giữ 11.716/11.716 sau khi kiểm tra khung tọa độ và tiền tố địa chỉ. |
| Final so với kết quả tính lại từ cache | Khớp toàn bộ 19 cột trên 11.716 dòng, kể cả vị trí khuyết. |
| Tám feature không gian | Không có giá trị khuyết. |

## Mức độ hiện diện của tiện ích

Mẫu số dưới đây là **11.716 tin trong Final** để có thể đối chiếu trực tiếp với bản tính lại. Khoảng cách là trung vị từ tin đến POI gần nhất của từng nhóm.

| Nhóm | POI trong cache | Khoảng cách, m | Tin có ít nhất 1 POI trong 500 m | Tỷ lệ |
| --- | ---: | ---: | ---: | ---: |
| Trường học | 1.109 | 227,9 | 10.205 | 87,10% |
| Chợ, siêu thị, trung tâm thương mại | 479 | 341,4 | 8.596 | 73,37% |
| Bệnh viện | 137 | 664,1 | 4.285 | 36,57% |
| Công viên | 205 | 650,2 | 3.974 | 33,92% |

Một tin có thể gần nhiều nhóm POI. Chỉ số trên phụ thuộc độ phủ OSM, cách chọn POI có tên và vị trí đại diện của từng đối tượng.

## Giá trị khuyết cần xử lý

| Trường | Thiếu trên 11.716 tin | Tỷ lệ | Thiếu trên 11.510 tin | Tỷ lệ |
| --- | ---: | ---: | ---: | ---: |
| Số phòng ngủ | 4.895 | 41,78% | 4.892 | 42,50% |
| Số phòng tắm | 5.055 | 43,15% | 5.051 | 43,88% |
| Số tầng | 3.687 | 31,47% | 3.684 | 32,01% |

Nếu loại mọi dòng thiếu số phòng tắm, mẫu chỉ còn 6.459 tin trước khi xét các cột khác. Cần đánh giá tỷ lệ khuyết theo loại hình và địa bàn, thử biến chỉ báo thiếu và fit bước điền khuyết trên tập train. Riêng `Ma_moso` thiếu 3.407/11.716 giá trị, nên dùng `Ma_goc` để truy vết.

[Hướng dẫn kiểm tra lại trên dữ liệu local](../data/README.md)


## Sơ đồ của phiên bản thử nghiệm

[Ghép dữ liệu trong 500 m](spatial-join.svg) · [Cấu trúc bảng chi tiết cũ](property-amenity-erd.svg)
