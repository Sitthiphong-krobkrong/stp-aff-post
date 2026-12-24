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

    def test_bash_limited_to_pipeline_scripts(self):
        argv = self._argv({"AUTO_GEN_FULL_TOOLS": ""})
        allowed = argv[argv.index("--allowedTools") + 1]
        self.assertNotIn("Bash(python3:*)", allowed)
        self.assertNotIn("Bash(cat", allowed)
        self.assertIn("Bash(python3 scripts/pipeline.py:*)", allowed)

    def test_secret_files_denied(self):
        argv = self._argv({"AUTO_GEN_FULL_TOOLS": "1"})
        deny = argv[argv.index("--disallowedTools") + 1]
        for t in ("Read(./.env)", "Read(./.shopee_session.json)", "Write(./.env)"):
            self.assertIn(t, deny)

    def test_prompt_scripts_all_allowed(self):
        """ทุก script ที่ prompt สั่งรันต้องอยู่ใน allowlist (กัน gen ค้างเพราะ permission)"""
        import re
        found = set(re.findall(r"python3 (scripts/[a-z_]+\.py)", auto_gen.CAPTION_BRIEF_PROMPT + auto_gen.QA_PROMPT))
        found.discard("scripts/auto_gen.py")
        for f in found:
            self.assertIn(f"Bash(python3 {f}:*)", auto_gen.AI_TOOLS, f)


if __name__ == "__main__":
    unittest.main()
