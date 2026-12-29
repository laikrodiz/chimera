"""Examples in the installed planning guide must work as declared."""
from pathlib import Path
import sys
import unittest

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import test_v2110  # noqa: E402


class CheckDesign(unittest.TestCase):
    def test_classification_before_execution(self):
        g = test_v2110.Executions()
        g.setUp()
        self.addCleanup(g.doCleanups)
        guides = g.root / ".agents/skills/chimera/references"
        guide = (guides / "records.md").read_text().split("## Checks in chimera.yml")[1].split("\n## ")[0]
        planning = (guides / "plan.md").read_text().split("## decompose")[1].split("\n## ")[0]
        for rule in ("untracked", "timing", "uncertain", "external", "probe"):
            self.assertIn(rule, guide)
        for rule in ("integration", "separate", "tracked", "outputs"):
            self.assertIn(rule, planning.lower())
        examples = yaml.safe_load(guide.split("```yaml")[1].split("```")[0])["checks"]
        self.assertIs(examples["unit"]["reusable"], True)
        self.assertIs(examples["service"]["reusable"], False)
        marker = g.root.with_suffix(".status219")
        self.addCleanup(marker.unlink, missing_ok=True)
        marker.write_text("available")
        service = dict(examples["service"], command=[sys.executable, "-c",
                       f"from pathlib import Path; assert Path({str(marker)!r}).read_text() == 'available'"])
        g.setup_check(reviewed=True, reusable=examples["unit"]["reusable"], also={"service": service})
        self.assertIn("review result", g.cli("finish", "T-A", ok=False))
        g.witness("from pathlib import Path\nassert 'value=1' in Path('src/a.py').read_text()")
        g.decide("result", who="Bob")
        marker.write_text("offline")
        self.assertIn("FAILED", g.cli("finish", "T-A", ok=False))
        self.assertEqual(g.calls(), 1)
        self.assertFalse(g.report.with_name("request.json").exists())


if __name__ == "__main__":
    unittest.main()
