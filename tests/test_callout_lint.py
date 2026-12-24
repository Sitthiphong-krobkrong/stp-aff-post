"""CALLOUT RULE v2: บรรยายตรงๆ 4-7 คำ ไม่มีคำเสริม"""
import json
import tempfile
import unittest
from pathlib import Path

from scripts.callout_lint import lint_package, lint_text


class CalloutText(unittest.TestCase):
    def test_plain_description_passes(self):
        self.assertEqual(lint_text("เปิดฝา\nใส่ผ้าได้"), [])

    def test_filler_connector_overclaim_and_length(self):
        self.assertTrue(any("คำเสริม" in e for e in lint_text("ช็อกมาก\nเปิดถัง")))
        self.assertTrue(any("ตัวเชื่อม" in e for e in lint_text("เลยลองตัวนี้\nผ้าหนา")))
        self.assertTrue(any("overclaim" in e for e in lint_text("ผ้าหนา\nดีที่สุดแล้ว")))
        self.assertTrue(any("สั้น" in e for e in lint_text("ถัง")))
        self.assertTrue(any("ยาว" in e for e in lint_text("ผ้าม่านหนาสีเทาแขวนที่หน้าต่างห้องนอน")))
        self.assertTrue(any("บรรทัด" in e for e in lint_text("ผ้าหนา\nแขวนหน้าต่าง\nสีเทา")))


class CalloutPack(unittest.TestCase):
    def test_pack_roles_and_duplicates(self):
        with tempfile.TemporaryDirectory() as d:
            pk = Path(d)
            (pk / "product.json").write_text(json.dumps({"layout": "ba-v1"}))
            texts = ["ผ้าห่มกองมุมห้อง", "กล่องใสมีฝาหน้า", "เปิดฝาหยิบผ้า", "ผ้าห่มในกล่อง"]
            names = ["1-problem.png", "2-product.png", "3-in-use.png", "4-result.png"]
            co = {n: [{"text": t}] for n, t in zip(names, texts)}
            (pk / "post.json").write_text(json.dumps({"image_callouts": co}))
            self.assertTrue(lint_package(pk)["ok"])
            co["4-result.png"] = [{"text": texts[0]}]
            (pk / "post.json").write_text(json.dumps({"image_callouts": co}))
            self.assertTrue(any("ซ้ำ" in e for e in lint_package(pk)["errors"]))


class VisibleWidth(unittest.TestCase):
    def test_thai_marks_not_counted_in_width(self):
        from scripts.callout_lint import visible_len
        self.assertEqual(visible_len("ยังต้องเช็ดน้ำต่อ"), 12)   # 17 code point, 5 combining marks
        self.assertEqual(lint_text("ล้างจานเสร็จ\nยังต้องเช็ดน้ำต่อ"), [])   # STP approved 22 ธ.ค.
        self.assertTrue(any("ยาวเกิน" in e for e in lint_text("ผ้าม่านหนาสีเทาแขวนที่หน้าต่างห้องนอน")))
