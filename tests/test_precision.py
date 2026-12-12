"""Black box requirements for the new protocol. No dependency on implementation modules."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOL = Path(
    os.environ.get(
        "TEST_CHIMERA_TOOL", Path(__file__).resolve().parents[1] / "tools/chimera.py"
    )
).resolve()


class Precision(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = dict(os.environ)
        self.env.pop("CHIMERA_REQUEST_FILE", None)
        self.cli("init", "--kind", "software")
        self.file("src/f.py", "def add(x): return x\n")
        self.file(
            "tests/test_f.py",
            "import unittest\nfrom src.f import add\nclass T(unittest.TestCase):\n def test_zero(self): self.assertEqual(add(0),0)\n",
        )
        p = self.root / "chimera.yml"
        p.write_text(
            p.read_text()
            .replace(
                "checks:\n",
                "checks:\n  unit:\n    command: [python3, -B, -m, unittest, discover, -s, tests]\n    covers: ['src/**','tests/**']\n",
                1,
            )
            .replace("always: [", "always: [unit, ", 1)
        )
        self.job = dict(
            request="Double the argument and keep the original interface.",
            route="bug",
            owns=["src/f.py", "tests/test_f.py"],
        )

    def file(self, name, body):
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body)
        return p

    def cli(self, *args, body=None, error=False):
        result = subprocess.run(
            [sys.executable, "-B", str(TOOL), "--root", str(self.root), *args],
            input=body if isinstance(body, str) else json.dumps(body or {}),
            capture_output=True,
            text=True,
            cwd=self.root,
            env=self.env,
        )
        out = result.stdout + result.stderr
        self.assertNotIn(
            "Traceback", result.stderr
        )  # captured failures belong in the proof record
        if error:
            self.assertNotEqual(0, result.returncode, out)
            return out
        self.assertEqual(0, result.returncode, out)
        return json.loads(result.stdout)

    def start(self, **changes):
        return self.cli("start", body={**self.job, **changes})

    def build(self):
        self.file("src/f.py", "def add(x): return x * 2\n")
        p = self.root / "tests/test_f.py"
        p.write_text(
            p.read_text() + " def test_two(self): self.assertEqual(add(2),4)\n"
        )

    def approve(self, packet, by="external", **changes):
        data = dict(
            revision=packet["revision"],
            by=by,
            verdict="pass",
            findings={
                key: "Observed add(2) == 4 in src/f.py with unchanged signature."
                for key in packet["required"]
            },
        )
        return {**data, **changes}

    def reviewed_start(self, **changes):
        p = self.start(
            independent_review="on",
            plan="Check callers and verify all requirements.",
            **changes,
        )
        actor = self.env.get("CHIMERA_ACTOR")
        if actor:
            self.env["CHIMERA_ACTOR"] = "planner"
        self.cli("decide", body=self.approve(p, "planner"))
        if actor:
            self.env["CHIMERA_ACTOR"] = actor

    def ready(self):
        self.reviewed_start()
        self.build()
        self.cli("check")
        return self.cli("review")

    def test_external_original_cannot_be_substituted(self):
        self.env["CHIMERA_REQUEST_FILE"] = str(
            self.file("request.txt", "Never delete drafts.")
        )
        self.cli(
            "start",
            body=dict(self.job, request="Never delete published items."),
            error=True,
        )

    def test_one_sentence_can_support_many_checks(self):
        p = self.start(
            requirements=[
                {
                    "quote": "Double the argument",
                    "expect": "Output equals the input times two",
                },
                {
                    "quote": "Double the argument",
                    "expect": "Negative values also double",
                },
            ]
        )
        self.assertEqual(p["messages"], [self.job["request"]])
        self.assertTrue({"R1", "R2", "R3"} <= set(p["required"]))

    def test_read_only_no_record(self):
        for r in ("review", "priorities", "design", "outcomes"):
            self.assertEqual("READ_ONLY", self.start(route=r)["status"])
        self.assertEqual(self.cli("status")["status"], "IDLE")

    def test_open_job_cannot_be_replaced(self):
        self.start()
        self.cli("start", body=self.job, error=True)

    def test_only_exact_quotes(self):
        self.cli(
            "start",
            body=dict(
                self.job,
                requirements=[dict(quote="Remove the argument", expect="Removed")],
            ),
            error=True,
        )

    def test_direct_must_be_small(self):
        self.cli("start", body=dict(self.job, route="direct"), error=True)
        self.cli(
            "start",
            body=dict(self.job, route="direct", owns=["src/auth.py"]),
            error=True,
        )

    def test_direct_is_not_independent(self):
        self.start(route="direct", owns=["src/f.py"])
        self.file("src/f.py", "def add(x): return x*2\n")
        self.assertEqual("CHECKED", self.cli("check")["status"])
        self.assertEqual(self.cli("finish")["status"], "CHECKED")

    def test_no_self_approval_and_unexecuted_evidence(self):
        p = self.ready()
        self.cli("finish", error=True)
        self.cli("decide", body=self.approve(p, by="lead"), error=True)
        self.cli("decide", body=self.approve(p, findings={}), error=True)
        self.cli("decide", body=self.approve(p), error=True)

    def test_reviewer_executes_proof_and_rejects_stale(self):
        p = self.ready()
        self.cli(
            "witness", "external", body="from src.f import add\nassert add(-5)==-10"
        )
        self.cli("decide", body=self.approve(p))
        self.assertEqual("VERIFIED", self.cli("finish")["status"])
        self.file("src/f.py", "def add(x): return x\n")
        self.cli("finish", error=True)
        self.assertEqual("STALE", self.cli("status")["status"])

    def test_real_defect_must_be_detected(self):
        self.start()
        self.file("src/f.py", "def add(x): return x*2\n")
        self.cli("check", error=True)

    def test_scope_and_rule_drift(self):
        self.start()
        self.build()
        self.file("outside.txt", "surprise")
        self.cli("check", error=True)
        (self.root / "outside.txt").unlink()
        p = self.root / "chimera.yml"
        p.write_text(p.read_text() + "\n# policy changed\n")
        self.cli("check", error=True)

    def test_escalate_for_auth(self):
        p = self.start(
            owns=["src/auth.py"],
            plan="Check permitted and denied calls before enabling access.",
        )
        self.assertEqual("PLAN", p["status"])
        self.assertIn("denied", p["required"])
        self.file("src/auth.py", "pass")
        self.cli("decide", body=self.approve(p), error=True)

    def test_duplicate_plan_is_idempotent(self):
        p = self.start(
            risks=["privacy"],
            plan="Trace callers, apply the rule and test both outcomes.",
        )
        a = self.approve(p, by="planner")
        self.cli("decide", body=a)
        self.cli("decide", body=a)
        self.cli("decide", body=dict(a, by="different"), error=True)
        self.build()
        self.cli("check")
        q = self.cli("review")
        self.cli("witness", "planner", body="assert True", error=True)
        self.cli("decide", body=self.approve(q, by="planner"), error=True)

    def test_manual_rejection_sticks(self):
        p = self.ready()
        self.cli(
            "decide",
            body=self.approve(
                p, verdict="fail", findings={"R1": "Wrong behavior at the boundary"}
            ),
        )
        self.cli("check", error=True)
        self.cli("decide", body=self.approve(p), error=True)
        self.cli("finish", error=True)

    def test_failed_probe_blocks_approval(self):
        p = self.ready()
        self.cli("witness", "external", body="assert 1 == 2", error=True)
        self.cli("decide", body=self.approve(p), error=True)

    def test_unchanged_files_and_bounds(self):
        self.file("config.json", '{"size":12}')
        self.start(
            route="maintenance",
            owns=["config.json"],
            rules=[["number", "config.json", "size", 1, 15]],
        )
        self.file("config.json", '{"size":16}')
        self.cli("check", error=True)
        self.file("config.json", '{"size":15}')
        self.assertEqual(self.cli("check")["status"], "CHECKED")

    def test_correction_retains_history(self):
        p = self.ready()
        q = self.cli(
            "amend",
            body=dict(
                request="Also preserve negative inputs.", reason="Additional constraint"
            ),
        )
        self.assertEqual(
            q["messages"], [self.job["request"], "Also preserve negative inputs."]
        )
        self.assertIn("R2", q["required"])
        self.cli("decide", body=self.approve(p), error=True)

    def test_no_path_escape(self):
        for f in ("../outside", "/tmp/x", ".chimera/local/record", "chimera.yml"):
            self.cli("start", body=dict(self.job, owns=[f]), error=True)

    def test_cancellation(self):
        self.start()
        self.cli("cancel", "User stopped work")
        self.cli("check", error=True)
        self.cli("finish", error=True)

    def test_routes(self):
        self.assertGreaterEqual(len(self.cli("routes")["routes"]), 22)

    def test_constant_comparison_is_not_a_witness(self):
        self.ready()
        self.cli("witness", "external", body="assert 3 == 3", error=True)

    def test_skipped_witness(self):
        self.ready()
        self.cli("witness", "external", body="for x in []: assert x > 0", error=True)

    def test_required_negative_case(self):
        p = self.start(
            risks=["auth"], plan="Trace callers, apply the rule and test both outcomes."
        )
        a = self.approve(p)
        del a["findings"]["denied"]
        self.cli("decide", body=a, error=True)

    def test_unchanged(self):
        self.start(rules=[["unchanged", "src/f.py"]])
        self.build()
        self.cli("check", error=True)

    def test_signature(self):
        self.start(rules=[["signature", "src/f.py", "add"]])
        self.build()
        self.file("src/f.py", "def add(y): return 2*y")
        self.cli("check", error=True)

    def test_crossed_negative(self):
        self.start(
            route="document",
            owns=["note.txt"],
            rules=[["excludes", "note.txt", "private"]],
        )
        self.file("note.txt", "private")
        self.cli("check", error=True)

    def test_zero_effect_amendment_cannot_clear_rejection(self):
        p = self.ready()
        self.cli(
            "decide",
            body=self.approve(p, verdict="fail", findings={"R1": "behavior incorrect"}),
        )
        self.cli("amend", body={"reason": "try again"}, error=True)

    def test_latest_judgment_requires_current_evidence(self):
        p = self.ready()
        self.cli("witness", "external", body="from src.f import add\nassert add(1)==2")
        self.file("src/f.py", "def add(x): return x+1")
        self.cli("decide", body=self.approve(p), error=True)

    def test_specific_correction(self):
        self.start(
            requirements=[dict(quote="Double the argument", expect="twice the input")]
        )
        r = self.cli(
            "amend",
            body=dict(
                request="Triple it instead.", supersede=["R2"], reason="correction"
            ),
        )
        self.assertIn("R1", r["required"])
        self.assertIn("R3", r["required"])
        self.assertIn("correction", r["required"]["R2"])

    def test_direct_cannot_cover_policy(self):
        self.file(
            "knowledge/rules/RULE-1.md",
            "---\nid: RULE-1\ntype: rule\nstatus: active\ntitle: Frozen\npaths: [src/**]\n---\nDo not change behavior.",
        )
        self.cli(
            "start", body=dict(self.job, route="direct", owns=["src/f.py"]), error=True
        )

    def test_symlink_escape(self):
        (self.root / "src/outside").symlink_to(self.root.parent)
        self.cli("start", body=dict(self.job, owns=["src/outside/new"]), error=True)

    def test_project_input_required_for_verification(self):
        self.reviewed_start(route="maintenance", owns=["src/other.py"])
        self.file("src/other.py", "pass")
        self.cli("check")
        self.cli("decide", body=self.approve(self.cli("review")), error=True)

    def test_duplicate_json_keys(self):
        self.cli("start", body='{"route":"document","route":"bug"}', error=True)

    def test_review_accepts_grouped_evidence(self):
        self.reviewed_start(
            route="document", owns=["notice.md"], request="Send only the summary."
        )
        self.file("notice.md", "Send the summary and nothing else.")
        self.cli("check")
        p = self.cli("review")
        self.cli(
            "decide",
            body=self.approve(
                p,
                findings={
                    " ".join(
                        p["required"]
                    ): "Inspected the notice. It explicitly rules out any other content."
                },
            ),
        )
        self.assertEqual("VERIFIED", self.cli("finish")["status"])

    def test_write_guard(self):
        self.cli("permit", "src/f.py", error=True)
        self.start(
            risks=["privacy"],
            plan="Trace callers, apply the rule and test both outcomes.",
        )
        self.cli("permit", "src/f.py", error=True)
        self.cli("decide", body=self.approve(self.cli("review"), by="planner"))
        self.cli("permit", "src/f.py")
        self.cli("permit", "outside.py", error=True)
        self.cli("permit", "src/auth.py", error=True)
        self.env["CHIMERA_INTENT"] = "review"
        self.cli("permit", "src/f.py", error=True)

    def test_host_authority_overrides_route(self):
        self.env["CHIMERA_INTENT"] = "discuss"
        self.assertEqual(self.start()["status"], "READ_ONLY")
        self.assertEqual(self.cli("status")["status"], "IDLE")

    def test_host_identity(self):
        self.env["CHIMERA_ACTOR"] = "dev"
        p = self.ready()
        self.cli(
            "witness",
            "unrelated",
            body="from src.f import add\nassert add(1)==2",
            error=True,
        )
        self.env["CHIMERA_ACTOR"] = "reviewer-1"
        self.cli(
            "witness", "reviewer-1", body="from src.f import add\nassert add(1)==2"
        )
        self.env.pop("CHIMERA_ACTOR")
        self.cli("decide", body=self.approve(p, by="reviewer-1"), error=True)

    def test_review_known_regression_command(self):
        p = self.ready()
        self.cli("witness", "external", "--check", "unknown", error=True)
        self.cli("witness", "external", "--check", "unit")
        self.cli("decide", body=self.approve(p))
        self.assertEqual(self.cli("finish")["status"], "VERIFIED")

    def test_tampering(self):
        import sqlite3

        self.ready()
        with sqlite3.connect(self.root / ".chimera/local/precision.sqlite") as db:
            db.execute("UPDATE events SET data='{}' WHERE seq=1")
        self.cli("status", error=True)

    def test_evidence_on_check_failure(self):
        self.start()
        self.file("src/f.py", "def add(x):return x+1")
        self.cli("check", error=True)
        self.assertEqual(self.cli("status")["status"], "FAILED")
        self.assertTrue(self.cli("evidence")["failure"])
        self.build()
        self.assertEqual(self.cli("check")["status"], "CHECKED")

    def test_bad_witness_needs_fresh_reviewer(self):
        p = self.ready()
        self.cli(
            "witness",
            "first",
            body="from src.f import add\nassert add(1)==3",
            error=True,
        )
        q = self.cli("challenge", "The expected result should be twice the input")
        self.assertNotEqual(p["revision"], q["revision"])
        self.cli(
            "witness",
            "first",
            body="from src.f import add\nassert add(1)==2",
            error=True,
        )
        self.cli("witness", "fresh", body="from src.f import add\nassert add(1)==2")
        self.cli("decide", body=self.approve(q, by="fresh"))
        self.assertIn("dispute", self.cli("evidence"))
        self.assertEqual(self.cli("finish")["status"], "VERIFIED")

    def test_challenge_cannot_replace_verdict(self):
        p = self.ready()
        self.cli(
            "decide",
            body=self.approve(p, verdict="fail", findings={"R1": "behavior incorrect"}),
        )
        self.cli("challenge", "try another reviewer", error=True)

    def test_no_previous_approval_after_return_to_build(self):
        p = self.ready()
        self.cli("witness", "external", body="from src.f import add\nassert add(1)==2")
        self.cli("decide", body=self.approve(p))
        self.file("src/f.py", "def add(x): return 2*x")
        self.assertEqual("REVIEW", self.cli("check")["status"])
        self.cli("finish", error=True)

    def test_idle_actions_are_read_only(self):
        for op in ("review", "finish", "evidence", "check"):
            self.cli(op, error=True)
        self.cli("history")
        self.cli("status")
        self.assertFalse((self.root / ".chimera/local").exists())

    def test_read_only_intents_override_every_edit_route(self):
        for intent in (
            "review",
            "design",
            "investigate",
            "plan",
            "discuss",
            "priorities",
            "outcomes",
        ):
            self.env["CHIMERA_INTENT"] = intent
            for name in ("feature", "product", "direct", "incident"):
                self.assertEqual("READ_ONLY", self.start(route=name)["status"])
        self.assertFalse((self.root / ".chimera/local").exists())
