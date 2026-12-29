"""Independent outcomes may share original request lines. Coverage stays mandatory."""

import json
import subprocess
from pathlib import Path
import sys
import unittest


TESTS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TESTS), str(TESTS.parent / "engine")]
import test_v160  # noqa: E402


class Planning220(unittest.TestCase):
    """Source-based multi-task splitting at any line count without weakening gates."""

    def setUp(self):
        self.g = test_v160.Gates()
        self.g.setUp()
        self.addCleanup(self.g.doCleanups)

    def _setup_software_three_outcomes(
        self,
        *,
        lines_map=None,
        sources_map=None,
        same_command_for_c=False,
        overlap_b_c=False,
        independent_review="auto",
        c_source_type="feature",
        c_source_status="active",
    ):
        g = self.g
        lines_map = lines_map or {"T-A": [1, 2], "T-B": [1, 2], "T-C": [1, 2]}
        sources_map = sources_map or {"T-A": ["F-A"], "T-B": ["F-B"], "T-C": ["F-C"]}

        g.record("F-A", type="feature", status="active")
        g.record("F-B", type="feature", status="active")
        if c_source_type == "process":
            g.record("F-C", type="process", status=c_source_status, paths=["src/c.py"])
        elif c_source_type == "rule":
            g.record("F-C", type="rule", status=c_source_status, authority="product-owner", source="owner")
        else:
            g.record("F-C", type=c_source_type, status=c_source_status)

        g.put("src/a.py", "A = 1\n")
        g.put("src/b.py", "B = 1\n")
        g.put("src/c.py", "C = 1\n")
        g.put("tests/test_a.py", "from pathlib import Path\nassert 'A = 1' in Path('src/a.py').read_text()\n")
        g.put("tests/test_b.py", "from pathlib import Path\nassert 'B = 1' in Path('src/b.py').read_text()\n")
        g.put("tests/test_c.py", "from pathlib import Path\nassert 'C = 1' in Path('src/c.py').read_text()\n")
        g.put(
            "tests/test_all.py",
            "from pathlib import Path\n"
            "assert all(Path(p).is_file() for p in ('src/a.py', 'src/b.py', 'src/c.py'))\n",
        )

        checks = {
            "chk-a": dict(command=[sys.executable, "-B", "tests/test_a.py"], covers=["src/a.py"], reusable=True),
            "chk-b": dict(command=[sys.executable, "-B", "tests/test_b.py"], covers=["src/b.py"], reusable=True),
            "chk-c": dict(
                command=[sys.executable, "-B", "tests/test_a.py" if same_command_for_c else "tests/test_c.py"],
                covers=["src/c.py"],
                reusable=True,
            ),
            "chk-int": dict(command=[sys.executable, "-B", "tests/test_all.py"], covers=["src/**"], reusable=True),
        }
        g.change(
            "chimera.yml",
            independent_review=independent_review,
            coverage={"code_requires_command_check": True},
            acceptance_tests=["tests/test_*.py"],
            checks=checks,
            always=[],
        )

        def write_task(tid, outcome, owns, check_name):
            ac = [dict(
                id="AC-1",
                method="automated",
                check=check_name,
                expect=outcome,
                source=sources_map[tid],
                lines=lines_map[tid],
            )]
            g.record(
                tid,
                type="task",
                status="proposed",
                owner="lead",
                mode="standard",
                outcome=outcome,
                owns=owns,
                acceptance=ac,
            )

        write_task("T-A", "Deliver outcome A", ["src/a.py"], "chk-a")
        write_task("T-B", "Deliver outcome B", ["src/b.py"], "chk-b")
        write_task("T-C", "Deliver outcome C", ["src/b.py" if overlap_b_c else "src/c.py"], "chk-c")

    def _plan_three(self, request_text, *, order=("T-A", "T-B", "T-C"), extra=(), ok=True):
        return self.g.cli(
            "plan", "product", *order, "--integration", "chk-int", *extra,
            stdin=request_text, ok=ok,
        )

    def _plan_data(self, tid="T-A"):
        return json.loads((self.g.root / ".chimera/local/work" / tid / "plan.json").read_text(encoding="utf-8"))

    def test_01_two_line_prompt_with_three_distinct_sources_preserves_verbatim_request(self):
        """A two-line prompt splits across three distinct feature/process records without appending lines."""
        self._setup_software_three_outcomes(c_source_type="process")
        prompt = "Prepare the dispatch system.\nKeep every existing safety guarantee.\n"
        out = self._plan_three(prompt)
        self.assertIn("review plan T-A", out)
        data = self._plan_data()
        self.assertEqual(data["request"], [
            "Prepare the dispatch system.",
            "Keep every existing safety guarantee.",
        ])
        self.assertEqual(set(data["tasks"]), {"T-A", "T-B", "T-C"})
        self.assertTrue(data["review"])

    def test_02_three_line_prompt_with_shared_lines_and_distinct_sources(self):
        """Any line count > 1 allows distinct-source splitting when every request line is covered."""
        self._setup_software_three_outcomes(
            lines_map={"T-A": [1, 3], "T-B": [1, 2], "T-C": [2, 3]},
        )
        prompt = "Ship the approved milestone.\nPreserve backwards compatibility.\nKeep startup compact.\n"
        self._plan_three(prompt)
        data = self._plan_data()
        self.assertEqual(len(data["request"]), 3)
        self.assertEqual(set(data["tasks"]), {"T-A", "T-B", "T-C"})

    def test_03_wider_exception_requires_independent_review_even_when_review_off(self):
        """With independent_review: off, multi-line source splitting must either block without --review or enforce review."""
        self._setup_software_three_outcomes(independent_review="off")
        prompt = "Prepare the dispatch system.\nKeep every existing safety guarantee.\n"
        plan_path = self.g.root / ".chimera/local/work/T-A/plan.json"

        run = subprocess.run(
            [sys.executable, "-B", str(self.g.tool), "plan", "product", "T-A", "T-B", "T-C", "--integration", "chk-int"],
            input=prompt, cwd=self.g.root, text=True, capture_output=True,
        )
        out = run.stdout + run.stderr
        self.assertNotIn("Traceback", out)
        if run.returncode == 0:
            # Forced review automatically: must require plan review before start.
            self.assertTrue(plan_path.is_file())
            self.assertTrue(self._plan_data()["review"], "wider source-based exception must force independent review")
            self.assertIn("review plan", self.g.cli("start", "T-A", ok=False))
        else:
            # Denied without --review: error must explain review requirement, and --review must unlock planning.
            self.assertIn("review", out.lower(), f"expected review requirement error, got: {out}")
            out_rev = self._plan_three(prompt, extra=("--review",))
            self.assertIn("review plan T-A", out_rev)
            self.assertTrue(self._plan_data()["review"])
            self.assertIn("review plan", self.g.cli("start", "T-A", ok=False))

    def test_04_presentation_invariance_line_breaks_and_task_order(self):
        """Varying prompt line breaks (1, 2, 3 lines) or non-overlapping task order keeps identical proof sets."""
        variants = [
            ("1-line", "Deliver outcomes A, B, and C cleanly.\n",
             {"T-A": [1], "T-B": [1], "T-C": [1]}, ("T-A", "T-B", "T-C")),
            ("2-line", "Deliver outcomes A, B, and C.\nPreserve all guarantees.\n",
             {"T-A": [1, 2], "T-B": [1, 2], "T-C": [1, 2]}, ("T-A", "T-B", "T-C")),
            ("2-line-reordered", "Deliver outcomes A, B, and C.\n\nPreserve all guarantees.\n",
             {"T-A": [1, 2], "T-B": [1, 2], "T-C": [1, 2]}, ("T-C", "T-A", "T-B")),
            ("3-line", "Deliver A.\nDeliver B.\nDeliver C.\n",
             {"T-A": [1], "T-B": [2], "T-C": [3]}, ("T-A", "T-B", "T-C")),
        ]
        observed = {}
        for label, prompt, lines_map, order in variants:
            with self.subTest(variant=label):
                g = test_v160.Gates()
                g.setUp()
                self.addCleanup(g.doCleanups)
                self.g = g
                self._setup_software_three_outcomes(lines_map=lines_map)
                self._plan_three(prompt, order=order)
                data = self._plan_data()
                observed[label] = (
                    set(data["tasks"]),
                    data["integration"],
                    data["checks"],
                    data["review"],
                    data["routes"],
                )
        baseline = observed["1-line"]
        for label, sig in observed.items():
            self.assertEqual(sig, baseline, f"presentation variant {label} diverged from 1-line baseline")

    def test_05_old_one_line_behavior_preserved_with_review_off(self):
        """Legacy one-line distinct-feature split still works even when independent_review is off."""
        self._setup_software_three_outcomes(
            lines_map={"T-A": [1], "T-B": [1], "T-C": [1]},
            independent_review="off",
        )
        self._plan_three("Implement all approved features.\n")
        data = self._plan_data()
        self.assertFalse(data["review"])
        self.g.cli("start", "T-A", "T-B", "T-C")

    def test_06_reject_fake_split_shared_sources_only(self):
        """Reject multi-task split when a task has no distinct feature/process source and no unique request line."""
        self._setup_software_three_outcomes(
            sources_map={"T-A": ["F-A"], "T-B": ["F-B"], "T-C": ["F-A"]},
        )
        out = self._plan_three("Implement both features.\nKeep guarantees.\n", ok=False)
        self.assertIn("T-C", out)
        self.assertIn("own", out.lower())

    def test_07_reject_non_feature_rule_source_for_multi_line_split(self):
        """A distinct rule record alone cannot justify a feature split without a unique request line."""
        self._setup_software_three_outcomes(c_source_type="rule")
        out = self._plan_three("Implement approved changes.\nKeep guarantees.\n", ok=False)
        self.assertIn("T-C", out)

    def test_08_reject_identical_check_command_across_tasks(self):
        """Multi-task software plans must still reject identical check commands."""
        self._setup_software_three_outcomes(same_command_for_c=True)
        out = self._plan_three("Implement approved changes.\nKeep guarantees.\n", ok=False)
        self.assertIn("independent check", out.lower())

    def test_09_reject_unreferenced_task_and_uncovered_line(self):
        """Every task must map at least one request line, and every nonblank request line must be covered."""
        # Case A: unreferenced task (T-C maps no lines)
        self._setup_software_three_outcomes(
            lines_map={"T-A": [1], "T-B": [2], "T-C": []},
        )
        out_a = self._plan_three("Line one.\nLine two.\n", ok=False)
        self.assertIn("T-C", out_a)

        # Case B: uncovered line 2
        g2 = test_v160.Gates()
        g2.setUp()
        self.addCleanup(g2.doCleanups)
        self.g = g2
        self._setup_software_three_outcomes(
            lines_map={"T-A": [1], "T-B": [1], "T-C": [1]},
        )
        out_b = self._plan_three("Line one.\nUncovered constraint on line two.\n", ok=False)
        self.assertIn("line 2", out_b.lower())

    def test_10_preserve_effective_source_and_overlap_gates(self):
        """Draft/retired sources cannot authorize a split, and overlapping owns still require depends_on."""
        # Draft feature source rejected
        self._setup_software_three_outcomes(c_source_status="draft")
        out_draft = self._plan_three("Implement A.\nImplement B.\n", ok=False)
        self.assertTrue("draft" in out_draft.lower() or "active" in out_draft.lower() or "F-C" in out_draft, out_draft)

        # Retired feature source rejected
        g2 = test_v160.Gates()
        g2.setUp()
        self.addCleanup(g2.doCleanups)
        self.g = g2
        self._setup_software_three_outcomes(c_source_status="retired")
        out_ret = self._plan_three("Implement A.\nImplement B.\n", ok=False)
        self.assertTrue("retired" in out_ret.lower() or "active" in out_ret.lower() or "F-C" in out_ret, out_ret)

        # Overlapping owns without depends_on rejected
        g3 = test_v160.Gates()
        g3.setUp()
        self.addCleanup(g3.doCleanups)
        self.g = g3
        self._setup_software_three_outcomes(overlap_b_c=True)
        out_ov = self._plan_three("Implement A.\nImplement B.\n", ok=False)
        self.assertIn("depends_on", out_ov)

    def test_11_preserve_simple_single_task_bug(self):
        """A simple single-task software bug keeps its lightweight flow with no multi-task overhead."""
        g = self.g
        g.put("src/a.py", "def parse(x): return 0\n")
        g.put(
            "tests/test_bug.py",
            "import sys\nfrom pathlib import Path\n"
            "if 'return 1' not in Path('src/a.py').read_text():\n"
            "    print('CHIMERA_REGRESSION AC-1')\n"
            "    sys.exit(1)\n",
        )
        g.change(
            "chimera.yml",
            coverage={"code_requires_command_check": True},
            acceptance_tests=["tests/test_*.py"],
            checks={"bug-reg": dict(command=[sys.executable, "-B", "tests/test_bug.py"], covers=["src/a.py"], reusable=True)},
            always=[],
        )
        ac = [dict(
            id="AC-1",
            method="automated",
            check="bug-reg",
            expect="Fix parser return value",
            source=["F-A"],
            proves=["reproduction", "cause", "regression"],
            lines=[1, 2],
        )]
        g.record(
            "T-A",
            type="task",
            status="proposed",
            owner="lead",
            mode="standard",
            outcome="Fix parser return value",
            owns=["src/a.py"],
            acceptance=ac,
        )
        out = g.cli("plan", "bug", "T-A", stdin="Fix parser return value.\nKeep existing API.\n")
        self.assertIn("Next: start T-A", out)
        self.assertFalse(self._plan_data()["review"])
        g.cli("start", "T-A")
        g.put("src/a.py", "def parse(x): return 1\n")
        self.assertIn("REQUEST VERIFIED", g.cli("finish", "T-A"))


    def test_keep_exclusions_and_bind_a_process_used_for_decomposition(self):
        self._setup_software_three_outcomes(c_source_type="process",
                                            lines_map={t: [1, 2, 3] for t in ("T-A", "T-B", "T-C")})
        prompt = "Prepare dispatch.\n\nDo not send.\nDo not send."
        self._plan_three(prompt)
        self._plan_three(prompt)
        data = self._plan_data()
        self.assertEqual(data["request"], ["Prepare dispatch.", "Do not send.", "Do not send."])
        self.assertEqual(data["original_request"], prompt)
        self.assertEqual(self.g.inspect("plan")["original_request"], prompt)
        self.g.decide("plan")
        self.g.change("knowledge/F-C.md", summary="Dispatch is now live.")
        out = self.g.cli("start", "T-A", ok=False)
        self.assertIn("plan", out.lower())

    def test_replan_keeps_the_first_wording_and_allows_source_correction(self):
        from chimera_engine import planning
        from chimera_engine.records import Project
        self._setup_software_three_outcomes(c_source_type="process")
        prompt = "Prepare dispatch.\nNo external changes."
        self._plan_three(prompt)
        self._plan_three(prompt.replace("\n", "\n\n"))
        data = self._plan_data()
        self.assertEqual(data.get("original_request", "\n".join(data["request"])), prompt)
        self.g.change("knowledge/F-C.md", summary="Change pending review.")
        changed = set()
        planning.checked(Project(self.g.root), "T-A", inspecting=True, governing=changed)
        self.assertEqual(changed, {"T-C"})


def regression():
    """An approved source split must not require invented text."""
    case = Planning220()
    case.setUp()
    try:
        case._setup_software_three_outcomes(c_source_type="process")
        prompt = "Prepare dispatch.\nDo not send."
        p = subprocess.run([sys.executable, case.g.tool, "plan", "product", "T-A", "T-B", "T-C",
                            "--integration", "chk-int"], text=True, cwd=case.g.root, capture_output=True,
                           input=prompt, timeout=30)
        if p.returncode:
            messages = (p.stdout + p.stderr).splitlines()
            case.assertTrue(messages and all("needs a request outcome of its own" in m for m in messages), messages)
            print("CHIMERA_REGRESSION AC-1")
            raise SystemExit(1)
        case.assertEqual(case._plan_data()["request"], prompt.splitlines())
        case.assertTrue(case._plan_data()["review"])
    finally:
        case.doCleanups()


if __name__ == "__main__":
    if sys.argv[1:] == ["--regression"]:
        regression()
    else:
        unittest.main()
