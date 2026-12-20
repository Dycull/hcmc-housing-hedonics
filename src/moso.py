"""Thu thập tin Moso và ghi hai bảng chuẩn hóa vào thư mục dữ liệu riêng."""
import time
from pathlib import Path

import pandas as pd
import requests

# ==========================================
# 1. CẤU HÌNH DANH MỤC (NMT, NH, NCC)
# ==========================================
# 'Link'    : đường dẫn tin trên moso để bạn bấm vào kiểm tra
# 'Ma_moso' : "Mã BĐS" ngắn hiện trên trang tin (vd U7DD6S) -> có thể gõ vào ô tìm kiếm của moso
# 'Ma_goc'  : mã tin gốc của Moso (_id), dùng để phát hiện tin trùng
COMMON_COLUMNS = [
    'Ma_BDS', 'Dia_chi', 'Vi_do', 'Kinh_do', 'Tong_gia (trieu)',
    'Tien_m2 (trieu/m2)', 'Loại hình', 'Số phòng ngủ', 'Số phòng tắm',
    'Số tầng', 'Diện tích', 'Link', 'Ma_moso', 'Ma_goc', 'Ngay_dang'   # Ngay_dang chỉ dùng để chọn tin mới nhất, bị bỏ trước khi lưu file
]

CATEGORY_CONFIG = {
    "Nhà mặt tiền": {"api_types": ["frontage"], "prefix": "NMT", "columns": COMMON_COLUMNS},
    "Nhà hẻm": {"api_types": ["detached_house", "alley"], "prefix": "NH", "columns": COMMON_COLUMNS},
    "Nhà chung cư": {"api_types": ["apartment"], "prefix": "NCC", "columns": COMMON_COLUMNS},
}

URL_API = "https://moso.vn/api"
SO_TIN_MOI_TRANG = 30
TRE_GIUA_REQUEST = 0.4
SORT_CAO = {"_publishedAt": -1, "_id": -1}
BBOX_HCM = (10.35, 106.35, 11.16, 107.02)


# ==========================================
# 2. TP.HCM TRƯỚC SÁP NHẬP 2025: 16 QUẬN, 5 HUYỆN VÀ TP. THỦ ĐỨC
# ==========================================
# Điểm tham chiếu và bán kính để phát hiện tọa độ lệch xa khu vực, không phải ranh giới.
# Mốc của Cần Giờ, Củ Chi, Hóc Môn và Thủ Đức lấy từ khung ranh giới geoBoundaries VNM ADM2 (2020).
# Mốc Thủ Đức dùng khung chung của Quận 2, Quận 9 và quận Thủ Đức cũ.
TAM_QUAN = {
    "1": (10.7724, 106.6929, 6),
    "3": (10.7835, 106.6826, 6),
    "4": (10.7580, 106.7039, 6),
    "5": (10.7557, 106.6730, 11),
    "6": (10.7477, 106.6343, 10),
    "7": (10.7394, 106.7163, 9),
    "8": (10.7424, 106.6673, 10),
    "10": (10.7718, 106.6687, 6),
    "11": (10.7646, 106.6470, 6),
    "12": (10.8703, 106.6561, 9),
    "bình chánh": (10.6914, 106.6106, 14),
    "cần giờ": (10.519253, 106.874351, 23),
    "củ chi": (11.036919, 106.507108, 22),
    "hóc môn": (10.877506, 106.594550, 13),
    "bình thạnh": (10.8077, 106.7032, 6),
    "bình tân": (10.7765, 106.6063, 9),
    "gò vấp": (10.8395, 106.6645, 6),
    "nhà bè": (10.6949, 106.7309, 8),
    "phú nhuận": (10.7982, 106.6799, 6),
    "thủ đức": (10.819727, 106.789859, 13),
    "tân bình": (10.7970, 106.6509, 6),
    "tân phú": (10.7911, 106.6272, 6),
}
# Muốn chỉ lấy khu trung tâm thì đổi thành tập nhỏ hơn, ví dụ:
# QUAN_DUOC_PHEP = {"1", "3", "4", "5", "10", "11", "phú nhuận", "bình thạnh", "tân bình"}
NGOAI_PHAM_VI = {"củ chi", "hóc môn", "cần giờ"}
QUAN_DUOC_PHEP = set(TAM_QUAN) - NGOAI_PHAM_VI

# Từ khóa khu vực ngoài TP.HCM cũ. CHỈ kiểm tra ở phần phường/quận, KHÔNG kiểm tra ở tên đường
# (vì "Xa Lộ Hà Nội" là đường thật ở TP.HCM, nếu kiểm tra cả tên đường sẽ loại nhầm).
TU_KHOA_NGOAI_TINH = [
    'đà nẵng', 'hải châu', 'nha trang', 'khánh hòa',
    'bình dương', 'dĩ an', 'thuận an', 'thủ dầu một', 'tân uyên', 'bến cát',
    'long an', 'tân an', 'đồng nai', 'biên hòa', 'hà nội', 'bà rịa', 'vũng tàu',
]

# ---- Các quy tắc lọc chất lượng (chỉnh ở đây nếu muốn nới/siết) ----
# Loại hình BẮT BUỘC phải có SỐ NHÀ. Tin chỉ ghi "Lê Công Phép, Phường An Lạc..." (không số nhà) bị bỏ.
# Chung cư không áp dụng vì địa chỉ chung cư là địa chỉ cả tòa nhà.
CAN_SO_NHA = {"Nhà mặt tiền", "Nhà hẻm"}
# Diện tích hợp lý (m2). Ngoài khoảng này coi là nhập sai (trong dữ liệu có cả diện tích 663 triệu m2).
KHOANG_DIEN_TICH = {"Nhà chung cư": (15, 500)}
KHOANG_DIEN_TICH_MAC_DINH = (10, 3000)
# Giá hợp lý (triệu/m2) = tổng giá / diện tích. Ngoài khoảng này coi là nhập sai đơn vị.
KHOANG_GIA_M2 = (5, 2500)
# Với nhà mặt đất, chỉ gộp tin cùng địa chỉ khi các đặc trưng chính cũng trùng.
CHI_GIU_TIN_MOI_NHAT_THEO_DIA_CHI = True

LY_DO_LOAI = {}
DA_THAY_ID = set()


def tang_dem(d, key, so_luong=1):
    d[key] = d.get(key, 0) + so_luong


def chuan_hoa_quan(ten):
    """Quy các nhãn địa chỉ Moso về 22 đơn vị cấp huyện trước đợt sáp nhập 2025."""
    s = " ".join(str(ten or "").casefold().split())
    s = s.removesuffix("(cũ)").strip().removesuffix(" cũ")
    for prefix in ("quận ", "q.", "huyện ", "h.", "thành phố ", "tp.", "tp ", "thị xã ", "thị trấn "):
        if s.startswith(prefix):
            s = s[len(prefix):].strip()
            break
    s = s.strip(" ,.)")
    if s.isascii() and s.isdigit():
        s = s.lstrip("0")
    return "thủ đức" if s in {"2", "9"} else s


def khoang_cach_km(lat1, lon1, lat2, lon2):
    """Khoảng cách chim bay (km), đủ chính xác ở vĩ độ TP.HCM (1 độ vĩ ≈ 111.1 km, 1 độ kinh ≈ 109.2 km)."""
    dy = (lat2 - lat1) * 111.132
    dx = (lon2 - lon1) * 109.160
    return (dx * dx + dy * dy) ** 0.5


# ==========================================
# 3. LÀM SẠCH ĐỊA CHỈ
# ==========================================
def clean_and_format_address(raw_address, public_address):
    def safe_str(val):
        if val is None or isinstance(val, bool):
            return ""
        s = str(val).strip()
        if s.lower() in ['true', 'false', 'none', 'null', 'nan']:
            return ""
        return s

    dia_chi_chuan = ""
    if isinstance(raw_address, dict):
        so_nha = safe_str(raw_address.get('streetNumber'))
        ten_duong = safe_str(raw_address.get('streetName'))
        phuong = safe_str(raw_address.get('ward'))
        quan = safe_str(raw_address.get('district'))
        full_raw = safe_str(raw_address.get('full')) or safe_str(public_address)

        if phuong.isdigit():
            phuong = f"Phường {phuong}"
        if quan.isdigit():
            quan = f"Quận {quan}"

        duong_day_du = f"{so_nha} {ten_duong}".strip()
        cac_thanh_phan = [p for p in [duong_day_du, phuong, quan] if p]

        if len(cac_thanh_phan) >= 2:
            dia_chi_chuan = ", ".join(cac_thanh_phan) + ", Thành phố Hồ Chí Minh"
        else:
            dia_chi_chuan = full_raw
    else:
        dia_chi_chuan = safe_str(public_address) or safe_str(raw_address)

    if not dia_chi_chuan:
        return ""

    # Xóa mọi cụm trong ngoặc đơn (...)
    while '(' in dia_chi_chuan and ')' in dia_chi_chuan:
        start = dia_chi_chuan.find('(')
        end = dia_chi_chuan.find(')', start)
        if end == -1:
            break
        dia_chi_chuan = dia_chi_chuan[:start] + " " + dia_chi_chuan[end + 1:]

    for ky_tu in "()[]{}\"';":
        dia_chi_chuan = dia_chi_chuan.replace(ky_tu, "")

    parts = [p.strip() for p in dia_chi_chuan.split(',') if p.strip()]
    parts = [p for p in parts if p.lower() not in ['true', 'false', 'none', 'null']]

    for i in range(len(parts)):
        if parts[i].isdigit():
            num = int(parts[i])
            if i == len(parts) - 2 and 1 <= num <= 12:
                parts[i] = f"Quận {parts[i]}"
            else:
                parts[i] = f"Phường {parts[i]}"

    while parts and parts[-1].lower() in ['vietnam', 'việt nam', 'vn', 'viet nam']:
        parts.pop()

    if parts:
        last_part = parts[-1].lower()
        if any(hcm in last_part for hcm in ['hồ chí minh', 'ho chi minh', 'tp hcm', 'tphcm', 'tp.hcm', 'sài gòn']):
            parts[-1] = "Thành phố Hồ Chí Minh"
        else:
            parts.append("Thành phố Hồ Chí Minh")

    dia_chi_chuan = ", ".join(parts)
    return " ".join(dia_chi_chuan.split()).strip(' ,.-/')


# ==========================================
# 4. LINK TIN ĐĂNG
# ==========================================
def lay_slug_page(item_json):
    """Trả slug do API cung cấp, chỉ chấp nhận đường dẫn tương đối của tin."""
    page = item_json.get("@page")
    slug = page.get("slug") if isinstance(page, dict) else None
    if not isinstance(slug, str):
        slug = item_json.get("slug")
    if isinstance(slug, str):
        slug = slug.strip().strip("/")
        parts = slug.split("-")
        if len(parts) > 1 and all(s.isascii() and s.isalnum() for s in parts):
            return slug
    return ""


def ma_moso_cua_tin(item_json):
    code = item_json.get("code")
    if isinstance(code, str):
        code = code.strip()
        if 4 <= len(code) <= 10 and code.isascii() and code.isalnum():
            return code.upper()
    tail = lay_slug_page(item_json).rsplit("-", 1)[-1]
    return tail.upper() if len(tail) == 6 else None


def lay_link_bds(item_json):
    slug = lay_slug_page(item_json)
    return f"https://moso.vn/{slug}" if slug else ""


# ==========================================
# 5. LỌC CHỈ LẤY TP.HCM
# ==========================================
def lay_toa_do(item_json):
    toa_do = item_json.get('pLocation')
    if isinstance(toa_do, dict):
        c = toa_do.get('coordinates')
        if isinstance(c, list) and len(c) >= 2:
            return c[1], c[0]
        return (toa_do.get('lat') or toa_do.get('latitude') or toa_do.get('y'),
                toa_do.get('lng') or toa_do.get('lon') or toa_do.get('longitude') or toa_do.get('x'))
    if isinstance(toa_do, list) and len(toa_do) >= 2:
        return toa_do[1], toa_do[0]
    return None, None


def lay_ten_quan(item_json, dia_chi_chuan):
    pa = item_json.get('pAddress')
    if isinstance(pa, dict):
        q = pa.get('district')
        if q and not isinstance(q, bool) and str(q).strip():
            return str(q)
    parts = [p.strip() for p in str(dia_chi_chuan or "").split(',') if p.strip()]
    return parts[-2] if len(parts) >= 2 else ""


def ly_do_khong_phai_hcm(dia_chi, vi_do, kinh_do, ten_quan=None):
    """
    None = căn HỢP LỆ (thuộc TP.HCM). Ngược lại trả về mã lý do bị loại.
    Không tin đuôi 'Thành phố Hồ Chí Minh' vì hàm làm sạch tự gắn đuôi đó vào MỌI địa chỉ.
    Thay vào đó kiểm tra: tên quận có thuộc danh sách quận TP.HCM không, và tọa độ có khớp quận đó không.
    """
    # 1. Tọa độ
    if vi_do is None or kinh_do is None:
        return "thieu_toa_do"
    try:
        lat, lon = float(vi_do), float(kinh_do)
    except (ValueError, TypeError):
        return "thieu_toa_do"
    south, west, north, east = BBOX_HCM
    if not (south <= lat <= north and west <= lon <= east):
        return "toa_do_ngoai_khung"

    # 2. Địa chỉ đủ cụ thể
    if not dia_chi:
        return "dia_chi_trong"
    dia_chi_lower = str(dia_chi).lower().strip()
    if dia_chi_lower in ['true', 'false', 'thành phố hồ chí minh', 'hồ chí minh', 'vietnam']:
        return "dia_chi_khong_cu_the"
    if dia_chi.count(',') < 2 or len(dia_chi_lower) < 15:
        return "dia_chi_khong_cu_the"
    if dia_chi_lower.startswith('thửa') or 'ko có số nhà' in dia_chi_lower or 'không có số nhà' in dia_chi_lower:
        return "dia_chi_khong_cu_the"

    # 3. Từ khóa tỉnh khác (bỏ qua mảnh đầu = số nhà + tên đường)
    parts = [p.strip() for p in dia_chi.split(',') if p.strip()]
    if ngoai_pham_vi(" ".join(parts[1:])):
        return "tinh_khac_hoac_huyen_ngoai"

    # 4. Tên quận phải nằm trong danh sách quận TP.HCM
    if ten_quan is None:
        ten_quan = parts[-2] if len(parts) >= 2 else ""
    k = chuan_hoa_quan(ten_quan)
    if not k:
        return "khong_xac_dinh_quan"
    if k not in TAM_QUAN:
        return "quan_khong_thuoc_hcm"
    if k not in QUAN_DUOC_PHEP:
        return "quan_ngoai_pham_vi_lay"

    # 5. Tọa độ phải nằm gần quận đã ghi (bắt lỗi Moso định vị nhầm sang chỗ khác)
    tam_lat, tam_lon, ban_kinh = TAM_QUAN[k]
    if khoang_cach_km(lat, lon, tam_lat, tam_lon) > ban_kinh:
        return "toa_do_lech_quan"
    return None


def ngoai_pham_vi(ten):
    if not isinstance(ten, str):
        return False
    tu = "".join(c if c.isalnum() else " " for c in ten.casefold()).split()
    ten = " " + " ".join(tu) + " "
    return any(f" {k} " in ten for k in TU_KHOA_NGOAI_TINH)


# 6. KIỂM TRA SỐ NHÀ
def la_so_nha(s):
    s = str(s or "").strip().lower()
    if not s or not any(c in "123456789" for c in s):
        return False
    chu = "abcdefghijklmnopqrstuvwxyz"
    dau = s.lstrip(chu + "đ")
    if len(s) - len(dau) > 2:
        return False
    parts = dau.replace(".", "/").replace("-", "/").split("/")
    return all(part.rstrip(chu).isdecimal() for part in parts)


def co_so_nha(item_json, dia_chi):
    """Ưu tiên trường số nhà, sau đó đọc đầu địa chỉ."""
    pa = item_json.get("pAddress")
    if isinstance(pa, dict) and la_so_nha(pa.get("streetNumber")):
        return True
    first = str(dia_chi or "").split(",", 1)[0].strip().casefold()
    for prefix in ("số nhà ", "số "):
        if first.startswith(prefix):
            first = first[len(prefix):].strip()
            break
    parts = first.split()
    return len(parts) >= 2 and parts[1] != "tháng" and la_so_nha(parts[0])


def danh_gia_tin(item_json):
    p_address = item_json.get("pAddress")
    vi_do, kinh_do = lay_toa_do(item_json)
    if isinstance(p_address, dict):
        province = p_address.get("provinceCity")
        if ngoai_pham_vi(province):
            return "", vi_do, kinh_do, "tinh_khac_hoac_huyen_ngoai"
    dia_chi = clean_and_format_address(p_address, item_json.get("publicAddress"))
    ly_do = ly_do_khong_phai_hcm(dia_chi, vi_do, kinh_do, lay_ten_quan(item_json, dia_chi))
    return dia_chi, vi_do, kinh_do, ly_do


# ==========================================
# 7. BÓC TÁCH DỮ LIỆU JSON
# ==========================================
def parse_json_to_dict(item_json, category_name, ma_tuy_chinh):
    try:
        dia_chi_chuan, vi_do, kinh_do, ly_do = danh_gia_tin(item_json)
        if ly_do:                                   # không thuộc TP.HCM
            tang_dem(LY_DO_LOAI, ly_do)
            return None

        # Tin của nhà mặt tiền / nhà hẻm mà không ghi số nhà -> bỏ
        if category_name in CAN_SO_NHA and not co_so_nha(item_json, dia_chi_chuan):
            tang_dem(LY_DO_LOAI, "khong_co_so_nha")
            return None

        # Giá và diện tích phải có và hợp lý (tính lại giá/m2 từ tổng giá, không tin trường pricePerMeter)
        dien_tich = item_json.get('pArea') or item_json.get('pLandArea') or item_json.get('pGrossFloorArea') or 0.0
        gia = item_json.get('price')
        if not isinstance(gia, (int, float)) or isinstance(gia, bool) or gia <= 0:
            tang_dem(LY_DO_LOAI, "thieu_gia")
            return None
        if not isinstance(dien_tich, (int, float)) or isinstance(dien_tich, bool) or dien_tich <= 0:
            tang_dem(LY_DO_LOAI, "thieu_dien_tich")
            return None
        dt_min, dt_max = KHOANG_DIEN_TICH.get(category_name, KHOANG_DIEN_TICH_MAC_DINH)
        if not (dt_min <= dien_tich <= dt_max):
            tang_dem(LY_DO_LOAI, "dien_tich_bat_thuong")
            return None
        tong_gia = gia / 1000000
        tien_m2 = round(tong_gia / dien_tich, 2)
        if not (KHOANG_GIA_M2[0] <= tien_m2 <= KHOANG_GIA_M2[1]):
            tang_dem(LY_DO_LOAI, "gia_m2_bat_thuong")
            return None

        so_tang = item_json.get('pNumberOfFloors')
        if category_name == "Nhà chung cư" and not so_tang:
            so_tang = 1

        item_data = {
            'Ma_BDS': ma_tuy_chinh,
            'Dia_chi': dia_chi_chuan,
            'Vi_do': float(vi_do),
            'Kinh_do': float(kinh_do),
            'Tong_gia (trieu)': tong_gia,
            'Tien_m2 (trieu/m2)': tien_m2,
            'Loại hình': category_name,
            'Số phòng ngủ': item_json.get('pNumberOfBedrooms'),
            'Số phòng tắm': item_json.get('pNumberOfBathrooms'),
            'Diện tích': dien_tich,
            'Số tầng': so_tang,
            'Link': lay_link_bds(item_json),
            'Ma_moso': ma_moso_cua_tin(item_json),
            'Ma_goc': item_json.get('_id'),
            'Ngay_dang': item_json.get('_publishedAt'),
        }

        return item_data

    except (TypeError, ValueError, OverflowError):
        tang_dem(LY_DO_LOAI, "loi_phan_tich_json")
        print(f"Lỗi kiểu dữ liệu ở tin {ma_tuy_chinh}")
        return None


# ==========================================
# 8. PAYLOAD + GỌI API
# ==========================================
FIELDS_CAO = [
    "_id", "code", "slug", "page", "price", "pAddress", "publicAddress", "pLocation",
    "pArea", "pLandArea", "pGrossFloorArea", "pNumberOfBedrooms",
    "pNumberOfBathrooms", "pNumberOfFloors", "_publishedAt",
]
RAW_ADDRESS_FIELDS = ("full", "streetNumber", "streetName", "ward", "district", "provinceCity")


def tao_filter(api_types):
    return {
        "listingStatus": "published",
        "pTypeLvl0": {"$in": api_types},
        "deleted": {"$ne": True},
        "sourceType": {"$ne": "crawler"},
        "status": {"$in": ["open"]},
        "type": "sale"
    }


def tao_payload(api_types, page_key=None):
    options = {
        "limit": SO_TIN_MOI_TRANG,
        "refFields": ["@page"],
        "sort": SORT_CAO,
        "fields": FIELDS_CAO,
    }
    if page_key:
        options["pageKey"] = page_key
    return {"action": "find", "modelName": "Transaction",
            "filter": tao_filter(api_types), "options": options}


class LoiAPI(RuntimeError):
    def __init__(self, message, dung_toan_bo=False):
        super().__init__(message)
        self.dung_toan_bo = dung_toan_bo


def doc_retry_after(value):
    if not value:
        return 0.0
    try:
        return max(0.0, float(value))
    except ValueError:
        try:
            retry_at = pd.to_datetime(value, utc=True)
            return max(0.0, (retry_at - pd.Timestamp.now(tz="UTC")).total_seconds())
        except (ValueError, TypeError, OverflowError):
            return 0.0


def goi_api(session, payload, so_lan=4):
    status = None
    for lan in range(1, so_lan + 1):
        retry_after = 0.0
        try:
            resp = session.post(URL_API, json=payload, timeout=(7, 25))
            status = resp.status_code
            if status == 200:
                data = resp.json()
                if isinstance(data, dict) and data.get("code") in (None, "ok"):
                    return data
                raise LoiAPI("API trả JSON với trạng thái không thành công")
            if status not in (408, 429) and not 500 <= status < 600:
                raise LoiAPI(f"MOSO trả HTTP {status}", dung_toan_bo=status in (401, 403))
            retry_after = doc_retry_after(resp.headers.get("Retry-After"))
            ly_do = f"HTTP {status}"
        except (requests.RequestException, ValueError) as exc:
            ly_do = type(exc).__name__

        if lan == so_lan or retry_after > 60:
            raise LoiAPI(f"MOSO chưa trả dữ liệu sau {lan} lần ({ly_do})",
                         dung_toan_bo=status == 429 or retry_after > 60)
        cho = max(retry_after, 2 ** lan)
        print(f"{ly_do} ở lần {lan}/{so_lan}, thử lại sau {cho:.1f} giây")
        time.sleep(cho)


# ==========================================
# 9. CÀO TỪNG LOẠI HÌNH
# ==========================================
def raw_item(item):
    """Chỉ lưu các trường phục vụ pipeline, thu gọn @page về slug."""
    row = {key: item[key] for key in FIELDS_CAO if key in item and key != "page"}
    address = row.get("pAddress")
    if isinstance(address, dict):
        row["pAddress"] = {key: address[key] for key in RAW_ADDRESS_FIELDS if key in address}
    slug = lay_slug_page(item)
    if slug:
        row["@page"] = {"slug": slug}
    return row


def scrape_category_api(category_name, config, session, raw_file, properties_data, stats):
    prefix = config["prefix"]
    page_key = None
    cursor_seen = set()
    category_ids = set()
    page = 0
    print(f"[{prefix}] Bắt đầu duyệt {category_name}")
    while True:
        data = goi_api(session, tao_payload(config["api_types"], page_key))
        items = data.get("models")
        if not isinstance(items, list):
            raise LoiAPI("Response thiếu danh sách models")
        if not items:
            break

        page += 1
        stats["trang"] += 1
        stats["tai"] += len(items)
        new_ids = 0
        raw_page = []
        for item in items:
            if not isinstance(item, dict):
                tang_dem(LY_DO_LOAI, "tin_sai_kieu")
                continue
            item = raw_item(item)
            raw_page.append({"loai_hinh": category_name, "tin": item})
            item_id = item.get("_id")
            if not isinstance(item_id, str) or not item_id.strip():
                tang_dem(LY_DO_LOAI, "thieu_id")
                continue
            if item_id not in category_ids:
                category_ids.add(item_id)
                new_ids += 1
            if item_id in DA_THAY_ID:
                tang_dem(LY_DO_LOAI, "trung_id")
                continue
            DA_THAY_ID.add(item_id)
            ma_moi = f"{prefix}_{stats['giu_truoc_gop'] + 1:04d}"
            prop_row = parse_json_to_dict(item, category_name, ma_moi)
            if prop_row:
                prop_row["Quan_huyen_cu"] = chuan_hoa_quan(lay_ten_quan(item, prop_row["Dia_chi"]))
                properties_data.append(prop_row)
                stats["giu_truoc_gop"] += 1

        if raw_page:
            raw_file.write(pd.DataFrame(raw_page).to_json(orient="records", lines=True,
                                                         force_ascii=False, double_precision=15))
            raw_file.flush()
        if page == 1 or page % 20 == 0:
            print(f"[{prefix}] Trang {page}, đã tải {stats['tai']}, qua lọc {stats['giu_truoc_gop']}")
        if new_ids == 0:
            raise LoiAPI(f"Trang {page} không có ID mới")

        meta = data.get("meta")
        next_key = meta.get("nextPageKey") if isinstance(meta, dict) else None
        if not next_key:
            if len(items) >= SO_TIN_MOI_TRANG:
                raise LoiAPI(f"Trang {page} đầy nhưng thiếu cursor")
            break
        if not isinstance(next_key, str) or next_key in cursor_seen:
            raise LoiAPI(f"Cursor không hợp lệ hoặc bị lặp ở trang {page}")
        cursor_seen.add(next_key)
        page_key = next_key
        time.sleep(TRE_GIUA_REQUEST)

    stats["hoan_tat"] = True
    print(f"[{prefix}] Hết trang, đã tải {stats['tai']}, qua lọc {stats['giu_truoc_gop']}")


# ==========================================
# 10. CHẠY CHÍNH
# ==========================================
def tao_session():
    session = requests.Session()
    session.headers.update({
        "accept": "application/json",
        "origin": "https://moso.vn",
        "user-agent": "HCM_RealEstate_StudentProject/1.0",
    })
    return session


COT_MA = ["Ma_moso", "Ma_goc"]
COT_BO_O_FILE_GON = COT_MA + ["Link"]


def luu_hai_file_bds(df, thu_muc):
    df.to_csv(f"{thu_muc}/BĐS_HCM_CoMa.csv", index=False, encoding="utf-8-sig")
    gon = df.drop(columns=COT_BO_O_FILE_GON)
    gon.to_csv(f"{thu_muc}/BĐS_HCM.csv", index=False, encoding="utf-8-sig")


def giu_tin_moi_nhat_theo_dia_chi(df):
    if not CHI_GIU_TIN_MOI_NHAT_THEO_DIA_CHI or df.empty:
        return df, 0
    nha = df[df["Loại hình"] != "Nhà chung cư"].copy()
    nha = nha.assign(
        _dia_chi=nha["Dia_chi"].str.normalize("NFC").str.casefold(),
        _lat=nha["Vi_do"].round(5),
        _lng=nha["Kinh_do"].round(5),
        _ngay=pd.to_datetime(nha["Ngay_dang"], errors="coerce", utc=True, format="mixed"),
    ).sort_values("_ngay", ascending=False, kind="stable")
    khoa = ["Loại hình", "_dia_chi", "_lat", "_lng", "Diện tích", "Tong_gia (trieu)",
            "Số phòng ngủ", "Số phòng tắm", "Số tầng"]
    bo = nha.index[nha.duplicated(khoa, keep="first")]
    return df.drop(index=bo), len(bo)


def crawl(data_dir, *, overwrite=False):
    bat_dau = time.monotonic()
    LY_DO_LOAI.clear()
    DA_THAY_ID.clear()
    thu_muc = Path(data_dir) / "properties"
    thu_muc.mkdir(parents=True, exist_ok=True)
    if not overwrite and any((thu_muc / f).exists() for f in ("BĐS_HCM.csv", "BĐS_HCM_CoMa.csv")):
        raise FileExistsError("Đã có bảng tin rao. Dùng thư mục trống hoặc chủ động bật overwrite.")
    now = time.strftime("%Y%m%d_%H%M%S", time.gmtime(time.time() + 7 * 3600))
    run_id = f"moso_{now}_{time.time_ns() % 1000000:06d}"
    raw_path = f"{thu_muc}/{run_id}_raw.jsonl"
    print(f"Phiên crawl {run_id}")
    all_properties = []
    stats = {name: {"trang": 0, "tai": 0, "giu_truoc_gop": 0, "hoan_tat": False}
             for name in CATEGORY_CONFIG}

    with tao_session() as session, open(raw_path, "x", encoding="utf-8") as raw_file:
        for name, config in CATEGORY_CONFIG.items():
            try:
                scrape_category_api(name, config, session, raw_file, all_properties, stats[name])
            except LoiAPI as exc:
                stats[name]["loi"] = str(exc)
                print(f"[{config['prefix']}] {exc}")
                if exc.dung_toan_bo:
                    break
            except KeyboardInterrupt:
                stats[name]["loi"] = "Đã dừng theo yêu cầu"
                break
            time.sleep(TRE_GIUA_REQUEST)

    df = pd.DataFrame(all_properties, columns=COMMON_COLUMNS + ["Quan_huyen_cu"])
    df, so_bo = giu_tin_moi_nhat_theo_dia_chi(df)
    if so_bo:
        tang_dem(LY_DO_LOAI, "trung_dia_chi_va_dac_diem", so_bo)
    dem_quan_huyen = df["Quan_huyen_cu"].value_counts().reindex(list(TAM_QUAN), fill_value=0)
    df = df.drop(columns=["Ngay_dang", "Quan_huyen_cu"])
    hoan_tat = all(group["hoan_tat"] for group in stats.values())
    if hoan_tat and not df.empty:
        luu_hai_file_bds(df, thu_muc)
    else:
        print("Phiên chưa hoàn tất hoặc không có dòng sạch, bỏ qua bước ghi CSV.")

    null_rates = df.replace("", pd.NA).isna().mean().mul(100).round(2)
    summary = {
        "hoan_tat": hoan_tat,
        "nhom": stats,
        "so_dong_sach": len(df),
        "thoi_gian_giay": round(time.monotonic() - bat_dau, 2),
        "giu_theo_quan_huyen": dem_quan_huyen.to_dict(),
        "giu_theo_loai": df["Loại hình"].value_counts().to_dict(),
        "loai_theo_ly_do": dict(sorted(LY_DO_LOAI.items(), key=lambda kv: kv[1], reverse=True)),
        "phan_tram_khuyet": null_rates.dropna().to_dict(),
    }
    bao_cao = pd.Series(summary).to_json(force_ascii=False, indent=2)
    with open(f"{thu_muc}/summary_{run_id}.json", "x", encoding="utf-8") as f:
        f.write(bao_cao + "\n")
    trang_thai = "đầy đủ" if summary["hoan_tat"] else "một phần"
    print(f"Kết quả {trang_thai}: {len(df)} dòng sạch trong {thu_muc}")
    print(bao_cao)
    if not df.empty:
        print(df[["Loại hình", "Diện tích", "Tien_m2 (trieu/m2)"]].head(3).to_string(index=False))
    return summary
