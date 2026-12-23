"""Notepad tabs, waiting for windows, elevated windows, matching program names."""

import _boot  # noqa: F401

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import claude_tools
import win_apps


class NotepadTabsTest(unittest.TestCase):
    """Windows 11 Notepad keeps its documents as tabs of one window. Since 2026-12-22 there is no «Pixie's own tab»
    tracking: a named document is closed as the active tab (Ctrl+W), the program name closes the window."""

    def setUp(self):
        win_apps._opened_docs.clear()
        win_apps._recent_windows.clear()

    def test_tab_key_ignores_unsaved_marks(self):
        self.assertEqual(win_apps._tab_key("*Без имени — Блокнот"), win_apps._tab_key("Без имени — Блокнот"))
        self.assertEqual(win_apps._tab_key("● notes.txt - Notepad"), "notes.txt - notepad")

    def test_document_name_vs_program_name(self):
        self.assertTrue(win_apps._names_document("важно", "*важно.md — Блокнот"))
        self.assertTrue(win_apps._names_document("важно.md", "важно.md — Блокнот"))
        self.assertFalse(win_apps._names_document("блокнот", "важно.md — Блокнот"))
        self.assertFalse(win_apps._names_document("notepad", "notes.txt - Notepad"))
        self.assertTrue(win_apps._names_document("notes.txt", "notes.txt - Notepad"))

    def test_close_windows_closes_the_window_with_wm_close(self):
        with mock.patch.object(win_apps._u32e, "PostMessageW") as post, \
                mock.patch.object(win_apps, "_wait_until_gone"), \
                mock.patch.object(win_apps, "_window_alive", return_value=False):
            res = win_apps.close_windows([(701, "Без имени — Блокнот", 9, "Notepad")])
        post.assert_called_once_with(701, win_apps.WM_CLOSE, 0, 0)
        self.assertIn("Closed", res)

    def _close(self, titles, prompts, force=False, tap_effect=None):
        """titles: what the window shows before and after Ctrl+W; prompts: answers of the save-question lookup."""
        state = {"title": titles[0]}

        def tap(*keys):
            state["title"] = titles[1]

        def prompt(_hwnd, dont_save=False):
            answer = prompts.pop(0)
            if answer == "clicked":
                state["title"] = titles[2]
            return answer

        with mock.patch.object(win_apps, "_window_alive", return_value=True), \
                mock.patch.object(win_apps, "force_foreground", return_value=True), \
                mock.patch.object(win_apps, "_title", side_effect=lambda h: state["title"]), \
                mock.patch.object(win_apps, "_save_prompt", side_effect=prompt), \
                mock.patch.object(win_apps, "_tap", side_effect=tap) as pressed, \
                mock.patch.object(win_apps.time, "sleep"), \
                mock.patch.object(win_apps, "_wait_title", side_effect=lambda h, ok, t: ok(state["title"])):
            res = win_apps.close_notepad_tab(801, force=force)
        return res, [c[0] for c in pressed.call_args_list]

    def test_close_notepad_tab_presses_ctrl_w_once_on_the_active_tab(self):
        res, keys = self._close(["важно.md — Блокнот", "другой.md — Блокнот"], [])
        self.assertEqual(keys, [("ctrl", "w")])
        self.assertTrue(res.startswith("✅ Closed «важно.md — Блокнот»"), res)
        self.assertIn("other tabs", res)

    def test_close_notepad_tab_asks_when_the_document_wants_to_save(self):
        res, keys = self._close(["*Без имени — Блокнот"] * 2, ["asking"])
        self.assertTrue(res.startswith("⚠️"), res)
        self.assertIn("force=true", res)
        self.assertEqual(keys, [("ctrl", "w")])

    def test_next_tab_with_the_same_title_means_closed(self):
        # Two empty «Без имени» tabs: the title does not change. It used to say «still open», and with force=True it
        # pressed Tab+Enter into the user's next document.
        for title in ("Без имени — Блокнот", "*Без имени — Блокнот"):
            res, keys = self._close([title] * 2, ["none"])
            self.assertTrue(res.startswith("✅ Closed"), res)
            self.assertEqual(keys, [("ctrl", "w")])

    def test_close_notepad_tab_with_force_answers_dont_save(self):
        res, keys = self._close(["*Без имени — Блокнот"] * 2 + ["другой.md — Блокнот"],
                                ["none", "asking", "clicked"], force=True)
        self.assertTrue(res.startswith("✅ Closed «Без имени — Блокнот» WITHOUT saving"), res)
        self.assertEqual(keys, [("ctrl", "w")], "no blind Tab/Enter: the button itself is pressed")

    def test_force_answers_a_question_that_is_already_open(self):
        res, keys = self._close(["*a.txt — Блокнот"] * 2 + ["b.txt — Блокнот"], ["asking", "clicked"], force=True)
        self.assertTrue(res.startswith("✅ Closed"), res)
        self.assertEqual(keys, [])

    def test_no_key_is_pressed_when_windows_cannot_tell(self):
        res, keys = self._close(["*a.txt — Блокнот"] * 2, ["", ""], force=True)
        self.assertTrue(res.startswith("❌"), res)
        self.assertEqual(keys, [("ctrl", "w")])


class WaitWindowTest(unittest.TestCase):
    """The user's Notepad document in front was taken for "the opened Notepad" (typing went into it)."""

    def _run(self, fg, title, exe, before_titles, fg_before, timeout=0.35, name="Notepad"):
        with mock.patch.object(win_apps, "top_windows", return_value=[(fg, title)]), \
                mock.patch.object(win_apps.user32, "GetForegroundWindow", return_value=fg), \
                mock.patch.object(win_apps, "_pid", return_value=12345), \
                mock.patch.object(win_apps, "_title", return_value=title), \
                mock.patch.object(win_apps, "window_pid", return_value=12345), \
                mock.patch.object(win_apps, "_exe", return_value=exe), \
                mock.patch.object(win_apps.time, "sleep"):
            return win_apps._wait_window({fg}, name, timeout=timeout, before_titles=before_titles,
                                         fg_before=fg_before)

    def test_unchanged_user_notepad_in_front_is_not_the_new_window(self):
        hit = self._run(10, "USER_DOC.txt — Блокнот", "Notepad.exe", {10: "USER_DOC.txt — Блокнот"}, 10, timeout=2.5)
        self.assertIsNone(hit)

    def test_new_tab_in_the_same_window_is_accepted(self):
        hit = self._run(10, "Без имени — Блокнот", "Notepad.exe", {10: "USER_DOC.txt — Блокнот"}, 10)
        self.assertEqual(hit, (10, "Без имени — Блокнот"))

    def test_a_window_brought_to_front_is_accepted(self):
        hit = self._run(11, "Калькулятор", "CalculatorApp.exe", {11: "Калькулятор"}, 99, name="Calculator")
        self.assertEqual(hit, (11, "Калькулятор"))


class ElevatedAndSharedProcessTest(unittest.TestCase):
    def setUp(self):
        win_apps._opened_docs.clear()

    def test_elevated_window_is_reported_honestly(self):
        with mock.patch.object(win_apps._u32e, "PostMessageW", return_value=0), \
                mock.patch.object(win_apps.ctypes, "get_last_error", return_value=5), \
                mock.patch.object(win_apps, "_window_alive", return_value=True), \
                mock.patch.object(win_apps, "_wait_until_gone"), \
                mock.patch.object(win_apps, "kill_pid_verified") as kill:
            res = win_apps.close_windows([(41, "Task Manager", 77, "Taskmgr")], force=True)
        self.assertIn("runs as administrator", res)
        self.assertNotIn("asking whether to save", res)
        kill.assert_not_called()

    def test_force_never_kills_a_process_that_shows_other_windows(self):
        with mock.patch.object(win_apps._u32e, "PostMessageW", return_value=1), \
                mock.patch.object(win_apps, "_window_alive", return_value=True), \
                mock.patch.object(win_apps, "_wait_until_gone"), \
                mock.patch.object(win_apps, "top_windows", return_value=[(51, "Pixie"), (52, "*USER.txt — Блокнот")]), \
                mock.patch.object(win_apps, "window_pid", return_value=88), \
                mock.patch.object(win_apps, "kill_pid_verified") as kill:
            res = win_apps.close_windows([(51, "Pixie", 88, "WordPad")], force=True)
        kill.assert_not_called()
        self.assertIn("Not force-closed", res)


class CloseOpenedTest(unittest.TestCase):
    def setUp(self):
        win_apps._recent_windows.clear()
        win_apps._opened_docs.clear()
        win_apps._preexisting.clear()
        win_apps._launchers_started.clear()

    def test_nothing_open(self):
        res = win_apps.close_opened()
        self.assertTrue(res.startswith("✅ Nothing to close"), res)

    def test_closes_each_window_once_and_steam(self):
        win_apps._recent_windows.update({"calculator": (1.0, 21, "Калькулятор"), "калькулятор": (1.0, 21, "Калькулятор"),
                                         "taskmanager": (2.0, 22, "Task Manager")})
        win_apps._launchers_started.add("steam")
        running = iter([{"steam"}, {"steam"}, set(), set()])
        with mock.patch.object(win_apps, "_window_alive", return_value=True), \
                mock.patch.object(win_apps, "window_pid", return_value=5), \
                mock.patch.object(win_apps, "_exe", return_value="x.exe"), \
                mock.patch.object(win_apps, "_title", side_effect=lambda h: {21: "Калькулятор", 22: "Task Manager"}[h]), \
                mock.patch.object(win_apps, "close_windows", return_value="✅ Closed") as close, \
                mock.patch.object(win_apps, "_running_exe_stems", side_effect=lambda: next(running, set())), \
                mock.patch.object(win_apps.os, "startfile", create=True) as start, \
                mock.patch.object(win_apps.time, "sleep"):
            res = win_apps.close_opened()
        self.assertEqual(close.call_count, 2)
        start.assert_called_once_with("steam://exit")
        self.assertIn("Closed Steam", res)


class AppMatchingTest(unittest.TestCase):
    APPS = [
        {"name": "Control Panel", "target": "control.exe", "builtin": True},
        {"name": "Task Manager", "target": "taskmgr.exe", "builtin": True},
        {"name": "SKYPESERVER", "target": r"C:\Office\SKYPESERVER.EXE", "exe": "SKYPESERVER"},
        {"name": "Arena Breakout Infinite", "target": "steam://rungameid/2073620", "protocol": True},
        {"name": "Wallpaper Engine", "target": "steam://rungameid/431960", "protocol": True},
        {"name": "Google Chrome", "target": r"C:\Chrome\chrome.exe", "exe": "chrome"},
    ]

    def best(self, query):
        found = win_apps.match_apps(query, self.APPS)
        return (round(found[0][0], 2), found[0][1]["name"]) if found else (0, "")

    def test_no_substitution_by_a_partial_word(self):
        self.assertLess(self.best("контра")[0], 0.75)          # not Control Panel
        self.assertLess(self.best("skype")[0], 0.75)           # not Office's SKYPESERVER helper

    def test_transliterated_names_still_match(self):
        self.assertEqual(self.best("таск менеджер")[1], "Task Manager")
        self.assertGreaterEqual(self.best("таск менеджер")[0], 0.75)
        self.assertEqual(self.best("арена брейкаут")[1], "Arena Breakout Infinite")
        self.assertGreaterEqual(self.best("арена брейкаут")[0], 0.75)
        self.assertGreaterEqual(self.best("валпейпер")[0], 0.75)
        self.assertGreaterEqual(self.best("хром")[0], 0.9)

    def test_steam_library_games_are_found_without_start_menu(self):
        root = Path(tempfile.mkdtemp())
        lib2 = Path(tempfile.mkdtemp())
        (root / "steamapps").mkdir()
        (lib2 / "steamapps").mkdir()
        (root / "steamapps" / "libraryfolders.vdf").write_text(
            '"libraryfolders"\n{\n "0" { "path" "%s" }\n "1" { "path" "%s" }\n}\n'
            % (str(root).replace("\\", "\\\\"), str(lib2).replace("\\", "\\\\")), encoding="utf-8")
        (root / "steamapps" / "appmanifest_105600.acf").write_text('"AppState" { "appid" "105600" "name" "Terraria" }',
                                                                  encoding="utf-8")
        (lib2 / "steamapps" / "appmanifest_218.acf").write_text(
            '"AppState" { "appid" "228980" "name" "Steamworks Common Redistributables" }', encoding="utf-8")
        (lib2 / "steamapps" / "appmanifest_570.acf").write_text('"AppState" { "appid" "570" "name" "Dota 2" }',
                                                               encoding="utf-8")
        with mock.patch.object(win_apps, "_steam_root", return_value=root):
            games = {g["name"]: g["target"] for g in win_apps._steam_library_apps()}
        self.assertEqual(games, {"Terraria": "steam://rungameid/105600", "Dota 2": "steam://rungameid/570"})

    def test_broken_shortcut_tries_the_next_entry(self):
        apps = [{"name": "Steam", "target": r"C:\Users\Public\Desktop\Steam.lnk"},
                {"name": "Steam", "target": r"C:\Steam\steam.exe", "exe": "steam"}]
        with mock.patch.object(win_apps, "match_apps", return_value=[(1.0, apps[0]), (0.999, apps[1])]), \
                mock.patch.object(win_apps, "_start_and_wait", side_effect=[None, "✅ Opened «Steam»"]) as start:
            res = win_apps.open_app("Steam")
        self.assertEqual(res, "✅ Opened «Steam»")
        self.assertEqual(start.call_count, 2)


class TerminalStartTest(unittest.TestCase):
    def test_start_program_goes_through_open_app(self):
        with mock.patch.object(win_apps, "open_app", return_value="✅ Opened «Discord»") as app:
            res = win_apps.terminal_start_redirect("start discord")
        app.assert_called_once_with("discord")
        self.assertIn("open_app", res)

    def test_start_url_goes_through_open_url(self):
        with mock.patch.object(win_apps, "open_url", return_value="✅ Opened") as url:
            win_apps.terminal_start_redirect('start "" "https://example.com"')
        url.assert_called_once_with("https://example.com")

    def test_other_commands_are_left_alone(self):
        for cmd in ("dir", r"start notepad C:\x.txt", "start steam://rungameid/570", "start a.bat", "start x & del y"):
            self.assertIsNone(win_apps.terminal_start_redirect(cmd), cmd)


class SimilarFolderTest(unittest.TestCase):
    def test_misheard_folder_is_refused_with_the_real_name(self):
        base = tempfile.mkdtemp()
        os.mkdir(os.path.join(base, "pixie_test"))
        why = win_apps.similar_folder_reason(os.path.join(base, "test", "заметки"))
        self.assertIn("pixie_test", why)
        self.assertIn("nothing was created", why)
        self.assertEqual(win_apps.similar_folder_reason(os.path.join(base, "pixie_test", "заметки")), "")
        self.assertEqual(win_apps.similar_folder_reason(os.path.join(base, "brand_new", "x")), "")


class BrainStatusTest(unittest.TestCase):
    def test_both_off(self):
        line = claude_tools.brain_status_line({"claude_enabled": False, "openrouter_enabled": False,
                                               "opencode_enabled": False})
        self.assertIn("NOT CONNECTED", line)
        self.assertIn("Do not call claude_delegate", line)

    def test_claude_installed(self):
        with mock.patch.object(claude_tools.claude_agent, "find_cli", return_value="C:/claude.exe"):
            line = claude_tools.brain_status_line({"claude_enabled": True, "openrouter_enabled": False,
                                                   "opencode_enabled": False})
        self.assertIn("set up (Claude)", line)

    def test_opencode_installed_is_named_in_the_status(self):
        import cli_brains
        with mock.patch.object(cli_brains, "find_cli", side_effect=lambda p, c: "C:/x.exe" if p == "opencode" else ""):
            line = claude_tools.brain_status_line({"claude_enabled": False, "openrouter_enabled": False,
                                                   "opencode_enabled": True})
        self.assertIn("set up (OpenCode)", line)

    def test_codex_or_gemini_alone_is_a_second_brain_too(self):
        import cli_brains
        for provider, label in (("codex", "Codex"), ("gemini", "Gemini CLI")):
            with mock.patch.object(cli_brains, "find_cli", side_effect=lambda p, c: "x" if p == provider else ""):
                line = claude_tools.brain_status_line({"claude_enabled": False, "openrouter_enabled": False})
            self.assertIn(f"set up ({label})", line)


if __name__ == "__main__":
    unittest.main()
