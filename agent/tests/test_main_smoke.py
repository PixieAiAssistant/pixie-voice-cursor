import _boot  # noqa: F401

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

HELPER = Path(__file__).with_name("main_smoke_helper.py")


class MainSmokeTest(unittest.TestCase):
    """main.py really imports (with stand-ins for audio/screen/Gemini) and its wiring is complete."""

    @classmethod
    def setUpClass(cls):
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        env.pop("GEMINI_API_KEY", None)
        proc = subprocess.run([sys.executable, str(HELPER)], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=180, cwd=str(HELPER.parent), env=env)
        marker = "@@REPORT@@"
        if marker not in proc.stdout:
            raise AssertionError(f"no report from the helper:\n{proc.stdout[-3000:]}\n{proc.stderr[-3000:]}")
        cls.report = json.loads(proc.stdout.split(marker, 1)[1].strip().splitlines()[0])

    def test_imports(self):
        self.assertNotIn("error", self.report, self.report.get("error"))
        self.assertEqual(self.report["missing_handler"], [])
        self.assertEqual(self.report["duplicates"], [])

    def test_only_windows_tools(self):
        self.assertEqual(self.report["leftovers"], [])
        for name in self.report["declared"] + self.report["mcp_tools"]:
            self.assertFalse(name.startswith("ue_") or "unreal" in name, name)


    def test_prompt_and_defaults(self):
        self.assertTrue(self.report["system_instruction_has_delegation"])
        self.assertTrue(self.report["system_instruction_has_stream"],
                        "the prompt describes the steady screen stream (1 frame every 3 s)")
        self.assertEqual(self.report["vision_tools_declared"], [],
                         "mouse_control and see_screen are removed from the tool list")
        self.assertFalse(self.report["system_instruction_has_mouse"])
        self.assertFalse(self.report["system_instruction_has_see_screen"])
        self.assertEqual(self.report["model"], "gemini-live-1")

    def test_dispatch_through_router(self):
        self.assertEqual(self.report["background_tasks_list"], "✅ No background tasks.")
        self.assertTrue(self.report["unknown"].startswith("Unknown tool: no_such_tool"), self.report["unknown"])
        self.assertIn("project_dir", self.report["claude_context_keys"])


if __name__ == "__main__":
    unittest.main()
