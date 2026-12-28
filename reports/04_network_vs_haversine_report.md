# Báo cáo Đối chứng: Khoảng cách Đường chim bay (Haversine) vs Đường di chuyển thực tế (OSM Network Distance & Travel Time)

- **Nhánh Git:** `da/hedonic-modeling`
- **Modules tái lập:** [network_routing.py](../src/analysis/utils/network_routing.py) · [network_hedonic_benchmark.py](../src/analysis/utils/network_hedonic_benchmark.py)
- **Notebook tái lập:** [05_network_distance_comparison.ipynb](../src/analysis/notebooks/05_network_distance_comparison.ipynb)
- **Nguồn dữ liệu mạng lưới:** Đồng bộ đúng mốc lịch sử **OSM Attic `2024-12-01`** của dự án — gộp `66.826` đường & hẻm có tên cục bộ với `5.915` đoạn nối không tên (`*_link`, `unclassified`, vòng xoay, tuyến phà) và **`1.511` quan hệ cấm rẽ (`relation["type"="restriction"]`)** → tổng **`72.741` ways duy nhất**.
- **Cam kết phạm vi:** Giữ nguyên 100% bảng gốc của DE (`src/code_crawl/`, `src/sql/`, `data/`) và không ghi lên database Neon PostgreSQL.

---

## 1. Cấu trúc đồ thị giao thông có hướng & xử lý luật giao thông TP.HCM

| Chỉ tiêu đồ thị | Chế độ Xe máy (`motorcycle`) | Chế độ Đi bộ vỉa hè (`foot`) |
| --- | ---: | ---: |
| Số `ways` đưa vào đồ thị | `69.511` | `70.908` |
| Số nút gốc → nút sau tách nút ảo cấm rẽ | `420.005 → 420.360` (`+355` nút ảo) | `425.950` (không tách) |
| Số cạnh | `807.537` cạnh có hướng | `452.851` cạnh 2 chiều |
| Thành phần liên thông lớn nhất (SCC / WCC) | `400.216` (`95,29%`) | `410.624` (`96,40%`) |
| Đường 1 chiều (`oneway=yes` / `-1` / vòng xoay) | **`12.607` xuôi · `18` ngược** | Đi 2 chiều trên vỉa hè |
| Đoạn phà (`route=ferry`, gồm Bình Khánh, Cát Lái) | `1.688` đoạn | `1.688` đoạn |
| Luật cấm rẽ / bắt buộc rẽ (`restriction`) | `116` `no_*` + `8` `only_*` (khóa `104` phép rẽ tại `104` nút giao; **`1.144` quan hệ miễn trừ xe máy `except=motorcycle`**) | Không áp dụng |

- **Kiểm tra đồng bộ Haversine:** Đếm lại `cnt_school_1000m` bằng công thức Haversine từ CSV gốc khớp **100% (`10.661/10.661` dòng)** với bảng feature mart.
- **Bắt điểm thông minh (Street-Aware Snapping):** **`4.116 / 4.709` nhà mặt tiền** được bắt trực tiếp vào đúng nút đường trùng tên với địa chỉ (bán kính `100 m`), giảm lỗi bắt nhầm sang hẻm cụt kế bên. Trung vị khoảng cách bắt điểm chỉ **`16,5 m`** (xe máy) và **`15,7 m`** (đi bộ).
- **Khả năng kết nối:** `10.661 / 10.661` tin rao đều có khoảng cách/thời gian xe máy hữu hạn về CBD Quận 1 (0 giá trị `inf`), thỏa mãn 100% bất đẳng thức tam giác ($d_{\text{network}} \ge d_{\text{haversine}}$).

---

## 2. Đường thực tế khác đường chim bay bao nhiêu tại TP.HCM?

Chi tiết đầy đủ tại [15_network_vs_haversine_circuity.csv](tables/15_network_vs_haversine_circuity.csv) và biểu đồ [12_network_circuity_and_oneway_asymmetry.png](figures/12_network_circuity_and_oneway_asymmetry.png):

### 2.1. Về CBD Quận 1 (Chợ Bến Thành, `n = 7.295` nhà đất sạch)
- **Trung vị hệ số đường vòng (`circuity = d_xe máy khứ hồi / d_chim bay`):** **`1,241×`** (P90 **`1,439×`**).
- **Bất đối xứng lượt đi vs lượt về (`|d(Nhà→CBD) − d(CBD→Nhà)|`) do đường 1 chiều, con lươn & cấm rẽ:**
  - **`7.293 / 7.295` (`100%`)** BĐS có quãng đường lượt đi khác lượt về.
  - Trung vị chênh lệch **`242,9 m`**, P90 **`681,0 m`**, **`4.284 / 7.295` (`58,7%`)** căn lệch hơn `200 m`.
- **Top 5 địa bàn vòng vèo nhất:**
  1. **Quận 1 (`1,425×`, P90 `1,671×`):** Cao nhất toàn TP.HCM do mạng đường 1 chiều, vòng xoay dày đặc quanh Chợ Bến Thành (`NMT_3889` cách `102 m` chim bay nhưng lượt về phải chạy **`1.031 m`**, hệ số `6,03×`!).
  2. **Quận 4 (`1,371×`, P90 `1,645×`, `85,7%` lệch > 200 m):** Bị kênh Bến Nghé ngăn cách.
  3. **TP Thủ Đức (`1,344×`, P90 `1,575×`, trung vị lệch `488,9 m`):** Bị sông Sài Gòn ngăn cách.
  4. **Quận 7 (`1,341×`, P90 `1,707×`):** Bị kênh Tẻ chia cắt.
  5. **Quận Bình Thạnh (`1,330×`, P90 `1,454×`, `76,8%` lệch > 200 m):** Bị kênh Nhiêu Lộc – Thị Nghè & sông Sài Gòn chia cắt.

### 2.2. Với 6 nhóm tiện ích trong vòng `1.000 m`
Khi chuyển từ hình tròn Haversine `1.000 m` sang `1.000 m` di chuyển thực tế:
- Hệ số vòng vèo trung vị ở cự ly ngắn dao động **`1,50× – 1,62×`** (P90 `2,26× – 2,74×`).
- Trung bình số lượng tiện ích đếm được **co hẹp `-54,3%` đến `-67,4%`** (ví dụ `school`: `18,47` chim bay → `9,10` đi bộ → `7,52` xe máy khứ hồi).
- Lưu ý **giới hạn dữ liệu quan trọng:** Tập OSM `roads_*.json` cục bộ gồm `66.826` đường có tên + `5.915` đường nối chính, chưa bao gồm toàn bộ các nhánh **hẻm cụt/hẻm nhỏ không tên** (`~145.812` ways `residential`/`living_street` không tên trên OSM toàn TP.HCM), khiến hệ số vòng vèo ở bán kính ngắn `1.000 m` bị thổi phồng nhẹ.

---

## 3. Kết quả đối chứng mô hình Hedonic Pricing (`n = 7.295`)

Chi tiết đầy đủ tại [16_hedonic_haversine_vs_network_models.csv](tables/16_hedonic_haversine_vs_network_models.csv) và biểu đồ [13_hedonic_haversine_vs_network_comparison.png](figures/13_hedonic_haversine_vs_network_comparison.png):

| Mã mô hình | Thước đo khoảng cách | $R^2$ | Adj $R^2$ | AIC ($\Delta$AIC vs Hav) | 5-Fold CV $R^2$ | CV RMSE (`ln`) | KTC Bootstrap 95% $\Delta$CV RMSE ($\times 10^{-3}$) | CV RMSE quận ven sông/kênh |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **`M2_NetCBD_Speed`** | **CBD xe máy + Tốc độ tuyến (km/h)** | **`0,6506`** | **`0,6489`** | **`10.954,9` (`-7,1`)** | **`0,6460`** | **`0,5134`** | `[-1,62 ; +1,44]` | `0,5405` |
| `M2_Hav` *(Baseline)* | Haversine 1 km *(hiện tại)* | `0,6501` | `0,6485` | `10.962,0` (`0,0`) | `0,6459` | `0,5135` | *(chuẩn gốc)* | `0,5375` |
| `M2_Iso5m_MC` | Đẳng thời 5 phút xe máy (khứ hồi) | `0,6498` | `0,6482` | `10.969,2` (`+7,2`) | `0,6455` | `0,5138` | `[-1,25 ; +1,94]` | `0,5407` |
| `M2_Iso3m_MC` | Đẳng thời 3 phút xe máy (khứ hồi) | `0,6470` | `0,6453` | `11.027,3` (`+65,3`) | `0,6428` | `0,5158` | `[+0,36 ; +3,99]` | `0,5458` |
| `M2_NetCBD_Only` | Chỉ nâng cấp CBD → Xe máy khứ hồi | `0,6470` | `0,6453` | `11.027,5` (`+65,5`) | `0,6426` | `0,5159` | `[+1,28 ; +3,66]` | `0,5466` |
| `M2_Net1km_MC_Fwd` | Xe máy 1 chiều đi 1 km (Nhà→Đích) | `0,6460` | `0,6444` | `11.047,1` (`+85,1`) | `0,6415` | `0,5167` | `[+1,33 ; +4,77]` | `0,5469` |
| `M2_Walk1km` | Đi bộ vỉa hè 1 km (2 chiều) | `0,6457` | `0,6441` | `11.053,1` (`+91,1`) | `0,6414` | `0,5168` | `[+1,50 ; +4,86]` | `0,5485` |
| `M2_Hybrid_Mechanism` | Đường đi + Ngoại tác chim bay | `0,6456` | `0,6439` | `11.056,1` (`+94,1`) | `0,6412` | `0,5169` | `[+1,70 ; +5,07]` | `0,5447` |
| `M2_Net1km_MC_RT` | Xe máy khứ hồi 1 km (full network) | `0,6453` | `0,6436` | `11.063,1` (`+101,1`) | `0,6408` | `0,5172` | `[+1,88 ; +5,45]` | `0,5471` |

### 3.1. Vì sao `M2_NetCBD_Only` thua `M2_Hav`, còn `M2_NetCBD_Speed` và `M2_Iso5m_MC` lại đuổi kịp / vượt `M2_Hav`?
Đây là phát hiện thực nghiệm giá trị nhất của bài kiểm chứng:
1. **Nghịch lý vòng lặp đường 1 chiều lõi Quận 1:** Các căn nhà mặt tiền đắt nhất TP.HCM (`1.400 – 1.900 tr/m²`) nằm sát Chợ Bến Thành nhưng bị đẩy xa gấp `3× – 6×` trên đồ thị đường bộ (`NMT_3889`: `102 m` chim bay → `1.031 m` lượt về). Phép lấy `ln()` khiến `ln_net_cbd_km` nén chặt lõi siêu đắt đỏ này vào cùng nhóm với nhà cách `600 m`.
2. **Kiểm định bao trùm biến CBD (`ln_dist_cbd_q1_km` + `ln_net_cbd_km` + `ln_time_cbd_min`):**
   - `ln_time_cbd_min` đạt **$\beta = -1,2441$ ($p < 0,0001$)**, trong khi `ln_net_cbd_km` đảo sang dương **$\beta = +1,1828$ ($p < 0,0001$)**.
   - Khi đưa thêm **tốc độ tuyến trung bình (`mc_speed_cbd_kmh`)** vào mô hình (`M2_NetCBD_Speed`), **$R^2$ tăng lên `0,6506` và AIC giảm `7,1` điểm so với `M2_Hav`** (`beta_net = -0,6585`, `beta_speed = +0,0619`). Ý nghĩa kinh tế rất rõ: **ở cùng một quãng đường về trung tâm, nhà kết nối qua trục đại lộ nhanh đáng giá hơn nhà đi qua đường nhỏ/hẻm chậm.**
3. **Kiểm định Davidson-MacKinnon $J$-test (`M2_Hav` vs `M2_Net1km_MC_RT`):**
   - Thêm dự báo của `Net1km` vào `Hav`: hệ số `0,1918` (`p = 0,1467` — không có ý nghĩa ở mức 5%).
   - Thêm dự báo của `Hav` vào `Net1km`: hệ số `1,0329` (`p = 1,54e-22` — áp đảo hoàn toàn).

---

## 4. Phát hiện sâu sắc về cơ chế định giá của từng nhóm tiện ích

Đối chiếu từ [17_hedonic_haversine_vs_network_coefficients.csv](tables/17_hedonic_haversine_vs_network_coefficients.csv) và kiểm định bao trùm khi đặt **song song** Haversine `1 km` và Xe máy khứ hồi `1 km` trong cùng mô hình:

| Nhóm tiện ích | Haversine `1 km` | Xe máy `1 km` | Đi bộ `1 km` | Đẳng thời `5 phút` | Kết quả kiểm định bao trùm (`Hav` vs `Net`) |
| --- | ---: | ---: | ---: | ---: | --- |
| **Chợ / Siêu thị** (`market`) | `-2,71%` (`p_cl=0,17`) | **`-4,06%` (`p_cl=0,0011`)** | **`-3,37%` (`p_cl=0,020`)** | `-2,85%` | **Đường thực tế thắng tuyệt đối:** `Hav=+0,017 (p=0,39)` vs **`Net=-0,062 (p=0,0001)`** → Kẹt xe/giao hàng chợ lan theo **mạng đường**. |
| **Y tế** (`healthcare`) | **`-5,66%` (`p_cl=0,0004`)** | `-2,73%` (`p_cl=0,17`) | `-2,95%` (`p_cl=0,081`) | **`-7,65%` (`p_cl<0,0001`)** | **Đường chim bay thắng tuyệt đối:** **`Hav=-0,111 (p<0,0001)`** vs `Net=+0,033 (p=0,061)` → Tiếng còi/tâm lý né BV lan **tỏa tròn**. |
| **Trường học** (`school`) | **`+3,20%` (`p=0,011`)** | `-0,26%` (`p=0,77`) | `+1,30%` (`p=0,17`) | **`+2,94%` (`p=0,015`)** | `Hav` bền ở `1 km`; ở cự ly **5 phút xe máy** tín hiệu `+2,94%` khôi phục rõ ràng. |
| **Công viên** (`park`) | **`+3,15%`** | **`+2,68%`** | **`+3,38%`** | **`+3,20%`** | **Bền vững tuyệt đối trên cả 4 thước đo** (`+2,7%` → `+3,4%`, đều $p_{\text{HC3}} < 0,015$). |
| **Văn hóa – Du lịch** (`culture_tourism`) | **`+3,93%`** | **`+5,08%`** | **`+6,85%` (`p_cl=0,0012`)** | **`+4,31%`** | Đều dương mạnh và **mạnh hơn rõ rệt** theo đường đi bộ & xe máy. |
| **Trường dạy nghề** (`vocational`) | **`+4,20%`** | **`+7,88%` (`p_cl=0,0079`)** | **`+6,12%`** | **`+5,04%`** | Đều dương mạnh cả trên chim bay lẫn mạng lưới đường thực tế. |

---

## 5. Khuyến nghị thực hành cho dự án

1. **Không vội thay thế toàn bộ Haversine `1 km` bằng Network Distance `1 km` trên dữ liệu OSM hiện tại**, vì (a) thiếu `~145.812` hẻm nhỏ không tên làm méo cự ly ngắn, (b) vòng lặp đường 1 chiều lõi Q.1 nén thang `ln(dist_cbd)` làm giảm $R^2$ (`0,6501 → 0,6453`), và (c) ngoại tác y tế vận hành theo bán kính tỏa tròn.
2. **Nên nâng cấp có chọn lọc sang mô hình `M2_NetCBD_Speed` hoặc `M2_Iso5m_MC`:**
   - **Thời gian / tốc độ tiếp cận CBD** phản ánh giá trị kết nối hạ tầng giao thông tốt hơn khoảng cách thuần túy (`ΔAIC = -7,1`, `R² = 0,6506`, `CV5 R² = 0,6460`).
   - **Vùng đẳng thời 5 phút xe máy (`M2_Iso5m_MC`)** giữ nguyên độ chính xác ngang Haversine (`R² = 0,6498`, Bootstrap 95% CI cắt qua 0) nhưng trực quan và sát trải nghiệm người dân TP.HCM hơn rất nhiều.
3. **Hướng mở rộng tiếp theo (nếu muốn làm bài báo/chuyên sâu):** Tải file `.osm.pbf` TP.HCM đầy đủ (bao gồm toàn bộ hẻm không tên) và chạy **Valhalla / OSRM Docker** với profile `motorcycle` để loại bỏ nốt độ nhiễu do thiếu nhánh hẻm phụ ở cự ly `< 1 km`.
