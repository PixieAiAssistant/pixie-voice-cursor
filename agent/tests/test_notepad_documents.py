"""Notepad tabs and opening the user's documents."""

import _boot  # noqa: F401

import os
import unittest
from unittest import mock

import win_apps


class NotepadFreshTabTest(unittest.TestCase):
    def setUp(self):
        win_apps._opened_docs.clear()
        win_apps._recent_windows.clear()

    def test_dirty_and_bare_program_titles(self):
        self.assertTrue(win_apps._title_dirty("*Без имени — Блокнот"))
        self.assertTrue(win_apps._title_dirty("● notes.txt — Блокнот"))
        self.assertFalse(win_apps._title_dirty("Без имени — Блокнот"))
        self.assertTrue(win_apps._is_program_only_title("Блокнот"))
        self.assertTrue(win_apps._is_program_only_title("Notepad"))
        self.assertFalse(win_apps._is_program_only_title("Без имени — Блокнот"))

    def _monotonic(self):
        clock = {"t": 100.0}

        def tick():
            clock["t"] += 0.2
            return clock["t"]
        return tick

    def test_dirty_user_tab_gets_a_real_new_tab(self):
        state = {"title": "*Без имени — Блокнот"}

        def tap(*keys):
            if keys == ("ctrl", "n"):
                state["title"] = "Без имени — Блокнот"

        with mock.patch.object(win_apps, "_window_alive", return_value=True), \
                mock.patch.object(win_apps, "_title", side_effect=lambda h: state["title"]), \
                mock.patch.object(win_apps, "force_foreground", return_value=True), \
                mock.patch.object(win_apps, "_tap", side_effect=tap) as tap_mock, \
                mock.patch.object(win_apps.time, "sleep"), \
                mock.patch.object(win_apps.time, "monotonic", side_effect=self._monotonic()):
            title = win_apps._ensure_fresh_notepad_tab(501, state["title"])
        self.assertEqual(title, "Без имени — Блокнот")
        tap_mock.assert_any_call("ctrl", "n")

    def test_clean_new_tab_is_used_without_ctrl_n(self):
        state = {"title": "Без имени — Блокнот"}
        with mock.patch.object(win_apps, "_window_alive", return_value=True), \
                mock.patch.object(win_apps, "_title", side_effect=lambda h: state["title"]), \
                mock.patch.object(win_apps, "force_foreground", return_value=True), \
                mock.patch.object(win_apps, "_tap") as tap_mock, \
                mock.patch.object(win_apps.time, "sleep"), \
                mock.patch.object(win_apps.time, "monotonic", side_effect=self._monotonic()):
            title = win_apps._ensure_fresh_notepad_tab(502, state["title"])
        self.assertEqual(title, "Без имени — Блокнот")
        tap_mock.assert_not_called()

    def test_bare_program_title_is_not_tracked_as_a_tab(self):
        state = {"title": "Блокнот"}

        def tap(*keys):
            if keys == ("ctrl", "n"):
                state["title"] = "Без имени — Блокнот"

        with mock.patch.object(win_apps, "_window_alive", return_value=True), \
                mock.patch.object(win_apps, "_title", side_effect=lambda h: state["title"]), \
                mock.patch.object(win_apps, "force_foreground", return_value=True), \
                mock.patch.object(win_apps, "_tap", side_effect=tap) as tap_mock, \
                mock.patch.object(win_apps.time, "sleep"), \
                mock.patch.object(win_apps.time, "monotonic", side_effect=self._monotonic()):
            title = win_apps._ensure_fresh_notepad_tab(503, "Блокнот", force_new=True)
        self.assertEqual(title, "Без имени — Блокнот")
        tap_mock.assert_any_call("ctrl", "n")


class OpenDocumentsTest(unittest.TestCase):
    def setUp(self):
        win_apps._opened_docs.clear()
        win_apps._recent_windows.clear()
        self.desktop = _boot.tmpdir("desktop")
        self.file_a = self.desktop / "важно.md"
        self.file_b = self.desktop / "план.txt"
        self.file_a.write_text("# важно", encoding="utf-8")
        self.file_b.write_text("план", encoding="utf-8")

    def test_bare_names_are_found_on_the_desktop(self):
        with mock.patch.object(win_apps, "_user_folder_roots", return_value=[str(self.desktop)]):
            self.assertEqual(win_apps._document_target("важно.md"), str(self.file_a))
            self.assertEqual(win_apps._document_target("Desktop/план.txt"), str(self.file_b))
            self.assertEqual(win_apps._document_target("missing.txt"), "")

    def test_open_app_files_opens_every_document(self):
        opened = []
        with mock.patch.object(win_apps, "_user_folder_roots", return_value=[str(self.desktop)]), \
                mock.patch.object(win_apps.os, "startfile", side_effect=lambda p: opened.append(p), create=True), \
                mock.patch.object(win_apps, "top_windows", return_value=[(77, "план.txt — Блокнот")]), \
                mock.patch.object(win_apps, "force_foreground", return_value=True), \
                mock.patch.object(win_apps.time, "sleep"):
            result = win_apps.open_app("", files=["важно.md", "план.txt", "нет-такого.txt"])
        self.assertTrue(result.startswith("✅"), result)
        self.assertIn(str(self.file_a), opened)
        self.assertIn(str(self.file_b), opened)
        self.assertIn("важно.md", result)
        self.assertIn("план.txt", result)
        self.assertIn("Not found", result)
        self.assertEqual(win_apps._opened_docs, {}, "the user's documents are not marked as something Pixie opened")
        self.assertEqual(win_apps._recent_windows, {}, "close_opened must leave the user's documents open")

    def test_a_single_file_path_can_be_the_name(self):
        with mock.patch.object(win_apps, "_open_documents", return_value="✅ opened") as docs:
            result = win_apps.open_app(str(self.file_a))
        self.assertEqual(result, "✅ opened")
        docs.assert_called_once_with([str(self.file_a)])

    def test_missing_documents_report_clearly(self):
        with mock.patch.object(win_apps, "_user_folder_roots", return_value=[str(self.desktop)]):
            result = win_apps.open_app("", files=["no-such-file.txt"])
        self.assertTrue(result.startswith("❌"), result)
        self.assertIn("no-such-file.txt", result)
        self.assertIn("manage_file action=list", result)

