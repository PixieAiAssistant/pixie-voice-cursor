"""What Pixie cannot do herself goes to the second brain (the banana of 23 Dec 2026)."""

from __future__ import annotations

import _boot  # noqa: F401  (first)

import unittest
from unittest import mock

import claude_agent
import claude_tools
import cli_brains
from job_manager import JobManager
from promise_watch import PromiseWatch


class StuckTest(unittest.TestCase):
    def setUp(self):
        self.now = 1000.0
        self.w = PromiseWatch(clock=lambda: self.now)

    def turn(self, user, said, *tools):
        self.now += 20
        for chunk in user:
            self.w.user_spoke(chunk)
        hints = []
        for name, result in tools:
            self.w.tool_called()
            hints.append(self.w.tool_result(name, result))
        self.w.pixie_said(said)
        return hints, self.w.turn_complete()


    def test_no_nudge(self):
        for said in ("Не могу подвинуть свет: Клод сейчас занят.", "Я не расслышала, не могу понять.",
                     "Не могу сделать сама. Отдать Клоду?", "Готово, если не получится — скажи.", "Готово."):
            self.assertIsNone(self.turn(["Сделай."], said)[1], said)

    def test_a_rule_is_never_worked_around(self):
        for refusal in ("❌ Security: the command was blocked by Pixie (format).", "⛔ BLOCKED, nothing was changed",
                        "❌ Security: a protected folder."):
            hints, nudge = self.turn(["Сделай."], "Не могу это сделать.", ("t", refusal), ("t", refusal))
            self.assertEqual((hints, nudge), (["", ""], None), refusal)


    def test_old_words_are_not_passed_on(self):
        self.w.user_spoke("старое", typed=True)
        self.now += 1000
        self.w.user_spoke("новое", typed=True)
        self.assertEqual(self.w.recent_user_words(), ["новое"])


class DelegateTest(unittest.TestCase):
    TASK = {"task": "Create a banana model and put it in front of the fridge."}

    def run_with(self, codes, args=None, config=None):
        seen = {}

        def claude(cfg, **k):
            return claude_agent.ClaudeStatus(codes.get("claude", "not_installed"), "claude.exe")

        def cli(provider, cfg, **k):
            return cli_brains.CliStatus(codes.get(provider, "not_installed"), "x.exe", provider=provider)

        def runner(job, cli_path, prompt, *a, **k):
            seen["prompt"] = prompt
            return True, "ok"

        jobs = JobManager()
        with mock.patch.object(claude_agent, "check_status", claude), mock.patch.object(cli_brains, "check_status", cli):
            res = claude_tools.delegate({**self.TASK, **(args or {})}, config=config or {"heavy_provider": "claude"},
                                        jobs=jobs, runner=runner,
                                        context=lambda: {"user_words": ["Поставь банан перед холодильником"]})
            for job in jobs.list():
                job.thread.join(5) if getattr(job, "thread", None) else None
        return res, jobs, seen

    def test_another_connected_brain_steps_in(self):
        res, jobs, _ = self.run_with({"codex": "ready"}, {"provider": "claude"})
        self.assertTrue(res.startswith("✅"), res)
        self.assertIn("Codex", res)
        self.assertIn("Claude is not connected", res)
        self.assertEqual(jobs.list()[0].kind, "codex")

    def test_never_a_paid_one(self):
        res, jobs, _ = self.run_with({"codex": "api_billing"})
        self.assertTrue(res.startswith("❌ Claude is not connected"), res)
        self.assertEqual(jobs.list(), [])

    def test_a_brain_named_by_the_user_is_not_replaced(self):
        res, _j, _s = self.run_with({"claude": "ready"}, {"provider": "gemini"})
        self.assertIn("Gemini CLI is not ready", res)

    def test_not_announced_as_done(self):
        self.assertIn("NOTHING is made yet", self.run_with({"claude": "ready"})[0])

    def test_brief_has_the_users_words(self):
        prompt = claude_agent.build_prompt("Make a banana", {"user_words": ["перед холодильником"]})
        self.assertIn("- перед холодильником", prompt)
        self.assertNotIn("USER SAID", claude_agent.build_prompt("Make a banana", {}))


if __name__ == "__main__":
    unittest.main()
