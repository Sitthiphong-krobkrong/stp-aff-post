import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from scripts import notify as nt


class NotifyTests(unittest.TestCase):
    def setUp(self):
        p = patch.object(nt, "enabled", return_value=True)
        p.start()
        self.addCleanup(p.stop)

    def test_disabled_logs_only(self):
        with tempfile.TemporaryDirectory() as d, patch.object(nt, "enabled", return_value=False), \
                patch.object(nt, "LOG_PATH", Path(d) / "n.jsonl"), patch.object(nt, "send_ntfy") as ntfy, \
                patch.object(nt, "notify_mac") as mac:
            nt.notify("t", "m https://shp.ee/abc")
            ntfy.assert_not_called()
            mac.assert_not_called()
            line = (Path(d) / "n.jsonl").read_text(encoding="utf-8")
            self.assertIn('"title": "t"', line)
            self.assertNotIn("shp.ee", line)

    def test_scrub_removes_token_and_link(self):
        t = nt.scrub("tok EAAB" + "x" * 30 + " link https://shope.ee/abc และ https://s.shopee.co.th/x")
        self.assertNotIn("EAAB", t)
        self.assertNotIn("s.shopee", t)

    def test_build_request_text(self):
        r = nt.build_request("tp", "หัวข้อ", "ข้อความ", tags="x", click="https://e.com")
        self.assertEqual(r.get_method(), "POST")
        self.assertIn("/tp?", r.full_url)
        self.assertIn("click=", r.full_url)
        self.assertEqual(r.data, b"")

    def test_build_request_image_put(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "g.png"
            p.write_bytes(b"png")
            r = nt.build_request("tp", "t", "m", image=p)
            self.assertEqual(r.get_method(), "PUT")
            self.assertEqual(r.data, b"png")
            self.assertIn("filename=image.png", r.full_url)

    def test_no_topic_falls_back_to_mac(self):
        with patch.dict("os.environ", {"NTFY_TOPIC": ""}), patch.object(nt, "load_env_value", return_value=""), \
                patch.object(nt, "notify_mac") as mac:
            nt.notify("t", "m")
            mac.assert_called_once()

    def test_ntfy_error_falls_back_and_never_raises(self):
        with patch.object(nt, "load_env_value", return_value="topic"), \
                patch.object(nt.urllib.request, "urlopen", side_effect=OSError("down")), \
                patch.object(nt, "notify_mac") as mac:
            nt.notify("t", "m")
            mac.assert_called_once()

    def test_success_skips_mac(self):
        resp = MagicMock(status=200)
        resp.__enter__.return_value = resp
        env = lambda k, *a: "topic" if k == "NTFY_TOPIC" else ""  # noqa: E731
        with patch.object(nt, "load_env_value", side_effect=env), \
                patch.object(nt.urllib.request, "urlopen", return_value=resp), patch.object(nt, "notify_mac") as mac:
            nt.notify("t", "m")
            mac.assert_not_called()

    def test_init_creates_once(self):
        with tempfile.TemporaryDirectory() as d, patch.dict("os.environ", {"NTFY_TOPIC": ""}):
            env = Path(d) / ".env"
            a = nt._init_env(env)
            b = nt._init_env(env)
            self.assertEqual(a, b)
            self.assertGreaterEqual(len(a), 30)


if __name__ == "__main__":
    unittest.main()
