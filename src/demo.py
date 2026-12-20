"""Chạy offline với dữ liệu tự tạo. Không ghi file và không gọi API."""
from pathlib import Path

import pandas as pd

from .spatial import lay_tien_ich, loc_co_ban, tinh_dac_trung_khong_gian

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "sample"


def demo():
    houses = loc_co_ban(pd.read_csv(SAMPLE / "properties.csv"))
    amenities = lay_tien_ich(SAMPLE / "amenities.csv")
    return tinh_dac_trung_khong_gian(houses, amenities)


if __name__ == "__main__":
    frame = demo()
    print(frame[["Ma_BDS", "Tien_m2 (trieu/m2)", "min_dist_school_m",
                 "count_school_500m", "min_dist_park_m"]].to_string(index=False))
