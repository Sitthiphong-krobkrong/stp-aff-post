"""pack_status: เลือกขั้นแรกที่ค้าง + owner + คำสั่ง"""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts import pack_status


def _st(**ok):
    checks = {k: False for k in pack_status.ORDER}
    checks.update(ok)
    return {"package": "p", "checks": checks, "next": ""}


class PackStatusTests(unittest.TestCase):
    def test_first_failing_stage(self):
        with mock.patch.object(pack_status, "queue_state", return_value=_st(ref_512=True)):
            r = pack_status.pack_report(Path("output/ready-to-post/x"))
        self.assertEqual((r["stage"], r["owner"]), ("sub_id_link", "STP"))
        self.assertIn("offer_snippet.py --packs", r["cmd"])

    def test_caption_cmd_has_pack_path(self):
        ok = dict(ref_512=True, sub_id_link=True, offer_live=True)
        with mock.patch.object(pack_status, "queue_state", return_value=_st(**ok)):
            r = pack_status.pack_report(Path("output/ready-to-post/x"))
        self.assertEqual(r["owner"], "AI")
        self.assertIn("--package output/ready-to-post/x", r["cmd"])

    def test_all_ok_goes_to_qa(self):
        with mock.patch.object(pack_status, "queue_state", return_value=_st(**{k: True for k in pack_status.ORDER})):
            self.assertEqual(pack_status.pack_report(Path("p"))["stage"], "qa_overlay")

    def test_render_empty(self):
        with tempfile.TemporaryDirectory() as t:
            with mock.patch.object(pack_status, "pending_shortlists", return_value=[]):
                self.assertIn("ไม่มี pack ค้าง", pack_status.render(Path(t)))


if __name__ == "__main__":
    unittest.main()
