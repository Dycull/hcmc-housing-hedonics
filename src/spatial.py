"""Tính khoảng cách và mật độ tiện ích bằng BallTree, ưu tiên cache OSM."""
from pathlib import Path
import requests
import pandas as pd
import numpy as np
from sklearn.neighbors import BallTree

# ==========================================
# CẤU HÌNH (muốn đổi tên file hay bán kính thì sửa ở đây)
# ==========================================
BAN_KINH_M = 500                       # đếm tiện ích trong vòng bao nhiêu mét quanh mỗi căn nhà
FILE_BDS_VAO = "BĐS_HCM.csv"           # nằm trong data/properties (do bộ cào tạo ra)
FILE_TIEN_ICH = "osm_amenities_hcm.csv"  # nằm trong data/amenities
FILE_KET_QUA = "BĐS_HCM_Final.csv"     # nằm trong data/Final

LOAI_TIEN_ICH = ["school", "hospital", "market_supermarket", "park"]
COT_TIEN_ICH = ["OSM_ID", "Loai", "Ten", "Vi_do", "Kinh_do"]
BAN_KINH_TRAI_DAT_M = 6371000.0


# ==========================================
# BƯỚC 1: LẤY TIỆN ÍCH TP.HCM TỪ OSM (CHỈ LẤY TIỆN ÍCH CÓ TÊN)
# ==========================================
def tai_tien_ich_osm():
    # Khung tọa độ bao trọn TP.HCM: (Nam, Tây, Bắc, Đông)
    bbox = "10.35,106.35,11.15,107.05"

    # Dấu ^...$ để chỉ lấy đúng loại cần (không dính driving_school, language_school...)
    cau_truy_van = (
        f'[out:json][timeout:90];('
        f'nwr["amenity"~"^(school|hospital|marketplace)$"]({bbox});'
        f'nwr["shop"~"^(supermarket|mall)$"]({bbox});'
        f'nwr["leisure"="park"]({bbox});'
        f');out center;'
    )

    # 3 máy chủ Overpass, máy chủ đầu lỗi thì tự đổi sang máy chủ sau
    may_chu = [
        "https://lz4.overpass-api.de/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter",
        "https://overpass-api.de/api/interpreter",
    ]
    headers = {"User-Agent": "HCM_RealEstate_DataScience_StudentProject/1.0", "Accept": "application/json"}

    phan_tu = []
    for url in may_chu:
        try:
            print(f"⏳ Đang kết nối máy chủ OSM: {url} ...")
            resp = requests.get(url, params={"data": cau_truy_van}, headers=headers, timeout=120)
            if resp.status_code == 429:
                raise RuntimeError("Overpass giới hạn tần suất. Dừng tải và thử lại sau.")
            if resp.status_code == 200:
                phan_tu = resp.json().get("elements", [])
                print(f"✅ Kết nối thành công từ: {url}")
                break
            print(f"⚠️ Máy chủ trả mã {resp.status_code}, đang chuyển sang máy chủ dự phòng...")
        except (requests.RequestException, ValueError) as e:
            print(f"⚠️ Lỗi kết nối tới {url}: {e}, đang thử máy chủ tiếp theo...")

    if not phan_tu:
        raise RuntimeError("❌ Không tải được dữ liệu từ tất cả các máy chủ OSM. Kiểm tra lại mạng rồi chạy lại.")

    danh_sach, khong_ten = [], 0
    for el in phan_tu:
        tags = el.get("tags", {})
        ten = str(tags.get("name") or tags.get("name:vi") or "").strip()
        if not ten:                                  # bỏ tiện ích không có tên
            khong_ten += 1
            continue

        lat = el.get("lat") or el.get("center", {}).get("lat")
        lon = el.get("lon") or el.get("center", {}).get("lon")
        if not lat or not lon:
            continue

        if tags.get("amenity") == "school":
            loai = "school"
        elif tags.get("amenity") == "hospital":
            loai = "hospital"
        elif tags.get("amenity") == "marketplace" or tags.get("shop") in ("supermarket", "mall"):
            loai = "market_supermarket"
        elif tags.get("leisure") == "park":
            loai = "park"
        else:
            continue

        danh_sach.append([el.get("id"), loai, ten, float(lat), float(lon)])

    df = pd.DataFrame(danh_sach, columns=COT_TIEN_ICH)
    print(f"🧹 Bỏ {khong_ten} địa điểm không có tên. Còn {len(df)} tiện ích có tên trên toàn TP.HCM.")
    return df


def lay_tien_ich(duong_dan, *, cho_tai=False):
    """Không ghi đè cache. Chỉ tải khi thiếu file và được bật rõ ràng."""
    duong_dan = Path(duong_dan)
    if duong_dan.exists():
        df = pd.read_csv(duong_dan, encoding="utf-8-sig")
        if set(COT_TIEN_ICH) <= set(df.columns):
            so_dong_cache = len(df)
            df = df.loc[df["Loai"].isin(LOAI_TIEN_ICH)].copy()
            print(f"♻️ Dùng {len(df)}/{so_dong_cache} tiện ích từ {duong_dan.name} "
                  f"(bỏ {so_dong_cache - len(df)} dòng ngoài danh mục).")
            return df
        raise ValueError(f"Cache thiếu cột: {sorted(set(COT_TIEN_ICH) - set(df.columns))}")
    if not cho_tai:
        raise FileNotFoundError(f"Thiếu cache {duong_dan}. Chế độ offline đang bật.")
    duong_dan.parent.mkdir(parents=True, exist_ok=True)

    df = tai_tien_ich_osm()
    if df.empty:
        raise ValueError("Không có POI hợp lệ để lưu cache.")
    df.to_csv(duong_dan, index=False, encoding="utf-8-sig", mode="x")
    print(f"💾 Đã lưu danh sách tiện ích vào: {duong_dan.resolve()}")
    return df


# ==========================================
# BƯỚC 2: LỌC CƠ BẢN BĐS
# (bộ cào đã lọc TP.HCM, số nhà, trùng tin rồi nên ở đây chỉ chặn dòng hỏng)
# ==========================================
def loc_co_ban(df):
    ban_dau = len(df)
    df = df.copy()
    df["Vi_do"] = pd.to_numeric(df["Vi_do"], errors="coerce")
    df["Kinh_do"] = pd.to_numeric(df["Kinh_do"], errors="coerce")

    trong_khung_tphcm = df["Vi_do"].between(10.35, 11.16) & df["Kinh_do"].between(106.35, 107.02)   # NaN -> False
    la_thua_dat = df["Dia_chi"].astype(str).str.lower().str.strip().str.startswith("thửa")

    print(f"Tọa độ thiếu/ngoài khung: {(~trong_khung_tphcm).sum()}. "
          f"Địa chỉ thửa đất trong khung: {(trong_khung_tphcm & la_thua_dat).sum()}.")
    df = df[trong_khung_tphcm & ~la_thua_dat].reset_index(drop=True)
    print(f"🧹 Giữ {len(df)}/{ban_dau} căn (bỏ dòng thiếu tọa độ, ngoài khung TP.HCM, hoặc địa chỉ 'Thửa...').")
    return df


# ==========================================
# BƯỚC 3: TÍNH KHOẢNG CÁCH VÀ SỐ LƯỢNG TIỆN ÍCH BẰNG BALLTREE
# ==========================================
def tinh_dac_trung_khong_gian(df_bds, df_tien_ich, ban_kinh_m=BAN_KINH_M):
    if df_bds.empty:
        raise ValueError("Không còn tin hợp lệ sau khi lọc.")
    kq = df_bds.copy()
    toa_do_nha = np.radians(kq[["Vi_do", "Kinh_do"]].to_numpy(dtype=float))
    ban_kinh_rad = ban_kinh_m / BAN_KINH_TRAI_DAT_M

    for loai in LOAI_TIEN_ICH:
        cot_gan_nhat, cot_dem = f"min_dist_{loai}_m", f"count_{loai}_{ban_kinh_m}m"
        con = df_tien_ich[df_tien_ich["Loai"] == loai]
        if con.empty:                                 # không có tiện ích loại này: vẫn giữ đủ cột cho bảng đồng nhất
            kq[cot_gan_nhat], kq[cot_dem] = np.nan, 0
            print(f"⚠️ Không có tiện ích loại '{loai}' trong dữ liệu OSM.")
            continue

        cay = BallTree(np.radians(con[["Vi_do", "Kinh_do"]].to_numpy(dtype=float)), metric="haversine")
        khoang_cach, _ = cay.query(toa_do_nha, k=1)                                   # tiện ích gần nhất
        kq[cot_gan_nhat] = np.round(khoang_cach[:, 0] * BAN_KINH_TRAI_DAT_M, 1)
        kq[cot_dem] = cay.query_radius(toa_do_nha, r=ban_kinh_rad, count_only=True)   # số tiện ích trong bán kính
    print(f"BallTree: {len(df_bds)} → {len(kq)} dòng, {len(kq.columns)} cột.")
    print("Tỷ lệ khuyết (%):", kq.isna().mean().mul(100).round(2).to_dict())
    cot_mau = [c for c in kq if c.startswith(("min_dist_", "count_"))]
    print(kq[cot_mau].head(2).to_string(index=False))
    return kq


# ==========================================
# BƯỚC 4: ĐỌC DỮ LIỆU VÀ TÙY CHỌN GHI BẢNG FINAL
# ==========================================
def enrich(data_dir, *, cho_tai=False, ghi_file=False):
    root = Path(data_dir)
    file_bds = root / "properties" / FILE_BDS_VAO
    file_ra = root / "Final" / FILE_KET_QUA
    if ghi_file and file_ra.exists():
        raise FileExistsError(f"Đã có {file_ra}. Chọn thư mục dữ liệu khác để giữ bản cũ.")
    df_bds = loc_co_ban(pd.read_csv(file_bds, encoding="utf-8-sig"))
    df_poi = lay_tien_ich(root / "amenities" / FILE_TIEN_ICH, cho_tai=cho_tai)
    kq = tinh_dac_trung_khong_gian(df_bds, df_poi)
    if ghi_file:
        file_ra.parent.mkdir(parents=True, exist_ok=True)
        kq.to_csv(file_ra, index=False, encoding="utf-8-sig", mode="x")
        print(f"Đã lưu {file_ra}")
    return kq
