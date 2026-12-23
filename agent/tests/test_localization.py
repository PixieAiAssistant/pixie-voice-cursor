"""Every text exists in all 8 languages with the same {placeholders}, and no text the code asks for is missing."""

import _boot  # noqa: F401

import re
import string
import unittest

import localization

AGENT = _boot.AGENT_DIR
LANGS = ("en", "ru", "uk", "es", "zh", "hi", "fr", "de")


def fields(text):
    return {name for _, name, _, _ in string.Formatter().parse(text) if name}


class TextsTest(unittest.TestCase):
    def test_all_languages_have_all_texts(self):
        texts = localization.UI_LOCALIZATION
        self.assertEqual(set(texts), set(LANGS))
        for lang in LANGS:
            self.assertEqual(set(texts[lang]), set(texts["en"]), lang)
            for key, text in texts[lang].items():
                self.assertTrue(text.strip(), f"{lang}.{key}")
                self.assertEqual(fields(text), fields(texts["en"][key]), f"{lang}.{key}")

    def test_no_text_is_missing(self):
        call = re.compile(r"""\b(?:_loc|_t|self\._t)\(\s*["']([a-z0-9_]+)["']\s*[,)]""")
        for path in AGENT.glob("*.py"):
            for key in call.findall(path.read_text(encoding="utf-8")):
                self.assertIn(key, localization.UI_LOCALIZATION["en"], path.name)

    def test_the_free_version_never_mentions_a_purchase(self):
        for lang in LANGS:
            for key, text in localization.UI_LOCALIZATION[lang].items():
                self.assertNotRegex(text, r"(?i)unreal|pixie pro|licen[cs]e|лиценз|ліценз", f"{lang}.{key}")


if __name__ == "__main__":
    unittest.main()
