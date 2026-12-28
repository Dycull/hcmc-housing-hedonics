# Notebooks phân tích (DA)

Dự kiến lộ trình đánh số notebook:

1. `01_eda.ipynb` — Khám phá dữ liệu bất động sản, tiện ích, phân bố giá, missing/outliers và đối chiếu chất lượng dữ liệu.
2. `02_feature_engineering.ipynb` — Tổng hợp đặc trưng khoảng cách/mật độ tiện ích theo bán kính & vành đai về 1 dòng/`property_id`.
3. `03_statistical_tests.ipynb` — Kiểm định thống kê sự khác biệt đơn giá theo tiện ích, loại hình và địa bàn.
4. `04_hedonic_modeling.ipynb` — Ước lượng mô hình Hedonic Pricing, kiểm tra đa cộng tuyến (VIF), sai số chuẩn vững và phân tích độ nhạy.
5. `05_network_distance_comparison.ipynb` — Đối chứng Vòng 1 khoảng cách đường chim bay (Haversine) với đường di chuyển thực tế & thời gian đẳng thời OSM Attic `2024-12-01` (có xử lý đường 1 chiều, con lươn và luật cấm rẽ).
6. `06_hybrid_network_routing_v2.ipynb` — Nâng cấp Vòng 2: Làm sạch tọa độ 3 tầng (siết mặt tiền `<= 50 m`), nạp đầy đủ `305.873` đường & hẻm OSM `2025-01-01`, chiếu cạnh liên tục + giải làn con lươn và chốt mô hình chính thức `M2_Hybrid_V2_Walk1km` (`n = 7.114`).
