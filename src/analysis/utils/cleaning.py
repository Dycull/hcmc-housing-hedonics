"""Hàm chuẩn hóa địa bàn và phân nhóm khu vực cho dữ liệu BĐS TP.HCM (DA)."""

from __future__ import annotations

import re
import unicodedata
import pandas as pd

# Ánh xạ chuẩn về đúng 22 địa bàn TP.HCM (khớp với cột `amenities.quan_huyen_cu`)
_DISTRICT_ALIASES: dict[str, str] = {
    "quan 1": "Quận 1",
    "q 1": "Quận 1",
    "q1": "Quận 1",
    "quan 3": "Quận 3",
    "q 3": "Quận 3",
    "q3": "Quận 3",
    "quan 4": "Quận 4",
    "q 4": "Quận 4",
    "quan 5": "Quận 5",
    "q 5": "Quận 5",
    "quan 6": "Quận 6",
    "q 6": "Quận 6",
    "quan 7": "Quận 7",
    "q 7": "Quận 7",
    "quan 8": "Quận 8",
    "q 8": "Quận 8",
    "quan 10": "Quận 10",
    "q 10": "Quận 10",
    "quan 11": "Quận 11",
    "q 11": "Quận 11",
    "quan 12": "Quận 12",
    "q 12": "Quận 12",
    "quan binh thanh": "Quận Bình Thạnh",
    "q binh thanh": "Quận Bình Thạnh",
    "binh thanh": "Quận Bình Thạnh",
    "quan tan binh": "Quận Tân Bình",
    "q tan binh": "Quận Tân Bình",
    "tan binh": "Quận Tân Bình",
    "quan tan phu": "Quận Tân Phú",
    "q tan phu": "Quận Tân Phú",
    "tan phu": "Quận Tân Phú",
    "quan phu nhuan": "Quận Phú Nhuận",
    "q phu nhuan": "Quận Phú Nhuận",
    "phu nhuan": "Quận Phú Nhuận",
    "quan go vap": "Quận Gò Vấp",
    "q go vap": "Quận Gò Vấp",
    "go vap": "Quận Gò Vấp",
    "quan binh tan": "Quận Bình Tân",
    "q binh tan": "Quận Bình Tân",
    "binh tan": "Quận Bình Tân",
    # Ba địa bàn cũ sáp nhập thành TP Thủ Đức (22 địa bàn chuẩn)
    "thanh pho thu duc": "TP Thủ Đức",
    "tp thu duc": "TP Thủ Đức",
    "thu duc": "TP Thủ Đức",
    "quan thu duc": "TP Thủ Đức",
    "quan 2": "TP Thủ Đức",
    "q 2": "TP Thủ Đức",
    "quan 9": "TP Thủ Đức",
    "q 9": "TP Thủ Đức",
    "quan 9 cu": "TP Thủ Đức",
    # 5 huyện ngoại thành
    "huyen binh chanh": "Huyện Bình Chánh",
    "binh chanh": "Huyện Bình Chánh",
    "huyen hoc mon": "Huyện Hóc Môn",
    "hoc mon": "Huyện Hóc Môn",
    "huyen nha be": "Huyện Nhà Bè",
    "nha be": "Huyện Nhà Bè",
    "thi tran nha be": "Huyện Nhà Bè",
    "huyen cu chi": "Huyện Củ Chi",
    "cu chi": "Huyện Củ Chi",
    "huyen can gio": "Huyện Cần Giờ",
    "can gio": "Huyện Cần Giờ",
}

# Phân vùng vĩ mô (hữu ích cho trực quan hóa & lọc Power BI)
DISTRICT_ZONE_MAP: dict[str, str] = {
    "Quận 1": "Nội thành trung tâm",
    "Quận 3": "Nội thành trung tâm",
    "Quận 4": "Nội thành trung tâm",
    "Quận 5": "Nội thành trung tâm",
    "Quận 10": "Nội thành trung tâm",
    "Quận Phú Nhuận": "Nội thành trung tâm",
    "Quận Bình Thạnh": "Nội thành cận trung tâm",
    "Quận Tân Bình": "Nội thành cận trung tâm",
    "Quận 6": "Nội thành cận trung tâm",
    "Quận 8": "Nội thành cận trung tâm",
    "Quận 11": "Nội thành cận trung tâm",
    "Quận Gò Vấp": "Nội thành mở rộng",
    "Quận Tân Phú": "Nội thành mở rộng",
    "Quận 7": "Nội thành mở rộng",
    "Quận 12": "Nội thành mở rộng",
    "Quận Bình Tân": "Nội thành mở rộng",
    "TP Thủ Đức": "TP Thủ Đức",
    "Huyện Bình Chánh": "Ngoại thành",
    "Huyện Hóc Môn": "Ngoại thành",
    "Huyện Nhà Bè": "Ngoại thành",
    "Huyện Củ Chi": "Ngoại thành",
    "Huyện Cần Giờ": "Ngoại thành",
}


def _normalize_key(text: str) -> str:
    """Bỏ dấu tiếng Việt, dấu chấm và khoảng trắng dư để tra cứu an toàn."""
    text = unicodedata.normalize("NFD", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    text = text.replace("đ", "d").replace("Đ", "D").lower()
    text = re.sub(r"[^a-z0-9]+", " ", text).strip()
    return text


def extract_district(dia_chi: pd.Series) -> pd.Series:
    """Trích xuất và chuẩn hóa tên quận/huyện/TP Thủ Đức từ chuỗi `dia_chi`.

    Đọc thành phần áp chót (trước 'Thành phố Hồ Chí Minh') và ánh xạ về đúng
    22 địa bàn chuẩn khớp với cột `amenities.quan_huyen_cu`.
    """
    def _parse_one(addr: object) -> str | None:
        if not isinstance(addr, str) or not addr.strip():
            return None
        parts = [p.strip() for p in addr.split(",") if p.strip()]
        if len(parts) < 2:
            return None
        # Thường quận/huyện nằm ở phần tử áp chót; dự phòng quét ngược nếu cuối không phải TP.HCM
        for segment in reversed(parts[:-1]):
            key = _normalize_key(segment)
            if key in _DISTRICT_ALIASES:
                return _DISTRICT_ALIASES[key]
        return None

    return dia_chi.map(_parse_one)


def map_district_zone(quan_huyen: pd.Series) -> pd.Series:
    """Ánh xạ 22 địa bàn sang 5 vùng vĩ mô (Nội thành trung tâm → Ngoại thành)."""
    return quan_huyen.map(DISTRICT_ZONE_MAP)
