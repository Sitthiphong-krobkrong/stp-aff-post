"""run_claude: จำกัด built-in tools เป็นค่าเริ่มต้น และมีสวิตช์กลับแบบเดิม"""
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts import auto_gen


class ToolsetTest(unittest.TestCase):
    def _argv(self, env):
        done = subprocess.CompletedProcess([], 0, stdout='{"usage": {}, "result": "ok"}', stderr="")
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(auto_gen, "ROOT", Path(d)), \
                mock.patch.object(auto_gen, "LOG", Path(d) / "log.jsonl"), \
                mock.patch.dict("os.environ", env), \
                mock.patch.object(auto_gen.subprocess, "run", return_value=done) as run:
            auto_gen.run_claude("p", "t")
        return run.call_args.args[0]

    def test_limited_by_default(self):
        argv = self._argv({"AUTO_GEN_FULL_TOOLS": ""})
        self.assertEqual(argv[argv.index("--tools") + 1], "Bash,Read,Edit,Write")

    def test_switch_back(self):
        self.assertNotIn("--tools", self._argv({"AUTO_GEN_FULL_TOOLS": "1"}))


if __name__ == "__main__":
    unittest.main()
