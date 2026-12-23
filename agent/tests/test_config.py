"""config.json: defaults, migration, the encrypted key."""

import _boot  # noqa: F401

import json
import os
import unittest
from unittest import mock

import config_loader as cl


class ConfigTest(unittest.TestCase):
    def setUp(self):
        self.path = _boot.tmpdir("cfg") / "config.json"
        self._p = mock.patch.object(cl, "CONFIG_PATH", self.path)
        self._p.start()
        os.environ.pop("GEMINI_API_KEY", None)

    def tearDown(self):
        self._p.stop()

    def write(self, data):
        self.path.write_text(json.dumps(data), encoding="utf-8")

    def stored(self):
        return json.loads(self.path.read_text(encoding="utf-8"))

    def test_first_run_defaults(self):
        cfg = cl.load_config()
        self.assertEqual(cfg["live_model"], "gemini-live-1")
        self.assertTrue(cfg["claude_enabled"])
        self.assertEqual(cfg["claude_auth"], "subscription")
        self.assertTrue(self.path.exists())
        self.assertEqual(self.stored()["config_version"], cl.CONFIG_VERSION)

    def test_old_default_model_migrates(self):
        self.write({"live_model": "gemini-3.1-flash-live-preview"})
        self.assertEqual(cl.load_config()["live_model"], "gemini-live-1")
        self.assertEqual(self.stored()["config_version"], cl.CONFIG_VERSION)
        self.write({"live_model": "gemini-4-live", "config_version": 3})
        self.assertEqual(cl.load_config()["live_model"], "gemini-live-1", "the 1.8.2 default moves to live-1")

    def test_user_choice_kept(self):
        self.write({"live_model": "gemini-4-live", "live_model_user_set": True, "config_version": 3})
        self.assertEqual(cl.load_config()["live_model"], "gemini-4-live", "a hand-picked 4-live stays")
        self.write({"live_model": "gemini-3.8-live", "live_model_user_set": True, "config_version": 3})
        self.assertEqual(cl.load_config()["live_model"], "gemini-live-1", "a removed model is not kept")
        self.write({"live_model": "gemini-4-live", "config_version": 4})
        self.assertEqual(cl.load_config()["live_model"], "gemini-4-live", "migrates only once")

    def test_resolve_and_fallback(self):
        self.assertEqual(cl.LIVE_MODELS, ("gemini-live-1", "gemini-4-live"))
        self.assertEqual(cl.resolve_live_model("bogus"), "gemini-live-1")
        self.assertEqual(cl.resolve_live_model("gemini-3.8-live"), "gemini-live-1")
        self.assertEqual(cl.resolve_live_model(" gemini-4-live "), "gemini-4-live")
        self.assertEqual(cl.resolve_live_model("gemini-4-live  · предыдущая"), "gemini-4-live")
        self.assertEqual(cl.fallback_live_model("gemini-live-1", {"gemini-live-1"}), "gemini-4-live")
        self.assertIsNone(cl.fallback_live_model("x", set(cl.LIVE_MODELS)))

    def test_picker_marks_the_recommended_model(self):
        import localization
        self.assertEqual(localization.live_model_choice("gemini-live-1", "ru"),
                         "gemini-live-1  ★ рекомендуется · бесплатно")
        self.assertIn("предыдущая", localization.live_model_choice("gemini-4-live", "ru"))
        for lang in ("en", "ru", "uk", "es", "zh", "hi", "fr", "de"):
            label = localization.live_model_choice("gemini-live-1", lang)
            self.assertIn("★", label, lang)
            self.assertIn(localization._("live_model_free", lang), label, lang)   # the Gemini key costs nothing
            self.assertEqual(cl.resolve_live_model(label), "gemini-live-1", lang)
            self.assertIn("gemini-live-1", localization._("live_model_hint", lang), lang)

    def test_model_error_classification(self):
        yes = ["models/gemini-4-live is not found for API version v1alpha, or is not supported for bidiGenerateContent",
               "404 NOT_FOUND", "received 1008 (policy violation) model not found"]
        no = ["received 1007 User location is not supported for the API use.", "timed out during opening handshake",
              "429 RESOURCE_EXHAUSTED: quota exceeded for models/gemini-4-live", "API key not valid. models/x 404",
              "[Errno 11001] getaddrinfo failed", "1008 Location is not supported"]
        for text in yes:
            self.assertTrue(cl.is_model_unavailable_error(text), text)
        for text in no:
            self.assertFalse(cl.is_model_unavailable_error(text), text)

    @unittest.skipUnless(os.name == "nt", "DPAPI is Windows-only")
    def test_key_encrypted_at_rest(self):
        secret = "AIzaTEST_not_a_real_key_1234567890"
        cl.save_config({**cl.DEFAULTS, "gemini_api_key": secret})
        raw = self.path.read_text(encoding="utf-8")
        self.assertNotIn(secret, raw, "the key must never be stored in plain text")
        self.assertEqual(self.stored()["gemini_api_key"], "")
        self.assertTrue(self.stored()["gemini_api_key_dpapi"])
        self.assertEqual(cl.load_config()["gemini_api_key"], secret)
        self.assertNotIn("gemini_api_key_dpapi", cl.load_config(), "the encrypted field is internal")

    @unittest.skipUnless(os.name == "nt", "DPAPI is Windows-only")
    def test_legacy_plain_key_reencrypted(self):
        self.write({"gemini_api_key": "AIzaLEGACY_key\nsecond line", "config_version": 2})
        cfg = cl.load_config()
        self.assertEqual(cfg["gemini_api_key"], "AIzaLEGACY_key")
        self.assertNotIn("AIzaLEGACY", self.path.read_text(encoding="utf-8"))

    def test_undecryptable_token_kept(self):
        self.write({"gemini_api_key_dpapi": "bm90LWEtZHBhcGktYmxvYg==", "config_version": 2})
        cfg = cl.load_config()
        self.assertEqual(cfg["gemini_api_key"], "")
        cl.save_config(cfg)  # saving without a key must not destroy the token of another Windows user
        self.assertEqual(self.stored().get("gemini_api_key_dpapi"), "bm90LWEtZHBhcGktYmxvYg==")

    def test_env_key_wins(self):
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": " env-key \n"}):
            self.assertEqual(cl.api_key({"gemini_api_key": "stored"}), "env-key")
        self.assertEqual(cl.api_key({"gemini_api_key": "stored"}), "stored")

    def test_broken_file_and_atomic_save(self):
        self.path.write_text("{not json", encoding="utf-8")
        cfg = cl.load_config()
        self.assertEqual(cfg["live_model"], "gemini-live-1")
        cl.update_config(language="ru")
        self.assertEqual(cl.load_config()["language"], "ru")
        self.assertFalse(self.path.with_name("config.json.tmp").exists())


if __name__ == "__main__":
    unittest.main()
