"""A promise without an action is noticed; Notepad tab titles."""

from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import promise_watch  # noqa: E402
import win_apps  # noqa: E402


class NotepadTabTests(unittest.TestCase):
    def test_untitled_detection(self):
        self.assertTrue(win_apps._is_untitled("*Без имени — Блокнот"))
        self.assertTrue(win_apps._is_untitled("Untitled - Notepad"))
        self.assertFalse(win_apps._is_untitled("*List not found — Блокнот"))

    def test_renamed_tab_title_names_the_document(self):
        # Notepad names an untitled tab after its first line: «закрой привет» finds the tab by that name.
        self.assertTrue(win_apps._names_document("привет", "*Привет — Блокнот"))
        self.assertFalse(win_apps._names_document("блокнот", "*Привет — Блокнот"))

    def test_ctrl_n_key_known(self):
        self.assertEqual(win_apps._VK["n"], 0x4E)


class PromiseWatchTests(unittest.TestCase):
    def test_promise_without_tool_is_nudged_once(self):
        w = promise_watch.PromiseWatch()
        w.user_spoke()
        w.pixie_said("Отличная идея! Сейчас добавлю бег на шифт.")
        nudge = w.turn_complete()
        self.assertIsNotNone(nudge)
        self.assertIn("добавлю", nudge)
        w.pixie_said("Сейчас сделаю.")
        self.assertIsNone(w.turn_complete())

    def test_tool_or_question_means_no_nudge(self):
        w = promise_watch.PromiseWatch()
        w.user_spoke()
        w.tool_called()
        w.pixie_said("Сейчас добавлю.")
        self.assertIsNone(w.turn_complete())
        w.user_spoke()
        w.pixie_said("Могу сделать бег. Добавить?")
        self.assertIsNone(w.turn_complete())

    def test_plain_answer_and_english(self):
        w = promise_watch.PromiseWatch()
        w.user_spoke()
        w.pixie_said("Готово, куб стоит на полу.")
        self.assertIsNone(w.turn_complete())
        w.user_spoke()
        w.pixie_said("Sure, I'll add the light now.")
        self.assertIsNotNone(w.turn_complete())

    def test_background_announcement_is_not_a_promise(self):
        w = promise_watch.PromiseWatch()
        w.system_turn()
        w.pixie_said("Текстура готова, сейчас назначу её.")
        self.assertIsNone(w.turn_complete())


if __name__ == "__main__":
    unittest.main()
