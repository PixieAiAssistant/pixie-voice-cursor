"""manage_file rename and delete (the Recycle Bin), and the honesty rules of the prompt."""

import _boot  # noqa: F401

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path


HELPER = Path(__file__).with_name("main_smoke_helper.py")


class PromptAndManageFile56Test(unittest.TestCase):
    """main.py is imported in a helper process (it installs global hooks): see main_smoke_helper.py."""

    @classmethod
    def setUpClass(cls):
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        env.pop("GEMINI_API_KEY", None)
        proc = subprocess.run([sys.executable, str(HELPER)], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=180, cwd=str(HELPER.parent), env=env)
        marker = "@@REPORT@@"
        if marker not in proc.stdout:
            raise AssertionError(f"no report from the helper:\n{proc.stdout[-2000:]}\n{proc.stderr[-2000:]}")
        cls.report = json.loads(proc.stdout.split(marker, 1)[1].strip().splitlines()[0])

    def test_prompt_rules_from_the_56_run(self):
        rules = self.report.get("prompt_rules_56") or {}
        self.assertTrue(rules, "the helper reports the 5.6 prompt markers")
        for marker, present in rules.items():
            self.assertTrue(present, marker)

    def test_manage_file_rename_and_delete(self):
        info = self.report.get("manage_file_56") or {}
        self.assertTrue(info.get("rename_ok"), info)
        self.assertTrue(info.get("renamed"), "the new name exists")
        self.assertTrue(info.get("old_gone"), "the old name disappears")
        self.assertIn("Already exists", info.get("rename_existing", ""))
        self.assertTrue(info.get("kept_source"), "a failed rename leaves the source in place")
        self.assertIn("No such file", info.get("rename_missing", ""))
        self.assertTrue(info.get("delete_ok"), info)
        self.assertTrue(info.get("delete_dir_ok"), "delete removes a folder with its files")
        self.assertTrue(info.get("delete_missing", "").startswith("❌"))


if __name__ == "__main__":
    unittest.main()
