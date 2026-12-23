"""The tool router and the zones it protects: files Pixie and her second brain must not edit at the same time."""

import _boot  # noqa: F401

import asyncio
import unittest

import resource_locks
from resource_locks import LockManager
from tool_router import ToolRouter


class RouterTest(unittest.TestCase):
    def setUp(self):
        self.locks = LockManager()
        self.router = ToolRouter(lock_manager=self.locks)
        self.calls = []

        def tool(name, result):
            self.router.register(name, lambda args: (self.calls.append(name), result)[1])
        tool("open_app", "✅ opened")
        tool("window_control", "✅ closed")
        tool("manage_file", "✅ written")
        tool("type_text", "❌ no field")

    def run_tool(self, name, args):
        return asyncio.run(self.router.dispatch(name, args))

    def test_unknown_tool(self):
        self.assertTrue(self.run_tool("nope", {}).startswith("Unknown tool: nope"))

    def test_the_same_call_twice_runs_once(self):
        self.run_tool("open_app", {"app_name": "notepad"})
        self.assertIn("DUPLICATE SKIPPED", self.run_tool("open_app", {"app_name": "notepad"}))
        self.assertEqual(self.calls, ["open_app"])

    def test_open_close_open_runs_three_times(self):
        for name in ("open_app", "window_control", "open_app"):
            self.run_tool(name, {"app_name": "notepad"})
        self.assertEqual(self.calls, ["open_app", "window_control", "open_app"])

    def test_a_failed_call_is_not_repeated_unchanged(self):
        self.run_tool("type_text", {"text": "a"})
        self.assertIn("NOT run again", self.run_tool("type_text", {"text": "a"}))

    def test_a_file_the_second_brain_works_on_is_protected(self):
        args = {"action": "write", "path": "C:/work/a.txt", "content": "x"}
        zone = resource_locks.tool_resources("manage_file", args)
        self.assertTrue(zone)
        self.assertEqual(resource_locks.tool_resources("manage_file", {"action": "read", "path": "C:/work/a.txt"}), [])
        self.assertIsNone(self.locks.acquire("claude:7", zone, "edit a.txt"))
        text = self.run_tool("manage_file", args)
        self.assertNotIn("manage_file", self.calls, text)
        self.locks.release("claude:7")
        self.run_tool("manage_file", dict(args, content="y"))
        self.assertEqual(self.calls, ["manage_file"])


if __name__ == "__main__":
    unittest.main()
