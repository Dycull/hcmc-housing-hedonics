# Báo cáo Vòng 2: Làm sạch Tọa độ 3 Tầng, Nạp Đầy đủ 305.873 Đường/Hẻm OSM & Mô hình Hedonic Hybrid HCMC (6 Nhóm Chuẩn Wald)

- **Nhánh Git:** `da/hedonic-modeling`
- **Modules tái lập:** [coordinate_cleaning.py](../src/analysis/utils/coordinate_cleaning.py) · [network_routing_v2.py](../src/analysis/utils/network_routing_v2.py) · [network_hedonic_benchmark_v2.py](../src/analysis/utils/network_hedonic_benchmark_v2.py) · [generate_final_presentation_assets.py](../src/analysis/utils/generate_final_presentation_assets.py)
- **Notebook tái lập:** [06_hybrid_network_routing_v2.ipynb](../src/analysis/notebooks/06_hybrid_network_routing_v2.ipynb)
- **Báo cáo tổng hợp chính thức cho Power BI & `github.io`:** [FINAL_REPORT_HYBRID_HEDONIC_HCMC.md](FINAL_REPORT_HYBRID_HEDONIC_HCMC.md)
- **Nguồn mạng lưới đầy đủ:** Geofabrik `vietnam-250101.osm.pbf` → **`305.873` ways** (`57.072` đường có tên + **`248.801` hẻm/đường không tên**, gấp `4,2×` Vòng 1) cùng `1.516` quan hệ cấm rẽ.

---

## 1. Tóm tắt nâng cấp kỹ thuật (Tầng 1 – 2 – 3)

- **Tầng 1 (Làm sạch tọa độ bất đối xứng, siết mặt tiền `<= 50 m`):** Bảo toàn **`7.114 / 7.295` căn (`97,52%`)** đủ **22/22 địa bàn** (tối thiểu `96,2%`/quận; chi tiết tại [18_coordinate_cleaning_audit.csv](tables/18_coordinate_cleaning_audit.csv)). Sai số thực tế Nhà mặt tiền giảm từ `39,3 m` → **`21,5 m`** (`median = 12,5 m`, **`P90 = 50,0 m`**); neo chuẩn bảo thủ `49` căn mặt tiền khớp 1-1 OSM cùng Phường.
- **Tầng 2 & 3 (Chiếu cạnh liên tục + Giải làn con lươn + Đủ `248.801` hẻm không tên):** Liên thông mạnh đồ thị xe máy tăng từ `95,29%` → **`99,37%`** (nén bậc-2 bảo toàn `2,98×`); khoảng cách bắt điểm trung vị giảm còn **`9,53 m`** (mặt tiền) và **`6,84 m`** (`P90 = 15,03 m`, nhà hẻm bắt thẳng vào nhánh hẻm trước cửa); phát hiện **`580`** mặt tiền đại lộ có con lươn và giải làn theo Chẵn/Lẻ được **`323`** căn. Trung vị đường vòng CBD Q.1 giảm từ `1,241×` → **`1,207×`**, bất đối xứng 1 chiều giảm **`-37,3%`** (`242,9 m` → **`152,2 m`**).

---

## 2. Chuẩn hóa 6 Nhóm Tiện ích theo Kiểm định Wald & Khí hậu TP.HCM

- **Gộp Giáo dục:** `school` (`1.529`) + `vocational_school` (`38`) → **`education` (`1.567` điểm)**, đo bằng **đẳng thời `5 phút xe máy`** (khớp hành vi đưa đón đi học thực tế; tránh đa cộng tuyến `VIF > 5` khi chẻ 5 cấp học cùng cụm phường).
- **Tách đôi Thương mại (bắt buộc theo Kiểm định Wald):** `traditional_market` (`216` chợ truyền thống) vs `modern_retail` (`581` siêu thị, chuỗi thực phẩm & TTTM/Mall) — Wald test bác bỏ gộp chung ở mức **`p_HC3 = 1,41 × 10⁻¹⁴` (`p_cluster = 2,51 × 10⁻⁷`)**, cứu ngay **`-81,2` điểm AIC**!
- **Công viên (`182` điểm):** **Đi bộ thực tế ngắn `<= 400 m`** (khớp ngưỡng trần đi bộ dưới nắng nóng TP.HCM; đường cong phi tuyến xác nhận hiệu ứng rớt hơn một nửa ngay sau mốc `400 m`).
- **Y tế (`206` điểm):** **Đường chim bay `1 km`** (tỏa tròn), kèm mở rộng **3 vành đai đồng tâm `0–500 / 500–1.000 / 1.000–2.000 m`**.
- **Văn hóa – Du lịch (`109` điểm):** **Đường xe máy `1 km`**.

---

## 3. Đối chứng 10 Mô hình Chính thức (`n = 7.114`)

Chi tiết tại [20_v2_hybrid_model_benchmark.csv](tables/20_v2_hybrid_model_benchmark.csv) và [21_v2_hybrid_coefficients_and_segments.csv](tables/21_v2_hybrid_coefficients_and_segments.csv):

| Mã mô hình | $R^2$ | Adj $R^2$ | AIC ($\Delta$AIC vs Hav 6G) | 5-Fold CV $R^2$ | CV RMSE (`ln`) | KTC Bootstrap 95% $\Delta$CV RMSE ($\times 10^{-3}$) | CV RMSE Ven sông/kênh |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **`M_Hybrid_HCMC_3RingHC`** *(Mở rộng)* | **`0,6589`** | **`0,6571`** | **`10.496,4` (`-70,1`)** | **`0,6541`** | **`0,5068`** | **`[-4,89 ; -0,19]`** *(vượt 95% ngoài mẫu!)* | **`0,5274`** |
| **`M_Hybrid_HCMC_Main`** *(Chính thức)* | **`0,6570`** | **`0,6553`** | **`10.531,9` (`-34,6`)** | **`0,6523`** | **`0,5081`** | `[-3,47 ; +1,06]` | `0,5314` |
| `M_Hybrid_HCMC_ParkBin400` | `0,6569` | `0,6552` | `10.534,4` (`-32,0`) | `0,6522` | `0,5082` | `[-3,46 ; +1,07]` | `0,5315` |
| `M_Hybrid_HCMC_TimeCBD` | `0,6566` | `0,6549` | `10.539,5` (`-27,0`) | `0,6519` | `0,5084` | `[-3,10 ; +1,15]` | `0,5324` |
| `M_NetCBD_Speed_Hav6G` | `0,6559` | `0,6542` | `10.554,9` (`-11,5`) | `0,6512` | `0,5089` | `[-1,78 ; +0,82]` | `0,5314` |
| `M_Hav_6G_Baseline` *(Chuẩn 6 nhóm)* | `0,6552` | `0,6536` | `10.566,5` (`0,0`) | `0,6506` | `0,5093` | *(chuẩn gốc)* | `0,5319` |
| `M_Iso5m_Full_6G` | `0,6547` | `0,6530` | `10.577,9` (`+11,4`) | `0,6501` | `0,5097` | `[-1,28 ; +1,92]` | `0,5349` |
| `M_Walk1km_Full_6G` | `0,6531` | `0,6514` | `10.611,3` (`+44,8`) | `0,6482` | `0,5111` | `[-0,13 ; +3,54]` | `0,5412` |
| `M_Hybrid_Merged5G_Ref` *(chưa tách Chợ/ST)* | `0,6530` | `0,6513` | `10.613,1` (`+46,6`) | `0,6481` | `0,5112` | `[-0,44 ; +4,11]` | `0,5329` |
| `M_Net1km_MC_Full_6G` | `0,6519` | `0,6503` | `10.634,3` (`+67,8`) | `0,6470` | `0,5120` | `[+0,64 ; +4,64]` | `0,5406` |

- **Hệ số chính thức `M_Hybrid_HCMC_Main` (toàn bộ `VIF = 1,06 – 2,75`):** CBD km **`-34,89%`** ($p_{\text{cl}} < 0,0001$), Tốc độ CBD **`+5,35%` / `+1 km/h`** ($p_{\text{cl}} = 8 \times 10^{-6}$), Công viên đi bộ `<= 400 m` **`+9,62%`** ($p_{\text{cl}} = 0,0002$), Giáo dục `5p` xe máy **`+6,04%`** ($p_{\text{cl}} = 0,0041$), Văn hóa–DL `1 km` xe máy **`+4,59%`** ($p_{\text{cl}} = 0,0235$), Bán lẻ hiện đại **`+0,39%`** ($p = 0,62$, giải oan hoàn toàn), Y tế chim bay `1 km` **`-5,38%`** ($p_{\text{cl}} = 0,0008$), Chợ truyền thống `1 km` xe máy **`-10,20%`** ($p_{\text{cl}} < 0,00001$).
- **Kiểm định tương tác chính thức Mặt tiền vs Hẻm (`is_frontage × X`):** Khác biệt vững ở cấp Cluster Phường chỉ có **Khoảng cách CBD Q.1 (`p_cl = 0,00036`)**; các nhóm tiện ích còn lại tác động cùng chiều ở cả hai phân khúc (Chợ truyền thống hơi sâu hơn ở Nhà hẻm dưới HC3 `p = 0,037`, nhưng `p_cl = 0,093`).
