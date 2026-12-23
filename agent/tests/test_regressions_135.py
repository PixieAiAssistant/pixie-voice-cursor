"""Regression tests for the QA report on 1.3.4 and the live-test notes (fixed in 1.3.5)."""

import _boot  # noqa: F401

import base64
import os
import sys
import threading
import unittest
from unittest import mock

import claude_agent as ca
import claude_tools
import config_loader
import resource_locks as rl
from job_manager import JobManager
from resource_locks import LockManager


class JobManagerRegressionTest(unittest.TestCase):
    def test_cancel_with_bad_id(self):  # BUG-12
        jobs = JobManager(LockManager())
        self.assertIn("No background task", jobs.cancel("abc"))
        self.assertIn("No such background task", claude_tools.background_tasks(
            {"action": "status", "task_id": "abc"}, jobs=jobs))
        self.assertIn("No background task", claude_tools.background_tasks(
            {"action": "cancel", "task_id": "abc"}, jobs=jobs))

    def test_cancel_before_process_is_registered_kills_it(self):  # BUG-08
        jobs = JobManager(LockManager())
        gate = threading.Event()
        job = jobs.submit("claude", "t", lambda j: (gate.wait(5), (True, ""))[1])
        jobs.cancel(job.id)
        proc = mock.MagicMock()
        with mock.patch("job_manager.kill_tree") as kill:
            self.assertFalse(jobs.attach_process(job, proc))
            kill.assert_called_once_with(proc)
        gate.set()
        jobs.wait(job.id, 5)
        self.assertEqual(job.state, "cancelled")

    def test_run_task_respects_early_cancel(self):  # BUG-08, claude_agent side
        job = mock.MagicMock(id=1, cancel_requested=True, progress=[], meta={})
        popen = mock.MagicMock()
        ok, text = ca.run_task(job, "claude", "task", {}, "", None, popen=popen)
        self.assertFalse(ok)
        self.assertIn("cancelled", text)
        popen.assert_not_called()

    def test_finished_jobs_are_pruned(self):  # BUG-21
        jobs = JobManager(LockManager(), max_parallel={"shell": 50})
        for i in range(130):
            job = jobs.submit("shell", f"j{i}", lambda j: (True, "ok"), announce=False)
            jobs.wait(job.id, 5)
        jobs.submit("shell", "last", lambda j: (True, "ok"), announce=False)
        self.assertLessEqual(len(jobs.list()), 102)

    def test_is_active_owner(self):
        jobs = JobManager(LockManager())
        gate = threading.Event()
        job = jobs.submit("claude", "t", lambda j: (gate.wait(5), (True, ""))[1])
        self.assertTrue(jobs.is_active_owner(job.owner))
        self.assertFalse(jobs.is_active_owner("claude:999"))
        self.assertFalse(jobs.is_active_owner("shell:" + str(job.id)))
        self.assertFalse(jobs.is_active_owner("pixie"))
        gate.set()
        jobs.wait(job.id, 5)
        self.assertFalse(jobs.is_active_owner(job.owner))


class ClaudeSafetyTest(unittest.TestCase):
    def test_secrets_never_reach_children(self):  # BUG-14
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "AIzaSECRET", "GOOGLE_API_KEY": "x", "PATH": "p"}):
            env = ca.child_env({})
            self.assertNotIn("GEMINI_API_KEY", env)
            self.assertNotIn("GOOGLE_API_KEY", env)
            self.assertEqual(env.get("PATH"), "p")
            self.assertNotIn("GEMINI_API_KEY", ca.scrub_env())

    def test_reference_folder_is_read_only(self):  # BUG-15
        engine = _boot.tmpdir("SDK_5.8")
        cmd = ca.build_command("claude", {}, None, "sys.md", [str(engine)])
        self.assertIn("--disallowedTools", cmd)
        denied = cmd[cmd.index("--disallowedTools") + 1:]
        rule = ca._rule_path(str(engine))
        self.assertTrue(rule.startswith("//"), rule)
        self.assertIn(f"Edit({rule}/**)", denied)
        self.assertIn(f"Write({rule}/**)", denied)
        self.assertNotIn("\\", rule)
        self.assertIn("--add-dir", cmd)
        self.assertEqual(ca._rule_path("D:\\SDK_5.8\\"), "//d/SDK_5.8") if os.name == "nt" else None
        self.assertIn("READ-ONLY", ca.SYSTEM_APPEND)

    def test_install_script_is_hidden_and_reports_stages(self):  # live note 3 (now without a console)
        cmd = ca.encoded_powershell(ca.INSTALL_SCRIPT)
        self.assertEqual(cmd[-2], "-EncodedCommand")
        text = base64.b64decode(cmd[-1]).decode("utf-16-le")
        self.assertIn("irm https://claude.ai/install.ps1", text)
        self.assertLess(text.index("'PIXIE:check'"), text.index("irm https://"), "reports the check stage first")
        self.assertIn("PIXIE:version:", text)
        self.assertIn("PIXIE:done:", text)
        self.assertIn("PIXIE:error:region", text)
        self.assertIn("UTF8Encoding", text, "powershell output must be UTF-8 whatever the system code page is")
        self.assertNotIn("Read-Host", text, "nothing waits for a key press: there is no window to close")

    def test_delegation_asks_first(self):
        self.assertIn("ASK FIRST", claude_tools.DELEGATION_PROMPT)

    def test_zone_without_project_dir_is_not_cwd(self):  # BUG-13
        zone = claude_tools.zone_for({"files": "Source\\A.cpp", "kind": "cpp"}, "")
        self.assertIn("file:source/a.cpp", zone)
        self.assertIn(rl.BUILD, zone)
        self.assertFalse(any(os.getcwd().replace("\\", "/").lower() in z for z in zone))

    def test_stale_not_ready_status_is_rechecked(self):  # BUG-17
        calls = []

        def fake(config, use_cache=True, **kw):
            calls.append(use_cache)
            return ca.ClaudeStatus("not_logged_in" if use_cache else "ready", "claude")

        jobs = JobManager(LockManager())
        with mock.patch.object(ca, "check_status", side_effect=fake):
            res = claude_tools.delegate({"task": "Write a C++ component that rotates the actor."},
                                        config={"heavy_provider": "claude"},
                                        jobs=jobs, context=lambda: {}, runner=lambda *a: (True, "ok"))
        self.assertEqual(calls, [True, False])
        self.assertTrue(res.startswith("✅"), res)
        jobs.shutdown()


class ConfigRegressionTest(unittest.TestCase):
    def test_bad_config_version_does_not_crash(self):  # BUG-11
        for raw in ("v2", "abc", None, 2, "2"):
            data = {"config_version": raw, "live_model": "x"}
            config_loader._migrate(data)
            self.assertEqual(data["config_version"], config_loader.CONFIG_VERSION)


if __name__ == "__main__":
    unittest.main()
