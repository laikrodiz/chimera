"""Preserve engineering obligations when looking up less reference material."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / ".agents/skills/chimera"


class Reading(unittest.TestCase):
    def test_select_context_without_skipping_governing_records(self):
        entry = (SKILL / "SKILL.md").read_text()
        self.assertIn("knowledge_dirs", entry)
        self.assertRegex(entry, r"(?i)workflow.{0,80}(needed|relevant|only)")
        self.assertRegex(entry, r"(?i)(rules|records|contracts).{0,55}(full|complete)")
        self.assertRegex(entry, r"(?i)(links|manuals|references).{0,75}(gap|need|uncertain)")
        self.assertIn("status --handoff", entry)
        self.assertIn("references/routing.md#common-routes", entry)
        self.assertIn("references/plan.md#decompose", entry)
        self.assertIn("Tell the user:", entry)

    def test_small_change_does_not_require_opening_the_full_manual(self):
        entry = (SKILL / "SKILL.md").read_text()
        simple = next(s for s in entry.splitlines() if "unchanged checks" in s)
        self.assertIn("reversible", simple)
        self.assertIn("covered", simple)
        self.assertIn("finish", simple)
        self.assertNotIn("](", simple)
        self.assertLess(entry.index("unchanged checks"), entry.index("references/make.md"))
        self.assertIn("independent", (SKILL / "references/make.md").read_text().lower())

    def test_jobs_stay_independently_usable_and_keep_real_handoffs(self):
        for name in ("advise", "preview", "check", "measure", "make"):
            guide = (SKILL / "references" / (name + ".md")).read_text()
            with self.subTest(name=name):
                self.assertRegex(guide, r"(?i)(rules|decisions|records|governing|constraints)")
                self.assertLess(len(guide), 2000 if name == "make" else 980)
        check = (SKILL / "references/check.md").read_text().lower()
        for term in ("read-only", "handoff", "evidence", "independent", "verify.md#runtime"):
            self.assertIn(term, check)
        self.assertRegex(check, "no .{0,50}(edits|repairs|records|writes)")
        self.assertIn("live", check)

    def test_exact_format_takes_priority_over_supplementary_explanation(self):
        body = (SKILL / "references/preview.md").read_text().lower()
        self.assertRegex(body, r"format.{0,70}(stop|nothing else|no extra)")
        self.assertLess(body.index("format"), body.index("exception"))


if __name__ == "__main__":
    unittest.main()
