"""Programs, windows and paths."""

import _boot  # noqa: F401

import os
import unittest
from unittest import mock

import win_apps


class WinAppsTest(unittest.TestCase):
    def setUp(self):
        win_apps._recent_windows.clear()

    def test_aliases_and_web_entries(self):
        apps = [
            {"name": "Telegram Desktop", "app_id": "Telegram.TelegramDesktop_abc!App"},
            {"name": "Google Chrome", "app_id": "{x}\\Google\\Chrome\\Application\\chrome.exe"},
            {"name": "Some Portal", "app_id": "https://portal.example.com", "web": True},
        ]
        res = win_apps.match_apps("телеграм", apps)
        self.assertTrue(res)
        self.assertEqual(res[0][1]["name"], "Telegram Desktop")
        res2 = win_apps.match_apps("хром", apps)
        self.assertEqual(res2[0][1]["name"], "Google Chrome")
        self.assertEqual(win_apps.match_apps("Portal", apps), [], "a web shortcut is never an installed program")

    def test_open_app_refuses_web_request(self):
        res = win_apps.open_app("Discord Web")
        self.assertTrue(res.startswith("❌"), res)
        self.assertIn("open_url", res)

    def test_remembered_window_is_found_by_app_name(self):
        win_apps._remember_window("Calculator", 4242, "Калькулятор")
        with mock.patch.object(win_apps, "_window_alive", return_value=True), \
                mock.patch.object(win_apps.user32, "GetForegroundWindow", return_value=0), \
                mock.patch.object(win_apps, "top_windows", return_value=[]), \
                mock.patch.object(win_apps, "_title", return_value="Калькулятор"):
            hit = win_apps.find_window("Calculator")
        self.assertEqual(hit, (4242, "Калькулятор"))

    def test_close_by_name_no_window_is_not_success(self):
        with mock.patch.object(win_apps, "_windows_matching", return_value=[]), \
                mock.patch.object(win_apps, "_kill_processes_by_name", return_value=""):
            res = win_apps.close_by_name("Calculator")
        self.assertTrue(res.startswith("❌"), res)
        self.assertIn("nothing was closed", res)

    def test_close_by_name_closes_politely_and_verifies(self):
        hit = [(111, "Калькулятор", 222, "CalculatorApp")]
        with mock.patch.object(win_apps, "_windows_matching", return_value=hit), \
                mock.patch.object(win_apps._u32e, "PostMessageW") as post, \
                mock.patch.object(win_apps, "kill_pid_verified") as kill, \
                mock.patch.object(win_apps, "_window_alive", return_value=False):
            res = win_apps.close_by_name("Calculator")
        self.assertTrue(res.startswith("✅"), res)
        self.assertIn("verified", res)
        post.assert_called_once_with(111, win_apps.WM_CLOSE, 0, 0)
        kill.assert_not_called()

    def test_paths_decode_and_system_info(self):
        home = os.path.expanduser("~")
        self.assertEqual(win_apps.resolve_file_path("~/Downloads/plan.txt"),
                         os.path.normpath(os.path.join(home, "Downloads", "plan.txt")))
        self.assertEqual(win_apps.resolve_file_path("Downloads/plan.txt"),
                         os.path.normpath(os.path.join(home, "Downloads", "plan.txt")))
        self.assertEqual(win_apps.resolve_file_path("%USERPROFILE%/Desktop/a.txt"),
                         os.path.normpath(os.path.join(home, "Desktop", "a.txt")))
        self.assertEqual(win_apps.resolve_file_path(""), "")
        self.assertEqual(win_apps.decode_console_output("Привет".encode("utf-8")), "Привет")
        info = win_apps.windows_info()
        self.assertIn("Downloads", info["downloads"])
        self.assertTrue(info["os"].startswith("Windows"))


class PromptAndSourceTest(unittest.TestCase):

    def test_win_apps_source_has_no_url_shortcuts_and_never_falls_back_to_browser(self):
        from pathlib import Path
        src = (Path(__file__).resolve().parent.parent / "win_apps.py").read_text(encoding="utf-8")
        # Desktop .url shortcuts are read, but only non-web schemes (steam://...) count as programs.
        self.assertTrue(win_apps._classify({"name": "Site", "target": "https://example.com"}).get("web"))
        self.assertTrue(win_apps._classify({"name": "Dota 2", "target": "steam://rungameid/570"}).get("protocol"))
        self.assertIn("Do NOT open a website or browser yourself", src)
        self.assertIn("nothing was closed", src)


if __name__ == "__main__":
    unittest.main()
