"""Public interface tests. External receipts and review identities are synthetic."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "engine")]
import test_v160
from chimera_engine.records import Project


class Handoff(unittest.TestCase):
    setUp, cli, put = test_v160.Gates.setUp, test_v160.Gates.cli, test_v160.Gates.put
    record, task = test_v160.Gates.record, test_v160.Gates.task
    guide = "deliverables/guide.md"
    tid = "TASK-001"

    def plan(self, artifact=None, ok=True):
        target = {"ref": "desk"}
        if artifact is not None:
            target["artifact"] = artifact
        task = dict(outcome="Deliver reviewed guide", source=["F-A"], owns=[self.guide], delivery=target,
                    check="no-placeholders", proves=["readiness", "authorization"])
        return self.cli("plan", "release", "--submit",
                        stdin=json.dumps(dict(request="Send approved guide to desk.", tasks=[task])), ok=ok)

    def decide(self, stage):
        pkt = json.loads(self.cli("review", stage, self.tid))
        self.cli("review", stage, self.tid, "--by", {"plan":"Pine", "result":"Slate"}[stage],
                 "--approve", "--revision", pkt["revision"],
                 stdin=json.dumps({k:"Fixture evidence for "+k for k in pkt["required"]}))
        return pkt

    @property
    def folder(self):
        return self.root / ".chimera/local/work" / self.tid

    def accepted(self, bound=True):
        # Even the non-reusable check must not be launched by status or recording.
        policy = self.root / "chimera.yml"
        opts = yaml.safe_load(policy.read_text())
        self.counter = self.root / ".chimera/local/count"
        opts["checks"]["count"] = dict(command=[sys.executable, "-c",
            "from pathlib import Path;p=Path('.chimera/local/count');p.open('a').write('x')"],
            covers=[self.guide], reusable=False)
        opts["always"] = ["count"]
        policy.write_text(yaml.safe_dump(opts))
        self.plan(self.guide if bound else None)
        self.decide("plan")
        self.cli("start", self.tid)
        self.put(self.guide, "New guide.\n")
        self.assertIn("review result", self.cli("finish", self.tid, ok=False))
        self.cli("status", self.tid, "--delivery", ok=False)
        pkt = self.decide("result")
        last = self.cli("finish", self.tid)
        self.assertIn("REQUEST VERIFIED", last)
        self.assertEqual(self.counter.read_text(), "xx")
        self.assertIn("requires a fresh run: count", last)
        self.expected = sha256((self.root / self.guide).read_bytes()).hexdigest()
        if bound:
            self.assertIn(self.expected, json.dumps(pkt))
        return last

    def receipt(self, **diff):
        data = dict(ref="desk", version="v1", sha256=self.expected, access=True, behavior=True)
        data.update(diff)
        path = self.root / ".chimera/local/live.json"
        path.write_text(json.dumps(data))
        return str(path)

    def test_other_active_edits_are_announced_before_effect(self):
        self.put("tests/other.py", "v=1")
        self.task("T-B", "Change second", [1])
        g = test_v160.Gates.change
        g(self, "knowledge/T-B.md", owns=["tests/other.py"], depends_on=[])
        self.cli("plan", "feature", "T-B", stdin="Change second.")
        self.tid = "T-B"
        self.decide("plan")
        self.tid = "TASK-001"
        self.cli("start", "T-B")
        self.plan()
        self.decide("plan")
        self.cli("start", self.tid)
        self.put(self.guide, "New.\n")
        self.put("tests/other.py", "v=2")
        self.cli("finish", self.tid, ok=False)
        self.decide("result")
        last = self.cli("finish", self.tid)
        self.assertIn("sibling-exempt", self.cli("move", self.tid, "delivered", ok=False))
        self.assertIn("DELIVERY BLOCKED", last)
        self.assertIn("DELIVERY BLOCKED", self.cli("status", self.tid, "--handoff"))
        self.cli("status", self.tid, "--delivery", ok=False)

    def test_verifier_can_withdraw_after_approval(self):
        self.accepted()
        task = self.tid
        info = json.loads(self.cli("review", "result", task))
        self.cli("review", "result", task, "--reject", "--by", "Slate", "--revision", info["revision"],
                 stdin=json.dumps({"scope": "A wrong price survived the earlier check."}))
        self.cli("status", task, "--delivery", ok=False)
        self.cli("move", task, "delivered", "--receipt", self.receipt(), ok=False)
        self.assertIn("rejected", self.cli("finish", task, ok=False))
        self.assertEqual(self.counter.read_text(), "xx")

    def test_sealed_handoff_never_uses_changed_unowned_files(self):
        self.put("deliverables/two.md", "Original.")
        self.task("T-B", "Change secondary guide", [1])
        test_v160.Gates.change(self, "knowledge/T-B.md", owns=["deliverables/two.md"], depends_on=[])
        self.accepted()
        tid = self.tid
        self.tid = "T-B"
        self.cli("plan", "feature", "T-B", "--review", stdin="Update second.")
        self.decide("plan")
        self.cli("start", "T-B")
        self.put("deliverables/two.md", "Revised.")
        self.assertIn("--delivery", self.cli("status", tid, "--handoff"))
        self.assertNotIn("finish "+tid, self.cli("status", tid, "--handoff"))
        self.assertIn("approved artifact only", self.cli("status", tid, "--delivery"))
        self.cli("finish", "T-B", ok=False)
        self.decide("result")
        self.cli("finish", "T-B")
        self.cli("status", tid, "--delivery")
        self.put("deliverables/two.md", "Unowned edit.")
        self.cli("status", tid, "--delivery", ok=False)
        self.cli("move", tid, "delivered", "--receipt", self.receipt(), ok=False)
        self.put("deliverables/two.md", "Revised.")
        decision = json.loads((self.folder.parent / tid / "review-result.json").read_text())
        self.cli("review", "result", tid, "--reject", "--by", "Slate", "--revision", decision["revision"],
                 stdin=json.dumps({"scope": "A wrong price survived approval."}))
        self.cli("status", tid, "--delivery", ok=False)

    def test_receipt_is_not_an_editable_project_input(self):
        self.accepted()
        live = Path(self.receipt())
        alias = live.with_name("alias")
        alias.symlink_to(live)
        for path in (alias, live.relative_to(self.root)):
            self.cli("status", self.tid, "--delivery", "--receipt", str(path), ok=False)

    def test_existing_ref_only_handoff_does_not_repeat_checks(self):
        self.accepted(False)
        reply = json.loads(self.cli("status", self.tid, "--delivery"))
        self.assertEqual(reply["ref"], "desk")
        self.assertFalse(reply.get("sha256"))
        self.cli("move", self.tid, "delivered")
        self.cli("status", self.tid, "--delivery")
        self.assertEqual(self.counter.read_text(), "xx")

    def test_recover_lost_ack_and_confirm_live_without_reverification(self):
        self.assertIn("DELIVERY", self.accepted())
        live = self.receipt()
        before = json.loads(self.cli("status", self.tid, "--delivery"))
        self.assertEqual(before["sha256"], self.expected)
        self.cli("move", self.tid, "delivered", ok=False)
        self.cli("move", self.tid, "delivered", "--receipt", live)
        self.assertEqual(Project(self.root).task(self.tid).status, "delivered")
        after = json.loads(self.cli("status", self.tid, "--delivery", "--receipt", live))
        self.assertEqual(after["status"], "delivered")
        self.assertEqual(after["version"], "v1")
        self.cli("status", self.tid, "--delivery", "--receipt", self.receipt(access=False), ok=False)
        self.assertEqual(self.counter.read_text(), "xx")

    def test_no_new_authority_from_wrong_or_unhealthy_target(self):
        self.accepted()
        for change in (dict(ref="public"), dict(sha256="0"*64), dict(access=False), dict(behavior=False),
                       dict(behavior=1), dict(version=""), dict(secret="never-log-this")):
            with self.subTest(change=change):
                live = self.receipt(**change)
                self.cli("status", self.tid, "--delivery", "--receipt", live, ok=False)
                out = self.cli("move", self.tid, "delivered", "--receipt", live, ok=False)
                self.assertNotIn("never-log-this", out)
                self.assertEqual(Project(self.root).task(self.tid).status, "accepted")
        self.assertEqual(self.counter.read_text(), "xx")

    def test_refuse_stale_reverted_and_interrupted_delivery(self):
        self.accepted()
        live = self.receipt()
        for rel in (self.guide, ".chimera/local/work/TASK-001/incomplete.json", "knowledge/F-A.md",
                    ".chimera/local/work/TASK-001/request.json", ".chimera/local/work/TASK-001/review-result.json"):
            with self.subTest(path=rel):
                p = self.root / rel
                old = p.read_bytes() if p.exists() else None
                p.write_text("{}" if rel.endswith(".json") else "Changed.\n")
                self.cli("status", self.tid, "--delivery", ok=False)
                self.cli("move", self.tid, "delivered", "--receipt", live, ok=False)
                if old is not None:
                    p.write_bytes(old)
                else:
                    p.unlink()
        self.assertEqual(Project(self.root).task(self.tid).status, "accepted")
        self.assertEqual(self.counter.read_text(), "xx")

    def test_no_filename_or_manifest_escape(self):
        for path in ("", "/etc/passwd", "../test", ".chimera/local/log", "x/./y", "x\\y", 1, "x\n"):
            with self.subTest(path=path):
                self.plan(path, ok=False)
        self.assertNotIn(self.tid, Project(self.root).records)

    def test_changed_artifact_mapping_cannot_borrow_approval(self):
        self.accepted()
        path = self.root / Project(self.root).task(self.tid).path
        original = path.read_text()
        for change in (original.replace("artifact: "+self.guide, "artifact: other"),
                       original.replace("  artifact: "+self.guide+"\n", "")):
            self.assertNotEqual(original, change)
            path.write_text(change)
            self.cli("status", self.tid, "--delivery", ok=False)
            self.cli("move", self.tid, "delivered", ok=False)
        path.write_text(original)
        self.cli("status", self.tid, "--delivery")


if __name__ == "__main__":
    unittest.main()
