"""Closing only what Pixie opened, web versions of installed programs, misheard folders."""

import _boot  # noqa: F401

import os
import tempfile
import unittest
from unittest import mock

import win_apps


class CloseOpenedKeepsFocusedWindowsTest(unittest.TestCase):
    def setUp(self):
        win_apps._recent_windows.clear()
        win_apps._opened_docs.clear()
        win_apps._launchers_started.clear()
        win_apps._preexisting.clear()

    def tearDown(self):
        win_apps._preexisting.clear()
        win_apps._recent_windows.clear()
        win_apps._opened_docs.clear()


    def test_reactivated_window_of_a_running_program_is_kept_but_a_new_one_is_closed(self):
        app = {"name": "Calculator", "target": "calc.exe"}
        for hwnd, existed in ((31, True), (32, False)):
            before = [(31, "Калькулятор")] if existed else []
            with mock.patch.object(win_apps, "top_windows", return_value=before), \
                    mock.patch.object(win_apps, "_launch"), \
                    mock.patch.object(win_apps, "_wait_window", return_value=(hwnd, "Калькулятор")), \
                    mock.patch.object(win_apps, "_is_shell_error", return_value=False), \
                    mock.patch.object(win_apps, "_exe_stem_of", return_value="calculatorapp"), \
                    mock.patch.object(win_apps, "force_foreground", return_value=True), \
                    mock.patch.object(win_apps.user32, "GetForegroundWindow", return_value=0):
                win_apps._start_and_wait(app, "калькулятор")
            self.assertEqual(hwnd in win_apps._preexisting, existed)

    def test_a_reused_notepad_window_is_preexisting_and_its_new_tab_is_remembered(self):
        """Notepad was already open: the window is the user's (close_opened leaves it), the TAB Pixie added is
        remembered, so close_opened can close that tab while it is the one on screen."""
        app = {"name": "Notepad", "target": "notepad.exe"}
        with mock.patch.object(win_apps, "top_windows", return_value=[(41, "doc — Блокнот")]), \
                mock.patch.object(win_apps, "_launch"), \
                mock.patch.object(win_apps, "_wait_window", return_value=(41, "Без имени — Блокнот")), \
                mock.patch.object(win_apps, "_is_shell_error", return_value=False), \
                mock.patch.object(win_apps, "_exe_stem_of", return_value="notepad"), \
                mock.patch.object(win_apps, "_ensure_fresh_notepad_tab", return_value="Без имени — Блокнот"), \
                mock.patch.object(win_apps, "force_foreground", return_value=True), \
                mock.patch.object(win_apps.user32, "GetForegroundWindow", return_value=0):
            win_apps._start_and_wait(app, "блокнот")
        self.assertIn(41, win_apps._preexisting)
        self.assertEqual(win_apps._opened_docs.get(41), "Без имени — Блокнот")


class WebVersionOfInstalledProgramTest(unittest.TestCase):
    APPS = [{"name": "Telegram Desktop", "target": r"C:\Users\u\AppData\Roaming\Telegram Desktop\Telegram.exe"},
            {"name": "Discord", "app_id": "com.squirrel.Discord.Discord"}]

    def test_web_telegram_start_page_opens_the_desktop_program(self):
        with mock.patch.object(win_apps, "installed_apps", return_value=self.APPS), \
                mock.patch.object(win_apps, "open_app", return_value="✅ Opened «Telegram Desktop»") as app, \
                mock.patch.object(win_apps.os, "startfile", create=True) as start:
            res = win_apps.open_url("https://web.telegram.org/a/")
        app.assert_called_once_with("Telegram Desktop")
        start.assert_not_called()
        self.assertIn("web_version=true", res)

    def test_explicit_web_version_opens_the_browser(self):
        with mock.patch.object(win_apps, "installed_apps", return_value=self.APPS), \
                mock.patch.object(win_apps, "open_app") as app, \
                mock.patch.object(win_apps.os, "startfile", create=True) as start:
            res = win_apps.open_url("https://web.telegram.org", web_version=True)
        app.assert_not_called()
        start.assert_called_once()
        self.assertTrue(res.startswith("✅ Opened in the default browser"), res)

    def test_a_specific_page_or_a_missing_program_stays_a_website(self):
        with mock.patch.object(win_apps, "installed_apps", return_value=self.APPS), \
                mock.patch.object(win_apps, "open_app") as app, \
                mock.patch.object(win_apps.os, "startfile", create=True) as start:
            win_apps.open_url("https://discord.com/channels/123/456")      # a channel link
            win_apps.open_url("https://open.spotify.com")                   # Spotify is not installed
            win_apps.open_url("https://www.youtube.com/results?search_query=x")
        app.assert_not_called()
        self.assertEqual(start.call_count, 3)

    def test_discord_app_page_opens_discord(self):
        with mock.patch.object(win_apps, "installed_apps", return_value=self.APPS), \
                mock.patch.object(win_apps, "open_app", return_value="✅ Opened «Discord»") as app, \
                mock.patch.object(win_apps.os, "startfile", create=True):
            win_apps.open_url("discord.com/app")
        app.assert_called_once_with("Discord")


class InstalledAppsFallbackTest(unittest.TestCase):
    def test_start_menu_folders_are_read_when_get_startapps_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            progs = os.path.join(tmp, "Microsoft", "Windows", "Start Menu", "Programs", "Telegram Desktop")
            os.makedirs(progs)
            open(os.path.join(progs, "Telegram.lnk"), "w").close()
            env = {"ProgramData": tmp, "APPDATA": os.path.join(tmp, "none")}
            with mock.patch.dict(os.environ, env), \
                    mock.patch.object(win_apps.subprocess, "run", side_effect=OSError("powershell missing")), \
                    mock.patch.object(win_apps, "_shortcut_apps", return_value=[]), \
                    mock.patch.object(win_apps, "_registry_app_paths", return_value=[]), \
                    mock.patch.object(win_apps, "_steam_library_apps", return_value=[]), \
                    mock.patch.object(win_apps, "_epic_library_apps", return_value=[]):
                apps = win_apps.installed_apps(refresh=True)
            self.assertIn("Telegram", [a["name"] for a in apps])
            # a failed scan is retried soon, not kept for the whole cache period
            self.assertLess(win_apps._apps_cache["time"], win_apps.time.time() - win_apps._CACHE_TTL + 120)
        win_apps._apps_cache.update(time=0.0, apps=[])

    def test_browser_web_app_loses_to_the_desktop_program(self):
        apps = [win_apps._mark_browser_app({"name": "Spotify", "app_id": "Chrome._crx_" + "a" * 32}),
                win_apps._mark_browser_app({"name": "Spotify", "app_id": "SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify"})]
        self.assertTrue(apps[0].get("browser_app"))
        self.assertFalse(apps[1].get("browser_app"))
        best = win_apps.match_apps("спотифай", apps) or win_apps.match_apps("Spotify", apps)
        self.assertEqual(best[0][1]["app_id"], apps[1]["app_id"])


class MisheardFolderTest(unittest.TestCase):
    def test_looks_like_squeezed_names(self):
        self.assertTrue(win_apps._looks_like("piki test", "pixie_test"))
        self.assertTrue(win_apps._looks_like("test", "pixie_test"))
        self.assertFalse(win_apps._looks_like("заметки", "pixie_test"))

    def test_profile_hint_names_the_desktop_folder(self):
        """E2.1: «pixie_test» heard as «test»: the hint must point at Desktop\\pixie_test, not the profile root."""
        with tempfile.TemporaryDirectory() as home:
            os.makedirs(os.path.join(home, "Desktop", "pixie_test"))
            with mock.patch.object(win_apps.os.path, "expanduser",
                                   side_effect=lambda p: p.replace("~", home, 1) if p.startswith("~") else p), \
                    mock.patch.dict(os.environ, {"OneDrive": ""}):
                why = win_apps.new_profile_folder_reason("test/заметки", os.path.join(home, "test", "заметки"))
            self.assertIn(os.path.join(home, "Desktop", "pixie_test"), why)
            self.assertIn("ASK", why)


if __name__ == "__main__":
    unittest.main()
