"""Lifecycle and sequence regressions. Local decisions are synthetic test fixtures."""

import json
import sys
import unittest

import test_v220
import yaml
from helpers import Repo


class Lifecycle(unittest.TestCase):
    setUp = test_v220.Maintenance.setUp
    cli = test_v220.Maintenance.cli
    record = test_v220.Maintenance.record
    task = test_v220.Maintenance.task
    change = test_v220.Maintenance.change
    put = test_v220.Maintenance.put
    plan = test_v220.Maintenance.plan
    focus = test_v220.Maintenance.focus
    inspect = test_v220.Maintenance.inspect
    decide = test_v220.Maintenance.decide

    def test_terminal_tasks_cannot_be_reopened_or_recancelled(self):
        for state in ("cancelled", "delivered"):
            self.change("knowledge/T-A.md", status=state)
            for target in ("ready", "proposed", "active", "cancelled", "accepted", "delivered"):
                with self.subTest(state=state, target=target):
                    path = self.root / "knowledge/T-A.md"
                    before = path.read_bytes()
                    self.cli("move", "T-A", target, ok=False)
                    self.assertEqual(before, path.read_bytes())

    def test_active_cancellation_stays_legal(self):
        self.focus()
        self.cli("start", "T-A")
        self.cli("move", "T-A", "cancelled")
        self.cli("start", "T-A", ok=False)
        self.cli("finish", "T-A", ok=False)

    def test_github_and_local_reject_the_same_closed_transitions(self):
        for old, new in (("delivered", "cancelled"), ("cancelled", "ready"), ("accepted", "cancelled")):
            with self.subTest(old=old, new=new):
                repo = Repo()
                self.addCleanup(repo.close)
                repo.task("status", old)
                repo.commit()
                repo.git("checkout", "-qb", "candidate")
                repo.task("status", new)
                repo.commit()
                self.assertTrue(repo.gate().blocked)
                self.change("knowledge/T-A.md", status=old)
                self.cli("move", "T-A", new, ok=False)

    def reviewed(self, multiple):
        ids = ["T-A", "T-B"] if multiple else ["T-A"]
        for key in ids:
            self.change(
                f"knowledge/{key}.md",
                delivery={"ref": "sample"},
                depends_on=[],
                owns=[f"deliverables/{key}.md"],
            )
        if multiple:
            self.plan()
        else:
            self.focus("--review")
        self.decide("plan")
        self.cli("start", *ids)
        for key in ids:
            self.put(f"deliverables/{key}.md", "Sample.")
        self.cli("finish", *ids, ok=False)
        self.decide("result", who="Birch")
        return ids

    def test_approval_is_not_a_completion_receipt(self):
        ids = self.reviewed(True)
        for key in ids:
            self.assertIn("finish", self.cli("status", key, "--handoff"))
            self.assertIn("finish", self.cli("status", key))
            self.assertIn("finish", self.cli("move", key, "delivered", ok=False))
        self.assertIn("finish", self.cli("status"))
        self.assertIn("pending", self.cli("finish", ok=False).lower())
        self.cli("finish", *ids)
        for key in reversed(ids):
            self.cli("move", key, "delivered")
            self.assertIn("REQUEST VERIFIED", self.cli("status", key, "--handoff"))

    def test_single_approval_waits_for_final_finish_too(self):
        ids = self.reviewed(False)
        self.cli("move", *ids, "delivered", ok=False)
        self.cli("finish", *ids)
        self.cli("move", *ids, "delivered")

    def test_changed_receipt_or_missing_integration_result_cannot_deliver(self):
        ids = self.reviewed(True)
        self.cli("finish", *ids)
        folder = self.root / ".chimera/local/work/T-A"
        for filename in ("request.json", "finish.json"):
            path = folder / filename
            raw = path.read_bytes()
            data = json.loads(raw)
            if filename == "request.json":
                data["verdict"] = "another revision"
            else:
                del data["checks"]["always/links-resolve"]
            path.write_text(json.dumps(data))
            with self.subTest(filename=filename):
                self.assertIn("REQUEST PENDING", self.cli("status", "T-B", "--handoff"))
                self.cli("move", "T-B", "delivered", ok=False)
            path.write_bytes(raw)

    def test_rejection_and_changed_files_never_release(self):
        ids = self.reviewed(True)
        self.cli("finish", *ids)
        self.put("deliverables/T-A.md", "Edited.")
        self.assertIn("REQUEST PENDING", self.cli("status", "T-B", "--handoff"))
        self.cli("move", "T-B", "delivered", ok=False)
        self.cli("finish", *ids, ok=False)
        self.decide("result", who="Cedar", approve=False)
        self.cli("move", "T-A", "delivered", ok=False)

    def software(self):
        self.change(
            "chimera.yml",
            coverage={"code_requires_command_check": True},
            always=[],
            checks={
                k: {"command": [sys.executable, "-B", "tests/" + k + ".py"], "covers": [v], "reusable": False}
                for k, v in (
                    ("verify-a", "src/a.py"),
                    ("verify-b", "src/b.py"),
                    ("together", "src/**"),
                    ("mutant", "src/a.py"),
                )
            },
        )
        for key in ("A", "B"):
            self.put("tests/verify-" + key.lower() + ".py", "assert True\n")
            self.change(
                f"knowledge/T-{key}.md",
                owns=[f"src/{key.lower()}.py"],
                depends_on=[],
                acceptance=[self.criterion(key)],
            )
        self.put("tests/together.py", "assert True\n")

    def criterion(self, key="A", **kw):
        base = {
            "id": "AC-1",
            "source": ["F-" + key],
            "lines": [1 if key == "A" else 2],
            "method": "automated",
            "check": "verify-" + key.lower(),
            "expect": "A late event has no effect",
        }
        base.update(kw)
        return base

    def scoped(self, **kw):
        self.record(
            "P-1",
            type="policy",
            status="active",
            authority="Owner",
            source="Scope",
            paths=["src/**"],
            risk_paths={"sequence": ["src/a.py"]},
            **kw,
        )

    def test_only_affected_task_must_prove_sequence(self):
        self.software()
        self.scoped()
        self.change("knowledge/T-B.md", acceptance=[self.criterion("B", proves=["sequence"])])
        self.assertIn(
            "T-A",
            self.cli(
                "plan", "product", "T-A", "T-B", "--integration", "together", stdin=self.request, ok=False
            ),
        )
        self.change("knowledge/T-A.md", acceptance=[self.criterion(proves=["sequence"])])
        self.change("knowledge/T-B.md", acceptance=[self.criterion("B")])
        out = self.cli("plan", "product", "T-A", "T-B", "--integration", "together", stdin=self.request)
        self.assertIn("design/state", out)
        packet = self.inspect("plan")
        self.assertIn("sequence", packet["required"])
        self.assertEqual(packet["task_risks"], {"T-A": ["sequence"]})
        self.assertIn("sequence", packet["instructions"])
        self.decide("plan", omit="sequence", ok=False)
        self.decide("plan")
        self.cli("start", "T-A", "T-B")
        self.put("src/a.py", "value=1")
        self.put("src/b.py", "value=1")
        self.cli("finish", "T-A", "T-B", ok=False)
        self.assertIn("sequence", self.inspect("result")["required"])

    def test_sequence_alone_does_not_raise_mode_or_review(self):
        self.software()
        self.scoped()
        self.change("knowledge/T-A.md", acceptance=[self.criterion(proves=["sequence"])])
        self.assertIn("Next: start", self.focus())
        self.cli("start", "T-A")
        self.put("src/a.py", "value=1")
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))

    def test_state_skill_requires_automated_sequence(self):
        self.software()
        self.change("knowledge/T-A.md", skills=["design/state"])
        self.assertIn("sequence", self.focus(ok=False))
        self.change("knowledge/T-A.md", acceptance=[self.criterion(method="manual", proves=["sequence"])])
        self.assertIn("sequence", self.focus(ok=False))

    def test_unrelated_or_missing_command_is_not_sequence_proof(self):
        self.software()
        self.change("knowledge/T-A.md", acceptance=[self.criterion(check="verify-b", proves=["sequence"])])
        self.assertIn("sequence", self.focus(ok=False))
        cfg = yaml.safe_load((self.root / "chimera.yml").read_text())
        cfg["checks"]["verify-a"] = {"builtin": "exists", "files": ["src/a.py"]}
        self.change("chimera.yml", checks=cfg["checks"])
        self.change("knowledge/T-A.md", acceptance=[self.criterion(proves=["sequence"])])
        self.assertIn("sequence", self.focus(ok=False))

    def test_partial_proof_cannot_rely_on_a_sibling_line(self):
        self.software()
        self.change(
            "knowledge/T-A.md",
            acceptance=[self.criterion(), self.criterion(id="AC-2", lines=[], proves=["sequence"])],
        )
        self.assertIn("sequence", self.focus(ok=False))

    def test_actual_sequence_command_must_pass(self):
        self.software()
        self.put(
            "tests/verify-a.py",
            "from pathlib import Path\n"
            "exec(Path('src/a.py').read_text())\n"
            "assert events(['begin', 'cancel', 'finish']) == []\n",
        )
        self.change("knowledge/T-A.md", acceptance=[self.criterion(proves=["sequence"])])
        self.focus()
        self.cli("start", "T-A")
        self.put("src/a.py", "def events(seq): return ['sent']\n")
        self.cli("finish", "T-A", ok=False)
        self.put("src/a.py", "def events(seq): return [] if 'cancel' in seq else ['sent']\n")
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))

    def test_critical_sequence_keeps_sensitivity_and_review(self):
        self.software()
        self.scoped(critical=True)
        self.change("knowledge/T-A.md", acceptance=[self.criterion(proves=["sequence"])])
        self.assertIn("sensitivity", self.focus(ok=False))
        self.change(
            "knowledge/T-A.md", acceptance=[self.criterion(proves=["sequence"], sensitivity="mutant")]
        )
        self.put("tests/mutant.py", "assert True\n")
        self.assertIn("review plan", self.focus())
        self.decide("plan")
        self.cli("start", "T-A")
        self.put("src/a.py", "value=1")
        self.assertIn("does not detect the known defect", self.cli("finish", "T-A", ok=False))

    def test_direct_and_late_scoped_changes_cannot_silently_pass(self):
        self.software()
        self.scoped()
        self.put("src/a.py", "value=1")
        self.assertIn("sequence", self.cli("finish", ok=False))
        self.assertIn("sequence", self.focus(ok=False))

    def test_plain_file_names_and_prose_do_not_match(self):
        self.software()
        self.change("knowledge/T-A.md", owns=["src/state.py"])
        out = self.cli("plan", "feature", "T-A", stdin="Update the Retry caption and state label.")
        self.assertNotIn("design/state", out)
        self.assertIn("Next: start", out)

    def test_document_work_has_no_new_command_requirement(self):
        self.change("knowledge/T-A.md", skills=["design/state"])
        self.focus()
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Describe the cancellation process.")
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))

    def test_closed_task_rejects_saved_start_or_claim(self):
        self.focus()
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Finished.")
        self.cli("finish", "T-A")
        for cmd in [("start", "T-A"), ("claim", "T-A"), ("move", "T-A", "active")]:
            with self.subTest(cmd=cmd):
                self.cli(*cmd, ok=False)
        self.assertIn("REQUEST VERIFIED", self.cli("status", "T-A", "--handoff"))

    def test_partial_or_malformed_receipt_blocks_delivery_and_upgrade(self):
        from chimera_engine.install import busy

        self.change("knowledge/T-A.md", delivery={"ref": "sample"})
        self.focus()
        self.cli("start", "T-A")
        self.put("deliverables/guide.md", "Guide.")
        self.cli("finish", "T-A")
        self.assertFalse(busy(self.root))
        receipt = self.root / ".chimera/local/work/T-A/request.json"
        for value in ("{", "{}", "null"):
            receipt.write_text(value)
            with self.subTest(value=value):
                self.assertTrue(busy(self.root))
                self.assertIn("finish", self.cli("status", "T-A"))
                self.assertIn("finish", self.cli("move", "T-A", "delivered", ok=False))
        self.cli("finish", "T-A")
        self.assertFalse(busy(self.root))
        self.cli("move", "T-A", "delivered")

    def test_no_review_partial_finish_cannot_serve_as_combined_evidence(self):
        self.change("chimera.yml", independent_review="off")
        for key in ("T-A", "T-B"):
            self.change(
                f"knowledge/{key}.md",
                delivery={"ref": "sample"},
                depends_on=[],
                owns=[f"deliverables/{key}.md"],
            )
        self.plan()
        self.cli("start", "T-A", "T-B")
        for key in ("T-A", "T-B"):
            self.put(f"deliverables/{key}.md", "Sample.")
            self.cli("finish", key)
        self.assertIn("finish", self.cli("move", "T-A", "delivered", ok=False))
        self.assertIn("REQUEST PENDING", self.cli("status", "T-B", "--handoff"))
        self.cli("finish", "T-A", "T-B")
        self.cli("move", "T-A", "delivered")

    def test_scoped_sequence_requires_implementation_coverage(self):
        self.software()
        self.scoped()
        self.change(
            "knowledge/T-A.md",
            owns=["src/a.py", "src/b.py", "tests/**"],
            acceptance=[self.criterion(check="verify-b", proves=["sequence"])],
        )
        self.assertIn("sequence", self.focus(ok=False))
        cfg = yaml.safe_load((self.root / "chimera.yml").read_text())
        cfg["checks"]["verify-b"]["covers"] = ["tests/**"]
        self.change("chimera.yml", checks=cfg["checks"])
        self.assertIn("sequence", self.focus(ok=False))

    def test_replan_cannot_forget_sequence(self):
        self.software()
        self.change("knowledge/T-A.md", acceptance=[self.criterion(proves=["sequence"])])
        self.focus()
        self.change("knowledge/T-A.md", acceptance=[self.criterion()])
        self.assertIn("sequence", self.focus(ok=False))
        self.change("knowledge/T-B.md", acceptance=[self.criterion("B", lines=[1, 2])])
        self.assertIn(
            "sequence",
            self.cli(
                "amend", "T-A", "T-B", "--reason", "Extend behavior", stdin="Add a second case.", ok=False
            ),
        )

    def test_late_scoped_rule_invalidates_an_ordinary_plan(self):
        self.software()
        self.focus()
        self.cli("start", "T-A")
        self.scoped()
        self.put("src/a.py", "value=0")
        self.assertIn("stale plan", self.cli("finish", "T-A", ok=False))

    def test_github_reads_protected_sequence_check(self):
        repo = Repo()
        self.addCleanup(repo.close)
        repo.policy(lambda p: p.update(coverage={"code_requires_command_check": True}))
        repo.task("owns", ["src/validator.py"])
        repo.set("knowledge/rules/R-AUDIO.md", "paths", ["src/**"])
        repo.set("knowledge/rules/R-AUDIO.md", "risk_paths", {"sequence": ["src/**"]})
        repo.commit()
        repo.branch()
        repo.task("claimed_by", "builder-bot")
        repo.task("status", "active")
        self.assertIn("sequence", repo.gate().render())
        criteria = yaml.safe_load(repo.read("tasks/T-VALIDATOR.md").split("---")[1])["acceptance"]
        criteria[1].update(proves=["sequence"], lines=[1])
        path = "tasks/T-VALIDATOR.md"
        _, front, body = repo.read(path).split("---", 2)
        repo.write(
            path, "---\n" + yaml.safe_dump(dict(yaml.safe_load(front), acceptance=criteria)) + "---" + body
        )
        repo.policy(lambda p: p["checks"]["bundle-no-audio"].update(covers=["src/**"]))
        self.assertIn("sequence", repo.gate(approvals=["ana", "mo"]).render())

    def test_declared_rule_and_sequence_can_share_one_command(self):
        self.software()
        self.record(
            "R-1",
            type="rule",
            status="active",
            authority="Owner",
            source="Scope",
            paths=["src/**"],
            risks=["sequence"],
        )
        self.change(
            "knowledge/T-A.md",
            acceptance=[self.criterion(source=["R-1", "F-A"], proves=["sequence", "allowed", "denied"])],
        )
        self.focus("--also", "rule")
        self.cli("start", "T-A")
        self.put("src/a.py", "value=1")
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))

    def test_transition_matrix(self):
        from chimera_engine.gate import transition_error

        legal = {
            "proposed": {"ready", "active", "verified", "accepted", "delivered", "cancelled"},
            "ready": {"active", "verified", "accepted", "delivered", "cancelled"},
            "active": {"verified", "accepted", "delivered", "cancelled"},
            "verified": {"active", "accepted", "delivered", "cancelled"},
            "accepted": {"delivered"},
            "delivered": set(),
            "cancelled": set(),
        }
        for state, targets in legal.items():
            for target in legal:
                with self.subTest(state=state, target=target):
                    self.assertEqual(transition_error(state, target) is None, target in targets)

    def test_removed_sequence_result_cannot_serve_as_proof(self):
        self.software()
        self.change(
            "knowledge/T-A.md", delivery={"ref": "sample"}, acceptance=[self.criterion(proves=["sequence"])]
        )
        self.focus()
        self.cli("start", "T-A")
        self.put("src/a.py", "value=0")
        self.cli("finish", "T-A")
        file = self.root / ".chimera/local/work/T-A/finish.json"
        report = json.loads(file.read_bytes())
        del report["checks"]["verify-a"]
        file.write_text(json.dumps(report))
        self.assertIn("REQUEST PENDING", self.cli("status", "T-A", "--handoff"))
        self.assertIn("finish", self.cli("move", "T-A", "delivered", ok=False))

    def test_result_without_original_approval_does_not_resume(self):
        self.reviewed(False)
        self.cli("finish", "T-A")
        (self.root / ".chimera/local/work/T-A/review-plan.json").unlink()
        self.assertIn("REQUEST PENDING", self.cli("status", "T-A", "--handoff"))
        self.assertIn("review plan", self.cli("status", "T-A"))
        self.cli("move", "T-A", "delivered", ok=False)

    def test_software_bug_sequence_retains_original_regression(self):
        self.software()
        self.put("src/a.py", "def collect(events): return events\n")
        self.put(
            "tests/verify-a.py",
            "from pathlib import Path\n"
            "exec(Path('src/a.py').read_text())\n"
            "if collect(['fire', 'fire']) != ['fire']:\n"
            "    print('CHIMERA_REGRESSION AC-1')\n    raise SystemExit(1)\n",
        )
        self.change(
            "knowledge/T-A.md",
            acceptance=[self.criterion(proves=["reproduction", "cause", "regression", "sequence"])],
        )
        self.cli("plan", "bug", "T-A", stdin="Suppress repeat signals.")
        self.cli("start", "T-A")
        self.put("src/a.py", "def collect(events): return list(dict.fromkeys(events))\n")
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))
        data = json.loads((self.root / ".chimera/local/work/T-A/finish.json").read_bytes())
        self.assertTrue(data["restored"])

    def test_ordinary_change_in_existing_project_does_not_require_new_evidence(self):
        self.software()
        self.focus()
        self.cli("start", "T-A")
        self.put("src/a.py", "value=0")
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A"))
        self.assertIn("REQUEST VERIFIED", self.cli("status", "T-A", "--handoff"))

    def test_sequence_requires_dedicated_sensitivity_for_critical_work(self):
        self.software()
        self.scoped(critical=True)
        self.change(
            "knowledge/T-A.md",
            acceptance=[self.criterion(proves=["sequence"]), self.criterion(id="AC-2", sensitivity="mutant")],
        )
        self.assertIn("sensitivity", self.focus(ok=False))
        self.change(
            "knowledge/T-A.md", acceptance=[self.criterion(proves=["sequence"], sensitivity="mutant")]
        )
        assertion = "assert events(['begin', 'cancel', 'finish']) == []\n"
        self.put("tests/verify-a.py", "exec(open('src/a.py').read())\n" + assertion)
        self.put("tests/mutant.py", "def events(seq): return ['sent']\n"
                 "if events(['begin', 'cancel', 'finish']) != []:\n"
                 "    print('CHIMERA_SENSITIVITY AC-1')\n    raise SystemExit(1)\n")
        self.focus()
        self.decide("plan")
        self.cli("start", "T-A")
        self.put("src/a.py", "def events(seq): return [] if 'cancel' in seq else ['sent']\n")
        self.assertIn("review result", self.cli("finish", "T-A", ok=False))
        self.assertTrue(self.inspect("result")["witness_required"])
        self.decide("result", who="Birch", ok=False)

    def test_a_waiver_cannot_replace_the_sequence_trial(self):
        self.software()
        self.change(
            "chimera.yml",
            checks={
                "verify-a": {"command": ["./missing"], "reusable": False, "covers": ["src/a.py"]},
                "verify-b": {"command": [sys.executable, "-V"]},
            },
            waivers=[
                {
                    "check": "verify-a",
                    "reason": "Not installed",
                    "approved_by": "owner",
                    "expires": "2099-01-01",
                }
            ],
        )
        self.change("knowledge/T-A.md", acceptance=[self.criterion(proves=["sequence"])])
        self.focus()
        self.cli("start", "T-A")
        self.put("src/a.py", "value=0")
        out = self.cli("finish", "T-A", ok=False)
        self.assertIn("sequence", out)
        self.assertNotIn("accepted under waiver", out)

    def test_scoped_plan_gives_only_affected_verifier_guidance(self):
        self.software()
        self.focus("--review")
        packet = self.inspect("plan")
        self.assertNotIn("sequence", packet["required"])
        self.assertNotIn("event sequences", packet["instructions"])
