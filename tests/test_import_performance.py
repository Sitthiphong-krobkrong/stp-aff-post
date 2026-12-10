"""
Tests: import_performance — parse Sub_id ทุก format, idempotent import, conversion report
"""

import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import import_performance as ip


def _write_csv(path: Path, headers: list[str], rows: list[list[str]]) -> None:
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(headers)
        w.writerows(rows)


class ParseItemIdTests(unittest.TestCase):
    def test_v2_four_field(self):
        self.assertEqual(ip.parse_item_id("STPPicks-TrashBin-41728392854-FB20261213-"), "41728392854")

    def test_v1_merged_field(self):
        self.assertEqual(ip.parse_item_id("STPPicks-24814615774FB20261208---"), "24814615774")

    def test_legacy_name_uses_map(self):
        legacy = {ip._norm_key("STPPicks-TrashBinFB20261203"): "41728392854"}
        self.assertEqual(ip.parse_item_id("STPPicks-TrashBinFB20261203---", legacy), "41728392854")

    def test_unknown_returns_none(self):
        self.assertIsNone(ip.parse_item_id("----"))
        self.assertIsNone(ip.parse_item_id("STPPicksFB1205----", {}))

    def test_short_number_is_not_item_id(self):
        self.assertIsNone(ip.parse_item_id("STPPicks-12345-FB20261213"))


class ImportTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self._patches = [
            patch.object(ip, "PERFORMANCE_PATH", self.root / "performance.json"),
            patch.object(ip, "SEEN_PATH", self.root / "seen.json"),
            patch.object(ip, "build_legacy_sub_id_map", return_value={}),
        ]
        for p in self._patches:
            p.start()

    def tearDown(self):
        for p in self._patches:
            p.stop()
        self._tmp.cleanup()

    def _perf(self) -> dict:
        return json.loads((self.root / "performance.json").read_text(encoding="utf-8"))

    def test_click_log_split_by_referrer_and_idempotent(self):
        f = self.root / "click.csv"
        _write_csv(f, ["รหัสคลิก", "เวลาคลิก", "ภาคที่คลิก", "Sub_id", "อ้างอิง"], [
            ["c1", "2026-12-09 10:00:00", "Thailand", "STPPicks-Fan-11111111-FB20261209-", "Facebook"],
            ["c2", "2026-12-09 10:01:00", "Thailand", "STPPicks-Fan-11111111-FB20261209-", "Others"],
            ["c3", "2026-12-09 10:02:00", "Thailand", "----", "Facebook"],
        ])
        ip.import_csv(str(f))
        ip.import_csv(str(f))  # import ซ้ำต้องไม่นับเพิ่ม
        e = self._perf()["11111111"]
        self.assertEqual((e["clicks"], e["clicks_facebook"], e["clicks_other"]), (2, 1, 1))

    def test_rebuild_resets_counts(self):
        f = self.root / "click.csv"
        _write_csv(f, ["รหัสคลิก", "Sub_id", "อ้างอิง"], [["c1", "STPPicks-X-22222222-FB20261209-", "Facebook"]])
        ip.import_csv(str(f))
        ip.import_csv(str(f), rebuild=True)
        self.assertEqual(self._perf()["22222222"]["clicks"], 1)

    def test_conversion_report_with_split_sub_id_fields(self):
        f = self.root / "conv.csv"
        _write_csv(
            f,
            ["รหัสการสั่งซื้อ", "สถานะการสั่งซื้อ", "Item id", "Sub_id1", "Sub_id2", "Sub_id3", "Sub_id4",
             "Sub_id5", "ค่าคอมมิชชั่นสุทธิของ Affiliate(฿)"],
            [
                ["O1", "สำเร็จ", "33333333", "STPPicks", "TrashBin", "33333333", "FB20261213", "", "57.97"],
                ["O2", "รอดำเนินการ", "44444444", "STPPicks", "TrashBin", "33333333", "FB20261213", "", "1,200.5"],
                ["O3", "ยกเลิก", "33333333", "STPPicks", "TrashBin", "33333333", "FB20261213", "", "50"],
            ],
        )
        ip.import_csv(str(f))
        ip.import_csv(str(f))
        e = self._perf()["33333333"]
        self.assertEqual(e["orders"], 2)
        self.assertAlmostEqual(e["revenue_thb"], 1258.47)
        self.assertEqual(e["cross_sell_item_ids"], ["44444444"])

    def test_unknown_format_returns_zero(self):
        f = self.root / "x.csv"
        _write_csv(f, ["foo", "bar"], [["1", "2"]])
        self.assertEqual(ip.import_csv(str(f)), 0)


class LegacyMapTests(unittest.TestCase):
    def test_build_from_product_json(self):
        with tempfile.TemporaryDirectory() as d:
            pkg = Path(d) / "output" / "published" / "2026-12-03-trash"
            pkg.mkdir(parents=True)
            (pkg / "product.json").write_text(json.dumps({
                "item_id": "41728392854", "sub_id": "STPPicks-TrashBinFB20261203",
            }))
            mapping = ip.build_legacy_sub_id_map(Path(d))
        self.assertEqual(ip.parse_item_id("STPPicks-TrashBinFB20261203---", mapping), "41728392854")


if __name__ == "__main__":
    unittest.main()
