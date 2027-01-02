"""Regression tests for 2.25 isolated snapshot reuse across external doc and manual note updates."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch

import yaml

ROOT = Path(os.environ.get("CHIMERA_TARGET_225", Path(__file__).resolve().parents[2])).resolve()
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "engine")]

import test_v2110  # noqa: E402
from chimera_engine.records import Project  # noqa: E402


class SnapshotNotes225(unittest.TestCase):
    def setUp(self):
        self.g = test_v2110.Executions()
        self.addCleanup(self.g.doCleanups)
        self.g.setUp()

    def _setup_snapshot_with_manual_note(self, *, reviewed: bool = True, extra_env: list[str] | None = None):
        g = self.g
        g.put("docs/guide.md", "Guide version one.\n")
        g.software()
        # Add a manual criterion alongside the automated snapshot check.
        criteria = [
            {"id": "AC-1", "method": "automated", "check": "verify-a", "source": ["F-A"], "lines": [1],
             "expect": "src passes"},
            {"id": "AC-2", "method": "manual", "source": ["F-A"], "lines": [1],
             "covers": ["docs/guide.md"], "expect": "External guide text matches the shipped behavior"},
        ]
        g.change("knowledge/T-A.md", owns=["src/**", "docs/guide.md"],
                 acceptance=criteria, delivery={"ref": "sample"})
        # Instrumented check runs in a private snapshot copy and cannot see docs/, knowledge/, or .chimera/.
        g.put(
            "tests/verify-a.py",
            g.script
            + "assert not any(Path(n).exists() for n in ('docs', 'docs/guide.md', 'knowledge', '.chimera', '.git'))\n"
            + "assert Path('src/a.py').read_text().strip() == 'value=1'\n",
        )
        checks = yaml.safe_load((g.root / "chimera.yml").read_text())["checks"]
        checks["verify-a"].update(
            reusable=True,
            snapshot=["src", "tests"],
            covers=["src/**"],
            **({"env": list(extra_env)} if extra_env else {}),
        )
        checks["doc-check"] = {
            "command": [sys.executable, "-c",
                        "assert open('docs/guide.md').read().strip().startswith('Guide version')"],
            "covers": ["docs/guide.md"],
            "reusable": False,
        }
        g.change("chimera.yml", checks=checks, always=["doc-check"])
        g.focus(*(["--review"] if reviewed else []))
        if reviewed:
            g.decide("plan")
        g.cli("start", "T-A")
        g.put("src/a.py", "value=1")

    def _observe(self, result: str, note: str, *, who: str = "Verifier Dana"):
        g = self.g
        brief_out = g.cli("brief", "T-A", "--role", "verifier")
        match = re.search(r"--revision\s+([0-9a-f]{12})", brief_out)
        if not match:
            status_out = g.cli("status", "T-A")
            match = re.search(r"revision\s+([0-9a-f]{12})", status_out)
        self.assertIsNotNone(match, f"could not locate verifier revision tag in:\n{brief_out}")
        g.cli("observe", "T-A", "AC-2", result, note, "--by", who, "--revision", match.group(1))

    def _approve_result(self, expected_doc: str, *, who: str = "Verifier Bob"):
        g = self.g
        info = g.inspect("result")
        g.witness(
            "from pathlib import Path\n"
            "assert Path('src/a.py').read_text().strip() == 'value=1'\n"
            f"assert Path('docs/guide.md').read_text().strip() == {expected_doc!r}\n",
            rev=info["revision"],
        )
        g.decide("result", who=who, info=info)

    def test_01_isolated_snapshot_not_reexecuted_on_external_doc_and_manual_note(self):
        """2.24 bug: editing an out-of-snapshot guide and recording a manual note must not rerun verify-a."""
        g = self.g
        self._setup_snapshot_with_manual_note(reviewed=True)

        self._observe("pass", "Checked guide version one")
        self.assertIn("review result", g.cli("finish", "T-A", ok=False))
        self.assertEqual(g.calls(), 1)

        self._approve_result("Guide version one.")
        self.assertIn("REQUEST VERIFIED", g.cli("finish", "T-A"))
        self.assertEqual(g.calls(), 1)
        self.assertEqual(g.check()["execution"]["reason"], "unchanged")

        # Update only the external guide (outside snapshot) and record a fresh manual observation.
        g.put("docs/guide.md", "Guide version two.\n")
        self._observe("pass", "Checked guide version two")

        # Prior approval must be invalidated, requiring a new result review before delivery.
        g.cli("move", "T-A", "delivered", ok=False)
        self.assertIn("review result", g.cli("finish", "T-A", ok=False))

        # Isolated snapshot inputs, plan, env, and outputs are unchanged: zero re-execution of verify-a.
        self.assertEqual(g.calls(), 1, "unrelated guide + manual note must not re-run isolated snapshot check")
        self.assertEqual(g.check()["execution"]["reason"], "unchanged")

        # New result review approves the updated guide and completes without re-running verify-a.
        self._approve_result("Guide version two.")
        self.assertIn("REQUEST VERIFIED", g.cli("finish", "T-A"))
        self.assertEqual(g.calls(), 1)
        self.assertEqual(g.check()["execution"]["reason"], "unchanged")
        g.cli("move", "T-A", "delivered")

    def test_02_stale_or_failed_manual_observation_invalidates_approval_and_blocks(self):
        """A cached snapshot pass never excuses a stale or failing manual observation."""
        g = self.g
        self._setup_snapshot_with_manual_note(reviewed=True)

        self._observe("pass", "Initial guide verified")
        self.assertIn("review result", g.cli("finish", "T-A", ok=False))
        self._approve_result("Guide version one.")
        self.assertIn("REQUEST VERIFIED", g.cli("finish", "T-A"))
        self.assertEqual(Project(g.root).task("T-A").status, "accepted")

        # Editing the covered guide makes the prior manual observation stale; finish must reject it.
        g.put("docs/guide.md", "Guide version two.\n")
        g.cli("move", "T-A", "delivered", ok=False)
        stale_out = g.cli("finish", "T-A", ok=False)
        self.assertNotIn("REQUEST VERIFIED", stale_out)
        self.assertEqual(Project(g.root).task("T-A").status, "active")

        # Recording a failing manual observation must keep T-A blocked despite prior passing snapshot check.
        self._observe("fail", "Guide wording fails check")
        fail_out = g.cli("finish", "T-A", ok=False)
        self.assertNotIn("REQUEST VERIFIED", fail_out)
        self.assertEqual(Project(g.root).task("T-A").status, "active")
        g.cli("move", "T-A", "delivered", ok=False)

        # Repairing the guide and recording a passing observation still requires fresh result review.
        g.put("docs/guide.md", "Guide version three.\n")
        self._observe("pass", "Guide wording repaired")
        self.assertIn("review result", g.cli("finish", "T-A", ok=False))
        self._approve_result("Guide version three.")
        self.assertIn("REQUEST VERIFIED", g.cli("finish", "T-A"))

    def test_03_changed_snapshot_inputs_and_visible_environment_force_rerun(self):
        """Counter-controls: in-snapshot file edits, mode changes, and allowlisted env changes must rerun."""
        g = self.g
        with patch.dict(os.environ, UNIT_MODE_225="alpha"):
            self._setup_snapshot_with_manual_note(reviewed=False, extra_env=["UNIT_MODE_225"])
            self._observe("pass", "Baseline note")
            g.cli("finish", "T-A")
            self.assertEqual(g.calls(), 1)

            # In-snapshot file addition must force a fresh execution.
            g.put("src/extra.py", "flag = True\n")
            self._observe("pass", "After src/extra.py")
            g.cli("finish", "T-A")
            self.assertEqual(g.calls(), 2)
            self.assertEqual(g.check()["execution"]["reason"], "inputs_changed")

            # In-snapshot permission change must force a fresh execution.
            (g.root / "src/a.py").chmod(0o755)
            self._observe("pass", "After chmod")
            g.cli("finish", "T-A")
            self.assertEqual(g.calls(), 3)
            self.assertEqual(g.check()["execution"]["reason"], "inputs_changed")

            # Visible allowlisted environment change must force a fresh execution.
            os.environ["UNIT_MODE_225"] = "beta"
            g.cli("finish", "T-A")
            self.assertEqual(g.calls(), 4)
            self.assertEqual(g.check()["execution"]["reason"], "environment_changed")

    def test_04_interrupted_run_and_prior_failure_invalidate_cached_snapshot(self):
        """Counter-controls: incomplete.json and snapshot failures cannot reuse an earlier pass."""
        g = self.g
        self._setup_snapshot_with_manual_note(reviewed=False)
        self._observe("pass", "Baseline note")
        g.cli("finish", "T-A")
        self.assertEqual(g.calls(), 1)

        # Simulated interrupted verification (incomplete.json) must discard earlier cached pass.
        marker = g.root / ".chimera/local/work/T-A/incomplete.json"
        marker.write_text(json.dumps({"tasks": ["T-A"], "failed": []}), encoding="utf-8")
        g.cli("finish", "T-A")
        self.assertEqual(g.calls(), 2, "interrupted run must re-execute snapshot check fresh")
        self.assertFalse(marker.exists())

        # Failing snapshot input must fail finish and never be excused by an earlier pass.
        g.put("src/a.py", "value=0")
        self._observe("pass", "Observe bad src")
        g.cli("finish", "T-A", ok=False)
        self.assertEqual(g.calls(), 3)
        self.assertEqual(g.check()["state"], "failing")
        self.assertEqual(Project(g.root).task("T-A").status, "active")

        # Repeated identical failure triggers the repeated-failure diagnostic block.
        g.cli("finish", "T-A", ok=False)
        self.assertEqual(g.calls(), 4)
        blocked = g.cli("finish", "T-A", ok=False)
        self.assertIn("--reassess", blocked)
        self.assertEqual(g.calls(), 4)

        # Restoring valid input requires a fresh execution and then passes cleanly.
        g.put("src/a.py", "value=1")
        self._observe("pass", "Observe restored src")
        g.cli("finish", "T-A")
        self.assertEqual(g.calls(), 5)
        self.assertEqual(g.check()["state"], "passing")


if __name__ == "__main__":
    unittest.main()
