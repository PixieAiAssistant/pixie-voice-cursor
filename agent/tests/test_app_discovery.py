"""Finding installed programs: Start menu, registry, the best name match."""

import _boot  # noqa: F401

import sys
import types
import unittest
from unittest import mock

import win_apps


class _FakeRegKey:
    def __init__(self, entries, base=False, name=""):
        self.entries, self.base, self.name = entries, base, name

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class _FakeWinreg(types.ModuleType):
    HKEY_LOCAL_MACHINE, HKEY_CURRENT_USER = 1, 2
    KEY_READ, KEY_WOW64_64KEY, KEY_WOW64_32KEY = 1, 0x100, 0x200

    def __init__(self, entries):
        super().__init__("winreg")
        self._entries = entries

    def OpenKey(self, root, path, reserved=0, access=0):
        if path.upper().endswith("APP PATHS"):
            return _FakeRegKey(self._entries, base=True)
        return _FakeRegKey(self._entries, name=path)

    def CloseKey(self, key):
        pass

    def EnumKey(self, key, index):
        names = list(key.entries)
        if index >= len(names):
            raise OSError("no more data")
        return names[index]

    def QueryValueEx(self, key, name):
        return key.entries[key.name], 1


class AppDiscoveryTests(unittest.TestCase):
    """Apps without a Start-menu entry (Chrome) were 'not installed', so the model fell back to the browser;
    'Word' matched 'Microsoft To Do' by the shared vendor word."""

    def test_name_score_does_not_match_unrelated_microsoft_apps(self):
        apps = [{"name": "Microsoft To Do", "app_id": "Microsoft.Todos_8wekyb3d8bbwe!App"}]
        self.assertTrue(all(score < 0.75 for score, _ in win_apps.match_apps("Word", apps)))

    def test_chrome_found_and_yandex_beats_yandex_music(self):
        apps = [{"name": "Google Chrome", "target": r"C:\Program Files\Google\Chrome\Application\chrome.exe"},
                {"name": "Яндекс Музыка", "app_id": "ru.yandex.desktop.music"},
                {"name": "Yandex", "app_id": "Yandex.ZC3DMMTDD5KQZB6FDUSQQQLYIE"}]
        self.assertEqual(win_apps.match_apps("Chrome", apps)[0][1]["name"], "Google Chrome")
        self.assertGreaterEqual(win_apps.match_apps("хром", apps)[0][0], 0.9)
        self.assertEqual(win_apps.match_apps("Яндекс", apps)[0][1]["name"], "Yandex")
        self.assertEqual(win_apps.match_apps("Yandex", apps)[0][1]["name"], "Yandex")

    def test_registry_app_paths_are_added_without_windowsapps(self):
        root = _boot.tmpdir("apppaths")
        chrome = root / "chrome.exe"
        chrome.write_bytes(b"")
        winapps_dir = root / "WindowsApps" / "Notepad"
        winapps_dir.mkdir(parents=True)
        store_exe = winapps_dir / "Notepad.exe"
        store_exe.write_bytes(b"")
        fake = _FakeWinreg({"chrome.exe": str(chrome), "Notepad.exe": str(store_exe),
                            "Gone.exe": str(root / "missing.exe")})
        with mock.patch.dict(sys.modules, {"winreg": fake}):
            got = win_apps._registry_app_paths()
        self.assertEqual(got, [{"name": "Google Chrome", "target": str(chrome), "exe": "chrome"}],
                         "ACL-protected Store paths and missing files are skipped")

    def test_installed_apps_include_registry_programs(self):
        with mock.patch.object(win_apps, "_registry_app_paths",
                               return_value=[{"name": "Google Chrome", "target": "C:/x/chrome.exe"}]):
            win_apps._apps_cache.update(time=0.0, apps=[])
            apps = win_apps.installed_apps(refresh=True)
        self.assertTrue(any(a.get("name") == "Google Chrome" for a in apps))


if __name__ == "__main__":
    unittest.main()


