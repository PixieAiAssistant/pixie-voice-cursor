import _boot

import json
import os
import subprocess
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

import claude_agent as ca
from job_manager import Job

FAKE = str(Path(__file__).with_name("fake_claude.py"))


def fake_popen(cmd, **kw):
    """Runs fake_claude.py with the arguments Pixie built (cmd[0] is the claude path)."""
    return subprocess.Popen([sys.executable, FAKE, *cmd[1:]], **kw)


class AuthStatusTest(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(ca.parse_auth_status(0, '{"loggedIn": true, "authMethod": "claude.ai"}'), (True, "claude.ai"))
        self.assertEqual(ca.parse_auth_status(1, '{"loggedIn": false, "authMethod": "none"}'), (False, "none"))
        self.assertEqual(ca.parse_auth_status(0, 'noise {"authMethod": "api_key"} tail'), (True, "api_key"))
        self.assertEqual(ca.parse_auth_status(0, '{"authMethod": "none"}'), (False, "none"))
        self.assertEqual(ca.parse_auth_status(0, "Logged in"), (True, ""))
        self.assertEqual(ca.parse_auth_status(1, "not logged in"), (False, ""))
        # No usable JSON and no explicit "logged in": not trusted (an unknown CLI answer is not a sign-in).
        self.assertEqual(ca.parse_auth_status(0, "{broken json"), (False, ""))
        self.assertEqual(ca.parse_auth_status(0, ""), (False, ""))
        self.assertEqual(ca.parse_auth_status(0, "You are logged out"), (False, ""))
        self.assertEqual(ca.parse_auth_status(0, '{"something": 1}'), (False, ""))

    def test_check_status_codes(self):
        cli = sys.executable  # any existing file
        cfg = {"claude_cli_path": cli}
        self.assertEqual(ca.check_status({"claude_enabled": False}).code, "disabled")
        with mock.patch.object(ca, "find_cli", return_value=None):
            self.assertEqual(ca.check_status({}).code, "not_installed")
        ca.forget_status()
        st = ca.check_status(cfg, runner=lambda c, e, t: (0, '{"loggedIn":true,"authMethod":"claude.ai"}'))
        self.assertEqual((st.code, st.ready, st.cli), ("ready", True, cli))
        # Cached: the runner is not called again.
        st2 = ca.check_status(cfg, runner=lambda c, e, t: self.fail("must use cache"))
        self.assertIs(st2, st)
        ca.forget_status()
        self.assertEqual(ca.check_status(cfg, runner=lambda c, e, t: (0, '{"loggedIn":true,"authMethod":"api_key"}')).code,
                         "api_billing")
        ca.forget_status()
        self.assertEqual(ca.check_status(cfg, runner=lambda c, e, t: (1, '{"loggedIn":false}')).code, "not_logged_in")
        ca.forget_status()
        self.assertEqual(ca.check_status(cfg, runner=lambda c, e, t: (-1, "timeout")).code, "not_logged_in")
        ca.forget_status()

    def test_old_cli_falls_back_to_credentials(self):
        home = _boot.tmpdir("home")
        cfg = {"claude_cli_path": sys.executable}
        with mock.patch.dict(os.environ, {"USERPROFILE": str(home)}):
            ca.forget_status()
            st = ca.check_status(cfg, runner=lambda c, e, t: (1, "error: unknown command 'auth'"))
            self.assertEqual(st.code, "not_logged_in")
            (home / ".claude").mkdir()
            (home / ".claude" / ".credentials.json").write_text("{}")
            ca.forget_status()
            st = ca.check_status(cfg, runner=lambda c, e, t: (1, "error: unknown command 'auth'"))
            self.assertEqual(st.code, "ready")
        ca.forget_status()


class EnvAndCommandTest(unittest.TestCase):
    def test_child_env_strips_keys_in_subscription_mode(self):
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "sk-test", "ANTHROPIC_AUTH_TOKEN": "t"}):
            env = ca.child_env({"claude_auth": "subscription"}, {"X": 1})
            self.assertNotIn("ANTHROPIC_API_KEY", env)
            self.assertNotIn("ANTHROPIC_AUTH_TOKEN", env)
            self.assertEqual(env["X"], "1")
            self.assertEqual(env["CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT"], "0")
            self.assertIn("ANTHROPIC_API_KEY", ca.child_env({"claude_auth": "api_key"}))
            self.assertNotIn("ANTHROPIC_API_KEY", ca.child_env(None), "default is subscription")

    def test_build_command(self):
        d = _boot.tmpdir("dirs")
        cmd = ca.build_command("claude", {"claude_model": "opus", "claude_max_turns": 30}, "m.json", "s.md",
                               [str(d), "Z:/does/not/exist"])
        self.assertEqual(cmd[:5], ["claude", "-p", "--output-format", "stream-json", "--verbose"])
        self.assertEqual(cmd[cmd.index("--permission-mode") + 1], "acceptEdits")
        self.assertIn("mcp__pixie__*", cmd)
        self.assertIn("Bash", cmd)
        self.assertEqual(cmd[cmd.index("--mcp-config") + 1], "m.json")
        self.assertEqual(cmd[cmd.index("--max-turns") + 1], "30")
        self.assertEqual(cmd[cmd.index("--model") + 1], "opus")
        self.assertEqual(cmd.count("--add-dir"), 1, "missing folders are skipped")
        cmd = ca.build_command("claude", {"claude_allow_shell": False}, None, "s.md")
        self.assertNotIn("Bash", cmd)
        self.assertNotIn("--mcp-config", cmd)
        self.assertNotIn("--max-turns", cmd)
        self.assertNotIn("--model", cmd)


class RunTaskTest(unittest.TestCase):
    def setUp(self):
        self.log = _boot.tmpdir("claude") / "log.json"
        self._env = mock.patch.dict(os.environ, {"FAKE_CLAUDE_LOG": str(self.log), "ANTHROPIC_API_KEY": "sk-x"})
        self._env.start()
        self.cwd = str(_boot.tmpdir("proj"))

    def tearDown(self):
        self._env.stop()

    def run_mode(self, mode, **cfg):
        job = Job(5, "claude", "t", [])
        config = {"claude_model": mode, "claude_reply_language": "Russian", **cfg}
        ok, text = ca.run_task(job, "claude", "TASK: do it\n", config, self.cwd,
                               {"url": "http://127.0.0.1:1/mcp", "token": "tok"}, [], popen=fake_popen)
        return job, ok, text

    def seen(self):
        return json.loads(self.log.read_text(encoding="utf-8"))


    def test_temp_files_removed(self):
        self.run_mode("ok")
        mcp_path = self.seen()["argv"][self.seen()["argv"].index("--mcp-config") + 1]
        self.assertFalse(os.path.exists(mcp_path), "the token file must not outlive the task")


    def test_limit_and_auth(self):
        _job, ok, text = self.run_mode("limit")
        self.assertFalse(ok)
        self.assertTrue(text.startswith("Claude subscription limit reached"), text)
        _job, ok, text = self.run_mode("auth")
        self.assertFalse(ok)
        self.assertTrue(text.startswith("Claude is not signed in"), text)

    def test_no_result(self):
        _job, ok, text = self.run_mode("no_result")
        self.assertFalse(ok)
        self.assertIn("code 3", text)
        self.assertIn("something broke", text)

    def test_timeout(self):
        t0 = time.time()
        job, ok, text = self.run_mode("sleep", claude_timeout_min=0.05)
        self.assertFalse(ok)
        self.assertIn("did not finish", text)
        self.assertLess(time.time() - t0, 30)
        self.assertTrue(job.meta.get("timed_out"))


    def test_start_failure(self):
        def broken(cmd, **kw):
            raise FileNotFoundError("no claude")

        job = Job(1, "claude", "t", [])
        ok, text = ca.run_task(job, "claude", "x", {}, "", None, [], popen=broken)
        self.assertFalse(ok)
        self.assertIn("Could not start Claude Code", text)


if __name__ == "__main__":
    unittest.main()
