import json
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

from scripts import run_log


class RunLogTest(unittest.TestCase):
    def test_parse_codex_tokens(self):
        self.assertEqual(run_log.parse_codex_tokens("...\ntokens used\n12,345\n"), 12345)
        self.assertEqual(run_log.parse_codex_tokens("tokens used: 10\ntokens used: 20"), 20)
        self.assertIsNone(run_log.parse_codex_tokens("nothing"))

    def test_add_tokens_unknown_sticks(self):
        run_log._tokens["value"] = 0
        run_log.add_tokens(5)
        run_log.add_tokens(None)
        run_log.add_tokens(3)
        self.assertIsNone(run_log._tokens["value"])

    def test_run_logged_records_exit_and_hides_values(self):
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / "run.jsonl"

            def fn():
                raise SystemExit(1)

            argv = ["x", "prepare", "--date", "2026-12-15", "--token=SECRET"]
            with mock.patch.object(run_log, "LOG_PATH", log), mock.patch.object(sys, "argv", argv):
                with self.assertRaises(SystemExit):
                    run_log.run_logged("pipeline", fn)
            row = json.loads(log.read_text().splitlines()[0])
            self.assertEqual(row["status"], 1)
            self.assertEqual(row["tokens"], 0)
            self.assertTrue(row["command"].startswith("pipeline prepare --date"))
            self.assertNotIn("2026-12-15", row["command"])
            self.assertNotIn("SECRET", row["command"])

    def test_summarize(self):
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / "run.jsonl"
            run_log.record("pipeline queue", 1.0, 0, 0, path=log)
            run_log.record("gen_images --run", 60.0, 0, 5000, path=log)
            run_log.record("gen_images --run", 40.0, 1, None, path=log)
            s = run_log.summarize(7, path=log, now=datetime.now(run_log.TZ))
            self.assertEqual(s["runs"], 3)
            self.assertEqual(s["tokens"], 5000)
            self.assertEqual(s["tokens_unknown_runs"], 1)
            g = s["by_command"]["gen_images --run"]
            self.assertEqual((g["runs"], g["failed"], g["avg_s"]), (2, 1, 50.0))


if __name__ == "__main__":
    unittest.main()
