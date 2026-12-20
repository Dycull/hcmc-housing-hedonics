"""Kiểm thử bằng dữ liệu tự tạo, chặn mọi HTTP thật."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import pandas as pd

from src import moso, spatial
from src.audit import FEATURES, TARGET, audit, study_scope, validate_prices
from src.check_links import cac_gia, check_links
from src.demo import SAMPLE, demo


def listing(i):
    return {
        "_id": f"sample-{i}", "code": f"TEST{i}", "slug": f"vi-du-{i}",
        "pAddress": {"streetNumber": str(i), "streetName": "Đường Mẫu",
                     "ward": "1", "district": "1", "provinceCity": "Hồ Chí Minh"},
        "pLocation": {"coordinates": [106.69, 10.77]},
        "price": 6_000_000_000, "pArea": 60, "pNumberOfBedrooms": 2,
        "pNumberOfBathrooms": 1, "pNumberOfFloors": 2,
        "_publishedAt": "2026-01-01T00:00:00Z", "owner": {"name": "test"},
    }


class PipelineTests(unittest.TestCase):
    def setUp(self):
        http = patch("requests.Session.request", side_effect=AssertionError("HTTP disabled"))
        http.start()
        self.addCleanup(http.stop)
        out = redirect_stdout(StringIO())
        out.__enter__()
        self.addCleanup(out.__exit__, None, None, None)
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch("time.sleep"))
        moso.DA_THAY_ID.clear()
        moso.LY_DO_LOAI.clear()

    def test_geojson_and_unit_price(self):
        item = moso.raw_item(listing(1))
        self.assertNotIn("owner", item)
        row = moso.parse_json_to_dict(item, "Nhà hẻm", "NH_0001")
        self.assertEqual((row["Vi_do"], row["Kinh_do"]), (10.77, 106.69))
        self.assertEqual(row[TARGET], 100)
        self.assertEqual(row["Ma_goc"], "sample-1")

    def test_scope(self):
        sample = pd.read_csv(SAMPLE / "properties.csv")
        for i, name in enumerate(["Huyện Hóc Môn", "Củ Chi", "Cần Giờ"]):
            sample.loc[i, "Dia_chi"] = f"Đường Mẫu, {name}, Thành phố Hồ Chí Minh"
        self.assertEqual(study_scope(sample)["Ma_BDS"].tolist(), ["NCC_0002"])
        self.assertEqual(len(sample), 4)
        self.assertEqual(moso.chuan_hoa_quan("Quận 9"), "thủ đức")

    def test_detect_bad_price(self):
        sample = pd.read_csv(SAMPLE / "properties.csv")
        validate_prices(sample)
        sample.loc[0, TARGET] += 1
        with self.assertRaises(ValueError):
            validate_prices(sample)

    def test_keep_apartments_and_latest_house(self):
        frame = pd.read_csv(SAMPLE / "properties.csv")
        frame["Ngay_dang"] = "2026-01-01"
        newer = frame.iloc[[0]].assign(Ngay_dang="2026-02-01", Ma_BDS="NMT_0002")
        result, removed = moso.giu_tin_moi_nhat_theo_dia_chi(pd.concat([frame, newer], ignore_index=True))
        self.assertEqual(removed, 1)
        self.assertCountEqual(result.Ma_BDS, ["NMT_0002", "NH_0001", "NCC_0001", "NCC_0002"])

    def test_offline_demo(self):
        frame = demo()
        self.assertEqual(frame.shape, (4, 19))
        self.assertEqual(list(frame.columns[-8:]), FEATURES)
        self.assertEqual(frame.loc[0, "min_dist_school_m"], 111.2)
        self.assertEqual(frame.loc[0, "count_school_500m"], 2)
        self.assertEqual(frame.loc[1, "count_hospital_500m"], 0)
        self.assertEqual(frame.loc[1, "min_dist_park_m"], 0)

    def test_cache_is_required_and_respects_categories(self):
        path = self.root / "cache.csv"
        with self.assertRaises(FileNotFoundError):
            spatial.lay_tien_ich(path)
        poi = pd.read_csv(SAMPLE / "amenities.csv")
        poi.loc[4, "Loai"] = "unknown"
        poi.to_csv(path, index=False)
        loaded = spatial.lay_tien_ich(path)
        self.assertEqual(len(loaded), 4)
        result = spatial.tinh_dac_trung_khong_gian(pd.read_csv(SAMPLE / "properties.csv"), loaded)
        self.assertTrue(result["min_dist_park_m"].isna().all())
        self.assertTrue(result["count_park_500m"].eq(0).all())

    def test_retry_after(self):
        session = Mock()
        session.post.side_effect = [
            Mock(status_code=429, headers={"Retry-After": "3"}),
            Mock(status_code=200, **{"json.return_value": {"models": []}}),
        ]
        self.assertEqual(moso.goi_api(session, {}), {"models": []})
        moso.time.sleep.assert_called_once_with(3)

    def test_partial_run_never_replaces_tables(self):
        with patch.object(moso, "goi_api", side_effect=moso.LoiAPI("stop", True)):
            summary = moso.crawl(self.root)
        self.assertFalse(summary["hoan_tat"])
        self.assertFalse(list(self.root.rglob("*.csv")))

    def test_end_to_end_replay(self):
        pages = [{"models": [listing(1), listing(1)]}, {"models": [listing(2)]},
                 {"models": [listing(3)]}]
        with patch.object(moso, "goi_api", side_effect=pages):
            summary = moso.crawl(self.root)
        self.assertTrue(summary["hoan_tat"])
        self.assertEqual(summary["loai_theo_ly_do"]["trung_id"], 1)
        with self.assertRaises(FileExistsError):
            moso.crawl(self.root)
        (self.root / "amenities").mkdir()
        (self.root / "amenities" / spatial.FILE_TIEN_ICH).write_bytes((SAMPLE / "amenities.csv").read_bytes())
        spatial.enrich(self.root, ghi_file=True)
        self.assertEqual(audit(self.root).shape, (3, 19))
        with self.assertRaises(FileExistsError):
            spatial.enrich(self.root, ghi_file=True)
        final = self.root / "Final" / spatial.FILE_KET_QUA
        changed = pd.read_csv(final)
        changed.loc[0, "count_school_500m"] += 1
        changed.to_csv(final, index=False)
        with self.assertRaises(AssertionError):
            audit(self.root)

    def test_link_check(self):
        self.assertEqual(cac_gia("14,5 tỷ và 1.200 triệu, 25 triệu/m²"), [14500, 1200])
        with self.assertRaises(ValueError):
            check_links(self.root, so_link=0)
        folder = self.root / "properties"
        folder.mkdir()
        pd.DataFrame([{"Ma_BDS": "NH_0001", "Tong_gia (trieu)": 6000,
                       "Link": "https://moso.vn/vi-du-1"}]).to_csv(folder / "BĐS_HCM_CoMa.csv", index=False)
        with patch("src.check_links.hieu_chinh"), patch("src.check_links.kiem", return_value=("CON_TIN", 6000, "KHOP")) as check:
            check_links(self.root)
            check_links(self.root)
            self.assertEqual(check.call_count, 1)
        self.assertFalse((folder / "BĐS_HCM_DaLoc.csv").exists())


if __name__ == "__main__":
    unittest.main()
