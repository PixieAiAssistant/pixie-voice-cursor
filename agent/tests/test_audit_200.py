"""Content tools and second-brain fixes."""

from __future__ import annotations

import _boot  # noqa: F401  (first)

import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

import content_tools
import tool_router


class Blender(unittest.TestCase):
    """Runs a stand-in for Blender: Python itself, started exactly like Blender by a background task."""

    def run_as_brain(self, body: str, out: Path):
        fake = _boot.tmpdir("fakebl") / "blender.py"
        fake.write_text(body, encoding="utf-8")
        real = subprocess.Popen
        with mock.patch.object(content_tools, "find_blender", lambda config=None: "blender.exe"), \
                mock.patch.object(content_tools.subprocess, "Popen",
                                  lambda cmd, **kw: real([sys.executable, str(fake)], **kw)):
            token = tool_router.current_cancel.set(lambda: False)
            try:
                return content_tools.run_blender("pixie_export()", output=str(out), config={}, timeout=20)
            finally:
                tool_router.current_cancel.reset(token)

    EXPORT = ("import os; p = os.environ['PIXIE_BLENDER_OUT']\n"
              "for _ in range(4000): print('x' * 60)\n"           # more than a pipe holds
              "open(p, 'w').write('mesh'); print('PIXIE_EXPORTED ' + p)\n")

    def test_a_talkative_blender_of_a_background_task_finishes(self):
        out = _boot.tmpdir("blout") / "a.fbx"
        self.assertEqual(self.run_as_brain(self.EXPORT, out)["file"], str(out))

    def test_an_old_file_is_not_a_result(self):
        out = _boot.tmpdir("blold") / "a.fbx"
        out.write_text("old", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "did not export"):
            self.run_as_brain("print('nothing')", out)


class Textures(unittest.TestCase):
    def rows(self, pattern, scale, size=128):
        return content_tools._texture(pattern, size, (255, 255, 255), (0, 0, 0), scale, 1)[0]

    def test_patterns_continue_over_the_edges(self):
        for pattern, scale in (("bricks", .9), ("stripes", .8), ("hexagons", .8), ("checker", 1.0)):
            rows = self.rows(pattern, scale)
            jump = lambda a, b: sum(abs(x - y) for x, y in zip(a, b)) / len(a)          # noqa: E731
            inside = max(jump(rows[i], rows[i + 1]) for i in range(len(rows) - 1))
            self.assertLessEqual(jump(rows[-1], rows[0]), inside + 1, pattern)
            columns = [bytes(r[x * 3] for r in rows) for x in range(len(rows))]
            inside = max(jump(columns[i], columns[i + 1]) for i in range(len(columns) - 1))
            self.assertLessEqual(jump(columns[-1], columns[0]), inside + 1, pattern)


if __name__ == "__main__":
    unittest.main()
