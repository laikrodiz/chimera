"""Adversarial policy validation for Chimera 2.26.

Verifies:
1. The six approved project checks in chimera.yml are isolated, reusable, and parallel-safe
   without weakening holdouts, always checks, historical aliases, or authority rules.
2. Unknown/unspecified checks stay fresh by default (never auto-reclassified).
3. Real CLI behavioral controls: split isolated package check vs. fresh external receiver
   contract check, post-review receiver drift rejection, transitive helper defect & recovery,
   and policy rollback invalidating prior reuse and approval.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "engine")]

import test_v2110  # noqa: E402
from chimera_engine import local_work, snapshot  # noqa: E402
from chimera_engine.records import Project  # noqa: E402

SIX_APPROVED = (
    "order-225",
    "observations-225",
    "comparisons-225",
    "verdict-225",
    "prior-decisions-225",
    "stopping-225",
)
MANDATORY_HOLDOUTS = (
    "doctor",
    "prepare-release",
    "release-integration",
    "trials-225",
    "install-225",
    "schema-225",
    "read-only-225",
    "restore-order",
    "restore-notes",
    "restore-claim",
    "restore-verdict",
)
HISTORICAL_ALIASES = ("stopping", "decision-contract")
REQUIRED_ALWAYS = ("doctor", "skill-links", "unit-tests", "adversarial-tests")
REQUIRED_SNAPSHOT_ROOTS = {"engine", "tests", "tools", ".agents", "chimera.yml"}


class Policy226Config(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy_path = ROOT / "chimera.yml"
        cls.raw = yaml.safe_load(cls.policy_path.read_text(encoding="utf-8"))
        cls.project = Project(ROOT)
        cls.policy = cls.project.policy
        cls.files = local_work.working_files(cls.project)

    def test_six_approved_checks_are_isolated_reusable_and_valid(self):
        checks = self.policy.checks
        for name in SIX_APPROVED:
            with self.subTest(check=name):
                self.assertIn(name, checks, f"missing approved check {name}")
                spec = checks[name]
                self.assertIs(spec.get("reusable"), True, f"{name} must set reusable: true")
                self.assertIs(spec.get("parallel_safe"), True, f"{name} must set parallel_safe: true")
                self.assertIn("snapshot", spec, f"{name} must declare explicit snapshot roots")
                self.assertFalse(spec.get("env"), f"{name} must not depend on ambient env allowlists")
                self.assertFalse(spec.get("outputs"), f"{name} must not declare outputs")
                self.assertTrue(
                    REQUIRED_SNAPSHOT_ROOTS.issubset(set(spec["snapshot"])),
                    f"{name} snapshot missing core roots: {REQUIRED_SNAPSHOT_ROOTS - set(spec['snapshot'])}",
                )
                snapshot.validate(spec)
                selected = snapshot.select(ROOT, spec, self.files)
                self.assertTrue(selected, f"{name} snapshot selected no files")
                self.assertFalse(
                    any(p.startswith(("docs/", "knowledge/", "tasks/")) for p in selected),
                    f"{name} snapshot unexpectedly pulled non-code docs/records",
                )

    def test_holdouts_aliases_always_and_authority_remain_intact(self):
        checks = self.policy.checks
        for name in MANDATORY_HOLDOUTS:
            with self.subTest(holdout=name):
                self.assertIn(name, checks, f"missing holdout check {name}")
                spec = checks[name]
                self.assertIs(spec.get("reusable"), False, f"holdout {name} must remain reusable: false")
                self.assertNotIn("snapshot", spec, f"holdout {name} must not be moved into a snapshot")
        for alias in HISTORICAL_ALIASES:
            self.assertIn(alias, checks, f"historical alias {alias} must not be silently removed")
        for req in REQUIRED_ALWAYS:
            self.assertIn(req, self.policy.always, f"always check {req} missing")
        authority = self.raw.get("authority") or {}
        for domain in ("intent", "architecture", "verification"):
            self.assertIn(domain, authority, f"authority.{domain} missing")


class Policy226Behavior(unittest.TestCase):
    def setUp(self):
        self.g = test_v2110.Executions()
        self.addCleanup(self.g.doCleanups)
        self.g.setUp()
        self.td = tempfile.TemporaryDirectory(prefix="policy226-ext-")
        self.addCleanup(self.td.cleanup)
        self.ext = Path(self.td.name).resolve()
        self.receiver = self.ext / "receiver.json"
        self.counts = self.ext / "launches.jsonl"

    def _launch_counts(self) -> dict[str, int]:
        if not self.counts.exists():
            return {}
        out: dict[str, int] = {}
        for line in self.counts.read_text(encoding="utf-8").splitlines():
            if line.strip():
                key = json.loads(line)["check"]
                out[key] = out.get(key, 0) + 1
        return out

    def _write_receiver(self, *, ready: bool = True, schema: str = "v2", fields: list[str] | None = None):
        payload = {"ready": ready, "version": schema, "fields": fields or ["id", "qty"]}
        self.receiver.write_text(json.dumps(payload), encoding="utf-8")

    def _setup_split_project(
        self, *, package_reusable: bool = True, omit_reusable: bool = False, plan_ok: bool = True
    ):
        g = self.g
        self._write_receiver()
        g.software()
        g.put(
            "src/common.py",
            "SCHEMA = 'v2'\ndef encode(row):\n    return {'id': row[0], 'qty': row[1]}\n",
        )
        g.put(
            "src/a.py",
            "from src.common import SCHEMA, encode\ndef export_rows(rows):\n    return [encode(r) for r in rows]\n",
        )
        # Isolated deterministic package check: reads only src/ and tests/, logs outside repo.
        g.put(
            "tests/verify-a.py",
            "import json, sys\n"
            "from pathlib import Path\n"
            "sys.path.insert(0, str(Path.cwd()))\n"
            f"with open({str(self.counts)!r}, 'a', encoding='utf-8') as f:\n"
            "    f.write(json.dumps({'check': 'package'}) + '\\n')\n"
            "from src.a import export_rows\n"
            "out = export_rows([('SKU-1', 0), ('SKU-2', -3)])\n"
            "assert out == [{'id': 'SKU-1', 'qty': 0}, {'id': 'SKU-2', 'qty': -3}], out\n",
        )
        # Fresh external receiver contract check: verifies actual exported keys against live receiver.
        g.put(
            "tests/receiver-check.py",
            "import json, sys\n"
            "from pathlib import Path\n"
            "sys.path.insert(0, str(Path.cwd()))\n"
            f"with open({str(self.counts)!r}, 'a', encoding='utf-8') as f:\n"
            "    f.write(json.dumps({'check': 'receiver'}) + '\\n')\n"
            f"live = json.loads(Path({str(self.receiver)!r}).read_text(encoding='utf-8'))\n"
            "assert live['ready'] is True, 'receiver unavailable'\n"
            "from src.a import SCHEMA, export_rows\n"
            "assert SCHEMA == live['version'], 'receiver version mismatch'\n"
            "sample = export_rows([('SKU-1', 1)])[0]\n"
            "assert sorted(sample.keys()) == sorted(live['fields']), 'receiver contract drift'\n",
        )
        pkg_spec = {
            "command": [sys.executable, "-B", "tests/verify-a.py"],
            "covers": ["src/**"],
        }
        if not omit_reusable:
            pkg_spec["reusable"] = package_reusable
            if package_reusable:
                pkg_spec["parallel_safe"] = True
                pkg_spec["snapshot"] = ["src", "tests"]
        checks = {
            "verify-a": pkg_spec,
            "receiver-boundary": {
                "command": [sys.executable, "-B", "tests/receiver-check.py"],
                "covers": ["src/a.py"],
                "reusable": False,
            },
        }
        g.change("chimera.yml", checks=checks, always=["receiver-boundary"])
        g.change("knowledge/T-A.md", owns=["src/**", "chimera.yml"])
        plan_out = g.focus("--review", ok=plan_ok)
        if plan_ok:
            g.decide("plan")
            g.cli("start", "T-A")
        return plan_out

    def _approve_result(self, *, who: str = "Verifier Bob"):
        g = self.g
        info = g.inspect("result")
        g.witness(
            "import sys\n"
            "from pathlib import Path\n"
            "sys.path.insert(0, str(Path.cwd()))\n"
            "from src.a import export_rows\n"
            "assert export_rows([('K', 2)]) == [{'id': 'K', 'qty': 2}]\n",
            rev=info["revision"],
        )
        g.decide("result", who=who, info=info)

    def test_unknown_unclassified_command_is_never_auto_reused(self):
        g = self.g
        # 1) Planning refuses an unclassified command (omitted reusable) instead of auto-reclassifying it.
        plan_out = self._setup_split_project(omit_reusable=True, plan_ok=False)
        self.assertIn("Classify 1 command (verify-a)", plan_out)
        self.assertFalse(Project(g.root).policy.checks["verify-a"].get("reusable"))

        # 2) Once explicitly classified reusable: false, it runs fresh on both sides of review.
        cfg = yaml.safe_load((g.root / "chimera.yml").read_text(encoding="utf-8"))
        cfg["checks"]["verify-a"]["reusable"] = False
        g.change("chimera.yml", checks=cfg["checks"])
        g.focus("--review")
        g.decide("plan")
        g.cli("start", "T-A")

        self.assertIn("review result", g.cli("finish", "T-A", ok=False))
        self.assertEqual(self._launch_counts(), {"package": 1, "receiver": 1})

        self._approve_result()
        self.assertIn("REQUEST VERIFIED", g.cli("finish", "T-A"))
        self.assertEqual(self._launch_counts(), {"package": 2, "receiver": 2})
        self.assertEqual(g.check()["execution"]["reason"], "reuse_disabled")

    def test_split_isolated_package_reuses_while_fresh_receiver_catches_post_review_drift(self):
        g = self.g
        self._setup_split_project(package_reusable=True)

        # Pre-approval finish runs both package (isolated) and receiver (fresh).
        self.assertIn("review result", g.cli("finish", "T-A", ok=False))
        self.assertEqual(self._launch_counts(), {"package": 1, "receiver": 1})

        # Approve result, then re-finish on identical files: package reuses (0 new launches), receiver runs fresh.
        self._approve_result()
        self.assertIn("REQUEST VERIFIED", g.cli("finish", "T-A"))
        self.assertEqual(self._launch_counts(), {"package": 1, "receiver": 2})
        self.assertEqual(g.check()["execution"]["reason"], "unchanged")

        # Post-review receiver drift behind a healthy service with the SAME version label ("v2"):
        # package files are unchanged, so receiver must run fresh and reject the drift.
        self._write_receiver(ready=True, schema="v2", fields=["id", "qty", "warehouse"])
        out = g.cli("finish", "T-A", ok=False)
        self.assertNotIn("REQUEST VERIFIED", out)
        self.assertIn("receiver-boundary", out)
        self.assertEqual(self._launch_counts(), {"package": 1, "receiver": 3})

    def test_shared_helper_defect_and_recovery_never_reuse_stale_pass(self):
        g = self.g
        self._setup_split_project(package_reusable=True)

        self.assertIn("review result", g.cli("finish", "T-A", ok=False))
        self.assertEqual(self._launch_counts(), {"package": 1, "receiver": 1})

        # Mutate transitive helper src/common.py inside snapshot: package must rerun and fail.
        bad_common = "SCHEMA = 'v2'\ndef encode(row):\n    return {'id': row[0], 'qty': row[1] + 1}\n"
        g.put("src/common.py", bad_common)
        out = g.cli("finish", "T-A", ok=False)
        self.assertNotIn("review result", out.lower())
        self.assertEqual(self._launch_counts()["package"], 2)
        self.assertEqual(g.check()["execution"]["reason"], "inputs_changed")

        # Restore helper: must run fresh after prior failure rather than reusing the earlier pass.
        g.put(
            "src/common.py",
            "SCHEMA = 'v2'\ndef encode(row):\n    return {'id': row[0], 'qty': row[1]}\n",
        )
        self.assertIn("review result", g.cli("finish", "T-A", ok=False))
        self.assertEqual(self._launch_counts()["package"], 3)
        self.assertEqual(g.check()["execution"]["reason"], "inputs_changed")

    def test_reverting_check_policy_invalidates_prior_reuse_and_approval(self):
        g = self.g
        self._setup_split_project(package_reusable=True)

        self.assertIn("review result", g.cli("finish", "T-A", ok=False))
        self._approve_result()
        self.assertIn("REQUEST VERIFIED", g.cli("finish", "T-A"))
        self.assertEqual(self._launch_counts(), {"package": 1, "receiver": 2})

        # Revert verify-a policy back to fresh (reusable: false, no snapshot).
        cfg = yaml.safe_load((g.root / "chimera.yml").read_text(encoding="utf-8"))
        cfg["checks"]["verify-a"] = {
            "command": [sys.executable, "-B", "tests/verify-a.py"],
            "covers": ["src/**"],
            "reusable": False,
        }
        g.change("chimera.yml", checks=cfg["checks"])

        # Reverted policy immediately blocks stale acceptance and delivery until amended.
        blocked = g.cli("finish", "T-A", ok=False)
        self.assertIn("checks changed since plan", blocked.lower())
        self.assertNotIn("REQUEST VERIFIED", blocked)
        g.cli("move", "T-A", "delivered", ok=False)

        # Amending into a fresh task ID under the reverted policy forces fresh execution
        # and a fresh result review (prior isolated pass and approval cannot carry over).
        t_a = yaml.safe_load((g.root / "knowledge/T-A.md").read_text(encoding="utf-8").split("---")[1])
        t_a.update(id="T-C", status="proposed")
        t_a.pop("claimed_by", None)
        g.put("knowledge/T-C.md", "---\n" + yaml.safe_dump(t_a) + "---\n")
        g.cli(
            "amend",
            "T-A",
            "T-C",
            "--reason",
            "Revert verify-a to fresh policy",
            "--supersede",
            "1",
            stdin="Find a service and require fresh verification.",
        )
        info = json.loads(g.cli("review", "plan", "T-C"))
        notes = {k: f"Reviewed {k}" for k in info["required"]}
        g.cli(
            "review",
            "plan",
            "T-C",
            "--by",
            "Verifier Carol",
            "--revision",
            info["revision"],
            "--approve",
            stdin=json.dumps(notes),
        )
        g.cli("start", "T-C")
        out = g.cli("finish", "T-C", ok=False)
        self.assertIn("review result", out.lower())
        self.assertNotIn("REQUEST VERIFIED", out)
        self.assertEqual(self._launch_counts(), {"package": 2, "receiver": 3})
        receipt = json.loads((g.root / ".chimera/local/work/T-C/finish.json").read_text(encoding="utf-8"))
        self.assertEqual(receipt["checks"]["verify-a"]["execution"]["reason"], "reuse_disabled")


if __name__ == "__main__":
    unittest.main()
