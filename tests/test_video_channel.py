"""ช่อง Reels (-V): Sub ID, snippet, apply, report แยกจากโพสต์รูป A/B"""
import json
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from scripts import auto_tune, browser_link, offer_snippet
from scripts import weekly_report as wr
from scripts.ab_variant import parse_variant, video_sub_id
from scripts.sub_id import sub_id_problem

TZ = ZoneInfo("Asia/Bangkok")
IID = "12345678901"
PHOTO = f"STPPicks-Fan-{IID}-FB20261213-A"
VID = f"STPPicks-Fan-{IID}-FB20261213-V"


class SubIdTest(unittest.TestCase):
    def test_parse_and_build(self):
        self.assertEqual(parse_variant(VID), "V")
        self.assertEqual(parse_variant(PHOTO), "A")
        self.assertEqual(video_sub_id(PHOTO), VID)
        self.assertEqual(video_sub_id(VID), VID)
        self.assertEqual(video_sub_id(f"STPPicks-Fan-{IID}-FB20261213"), VID)

    def test_gates_keep_channels_apart(self):
        self.assertIsNone(sub_id_problem(PHOTO, IID))
        self.assertIsNone(sub_id_problem(VID, IID, video=True))
        self.assertIn("-V", sub_id_problem(VID, IID))               # รูปห้ามใช้ -V
        self.assertIn("-V", sub_id_problem(PHOTO, IID, video=True))  # Reels ต้อง -V
        self.assertIn("ไม่ตรง", sub_id_problem(VID, "99999999999", video=True))  # ต้องมี item ID ที่ตรง


def _pack(root: Path, sub: str, **extra) -> Path:
    d = root / "ready-to-post" / "2026-12-13_1200-fan"
    d.mkdir(parents=True)
    j = {"item_id": IID, "shop_id": "55", "product_type": "fan", "target_post_date": "2026-12-13",
         "affiliate_link": "https://s.shopee.co.th/a", "sub_id": sub, "ab_variant": "A"}
    j.update(extra)
    (d / "product.json").write_text(json.dumps(j), encoding="utf-8")
    return d


class SnippetTest(unittest.TestCase):
    def test_parse_force_v_keeps_ab_state_untouched(self):
        self.assertEqual(offer_snippet.parse_force(f"{IID}:55:fan:2026-12-13:V")[4], "V")

    def test_video_packs_only_recommended_without_link(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            _pack(root, PHOTO, video_recommended=True)
            specs = offer_snippet.video_packs_needing_link(root, today=date(2026, 12, 11))
            self.assertEqual(specs, [[IID, "55", "Fan", "FB20261213", "V"]])
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            _pack(root, PHOTO, video_recommended=True, video_sub_id=VID)
            self.assertEqual(offer_snippet.video_packs_needing_link(root, today=date(2026, 12, 11)), [])
        with tempfile.TemporaryDirectory() as d:
            _pack(Path(d), PHOTO)  # ไม่ได้ถูกเลือกทำคลิป
            self.assertEqual(offer_snippet.video_packs_needing_link(Path(d), today=date(2026, 12, 11)), [])


class ApplyTest(unittest.TestCase):
    def _verify(self, items):
        class R:
            matched = True
            def to_dict(self): return {}
        return [R() for _ in items]

    def test_video_link_stored_separately(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            pack = _pack(root, PHOTO)
            lf = root / "links.json"
            lf.write_text(json.dumps({"products": {}, "links": {
                IID: {"link": "https://s.shopee.co.th/a2", "sub_id": PHOTO},
                f"{IID}:V": {"link": "https://s.shopee.co.th/v", "sub_id": VID}}}), encoding="utf-8")
            out = browser_link.apply_links(lf, [pack], verify=self._verify)
            self.assertEqual(out[f"{pack.name}#V"], "ok")
            pj = json.loads((pack / "product.json").read_text())
            self.assertEqual(pj["video_sub_id"], VID)
            self.assertEqual(pj["video_affiliate_link"], "https://s.shopee.co.th/v")
            self.assertEqual(pj["sub_id"], PHOTO)
            self.assertEqual(pj["ab_variant"], "A")

    def test_video_only_pack_keeps_photo_link(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            pack = _pack(root, PHOTO)
            lf = root / "links.json"
            lf.write_text(json.dumps({"products": {}, "links": {
                IID: {"link": "https://s.shopee.co.th/new", "sub_id": PHOTO},
                f"{IID}:V": {"link": "https://s.shopee.co.th/v", "sub_id": VID}}}), encoding="utf-8")
            browser_link.apply_links(lf, [pack], verify=self._verify, video_only={pack.name})
            pj = json.loads((pack / "product.json").read_text())
            self.assertEqual(pj["affiliate_link"], "https://s.shopee.co.th/a")  # ไม่ถูกทับ
            self.assertEqual(pj["video_sub_id"], VID)

    def test_non_v_sub_id_rejected_for_video_slot(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            pack = _pack(root, PHOTO)
            lf = root / "links.json"
            lf.write_text(json.dumps({"products": {}, "links": {f"{IID}:V": {"link": "https://s.shopee.co.th/v", "sub_id": PHOTO}}}), encoding="utf-8")
            out = browser_link.apply_links(lf, [pack], verify=self._verify)
            self.assertEqual(out[f"{pack.name}#V"], "sub_id_not_video")
            self.assertNotIn("video_sub_id", json.loads((pack / "product.json").read_text()))


class ReportTest(unittest.TestCase):
    def test_v_clicks_not_in_photo_post_and_credits(self):
        now = datetime(2026, 12, 14, 8, 0, tzinfo=TZ)
        when = datetime(2026, 12, 13, 12, 0, tzinfo=TZ)
        post = {"folder": "p", "when": when, "slot": "12:00", "item_id": IID, "name": "fan", "sub_id": PHOTO,
                "variant": "A", "hook": "h", "hook_full": "h", "fb_id": None, "reel": True,
                "video_credits": 50.0, "video_when": when.replace(hour=22)}
        t = lambda h: datetime(2026, 12, 13, h, 5, tzinfo=TZ)
        clicks = [{"t": t(13), "sub": PHOTO, "item_id": IID, "variant": "A", "ref": "Facebook"},
                  {"t": t(23), "sub": VID, "item_id": IID, "variant": "V", "ref": "Facebook"},
                  {"t": t(21), "sub": VID, "item_id": IID, "variant": "V", "ref": "Facebook"}]  # ก่อน Reels 22:00 = pre
        md = wr.build([post], clicks, {}, {}, {}, 7, now)
        self.assertEqual(post["clicks"], 1)  # เฉพาะ A
        self.assertEqual(post["video_clicks"], 1)
        self.assertIn("FB Reels (-V) | 1 | 1 (ทั้งหมด 2)", md)
        self.assertIn("50 Flow credits", md)
        self.assertIn("credits ต่อคลิก 50", md)
        self.assertIn("Reels 1)", wr.notify_text([post]))

    def test_auto_tune_ignores_v(self):
        import inspect
        self.assertIn('!= "V"', inspect.getsource(auto_tune.collect))


if __name__ == "__main__":
    unittest.main()
