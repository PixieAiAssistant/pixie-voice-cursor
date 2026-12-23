"""Misheard folders, launcher windows, the Gemini overload backoff and the loading card."""

import _boot  # noqa: F401

import unittest

import config_loader


class AppsAndFilesTest(unittest.TestCase):

    def test_misheard_relative_folder_is_not_created_in_the_profile(self):
        import win_apps
        bad = "прожекты_" + "x" * 6 + "/plan.txt"
        self.assertIn("no folder", win_apps.new_profile_folder_reason(bad, win_apps.resolve_file_path(bad)))
        self.assertEqual(win_apps.new_profile_folder_reason("plan.txt", win_apps.resolve_file_path("plan.txt")), "")
        self.assertEqual(win_apps.new_profile_folder_reason("~/new/a.txt", win_apps.resolve_file_path("~/new/a.txt")), "")

    def test_launcher_windows_do_not_count_as_the_game(self):
        import win_apps
        self.assertIn("steam", win_apps._LAUNCHER_EXES)
        self.assertIn("steamwebhelper", win_apps._LAUNCHER_EXES)


class OverloadTest(unittest.TestCase):
    def test_high_demand_is_a_temporary_overload(self):
        f = config_loader.is_overload_error
        self.assertTrue(f("1011 None. This model is currently experiencing high demand. Please try again later."))
        self.assertTrue(f("503 UNAVAILABLE"))
        self.assertFalse(f("1007 User location is not supported"))
        self.assertFalse(f("429 RESOURCE_EXHAUSTED"))


if __name__ == "__main__":
    unittest.main()


class LoadingCardTest(unittest.TestCase):
    def test_card_is_measured_with_the_longest_step_text(self):
        # Screenshots of the 5.8 live test: «…ружаю инструменты и прое…» / «…одключаюсь к Gemini Live.» — the card
        # was sized for step 1 and the later, longer steps were cut off on both sides.
        from pathlib import Path
        src = Path(__file__).resolve().parent.parent.joinpath("app_shell.py").read_text(encoding="utf-8")
        body = src[src.index("def _show_loading(self):"):src.index("def _hide_loading(self")]
        measure = body.index("w, h = pop.winfo_reqwidth(), pop.winfo_reqheight()")
        self.assertIn("max(steps, key=len)", body[:measure])
        self.assertIn('"loading_step3"', body[:measure])
