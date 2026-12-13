"""Public behavior of Engineer scheduling and independent Verifier invitations."""

import unittest
from pathlib import Path

import test_waves


class ParallelPolicy(unittest.TestCase):
    setUp = test_waves.Waves.setUp
    cli = test_waves.Waves.cli
    file = test_waves.Waves.file
    git = test_waves.Waves.git
    plan = test_waves.Waves.plan
    start = test_waves.Waves.start
    approve = test_waves.Waves.approve
    math = test_waves.Waves.math
    render = test_waves.Waves.render

    def setting(self, mode):
        policy = self.root / "chimera.yml"
        policy.write_text(
            policy.read_text().replace(
                "parallelism: auto\n", "" if mode is None else f"parallelism: {mode}\n"
            )
        )

    def test_missing_parallelism_keeps_review_and_blocks_waves(self):
        self.setting(None)
        brief = self.cli("brief")
        self.assertEqual(brief["independent_review"], "auto")
        self.assertEqual(brief["parallelism"], "off")
        self.plan()
        self.cli("wave", error=True)
        self.math()
        self.cli("step", "a")
        self.render()
        self.cli("step", "b")
        self.assertEqual(self.cli("check", "--short")["status"], "REVIEW")

    def test_explicit_auto_keeps_engineers_available(self):
        self.assertEqual(self.cli("brief")["parallelism"], "auto")
        self.plan()
        packet = self.cli("status")
        self.assertEqual(packet["parallelism"], "auto")
        self.assertIn("substantial", packet["next"])
        self.assertIn("wave", packet["next"])
        self.assertEqual(self.cli("wave")["workers"]["a"]["title"], "Engineer a")

    def test_invalid_mode_rejected_before_start(self):
        self.setting("maybe")
        self.assertIn("parallelism", self.cli("brief", error=True))

    def test_off_blocks_engineers_without_disabling_review(self):
        self.setting("off")
        self.cli("start", body=dict(self.job, parallelism="on"), error=True)
        self.plan()
        self.assertNotIn("wave", self.cli("status")["next"])
        self.assertIn("off", self.cli("wave", error=True))
        self.assertFalse((self.root / ".chimera/local/worktrees").exists())
        self.math()
        self.cli("step", "a")
        self.render()
        self.cli("step", "b")
        self.assertEqual(self.cli("check", "--short")["status"], "REVIEW")

    def test_on_prefers_ready_work_and_records_serial_fallback(self):
        self.setting("on")
        self.plan()
        self.assertTrue(self.cli("status")["next"].startswith("Run wave"))
        self.math()
        self.assertIn("--serial-reason", self.cli("step", "a", error=True))
        self.cli("step", "a", "--serial-reason", "No worker slots")
        self.assertEqual(
            self.cli("evidence")["steps"]["a"]["serial_reason"], "No worker slots"
        )
        self.render()
        self.cli("step", "b")

    def test_single_ready_task_can_run_on_lead_even_with_on(self):
        self.setting("on")
        self.job["tasks"][1]["after"] = ["a"]
        self.plan()
        self.assertNotIn("wave", self.cli("status")["next"])
        self.math()
        self.cli("step", "a")

    def test_request_can_choose_sequential_and_cannot_invent_a_mode(self):
        self.setting("on")
        self.cli("start", body=dict(self.job, parallelism="maybe"), error=True)
        self.job["parallelism"] = "off"
        self.plan()
        self.cli("wave", error=True)
        self.assertEqual(self.cli("status")["parallelism"], "off")
        self.assertEqual(self.cli("brief")["parallelism"], "on")

    def test_verifier_names_and_freshness_in_short_packets(self):
        plan = self.start()
        self.assertEqual(
            plan["verifier"], {"title": "Verifier Plan", "name": "verifier_plan"}
        )
        self.assertIn("Verifier Plan", plan["next"])
        self.assertNotIn("verifier", self.cli("review", "--inspect"))
        build = self.cli("decide", "--short", body=self.approve(plan, "verifier_plan"))
        self.assertNotIn("verifier", build)
        self.assertEqual(build["ready"], ["a", "b"])
        self.math()
        self.cli("step", "a", "--serial-reason", "Tiny independent expressions")
        self.render()
        self.cli("step", "b")
        result = self.cli("check", "--short")
        self.assertEqual(
            result["verifier"], {"title": "Verifier Result", "name": "verifier_result"}
        )
        self.assertIn("Verifier Result", result["next"])
        self.cli(
            "witness",
            "verifier_plan",
            body="from src.f import add\nassert add(1)==2",
            error=True,
        )
        self.cli(
            "witness", "verifier_result", body="from src.f import add\nassert add(1)==2"
        )
        self.cli("decide", body=self.approve(self.cli("review"), "verifier_result"))
        self.assertNotIn("verifier", self.cli("finish"))

    def test_review_off_does_not_disable_parallel_builds(self):
        policy = self.root / "chimera.yml"
        policy.write_text(
            policy.read_text().replace(
                "independent_review: auto", "independent_review: off"
            )
        )
        self.job["parallelism"] = "on"
        packet = self.start()
        self.assertEqual(packet["status"], "BUILD")
        self.assertNotIn("verifier", packet)
        self.assertEqual(packet["parallelism"], "on")
        self.assertEqual(len(self.cli("wave")["workers"]), 2)

    def test_amendment_replans_and_updates_execution_policy(self):
        self.plan()
        amended = self.cli(
            "amend",
            "--short",
            body={"reason": "User requested serial work", "parallelism": "off"},
        )
        self.assertEqual(amended["status"], "PLAN")
        self.assertEqual(amended["parallelism"], "off")
        self.cli("decide", body=self.approve(amended, "verifier_plan_2"))
        self.cli("wave", error=True)

    def test_on_reassesses_after_one_prerequisite_unlocks_two_tasks(self):
        self.setting("on")
        self.job["tasks"][1]["after"] = ["a"]
        self.job["tasks"].insert(
            1,
            dict(
                id="c",
                feature="Copy",
                quote="Double inputs",
                after=["a"],
                owns=["src/h.py", "tests/h_case.py"],
                check="tests/h_case.py",
                expect="Copy the double",
            ),
        )
        self.plan()
        self.math()
        step = self.cli("step", "a")
        self.assertEqual(step["ready"], ["c", "b"])
        self.assertTrue(step["next"].startswith("Run wave"))
        self.assertEqual(set(self.cli("wave")["workers"]), {"c", "b"})

    def test_lead_can_see_pending_wave_before_handoff(self):
        plan = self.start()
        self.assertIsNone(plan["active"])
        self.assertEqual(plan["ready"], [])
        self.assertEqual(plan["after_approval"], ["a", "b"])
        self.assertIn("After approval", plan["next"])
        self.assertIn("chimera.py wave", plan["next"])
        self.cli("wave", error=True)
        review = self.cli("review", "--inspect")
        self.assertNotIn("after_approval", review)
        self.assertNotIn("chimera.py wave", review["next"])
        self.cli("decide", body=self.approve(plan, "verifier_plan"))
        status = self.cli("status")
        self.assertIn("chimera.py wave", status["next"])
        self.assertNotIn("after_approval", status)
        self.assertIsNone(status["active"])

    def test_no_wave_invitation_for_serial_or_dependent_plan(self):
        self.job["parallelism"] = "off"
        p = self.start()
        self.assertNotIn("after_approval", p)
        self.assertNotIn("chimera.py wave", p["next"])
        self.cli("cancel", "new request")
        self.job["parallelism"] = "auto"
        self.job["tasks"][1]["after"] = ["a"]
        p = self.start()
        self.assertNotIn("after_approval", p)
        self.assertNotIn("chimera.py wave", p["next"])

    def test_amended_plan_recalculates_pending_tasks(self):
        self.job["tasks"][1]["after"] = ["a"]
        self.start()
        self.job["tasks"][1]["after"] = []
        packet = self.cli(
            "amend",
            "--short",
            body={"tasks": self.job["tasks"], "reason": "Remove unneeded ordering"},
        )
        self.assertEqual(packet["after_approval"], ["a", "b"])
        self.cli("wave", error=True)

    def test_auto_requires_a_visible_choice_when_multiple_tasks_are_ready(self):
        self.plan()
        self.math()
        self.assertIn("--serial-reason", self.cli("step", "a", error=True))
        self.cli("step", "a", "--serial-reason", " ", error=True)
        self.assertFalse(self.cli("evidence")["steps"])
        self.cli("step", "a", "--serial-reason", "Both changes are single expressions")
        self.render()
        self.cli("step", "b")
        self.cli("check")
        review = self.cli("review", "--inspect")
        self.assertEqual(
            review["serial_reasons"], {"a": "Both changes are single expressions"}
        )
        self.assertIn("serial", review["next"])

    def test_planning_and_review_distinguish_worktree_access_from_git_writes(self):
        self.assertIn("read-only .git", self.cli("brief")["guide"])
        self.start()
        review = self.cli("review", "--inspect")
        self.assertIn("read-only .git", review["next"])
        self.assertIn("dependencies", review["next"])

    def test_dependency_wave_cannot_be_skipped_after_first_step(self):
        self.job["tasks"][1]["after"] = ["a"]
        self.job["tasks"].insert(
            1,
            dict(
                id="c",
                feature="Copy",
                quote="Double inputs",
                after=["a"],
                owns=["src/h.py", "tests/h_case.py"],
                check="tests/h_case.py",
                expect="Copy the double",
            ),
        )
        self.plan()
        self.math()
        step = self.cli("step", "a")
        self.assertEqual(step["ready"], ["c", "b"])
        self.assertIsNone(step["active"])
        self.assertIn("chimera.py wave", step["next"])
        self.assertIn("read-only .git", step["next"])
        self.assertIn("--serial-reason", self.cli("step", "c", error=True))

    def test_auto_requires_a_time_benefit_not_just_multiple_modules(self):
        self.setting("auto")
        plan = self.start()
        self.assertIn("coordination", plan["next"])
        self.assertIn("sequential", plan["next"])
        self.cli("decide", body=self.approve(plan))
        build = self.cli("status")
        self.assertEqual(build["ready"], ["a", "b"])
        self.assertIn("step a --serial-reason", build["next"])
        self.assertIn("coordination", build["next"])
        self.math()
        self.cli("step", "a", "--serial-reason", "One short change per file")
        self.cli("check", error=True)
        self.render()
        self.cli("step", "b")
        result = self.cli("check", "--short")
        self.assertEqual(set(result["task_checks"]), {"a", "b", "integration"})
        self.assertEqual(result["verifier"]["name"], "verifier_result")
        self.cli("finish", error=True)

    def test_project_on_still_dispatches_small_tasks(self):
        self.setting("on")
        self.plan()
        self.assertTrue(self.cli("status")["next"].startswith("Run wave"))
        self.assertEqual(set(self.cli("wave")["workers"]), {"a", "b"})

    def test_automatic_work_reassesses_after_integration(self):
        self.setting("auto")
        self.job["tasks"][1]["after"] = ["a"]
        self.job["tasks"].insert(
            1,
            dict(
                id="c",
                feature="Copy",
                quote="Double inputs",
                after=["a"],
                owns=["src/h.py", "tests/h_case.py"],
                check="tests/h_case.py",
                expect="Copy the double",
            ),
        )
        self.plan()
        worker = self.cli("wave", "a")["workers"]["a"]
        test_waves.Waves.write(self, Path(worker["root"]), self.math)
        updated = self.cli("integrate", "a")
        self.assertEqual(updated["ready"], ["c", "b"])
        self.assertIn("coordination", updated["next"])
        self.assertIn("step c --serial-reason", updated["next"])

    def test_auto_partial_wave_does_not_force_another_worker(self):
        self.setting("auto")
        self.plan()
        self.cli("wave", "a")
        packet = self.cli("status")
        self.assertEqual(packet["ready"], ["b"])
        self.assertIn("coordination", packet["next"])
        self.assertNotIn("step b", packet["next"])
        self.cli("step", "b", "--serial-reason", "One line", error=True)

    def test_verifier_uses_current_evidence_and_keeps_independent_test(self):
        self.setting("off")
        self.plan()
        self.math()
        self.cli("step", "a")
        self.render()
        self.cli("step", "b")
        self.cli("check")
        review = self.cli("review", "--inspect")
        self.assertIn("current checks", review["next"])
        self.assertIn("witness", review["next"])
        self.assertIn("integration", review["task_checks"])
        self.cli("decide", body=self.approve(review, "fresh"), error=True)
