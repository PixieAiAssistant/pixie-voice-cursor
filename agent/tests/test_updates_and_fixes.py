"""The update banner, the check for a new version and the one-click update."""

import _boot  # noqa: F401

import json
import unittest
from pathlib import Path
from unittest import mock

import localization as loc
import resource_locks as rl
import updates

LANGS = ("en", "ru", "uk", "es", "zh", "hi", "fr", "de")

class UpdateBannerTest(unittest.TestCase):


    def test_banner_view_returns_none_for_no_update(self):
        self.assertIsNone(updates.banner_view(updates.UpdateInfo(), "ru", "1.3.5"))


    def test_web_fallback_rejects_anything_that_is_not_a_version_tag(self):
        self.assertEqual(updates._web_latest_release(get_url=lambda *a: f"https://github.com/{updates.GITHUB_REPO}/releases"), ("", ""))
        self.assertEqual(updates._web_latest_release(get_url=lambda *a: ""), ("", ""))
        self.assertEqual(updates._web_latest_release(get_url=lambda *a: "https://github.com/x/y/releases/tag/nightly"), ("", ""))

        def offline(*a, **k):
            raise OSError("offline")

        self.assertEqual(updates._web_latest_release(get_url=offline), ("", ""))

    def test_redirect_target_comes_from_the_location_header(self):
        import io
        import urllib.error
        import urllib.request

        def opener(code, location=""):
            class FakeOpener:
                def open(self, request, timeout=0):
                    raise urllib.error.HTTPError(request.full_url, code, "moved",
                                                 {"Location": location}, io.BytesIO(b""))

            return FakeOpener()

        target = f"https://github.com/{updates.GITHUB_REPO}/releases/tag/v1.3.6"
        with mock.patch.object(urllib.request, "build_opener", lambda *a, **k: opener(302, target)):
            self.assertEqual(updates._http_redirect_target(updates.RELEASES_PAGE), target)
        with mock.patch.object(urllib.request, "build_opener", lambda *a, **k: opener(302, "/releases/tag/v1.3.7")):
            self.assertEqual(updates._http_redirect_target(updates.RELEASES_PAGE), "https://github.com/releases/tag/v1.3.7")
        with mock.patch.object(urllib.request, "build_opener", lambda *a, **k: opener(403)):
            with self.assertRaises(urllib.error.HTTPError):
                updates._http_redirect_target(updates.RELEASES_PAGE)

    def test_injected_api_stub_never_touches_the_network(self):
        # No web_fetch given and fetch injected (tests): the github.com fallback must stay unused.
        self.assertEqual(updates.fetch_latest_release(fetch=lambda *a: {"name": "no version"}), ("", ""))
        self.assertEqual(updates.check_app_update("1.3.5", fetch=lambda *a: {}), ("", ""))


class UpdateLocalizationTest(unittest.TestCase):
    def test_placeholders_are_filled(self):
        for lang in LANGS:
            app = loc._("update_desc_app", lang, version="9.9.9", current="1.3.5")
            self.assertIn("9.9.9", app, lang)
            self.assertIn("1.3.5", app, lang)
            self.assertNotIn("{", app, lang)


class SafeBoolParsingTest(unittest.TestCase):
    def test_truthy(self):
        for value in (True, 1, "1", "true", "TRUE", " true ", "yes", "on", "да"):
            self.assertTrue(rl.truthy(value), repr(value))
        for value in (False, 0, None, "", "0", "false", "False", "no", "off", "нет", "maybe"):
            self.assertFalse(rl.truthy(value), repr(value))


class _FakeResponse:
    def __init__(self, data: bytes, length=None):
        import io
        self._buf = io.BytesIO(data)
        self.headers = {"Content-Length": str(len(data) if length is None else length)}

    def read(self, n=-1):
        return self._buf.read(n)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class OneClickUpdateTest(unittest.TestCase):
    """The banner's "Update now": download with progress, keep the user's files, silent install."""

    def setUp(self):
        import tempfile
        self.tmp = Path(tempfile.mkdtemp(prefix="pixie_upd_", dir=str(_boot.TMP_ROOT)))
        self.exe = b"MZ" + b"\0" * (updates.MIN_INSTALLER_BYTES + 10)

    def test_download_reports_progress_and_falls_back(self):
        calls, progress = [], []

        def opener(url):
            calls.append(url)
            if "/download/v9.9.9/" in url:
                raise OSError("404")
            return _FakeResponse(self.exe)

        dest = self.tmp / "PixieFreeSetup.exe"
        path = updates.download_file(updates.installer_urls("9.9.9"), dest,
                                     lambda d, t: progress.append((d, t)), opener=opener)
        self.assertEqual(path, dest)
        self.assertEqual(dest.read_bytes(), self.exe)
        self.assertEqual(calls[-1], updates.LATEST_INSTALLER_URL)
        self.assertEqual(progress[-1], (len(self.exe), len(self.exe)))
        self.assertFalse((self.tmp / "PixieFreeSetup.exe.part").exists())

    def test_download_rejects_html_and_truncated_files(self):
        dest = self.tmp / "bad.exe"
        with self.assertRaises(OSError):
            updates.download_file(["u"], dest, opener=lambda u: _FakeResponse(b"<html>" * 300000))
        with self.assertRaises(OSError):
            updates.download_file(["u"], dest, opener=lambda u: _FakeResponse(self.exe, length=len(self.exe) * 2))
        self.assertFalse(dest.exists())

    def test_download_can_be_cancelled(self):
        import threading
        cancel = threading.Event()
        cancel.set()
        with self.assertRaises(updates.DownloadCancelled):
            updates.download_file(["u"], self.tmp / "c.exe", cancel=cancel,
                                  opener=lambda u: _FakeResponse(self.exe))

    def test_backup_restores_only_missing_files_once(self):
        app, backup = self.tmp / "app", self.tmp / "backup"
        app.mkdir()
        (app / "config.json").write_text('{"api_key": "k"}', encoding="utf-8")
        (app / "notes.json").write_text("{}", encoding="utf-8")
        copied = updates.backup_user_data(app, backup, "1.3.6", "1.3.7")
        self.assertEqual(set(copied), {"config.json"})
        (app / "config.json").unlink()
        restored = updates.restore_user_data(app, backup)
        self.assertEqual(restored, ["config.json"])
        self.assertIn("api_key", (app / "config.json").read_text(encoding="utf-8"))
        self.assertFalse(backup.exists(), "the backup is used once")

    def test_old_backup_is_dropped_unused(self):
        app, backup = self.tmp / "app2", self.tmp / "backup2"
        app.mkdir()
        (app / "config.json").write_text("{}", encoding="utf-8")
        updates.backup_user_data(app, backup)
        (app / "config.json").unlink()
        import time
        restored = updates.restore_user_data(app, backup, now=time.time() + updates.BACKUP_MAX_AGE_SEC + 60)
        self.assertEqual(restored, [])
        self.assertFalse((app / "config.json").exists())
        self.assertFalse(backup.exists())

    def test_installer_runs_silently_over_the_same_folder(self):
        cmd = updates.installer_command("C:\\t\\PixieFreeSetup.exe", "C:\\Users\\u\\Pixie")
        for flag in ("/SILENT", "/RELAUNCH", "/SUPPRESSMSGBOXES", "/DIR=C:\\Users\\u\\Pixie"):
            self.assertIn(flag, cmd)
        iss = (Path(__file__).resolve().parents[2] / "installer" / "installer.iss").read_text(encoding="utf-8")
        self.assertIn("Check: IsRelaunch", iss)
        self.assertNotRegex(iss.split("[Files]")[1].split("[Icons]")[0], r"Source:.*config\.json", "the installer must never ship over the user's config")

    def test_progress_text_is_filled(self):
        for lang in LANGS:
            text = loc._("update_progress", lang, version="9.9.9", done="1.0", total="80.0", percent=1)
            self.assertNotIn("{", text, lang)
            self.assertIn("80.0", text, lang)
            claude = loc._("claude_setup_step1_progress", lang, done="10.0", total="302.3", percent=3)
            self.assertNotIn("{", claude, lang)
            self.assertIn("302.3", claude, lang)


if __name__ == "__main__":
    unittest.main()


