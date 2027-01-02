"""Public checks for the verification policy, planning instructions and launch counts."""
import json
from pathlib import Path
import sys
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
import test_v2110  # noqa: E402
from chimera_engine import VERSION  # noqa: E402


def guide_contract():
    refs = ROOT / ".agents/skills/chimera/references"
    plan = (refs / "plan.md").read_text()
    cli = (refs / "cli.md").read_text()
    return (VERSION == "2.26.1" and "Never add lines" in plan and "real prerequisites" in plan
            and "interrupted verification" in cli and "distinct native check" in cli)


class Economy(unittest.TestCase):
    def test_only_repeatable_offline_fixtures_are_selected(self):
        self.assertTrue(guide_contract())
        checks = yaml.safe_load((ROOT / "chimera.yml").read_text())["checks"]
        for name in ("verification-design", "stopping", "accounting", "review-cost", "review-convergence",
                     "snapshot-contract", "planning-contract"):
            spec = checks[name]
            self.assertTrue(spec["reusable"] and spec["parallel_safe"])
            self.assertIn("engine", spec["snapshot"])
            self.assertIn("tests", spec["snapshot"])
            self.assertNotIn("docs", spec["snapshot"])
            self.assertNotIn("outputs", spec)
        for name in ("doctor", "prepare-release", "release-integration", "procedural-work", "refresh-contract"):
            self.assertFalse(checks[name]["reusable"])
            self.assertNotIn("snapshot", checks[name])

    def test_resume_never_spends_evidence_or_refreshes_the_live_observation(self):
        g = test_v2110.Executions()
        self.addCleanup(g.doCleanups)
        g.setUp()
        live = g.log.with_suffix(".samples")
        self.addCleanup(live.unlink, missing_ok=True)
        probe = ("from pathlib import Path\n"
                 f"with open({str(live)!r},'a') as f: f.write('x')\n"
                 "assert not Path('.chimera/local/offline').exists()\n")
        g.setup_check(reviewed=True, snapshot=["tests", "src"], extra="assert '1' in Path('src/a.py').read_text()",
                      also={"service": dict(command=[sys.executable, "-c", probe], reusable=False)})
        g.cli("check", "T-A")
        self.assertEqual(g.calls(), 1)
        self.assertFalse(live.exists())
        self.assertIn("review result", g.cli("finish", "T-A", ok=False))
        self.assertEqual((g.calls(), live.read_text()), (1, "x"))
        for _ in range(2):
            self.assertIn("review result", g.cli("status", "T-A", "--handoff"))
        g.witness("from pathlib import Path\nassert 'value=1' in Path('src/a.py').read_text()")
        g.decide("result", who="Bob")
        self.assertIn("REQUEST VERIFIED", g.cli("finish", "T-A"))
        before = json.loads(g.cli("status", "T-A", "--stats"))["totals"]
        self.assertIn("REQUEST VERIFIED", g.cli("status", "T-A", "--handoff"))
        self.assertEqual(json.loads(g.cli("status", "T-A", "--stats"))["totals"], before)
        self.assertEqual((g.calls(), live.read_text()), (1, "xx"))
        g.put(".chimera/local/offline", "maintenance")
        g.cli("finish", "T-A", ok=False)
        self.assertEqual((g.calls(), live.read_text()), (1, "xxx"))
        g.cli("move", "T-A", "delivered", ok=False)
        g.put("src/a.py", "broken")
        g.cli("finish", "T-A", ok=False)
        self.assertEqual(g.calls(), 2)


if __name__ == "__main__":
    if sys.argv[1:] == ["--integrity"]:
        if not guide_contract():
            print("CHIMERA_INTEGRITY AC-2")
            raise SystemExit(1)
    else:
        unittest.main()
