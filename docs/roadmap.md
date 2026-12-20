# Lộ trình từ dữ liệu đến mô hình Hedonic

## Hiện tại · Có thể tái kiểm tra phần xử lý dữ liệu

| Thành phần | Trạng thái | Bằng chứng |
| --- | --- | --- |
| Thu thập và chuẩn hóa Moso | Có code và hai bảng local | [Notebook 01](../notebooks/01_moso.ipynb) và [test dùng phản hồi giả lập](../tests/test_pipeline.py) |
| OSM và BallTree | Tính lại từ cache thành công | [Notebook 02](../notebooks/02_spatial.ipynb) và [bảng đối chiếu](../reports/data_quality.md) |
| Kiểm tra schema, ID, phạm vi | Đã chạy trên bốn CSV | [Notebook 03](../notebooks/03_audit.ipynb) |
| Đối chiếu trạng thái link | Có code, kiểm thử offline | [Notebook tùy chọn](../notebooks/optional_check_links.ipynb). Chưa xác nhận toàn bộ link còn hoạt động. |

Phiên CSV ban đầu có phạm vi rộng hơn mẫu nghiên cứu. Crawler trong repo loại Hóc Môn, Củ Chi và Cần Giờ cho các phiên mới. Audit tách ba địa bàn này khỏi dữ liệu cũ mà không sửa file. Không suy ra số lượng tin của lần chạy mới từ snapshot hiện tại.

## 1 · Chốt mẫu và kiểm tra sai lệch

- **Nhà hẻm.** Rà soát mẫu phân tầng theo địa bàn cho hai nhãn nguồn `detached_house` và `alley`. Cần lưu nhãn nguồn trong bảng trung gian ở lần thu thập tiếp theo để đo tỷ lệ phân loại nhầm. Bản CSV hiện tại đã gộp hai nhãn.
- **Diện tích.** Phân biệt diện tích đất, diện tích sử dụng và tổng diện tích sàn. Lưu tên trường nguồn đã dùng làm mẫu số để kiểm tra các mức giá cực trị theo loại nhà.
- **Dữ liệu thiếu.** So sánh phân bố trước và sau xử lý theo loại hình. Kiểm tra riêng số tầng căn hộ được gán mặc định. Thống kê số dòng bị loại theo từng nguyên nhân.
- **Tiện ích.** Đánh giá độ phủ của bốn nhóm đang dùng, nhất là trường hợp POI thiếu tên. Thử thêm bán kính 1.000 m và 2.000 m trên cùng cache để đo độ nhạy.

Đầu ra dự kiến là một bảng phân tích có phiên bản, báo cáo chất lượng theo loại hình và danh sách feature đủ điều kiện đưa vào mô hình.

## 2 · Đo phần thông tin mà tiện ích bổ sung

Một kiểm tra có thể thực hiện là so sánh hai mô hình trên **cùng tập tin và cùng cách chia dữ liệu**.

| Mô hình dự kiến | Biến đầu vào |
| --- | --- |
| M0 · Đặc điểm nhà và khu vực | Log diện tích, loại hình, số phòng, số tầng, chỉ báo thiếu và biến kiểm soát khu vực |
| M1 · Bổ sung tiện ích | M0 cùng khoảng cách và số lượng POI của bốn nhóm |

Dùng log đơn giá làm biến phụ thuộc cho hồi quy Hedonic. Giữ đơn giá gốc để báo cáo MAE theo triệu đồng/m². Loại tổng giá khỏi predictors vì tổng giá chia cho diện tích tạo trực tiếp ra target. ID, link và địa chỉ nguyên văn chỉ dùng truy vết hoặc tạo nhóm.

Chia train/test theo cụm không gian, giữ các tin cùng tòa hoặc cùng vị trí trong cùng một tập. Fit bước điền khuyết trên train. Ghi lại MAE, RMSE và R² chung và theo từng loại hình. Kiểm tra độ ổn định của hệ số khi thay đổi bán kính và cách kiểm soát vị trí.

## 3 · Báo cáo kết quả

Trình bày độ lớn, chiều và khoảng bất định của mối liên hệ giữa từng nhóm tiện ích với đơn giá. Đặt kết quả cạnh sai số theo khu vực và các giới hạn về giá rao, sai số GPS và độ phủ POI. Chỉ cân nhắc mô hình phi tuyến hoặc dashboard sau khi có baseline và kết quả đánh giá ngoài mẫu.

## Cách áp dụng repo tham khảo

[Repo của TruongHaiTrieu](https://github.com/TruongHaiTrieu/real-estate-amenities-price-analysis) gợi ý cách chia giai đoạn, tách dữ liệu mẫu và đưa hướng dẫn chạy vào README. Dự án này giữ ba loại nhà ở, ghép trực tiếp POI từ OSM theo tọa độ và dành bước riêng cho kiểm tra dữ liệu. Việc huấn luyện, giải thích mô hình và dựng dashboard của repo tham khảo không thuộc kết quả hiện tại.
