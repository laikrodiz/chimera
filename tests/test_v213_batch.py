"""CLI regressions for safe multi-ID rolling collection (`collect T-A T-B`)."""

import json
import sys
import unittest
from pathlib import Path

import test_v160
from chimera_engine.records import Project


class BatchCollect(unittest.TestCase):
    fixture = test_v160.Gates
    setUp = fixture.setUp
    cli = fixture.cli
    put = fixture.put
    change = fixture.change
    record = fixture.record
    task = fixture.task
    inspect = fixture.inspect
    decide = fixture.decide

    def setup_workers(
        self,
        ids=("T-A", "T-B"),
        *,
        dispatch=None,
        deps=None,
        review="off",
        a_needs_b_on_main=False,
        extra_pending=None,
    ):
        """Create independent software tasks, plan, and dispatch selected workers."""
        dispatch = list(ids if dispatch is None else dispatch)
        deps = dict(deps or {})
        self.change("chimera.yml", independent_review=review, coverage={"code_requires_command_check": True})
        self.log = self.root / ".chimera/local/batch_runs.log"
        checks = {}
        all_ids = list(ids) + ([extra_pending] if extra_pending else [])
        lines = []
        for idx, tid in enumerate(all_ids, start=1):
            slug = tid.lower().replace("-", "_")
            rel = f"src/{slug}.py"
            test_rel = f"tests/check_{slug}.py"
            fid = f"F-{tid.split('-')[1]}"
            self.put(rel, "VAL = 1\n")
            extra_assert = ""
            if a_needs_b_on_main and tid == "T-A":
                # Passes in staged (non-main cwd), fails on main unless T-B was already installed.
                extra_assert = (
                    "if where == 'main':\n"
                    "    assert Path('src/t_b.py').read_text().strip() == 'VAL = 2'\n"
                )
            script = (
                "from pathlib import Path\n"
                f"log = Path({str(self.log)!r})\n"
                "log.parent.mkdir(parents=True, exist_ok=True)\n"
                f"where = 'main' if Path.cwd().resolve() == Path({str(self.root.resolve())!r}) else 'staged'\n"
                f"with log.open('a') as h:\n"
                f"    h.write(f'{tid}:{{where}}\\n')\n"
                f"assert Path({rel!r}).read_text().strip() == 'VAL = 2'\n"
                + extra_assert
            )
            self.put(test_rel, script)
            checks[f"check-{slug}"] = {
                "command": [sys.executable, "-B", test_rel],
                "reusable": True,
                "covers": [rel],
            }
            self.record(fid, type="feature", status="active")
            self.task(tid, f"Update {tid}", [idx], depends_on=deps.get(tid, []))
            self.change(
                f"knowledge/{tid}.md",
                owns=[rel],
                acceptance=[
                    dict(
                        id="AC-1",
                        source=[fid],
                        lines=[idx],
                        expect=f"{tid} is 2",
                        method="automated",
                        check=f"check-{slug}",
                    )
                ],
            )
            lines.append(f"Update {tid}.")
        # Combined integration check for multi-task plans.
        files_expr = ", ".join(repr(f"src/{t.lower().replace('-', '_')}.py") for t in all_ids)
        self.put(
            "tests/check_all.py",
            "from pathlib import Path\n"
            f"log = Path({str(self.log)!r})\n"
            "log.parent.mkdir(parents=True, exist_ok=True)\n"
            "with log.open('a') as h:\n"
            "    h.write('ALL:main\\n')\n"
            f"for rel in ({files_expr},):\n"
            "    assert Path(rel).read_text().strip() == 'VAL = 2', rel\n",
        )
        checks["check-all"] = {
            "command": [sys.executable, "-B", "tests/check_all.py"],
            "reusable": True,
            "covers": [f"src/{t.lower().replace('-', '_')}.py" for t in all_ids],
        }
        self.change("chimera.yml", checks=checks, always=[])
        plan_type = "product" if len(all_ids) > 1 else "feature"
        plan_args = ["plan", plan_type, *all_ids]
        if len(all_ids) > 1:
            plan_args += ["--integration", "check-all"]
        self.cli(*plan_args, stdin="\n".join(lines) + "\n")
        if review == "on":
            self.decide("plan", who="Verifier Alice")
        workers = {}
        if dispatch:
            self.cli("start", *dispatch)
            data = json.loads(self.cli("wave", *dispatch))
            for tid in dispatch:
                wroot = Path(data[tid]["root"])
                slug = tid.lower().replace("-", "_")
                (wroot / f"src/{slug}.py").write_text("VAL = 2\n")
                workers[tid] = wroot
        return workers

    def runs(self):
        return self.log.read_text().splitlines() if self.log.exists() else []

    def test_installed_instructions_share_command_not_checks(self):
        refs = self.root / ".agents/skills/chimera/references"
        section = (refs / "cli.md").read_text().split("## Rolling work")[1].split("## Scratch")[0]
        self.assertIn("collect ID ID", section)
        self.assertIn("stopped", section)
        self.assertIn("interrupted", section)
        self.assertIn("REQUEST VERIFIED", section)
        self.assertIn("collect ID ID", (refs / "coordinate.md").read_text())
        self.assertIn("collect ID ID", (refs / "plan.md").read_text())

    def test_command_help_has_one_index_and_per_command_details(self):
        help_text = self.cli("--help")
        self.assertIn("collect", help_text)
        self.assertNotIn("{list,search,show", help_text)
        self.assertIn("TASK-ID", self.cli("collect", "--help"))

    def test_single_collect_remains_unchanged(self):
        self.setup_workers(ids=("T-A",))
        out = self.cli("collect", "T-A")
        self.assertIn("REQUEST VERIFIED", out)
        self.assertEqual(Project(self.root).task("T-A").status, "accepted")
        self.assertEqual(self.runs(), ["T-A:staged", "T-A:main"])

    def test_interrupted_worker_recovers_after_a_disjoint_sibling_has_landed(self):
        from unittest.mock import patch
        from chimera_engine import rolling, storage

        self.setup_workers()
        with patch.object(storage, "collected", side_effect=RuntimeError("power loss")):
            with self.assertRaises(RuntimeError):
                rolling.collect(Project(self.root), "T-A")
        before = (self.root / "src/t_a.py").stat().st_mtime_ns
        self.cli("collect", "T-B")
        self.cli("collect", "T-A")
        self.assertEqual(self.runs(), ["T-A:staged", "T-B:staged", "T-B:main", "T-A:staged", "T-A:main"])
        self.assertEqual((self.root / "src/t_a.py").stat().st_mtime_ns, before)
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A", "T-B"))

    def test_batch_collect_two_workers_runs_separate_checks_and_combined_finish(self):
        self.setup_workers(ids=("T-A", "T-B"))
        out = self.cli("collect", "T-A", "T-B")
        self.assertIn("REQUEST VERIFIED", out)
        self.assertEqual(out.count("REQUEST"), 1)
        self.assertIn("Combined checks", out)
        self.assertNotIn("REQUEST PENDING", out)
        self.assertNotIn("TASK VERIFIED", out)
        self.assertEqual((self.root / "src/t_a.py").read_text(), "VAL = 2\n")
        self.assertEqual((self.root / "src/t_b.py").read_text(), "VAL = 2\n")
        proj = Project(self.root)
        self.assertEqual(proj.task("T-A").status, "accepted")
        self.assertEqual(proj.task("T-B").status, "accepted")
        # Both workers must run staged AND installed checks separately before combined finish.
        log = self.runs()
        self.assertIn("T-A:staged", log)
        self.assertIn("T-A:main", log)
        self.assertIn("T-B:staged", log)
        self.assertIn("T-B:main", log)
        self.assertIn("ALL:main", log)
        self.assertLess(log.index("T-A:main"), log.index("T-B:staged"))
        self.assertLess(log.index("T-B:main"), log.index("ALL:main"))
        # Worker copies auto-retire once the full request is verified.
        self.assertFalse((self.root / ".chimera/local/work/T-A/engineer").exists())
        self.assertFalse((self.root / ".chimera/local/work/T-B/engineer").exists())

    def test_batch_collect_with_third_pending_reports_pending_and_unlocks_dependent(self):
        self.setup_workers(ids=("T-A", "T-B"), extra_pending="T-C", deps={"T-C": ["T-A"]})
        out = self.cli("collect", "T-A", "T-B")
        self.assertIn("REQUEST PENDING", out)
        self.assertNotIn("REQUEST VERIFIED", out)
        proj = Project(self.root)
        self.assertEqual(proj.task("T-A").status, "accepted")
        self.assertEqual(proj.task("T-B").status, "accepted")
        self.assertEqual(proj.task("T-C").status, "proposed")
        # Copies stay until full request verifies.
        self.assertTrue((self.root / ".chimera/local/work/T-A/engineer").is_dir())
        self.assertTrue((self.root / ".chimera/local/work/T-B/engineer").is_dir())
        # Dependent T-C can now start and finish the whole plan.
        self.cli("start", "T-C")
        self.put("src/t_c.py", "VAL = 2\n")
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A", "T-B", "T-C"))

    def test_installed_failure_in_first_task_is_never_masked_by_second_worker(self):
        self.setup_workers(ids=("T-A", "T-B"), a_needs_b_on_main=True)
        out = self.cli("collect", "T-A", "T-B", ok=False)
        self.assertIn("T-A", out)
        proj = Project(self.root)
        self.assertEqual(proj.task("T-A").status, "active")
        self.assertEqual(proj.task("T-B").status, "active")
        # B was never installed or staged because A failed its installed check on main.
        self.assertEqual((self.root / "src/t_b.py").read_text(), "VAL = 1\n")
        log = self.runs()
        self.assertEqual(log, ["T-A:staged", "T-A:main"])

    def test_stop_on_first_failure_keeps_earlier_success_skips_later_and_retries_remaining(self):
        workers = self.setup_workers(ids=("T-A", "T-B", "T-C"))
        # Break T-B in its worker copy while T-A and T-C are valid.
        (workers["T-B"] / "src/t_b.py").write_text("VAL = 999\n")
        out = self.cli("collect", "T-A", "T-B", "T-C", ok=False)
        self.assertIn("T-A", out)
        self.assertIn("T-B", out)
        proj = Project(self.root)
        self.assertEqual(proj.task("T-A").status, "accepted")
        self.assertEqual(proj.task("T-B").status, "active")
        self.assertEqual(proj.task("T-C").status, "active")
        self.assertEqual((self.root / "src/t_a.py").read_text(), "VAL = 2\n")
        self.assertEqual((self.root / "src/t_b.py").read_text(), "VAL = 1\n")
        self.assertEqual((self.root / "src/t_c.py").read_text(), "VAL = 1\n")
        self.assertNotIn("T-C:staged", self.runs())

        # Fix T-B and collect only the remaining workers to complete the request.
        (workers["T-B"] / "src/t_b.py").write_text("VAL = 2\n")
        done = self.cli("collect", "T-B", "T-C")
        self.assertIn("REQUEST VERIFIED", done)
        proj = Project(self.root)
        self.assertEqual(proj.task("T-B").status, "accepted")
        self.assertEqual(proj.task("T-C").status, "accepted")

    def test_batch_collect_requires_independent_result_review_before_request_verified(self):
        self.setup_workers(ids=("T-A", "T-B"), review="on")
        out = self.cli("collect", "T-A", "T-B", ok=False)
        self.assertIn("review result", out)
        self.assertNotIn("REQUEST VERIFIED", out)
        self.assertEqual((self.root / "src/t_a.py").read_text(), "VAL = 2\n")
        self.assertEqual((self.root / "src/t_b.py").read_text(), "VAL = 2\n")
        self.assertTrue((self.root / ".chimera/local/work/T-A/engineer").is_dir())
        self.assertTrue((self.root / ".chimera/local/work/T-B/engineer").is_dir())
        packet = self.inspect("result")
        self.cli(
            "witness",
            "T-A",
            "--by",
            "Verifier Bob",
            "--revision",
            packet["revision"],
            stdin=(
                "from pathlib import Path\n"
                "assert Path('src/t_a.py').read_text().strip() == 'VAL = 2'\n"
                "assert Path('src/t_b.py').read_text().strip() == 'VAL = 2'\n"
            ),
        )
        self.decide("result", who="Verifier Bob", info=packet)
        self.assertIn("REQUEST VERIFIED", self.cli("finish", "T-A", "T-B"))

    def test_prevalidation_rejects_duplicates_dependencies_unprepared_and_mixed_plans_before_edits(self):
        # 1. Duplicate IDs rejected before writing src/t_a.py.
        self.setup_workers(ids=("T-A", "T-B"))
        out = self.cli("collect", "T-A", "T-A", ok=False)
        self.assertNotIn("unrecognized arguments", out)
        self.assertEqual((self.root / "src/t_a.py").read_text(), "VAL = 1\n")
        self.assertEqual(self.runs(), [])

        # 2. Unprepared worker in list rejected before writing src/t_a.py.
        self.setUp()
        self.setup_workers(ids=("T-A", "T-B"), dispatch=["T-A"])
        out = self.cli("collect", "T-A", "T-B", ok=False)
        self.assertNotIn("unrecognized arguments", out)
        self.assertEqual((self.root / "src/t_a.py").read_text(), "VAL = 1\n")
        self.assertEqual(self.runs(), [])

        # 3. In-group dependency rejected before writing src/t_a.py.
        self.setUp()
        self.setup_workers(ids=("T-A", "T-B"), dispatch=["T-A"], deps={"T-B": ["T-A"]})
        out = self.cli("collect", "T-A", "T-B", ok=False)
        self.assertNotIn("unrecognized arguments", out)
        self.assertEqual((self.root / "src/t_a.py").read_text(), "VAL = 1\n")
        self.assertEqual(self.runs(), [])

        # 4. Mixed plans rejected before writing src/t_a.py.
        self.setUp()
        self.setup_workers(ids=("T-A",))
        self.put("src/t_b.py", "VAL = 1\n")
        self.put("tests/check_t_b.py", "from pathlib import Path\nassert Path('src/t_b.py').read_text().strip() == 'VAL = 2'\n")
        checks = dict(Project(self.root).policy.checks)
        checks["check-t_b"] = {"command": [sys.executable, "-B", "tests/check_t_b.py"], "reusable": True, "covers": ["src/t_b.py"]}
        self.change("chimera.yml", checks=checks)
        self.record("F-B", type="feature", status="active")
        self.task("T-B", "Update T-B", [1])
        self.change(
            "knowledge/T-B.md",
            owns=["src/t_b.py"],
            acceptance=[dict(id="AC-1", source=["F-B"], lines=[1], expect="T-B is 2", method="automated", check="check-t_b")],
        )
        self.cli("plan", "feature", "T-B", stdin="Update T-B.\n")
        self.cli("start", "T-B")
        w = json.loads(self.cli("wave", "T-B"))
        (Path(w["T-B"]["root"]) / "src/t_b.py").write_text("VAL = 2\n")
        out = self.cli("collect", "T-A", "T-B", ok=False)
        self.assertNotIn("unrecognized arguments", out)
        self.assertEqual((self.root / "src/t_a.py").read_text(), "VAL = 1\n")
        self.assertEqual((self.root / "src/t_b.py").read_text(), "VAL = 1\n")
        self.assertEqual(self.runs(), [])

    def test_prevalidation_rejects_overlapping_owns_before_edits(self):
        self.setup_workers(ids=("T-A", "T-B"))
        # Simulate overlapping ownership between two prepared workers before batch collect.
        self.change("knowledge/T-B.md", owns=["src/t_a.py", "src/t_b.py"])
        out = self.cli("collect", "T-A", "T-B", ok=False)
        self.assertNotIn("unrecognized arguments", out)
        self.assertEqual((self.root / "src/t_a.py").read_text(), "VAL = 1\n")
        self.assertEqual((self.root / "src/t_b.py").read_text(), "VAL = 1\n")
        self.assertEqual(self.runs(), [])


if __name__ == "__main__":
    unittest.main()
