"""Đối chiếu bốn file local, không gọi mạng và không ghi lại CSV."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from .moso import CATEGORY_CONFIG, COMMON_COLUMNS, QUAN_DUOC_PHEP, TAM_QUAN, chuan_hoa_quan
from .spatial import FILE_BDS_VAO, FILE_KET_QUA, FILE_TIEN_ICH, LOAI_TIEN_ICH, enrich

TARGET = "Tien_m2 (trieu/m2)"
TOTAL = "Tong_gia (trieu)"
AREA = "Diện tích"
TYPE = "Loại hình"
FEATURES = [f for c in LOAI_TIEN_ICH for f in (f"min_dist_{c}_m", f"count_{c}_500m")]


def validate_prices(df):
    """Kiểm tra đơn vị triệu đồng và sai số làm tròn hai chữ số."""
    numeric = df[[AREA, TOTAL, TARGET]].apply(pd.to_numeric, errors="coerce")
    if not np.isfinite(numeric.to_numpy()).all() or (numeric <= 0).any().any():
        raise ValueError("Diện tích hoặc giá bị thiếu, không hữu hạn hoặc không dương.")
    delta = (numeric[TOTAL] / numeric[AREA] - numeric[TARGET]).abs()
    if (delta > 0.005001).any():
        raise ValueError(f"Có {(delta > 0.005001).sum()} tin sai đơn giá.")


def study_scope(frame):
    """Chỉ đọc tên đơn vị ngay trước phần thành phố trong địa chỉ đã chuẩn hóa."""
    district = frame["Dia_chi"].str.rsplit(",", n=2).str[-2].map(chuan_hoa_quan)
    unknown = ~district.isin(TAM_QUAN)
    if unknown.any():
        raise ValueError(f"Cần xem lại {unknown.sum()} dòng không nhận dạng được quận/huyện.")
    keep = district.isin(QUAN_DUOC_PHEP)
    selected = frame.loc[keep].copy()
    excluded = district.loc[~keep].value_counts().to_dict()
    print(f"Phạm vi nghiên cứu: {len(frame)} → {len(selected)} tin. Ngoài phạm vi: {excluded}")
    print("Khuyết trong phạm vi (%):", selected.isna().mean().mul(100).round(2).to_dict())
    print(selected.groupby(TYPE)[TARGET].agg(["size", "median"]).round(2).to_string())
    return selected


def audit(data_dir):
    """Đối chiếu snapshot cùng phiên. Trả về mẫu phân tích đã lọc trong RAM."""
    root = Path(data_dir)
    props = root / "properties"
    coded = pd.read_csv(props / "BĐS_HCM_CoMa.csv", encoding="utf-8-sig")
    plain = pd.read_csv(props / FILE_BDS_VAO, encoding="utf-8-sig")
    saved = pd.read_csv(root / "Final" / FILE_KET_QUA, encoding="utf-8-sig")
    poi = pd.read_csv(root / "amenities" / FILE_TIEN_ICH, encoding="utf-8-sig")
    expected = [col for col in COMMON_COLUMNS if col != "Ngay_dang"]
    if list(coded) != expected or list(plain) != expected[:-3] or list(saved) != [*plain, *FEATURES]:
        raise ValueError("Sai schema hoặc thứ tự cột. Đối chiếu các mục 14–16 trong README.md.")
    if coded.empty or not coded[TYPE].isin(CATEGORY_CONFIG).all():
        raise ValueError("Bảng trống hoặc có loại hình ngoài danh mục.")
    for key in ["Ma_BDS", "Ma_goc", "Link"]:
        values = coded[key].astype("string").str.strip()
        missing = values.fillna("").eq("").sum()
        repeated = values[values.fillna("").ne("")].duplicated().sum()
        print(f"{key}: thiếu {missing}, trùng {repeated}")
        if key != "Link" and (missing or repeated):
            raise ValueError(f"Kiểm tra lại khóa {key}.")
    validate_prices(coded)
    pd.testing.assert_frame_equal(plain, coded[plain.columns], check_exact=True)
    print("Bảng có mã và bản gọn khớp trên 11 cột.")
    print("POI:", poi["Loai"].value_counts().to_dict())
    if set(LOAI_TIEN_ICH) - set(poi["Loai"]):
        raise ValueError("Thiếu nhóm tiện ích trong cache.")
    rebuilt = enrich(root)
    pd.testing.assert_frame_equal(saved, rebuilt, check_exact=True)
    print(f"Final khớp hoàn toàn với kết quả tính lại: {len(saved):,} × {len(saved.columns)}.")
    print("Số tin có ít nhất một POI trong 500 m:", (saved.filter(regex="^count_") > 0).sum().to_dict())
    print("Trung vị khoảng cách (m):", saved.filter(regex="^min_dist_").median().round(2).to_dict())
    return study_scope(saved)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("data"), help="Thư mục chứa 4 file local")
    audit(parser.parse_args().data_dir)
