"""manage_file action=mkdir and the guard against writing over a folder."""

import _boot  # noqa: F401

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path


HELPER = Path(__file__).with_name("main_smoke_helper.py")


class PromptAndManageFile57Test(unittest.TestCase):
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

    def test_manage_file_mkdir_and_write_guard(self):
        info = self.report.get("manage_file_57") or {}
        self.assertTrue(info.get("mkdir_ok"), info)
        self.assertTrue(info.get("is_dir"), "action=mkdir makes a folder")
        self.assertIn("FOLDER", info.get("write_on_folder", ""), "write on a folder path must not make a file")
        self.assertTrue(info.get("write_file_ok"), info)
        self.assertEqual(info.get("file_body"), "привет")
        self.assertIn("FILE already exists", info.get("mkdir_on_file", ""))

    def test_declaration_offers_mkdir(self):
        self.assertIn("mkdir", self.report.get("manage_file_action_desc", ""))


if __name__ == "__main__":
    unittest.main()


