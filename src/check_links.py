"""Đối chiếu trạng thái và giá tin. Đây là nhánh kiểm tra tùy chọn."""
from hashlib import sha256
from pathlib import Path
import re
import time

import pandas as pd
import requests

# --- CẤU HÌNH ---
SO_LINK_MOI_LO = 100
NGHI_GIUA_HAI_LINK = 0.5  # Giây
COT_GIA = "Tong_gia (trieu)"
COT_KQ = ["Ma_BDS", "trang_thai", "gia_trang", "gia_so_voi_web"]
HEAD = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"}


# --- KIỂM TRA MỘT LINK ---
def chu_hien_thi(html):
    """Bỏ script, style và thẻ HTML rồi gộp khoảng trắng."""
    chu = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S | re.I)
    chu = re.sub(r"<[^>]+>", " ", chu).replace("&nbsp;", " ")
    return re.sub(r"\s+", " ", chu).lower()


def cac_gia(chu):
    """Đổi các giá như 14,5 tỷ và 1.200 triệu về triệu đồng. Bỏ giá theo m²."""
    gia = []
    for so, don_vi in re.findall(r"(\d+(?:[.,]\d+)*)\s*(tỷ|triệu)(?!\s*/)", chu):
        if don_vi == "triệu" and re.fullmatch(r"\d{1,3}(\.\d{3})+", so):
            so = so.replace(".", "")
        try:
            gia_trieu = float(so.replace(",", "."))
        except ValueError:
            continue
        gia.append(gia_trieu * 1000 if don_vi == "tỷ" else gia_trieu)
    return gia


def kiem(phien, link, gia_csv):
    """Trả về trạng thái tin, giá đầu tiên trên trang và kết quả so giá."""
    if not isinstance(link, str) or not re.fullmatch(r"https://moso[.]vn/[a-zA-Z0-9-]+/?", link):
        return "LOI_LINK", None, None

    time.sleep(NGHI_GIUA_HAI_LINK)
    for lan in range(2):
        try:
            trang = phien.get(link, timeout=20)
            break
        except requests.RequestException:
            if lan == 0:
                time.sleep(2)
    else:
        return "LOI_MANG", None, None

    if trang.status_code == 429:
        raise RuntimeError("Moso giới hạn tần suất. Dừng kiểm tra và thử lại sau.")
    if trang.status_code == 404:
        return "KHONG_TON_TAI", None, None
    if trang.status_code != 200:
        return f"LOI_{trang.status_code}", None, None
    if trang.url.rstrip("/") == "https://moso.vn":
        return "VE_TRANG_CHU", None, None

    the_title = re.search(r"<title>(.*?)</title>", trang.text, re.S | re.I)
    tieu_de = the_title.group(1).lower() if the_title else ""
    if "không tồn tại" in tieu_de or "not found" in tieu_de:
        return "KHONG_TON_TAI", None, None

    chu = chu_hien_thi(trang.text)
    trang_thai = "DA_BAN" if "bất động sản này đã bán" in chu else "CON_TIN"
    gia = cac_gia(tieu_de) + cac_gia(chu)
    if not gia:
        return trang_thai, None, None

    gia_csv = pd.to_numeric(gia_csv, errors="coerce")
    if pd.isna(gia_csv):
        return trang_thai, gia[0], None

    # Xét mọi giá tìm được, với sai số tối thiểu 50 triệu để tính phần làm tròn.
    sai_so = max(50, 0.005 * gia_csv)
    khop_gia = any(abs(gia_web - gia_csv) <= sai_so for gia_web in gia)
    return trang_thai, gia[0], "KHOP" if khop_gia else "LECH"


def hieu_chinh(phien, df):
    """Thử link ở dòng đầu và một link bịa trước khi kiểm tra hàng loạt."""
    dong_dau = df.iloc[0]
    link_bia = "https://moso.vn/ban-nha-hem-duong-abc-quan-1-tphcm-gia-5-ty-zzzzzz"
    tt_that, _, _ = kiem(phien, dong_dau["Link"], dong_dau[COT_GIA])
    tt_bia, _, _ = kiem(phien, link_bia, 5000)
    print(f"Link dòng đầu: {tt_that} | Link bịa: {tt_bia}")
    if tt_that not in ("CON_TIN", "DA_BAN") or tt_bia not in ("KHONG_TON_TAI", "VE_TRANG_CHU"):
        raise RuntimeError("Kiểm tra mẫu chưa đạt. Xem trạng thái hai link ở trên rồi chạy lại.")


def luu_csv(bang, duong_dan):
    """Chỉ thay file kết quả sau khi ghi xong CSV."""
    file_tam = duong_dan.with_suffix(".csv.tmp")
    try:
        bang.to_csv(file_tam, index=False, encoding="utf-8-sig")
        file_tam.replace(duong_dan)
    finally:
        file_tam.unlink(missing_ok=True)


def check_links(data_dir, *, so_link=10, loai_da_ban=False):
    """Giới hạn số link mặc định. Chỉ chạy toàn bộ khi chủ động chọn so_link=None."""
    if so_link is not None and (not isinstance(so_link, int) or so_link <= 0):
        raise ValueError("so_link phải là số nguyên dương hoặc None")
    thu_muc = Path(data_dir) / "properties"
    file_vao = thu_muc / "BĐS_HCM_CoMa.csv"
    # Ma_BDS đánh lại sau mỗi lần crawl. Chỉ tiếp tục nếu bảng đầu vào vẫn giữ nguyên.
    with file_vao.open("rb") as f:
        fingerprint = sha256()
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            fingerprint.update(chunk)
    file_kq = thu_muc / f"BĐS_HCM_KiemLink_{fingerprint.hexdigest()[:12]}.csv"
    file_cuoi = thu_muc / "BĐS_HCM_DaLoc.csv"
    df = pd.read_csv(file_vao, encoding="utf-8-sig")
    if so_link:
        mau = df.sample(n=min(so_link, len(df)), random_state=1)
    else:
        mau = df

    if file_kq.is_file():
        kq = pd.read_csv(file_kq, encoding="utf-8-sig")
        # Thử lại link từng bị lỗi. Mỗi mã chỉ giữ kết quả mới nhất.
        kq = kq.drop_duplicates("Ma_BDS", keep="last")
        kq = kq.loc[~kq["trang_thai"].str.startswith("LOI_", na=True), COT_KQ]
    else:
        kq = pd.DataFrame(columns=COT_KQ)

    can_kiem = mau.loc[~mau["Ma_BDS"].isin(kq["Ma_BDS"])]
    print(f"Cần kiểm tra {len(can_kiem)}/{len(mau)} link. Đã có kết quả cho {len(mau) - len(can_kiem)} link.")

    if not can_kiem.empty:
        # Dùng lại kết nối HTTP giữa các link.
        with requests.Session() as phien:
            phien.headers.update(HEAD)
            hieu_chinh(phien, df)

            for dau in range(0, len(can_kiem), SO_LINK_MOI_LO):
                lo = can_kiem.iloc[dau:dau + SO_LINK_MOI_LO]
                ket_qua_lo = []
                for ma, link, gia_csv in lo[["Ma_BDS", "Link", COT_GIA]].itertuples(index=False, name=None):
                    trang_thai, gia_trang, so_gia = kiem(phien, link, gia_csv)
                    ket_qua_lo.append((ma, trang_thai, gia_trang, so_gia))

                kq_lo = pd.DataFrame(ket_qua_lo, columns=COT_KQ)
                kq = kq_lo if kq.empty else pd.concat([kq, kq_lo], ignore_index=True)
                luu_csv(kq, file_kq)
                print(f"Đã kiểm tra {dau + len(lo)}/{len(can_kiem)} link.", flush=True)


    # --- LỌC VÀ LƯU FILE CUỐI ---
    tong = mau.merge(kq, on="Ma_BDS", how="left")
    chua_ro = tong["trang_thai"].isna() | tong["trang_thai"].str.startswith("LOI_", na=False)
    bo = tong["trang_thai"].isin(["KHONG_TON_TAI", "VE_TRANG_CHU"]) | tong["gia_so_voi_web"].eq("LECH")
    if loai_da_ban:
        bo |= tong["trang_thai"].eq("DA_BAN")

    df_giu = tong.loc[~bo, df.columns]
    print("\nTrạng thái link:\n", tong["trang_thai"].value_counts(dropna=False).to_string())
    print("\nGiá so với web:\n", tong["gia_so_voi_web"].value_counts(dropna=False).to_string())
    if len(tong):
        print(f"Thiếu giá trên trang để báo cáo: {tong['gia_trang'].isna().mean():.1%}")
    print(f"Loại {bo.sum()} tin, giữ {len(df_giu)}/{len(tong)}. Chưa kiểm tra được: {chua_ro.sum()}")
    if bo.any():
        cot_mau = ["Ma_BDS", "trang_thai", COT_GIA, "gia_trang", "gia_so_voi_web"]
        print(tong.loc[bo, cot_mau].head(20).to_string(index=False))

    if so_link:
        print("\nĐang chạy thử, chỉ lưu tiến độ.")
    else:
        luu_csv(df_giu, file_cuoi)
        print(f"\nĐã lưu {file_cuoi}")
        if chua_ro.any():
            print("Chạy lại ô này để thử lại các link chưa kiểm tra được.")
    return tong
