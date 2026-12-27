"""Public command tests. All review identities below are synthetic test fixtures."""

import json
import sys
import unittest
from pathlib import Path

import yaml
import test_planning


class Gates(unittest.TestCase):
    setUp = test_planning.Planning.setUp
    cli = test_planning.Planning.cli
    record = test_planning.Planning.record
    task = test_planning.Planning.task
    plan = test_planning.Planning.plan

    def change(self, name, **updates):
        path = self.root / name
        record = name.endswith(".md")
        data = yaml.safe_load(path.read_text().split("---")[1] if record else path.read_text())
        data.update(updates)
        path.write_text(("---\n" if record else "") + yaml.safe_dump(data) + ("---\n" if record else ""))

    def put(self, rel, content):
        path = self.root / rel
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(content)

    def controls(self, *items):
        raw = (self.root / "knowledge/T-A.md").read_text()
        ac = yaml.safe_load(raw.split("---")[1])["acceptance"]
        ac[0]["proves"] = list(items)
        self.change("knowledge/T-A.md", acceptance=ac)

    def inspect(self, stage):
        return json.loads(self.cli("review", stage, "T-A"))

    def decide(self, stage, who="Verifier Alice", approve=True, ok=True, info=None, omit=None):
        info = info or self.inspect(stage)
        notes = {key: f"Fixture finding for {key} in {stage}" for key in info["required"] if key != omit}
        return self.cli(
            "review",
            stage,
            "T-A",
            "--by",
            who,
            "--revision",
            info["revision"],
            "--approve" if approve else "--reject",
            stdin=json.dumps(notes),
            ok=ok,
        )

    def focus(self, *args, ok=True):
        return self.cli("plan", "feature", "T-A", *args, stdin="Find a service.", ok=ok)

    def test_whole_request_needs_two_distinct_reviews(self):
        self.plan()
        self.assertIn("review plan", self.cli("start", "T-A", ok=False))
        self.decide("plan", who="Lead", ok=False)
        self.decide("plan", omit="integration", ok=False)
        self.decide("plan", approve=False)
        self.cli("start", "T-A", ok=False)
        self.decide("plan", ok=False)
        self.change("knowledge/T-A.md", outcome="Find by service type")
        self.plan()
        self.decide("plan")
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Find a service.")
        self.assertIn("REQUEST PENDING", self.cli("finish", "T-A"))
        self.cli("review", "result", "T-A", ok=False)
        self.cli("start", "T-B")
        self.put("deliverables/guide.md", "Find and book.")
        self.assertIn("review result", self.cli("finish", "T-A", "T-B", ok=False))
        self.cli("finish", ok=False)
        self.decide("result", who="verifier ALICE", ok=False)
        self.decide("result", who="Verifier Bob")
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A", "T-B"))

    def test_weak_product_checks_never_approve_the_request(self):
        ids = []
        for i in range(5):
            name = chr(65 + i)
            ids.append("T-" + name)
            self.record("F-" + name, type="feature", status="active")
            self.task(ids[-1], "Explain service " + name, [i + 1])
            self.change("knowledge/" + ids[-1] + ".md", mode="rigorous", owns=[f"deliverables/{i}.md"])
        self.controls("exclusion")
        self.cli(
            "plan",
            "product",
            *ids,
            "--also",
            "privacy",
            "--integration",
            "links-resolve",
            stdin="\n".join("Explain service " + i for i in "ABCDE"),
        )
        self.assertIn("privacy", self.inspect("plan")["routes"])
        self.decide("plan")
        self.cli("start", *ids)
        for i in range(5):
            self.put(f"deliverables/{i}.md", "Unrelated content.")
        out = self.cli("finish", *ids, ok=False)
        self.assertNotIn("REQUEST VERIFIED", out)
        self.decide("result", who="Verifier Bob", approve=False)
        self.cli("finish", *ids, ok=False)
        self.change("knowledge/T-A.md", delivery={"ref": "release"})
        self.cli("move", "T-A", "delivered", ok=False)

    def test_reviewer_must_use_current_snapshot(self):
        self.change("chimera.yml", independent_review="on")
        self.focus()
        self.decide("plan")
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Find it.")
        self.cli("finish", "T-A", ok=False)
        old = self.inspect("result")
        self.put("deliverables/guide.md", "Changed.")
        self.decide("result", who="Verifier Bob", info=old, ok=False)
        self.cli("finish", "T-A", ok=False)
        self.decide("result", who="Verifier Bob")
        self.cli("finish", "T-A")
        self.put("deliverables/guide.md", "Different again.")
        self.cli("finish", "T-A", ok=False)

    def test_replan_invalidates_approval(self):
        self.plan()
        self.decide("plan")
        self.change("knowledge/T-A.md", outcome="Different goal")
        self.plan()
        self.cli("start", "T-A", ok=False)

    def test_declared_roles_cannot_self_approve(self):
        self.change("knowledge/T-A.md", owner="Alex", claimed_by="Alex")
        self.plan()
        for by in ("Alex", "Engineer T-A", "Builder", "self"):
            self.decide("plan", who=by, ok=False)

    def test_preference_and_route_floor(self):
        self.change("chimera.yml", independent_review="off")
        self.focus("--review")
        self.cli("start", "T-A", ok=False)
        self.focus()
        self.cli("start", "T-A", ok=False)

    def test_route_evidence_is_required_even_without_review(self):
        self.change("chimera.yml", independent_review="off")
        self.assertIn("comparison", self.cli("plan", "performance", "T-A", stdin="Speed up.", ok=False))
        self.controls("baseline", "comparison")
        self.cli("plan", "performance", "T-A", stdin="Speed up.")
        self.cli("start", "T-A")

    def test_sensitive_path_and_rule_add_risks(self):
        self.record(
            "R-1",
            type="rule",
            status="active",
            source="Policy",
            authority="Owner",
            paths=["src/**"],
            risks=["privacy"],
        )
        self.change("knowledge/T-A.md", mode="rigorous", owns=["src/auth/login.py"])
        self.controls("allowed", "denied", "exclusion")
        self.focus()
        info = self.inspect("plan")
        self.assertTrue({"security", "privacy"} <= set(info["routes"]))
        self.assertTrue({"allowed", "denied", "exclusion"} <= set(info["required"]))
        self.decide("plan", omit="denied", ok=False)
        self.cli("start", "T-A", ok=False)

    def test_unknown_risk_fails_closed(self):
        self.record(
            "R-1",
            type="rule",
            status="active",
            source="Policy",
            authority="Owner",
            paths=["deliverables/**"],
            risks=["privaccy"],
        )
        self.assertIn("risk", self.focus(ok=False))

    def test_late_risk_cannot_finish_or_use_direct(self):
        self.change("knowledge/T-A.md", owns=["deliverables/**"])
        self.focus()
        self.cli("start", "T-A", ok=False)
        self.decide("plan")
        self.cli("start", "T-A")
        self.put("deliverables/privacy.md", "Private data.")
        self.assertIn("privacy", self.cli("finish", "T-A", ok=False))

    def test_direct_risk_and_on_setting(self):
        self.put("deliverables/privacy.md", "Private data.")
        self.assertIn("privacy", self.cli("finish", ok=False))
        (self.root / "deliverables/privacy.md").unlink()
        self.put("deliverables/plain.md", "Ordinary")
        self.cli("finish")
        self.change("chimera.yml", independent_review="on")
        self.cli("finish", ok=False)

    def test_reducing_review_policy_cannot_bypass(self):
        self.plan()
        self.change("chimera.yml", independent_review="off")
        self.cli("start", "T-A", ok=False)

    def bug(self, test):
        self.change(
            "chimera.yml",
            coverage={"code_requires_command_check": True},
            checks={"reg": dict(command=[sys.executable, "tests/check.py"], reusable=False, covers=["src/**", "tests/**"])},
            always=["reg"],
        )
        self.change(
            "knowledge/T-A.md",
            owns=["src/**", "tests/check.py"],
            acceptance=[
                dict(
                    id="AC-1",
                    method="automated",
                    source=["F-A"],
                    expect="Correct sum",
                    check="reg",
                    lines=[1],
                    proves=["reproduction", "cause", "regression"],
                )
            ],
        )
        self.put("src/sum.py", "result = 1\n")
        self.put("tests/check.py", test)
        self.cli("plan", "bug", "T-A", stdin="Fix the sum.")
        self.cli("start", "T-A")
        self.put("src/sum.py", "result = 2\n")

    def test_insensitive_bug_check_blocked(self):
        self.bug("assert True\n")
        self.assertIn("restor", self.cli("finish", "T-A", ok=False))
        self.assertEqual((self.root / "src/sum.py").read_text(), "result = 2\n")

    def test_sensitive_bug_check_and_restart(self):
        self.bug("import runpy\nif runpy.run_path('src/sum.py')['result'] != 2:\n"
                 "    print('CHIMERA_REGRESSION AC-1'); raise SystemExit(1)\n")
        self.cli("start", "T-A", "--restart", "--reason", "same contract")
        self.cli("finish", "T-A")
        proof = json.loads((self.root / ".chimera/local/work/T-A/finish.json").read_text())
        self.assertIn("src/sum.py", proof["restored"])

    def rolling(self):
        self.change("chimera.yml", independent_review="off")
        for i, key in enumerate("ABC", 1):
            self.record("F-" + key, type="feature", status="active")
            self.task("T-" + key, "Write " + key, [i], depends_on=["T-A"] if key == "C" else [])
            self.change("knowledge/T-" + key + ".md", owns=[f"deliverables/{key}.md"])
        self.cli("plan", "product", "T-A", "T-B", "T-C", "--integration", "links-resolve", stdin="A\nB\nC")
        self.cli("start", "T-A", "T-B")
        return json.loads(self.cli("wave", "T-A", "T-B"))

    def test_rolling_dependents_see_integrated_files(self):
        workers = self.rolling()
        self.cli("start", "T-C", ok=False)
        for k in "AB":
            file = Path(workers["T-" + k]["root"]) / f"deliverables/{k}.md"
            file.parent.mkdir(exist_ok=True)
            file.write_text(k)
        self.cli("collect", "T-A")
        self.assertIn("T-C", self.cli("ready", "T-C"))
        self.cli("start", "T-C")
        child = Path(json.loads(self.cli("wave", "T-C"))["T-C"]["root"])
        self.assertEqual((child / "deliverables/A.md").read_text(), "A")
        (child / "deliverables/C.md").write_text("C")
        self.cli("collect", "T-C")
        self.cli("collect", "T-B")
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A", "T-B", "T-C"))

    def test_rolling_rejects_bad_check_outside_scope_and_conflict(self):
        worker = Path(self.rolling()["T-A"]["root"])
        f = worker / "deliverables/A.md"
        f.parent.mkdir(exist_ok=True)
        f.write_text("TODO")
        self.cli("collect", "T-A", ok=False)
        self.assertFalse((self.root / "deliverables/A.md").exists())
        f.write_text("Ready")
        (worker / "bad.txt").write_text("stray")
        self.cli("collect", "T-A", ok=False)
        (worker / "bad.txt").unlink()
        self.put("deliverables/A.md", "Owner changed")
        self.cli("collect", "T-A", ok=False)
        self.assertEqual((self.root / "deliverables/A.md").read_text(), "Owner changed")

    def test_test_script_edit_needs_new_plan_review(self):
        self.put("tests/acceptance/test_contract.py", "assert True")
        self.plan()
        self.decide("plan")
        self.put("tests/acceptance/test_contract.py", "assert False")
        self.cli("start", "T-A", ok=False)
        self.plan()
        self.cli("start", "T-A", ok=False)

    def test_direct_cannot_change_both_tests_and_deliverables(self):
        import subprocess

        self.change(
            "chimera.yml",
            coverage={"code_requires_command_check": True},
            checks={"test": dict(command=[sys.executable, "-c", "pass"], covers=["src/**", "tests/**"])},
            always=["test"],
        )
        self.put("src/app.py", "a=1")
        self.put("tests/test_app.py", "assert True")
        for args in (
            ["init", "-q"],
            ["add", "."],
            ["-c", "user.name=Unit", "-c", "user.email=test@example.invalid", "commit", "-qm", "fixture"],
        ):
            subprocess.run(["git", *args], cwd=self.root, check=True)
        self.put("src/app.py", "a=2")
        self.cli("finish")
        self.put("tests/test_app.py", "assert 1")
        self.assertIn("plan", self.cli("finish", ok=False))

    def test_missing_result_review_after_rejection_blocks_direct_finish(self):
        self.focus("--review")
        self.decide("plan")
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Find it.")
        self.cli("finish", "T-A", ok=False)
        self.decide("result", who="Verifier Bob", approve=False)
        self.cli("finish", ok=False)

    def test_wave_names_match_briefs_and_keep_task_number(self):
        self.change("chimera.yml", independent_review="off")
        self.record(
            "TASK-007",
            type="task",
            status="ready",
            mode="standard",
            owner="Lead",
            outcome="Publish directions",
            owns=["deliverables/map.md"],
            acceptance=[
                dict(
                    id="AC-1",
                    method="automated",
                    check="no-placeholders",
                    expect="Directions",
                    source=["F-A"],
                    lines=[1],
                )
            ],
        )
        self.cli("plan", "document", "TASK-007", stdin="Publish directions.")
        self.cli("start", "TASK-007")
        item = json.loads(self.cli("wave", "TASK-007"))["TASK-007"]
        self.assertIsInstance(item, dict)
        self.assertEqual(item["name"], "Engineer TASK-007")
        brief = self.cli("brief", "TASK-007", "--role", "engineer")
        self.assertIn("Subagent name: " + item["name"], brief)
        self.assertIn(item["root"], brief)
        self.assertNotIn("commit locally", brief)

    def test_rolling_copies_in_git_are_independent_of_the_parent_index(self):
        import subprocess

        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        worker = Path(self.rolling()["T-A"]["root"])
        p = worker / "deliverables/A.md"
        p.parent.mkdir(exist_ok=True)
        p.write_text("A")
        self.cli("collect", "T-A")
        self.assertEqual((self.root / "deliverables/A.md").read_text(), "A")

    def test_explicit_security_skill_cannot_be_ignored(self):
        self.task("T-A", "Remove credentials", [1], skills=["security/secrets"])
        self.assertIn("exposure", self.focus(ok=False))

    def test_non_git_software_change_with_new_test_needs_a_plan(self):
        self.cli("init", "--kind", "software", "--force")
        self.change(
            "chimera.yml",
            checks={"run": dict(command=[sys.executable, "-c", "pass"], covers=["src/**", "tests/**"])},
            always=["run"],
        )
        self.put("src/app.py", "answer=42")
        self.put("tests/test_answer.py", "assert True")
        self.assertIn("plan", self.cli("finish", ok=False))

    def test_review_without_distinct_actor_label(self):
        self.plan()
        self.decide("plan", who="Alice")
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Find.")
        self.cli("finish", "T-A")
        self.cli("start", "T-B")
        self.cli("finish", "T-A", "T-B", ok=False)
        self.decide("result", who="Verifier Alice", ok=False)
