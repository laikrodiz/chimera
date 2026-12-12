"""Product contracts, real check outcomes and dependency order through the installed CLI."""

import unittest
from copy import deepcopy

import test_precision


class Product(unittest.TestCase):
    cli = test_precision.Precision.cli
    file = test_precision.Precision.file
    approve = test_precision.Precision.approve

    def setUp(self):
        test_precision.Precision.setUp(self)
        self.job = dict(
            route="product",
            request="Double inputs. Format the result. Combine them.",
            plan="Double first, then render. Check results together.",
            owns=["src/**", "tests/**"],
            tasks=[
                dict(
                    id="a",
                    feature="Math",
                    quote="Double inputs",
                    expect="Twice the input",
                    owns=["src/f.py", "tests/math_case.py"],
                    check="tests/math_case.py",
                    after=[],
                ),
                dict(
                    id="b",
                    feature="Output",
                    quote="Format the result",
                    expect="Prefix result with #",
                    owns=["src/g.py", "tests/format_case.py", "tests/combo.py"],
                    check="tests/format_case.py",
                    after=["a"],
                ),
            ],
            integration=dict(expect="Render a doubled input", check="tests/combo.py"),
        )

    def start(self):
        return self.cli("start", "--short", body=self.job)

    def plan(self):
        p = self.start()
        self.cli("decide", "--short", body=self.approve(p, "planner"))

    def math(self):
        self.file("src/f.py", "def add(x): return 2*x\n")
        self.file("tests/math_case.py", "from src.f import add\nassert add(2)==4\n")

    def render(self, correct=True):
        self.file("src/g.py", "def render(x):return '#'+str(x)\n")
        self.file(
            "tests/format_case.py", "from src.g import render\nassert render(2)=='#2'\n"
        )
        self.file(
            "tests/combo.py",
            "from src.f import add\nfrom src.g import render\nassert render(add(2))=='#"
            + ("4" if correct else "6")
            + "'\n",
        )

    def both(self, correct=True):
        self.plan()
        self.math()
        self.cli("step", "a")
        self.render(correct)
        self.cli("step", "b")

    def test_one_giant_product_does_not_start(self):
        self.cli(
            "start",
            body={
                k: v for k, v in self.job.items() if k not in ("tasks", "integration")
            },
            error=True,
        )
        self.cli("start", body=dict(self.job, tasks=self.job["tasks"][:1]), error=True)
        self.assertEqual(self.cli("status")["status"], "IDLE")

    def test_host_can_require_decomposition_regardless_of_route(self):
        self.env["CHIMERA_REQUIRE_TASKS"] = "1"
        self.cli(
            "start",
            body=dict(route="bug", request="Build things", owns=["src/**"]),
            error=True,
        )
        self.assertEqual(
            self.cli("start", body=dict(route="discuss"))["status"], "READ_ONLY"
        )

    def test_distinct_capabilities_and_checks(self):
        for key, value in [
            ("id", "a"),
            ("feature", " math "),
            ("expect", "Twice the input"),
            ("quote", "invented text"),
            ("check", "tests/math_case.py"),
            ("check", "missing"),
            ("owns", ["unowned.md"]),
            ("owns", []),
            ("owns", ["src/**"]),
        ]:
            job = deepcopy(self.job)
            job["tasks"][1][key] = value
            with self.subTest(key=key):
                self.cli("start", body=job, error=True)
        self.cli(
            "start",
            body=dict(
                self.job, integration=dict(check="tests/math_case.py", expect="all")
            ),
            error=True,
        )
        self.cli("start", body=dict(self.job, integration=None), error=True)

    def test_missing_dependency_self_and_cycles(self):
        for after in (["missing"], ["a"], ["b"], ["b", "b"]):
            self.job["tasks"][0]["after"] = after
            self.cli("start", body=self.job, error=True)

    def test_missing_coverage(self):
        self.job["requirements"] = [
            dict(quote="Combine them", expect="Combined result")
        ]
        self.cli("start", body=self.job, error=True)

    def test_before_plan_and_future_edits(self):
        p = self.start()
        self.cli("step", "a", error=True)
        self.cli("permit", "src/f.py", error=True)
        self.cli("decide", body=self.approve(p, "planner"))
        self.cli("permit", "src/f.py")
        self.cli("permit", "src/g.py", error=True)
        self.cli("step", "b", error=True)
        self.math()
        self.render()
        self.cli("step", "a", error=True)
        self.cli("check", error=True)

    def test_plan_and_result_cover_every_task(self):
        p = self.start()
        self.assertTrue({"task/a", "task/b", "integration"} <= p["required"].keys())
        self.assertEqual(p["tasks"], self.job["tasks"])
        for name in ("task/a", "task/b", "integration"):
            decision = self.approve(p, "planner")
            del decision["findings"][name]
            self.cli("decide", body=decision, error=True)

    def test_failing_and_empty_checks_block_progress(self):
        self.plan()
        self.math()
        for source in (
            "assert True",
            "from src.f import add\nassert add(2)==99",
            "for x in []: assert x",
        ):
            self.file("tests/math_case.py", source)
            self.cli("step", "a", error=True)
            self.cli("permit", "src/g.py", error=True)
        self.math()
        self.assertEqual(self.cli("step", "a")["active"], "b")
        self.cli("check", error=True)

    def test_no_integration_pass_no_review(self):
        self.both(False)
        self.cli("check", "--short", error=True)
        self.cli("review", error=True)
        self.cli("finish", error=True)
        self.cli("reopen", "b")
        self.render()
        self.cli("step", "b")
        self.assertEqual(self.cli("check")["status"], "REVIEW")

    def test_reopen_invalidates_downstream_and_approval(self):
        self.both()
        self.cli("check")
        p = self.cli("review")
        self.cli("reopen", "a")
        self.cli("step", "b", error=True)
        self.cli("finish", error=True)
        self.cli("decide", body=self.approve(p), error=True)
        self.assertEqual(self.cli("status")["completed"], [])

    def test_final_combination_rechecks_earlier_tasks(self):
        self.job["tasks"][1]["owns"].append("src/f.py")
        self.plan()
        self.math()
        self.cli("step", "a")
        self.render()
        self.file("src/f.py", "def add(x): return x\n")
        self.file("tests/combo.py", "from src.g import render\nassert render(4)=='#4'")
        self.cli("step", "b")
        self.cli("check", error=True)
        self.cli("review", error=True)

    def test_changed_files_after_last_step_block_check(self):
        self.both()
        self.file("src/late.py", "pass")
        self.cli("check", error=True)
        self.cli("reopen", "b", error=True)

    def test_grouped_review_and_independent_witness(self):
        self.both()
        self.assertEqual(self.cli("check", "--short")["status"], "REVIEW")
        p = self.cli("review", "--inspect")
        self.assertEqual(p["completed"], ["a", "b"])
        self.assertEqual(
            p["task_checks"], {"a": "passing", "b": "passing", "integration": "passing"}
        )
        self.cli("decide", body=self.approve(p), error=True)
        self.cli("witness", "planner", body="x=3\nassert x==3", error=True)
        self.cli(
            "witness",
            "external",
            body="from src.f import add\nfrom src.g import render\nassert render(add(5))=='#10'",
        )
        bad = self.approve(p)
        del bad["findings"]["integration"]
        self.cli("decide", body=bad, error=True)
        self.cli("decide", body=self.approve(p))
        self.assertEqual(self.cli("finish", "--short")["status"], "VERIFIED")
        self.file("src/g.py", "pass")
        self.cli("finish", error=True)

    def test_amend_resets_task_proof_and_requires_fresh_plan(self):
        self.plan()
        self.math()
        self.cli("step", "a")
        revised = deepcopy(self.job["tasks"])
        revised[0]["expect"] = "Check negative inputs too"
        p = self.cli("amend", body=dict(reason="Stronger bound", tasks=revised))
        self.assertEqual(p["status"], "PLAN")
        self.assertEqual(p["completed"], [])
        self.cli("step", "a", error=True)

    def test_explicit_multitask_feature_and_simple_feature(self):
        self.job["route"] = "feature"
        self.assertIn("task/a", self.start()["required"])
        self.cli("cancel", "New request")
        simple = {
            k: v for k, v in self.job.items() if k not in ("tasks", "integration")
        }
        simple["request"] = "Add a single formatter"
        self.assertNotIn("tasks", self.cli("start", body=simple))

    def test_review_modes_are_not_public_overrides(self):
        self.env["CHIMERA_REVIEW"] = "none"
        self.cli("start", body=dict(self.job, review="none"), error=True)
        self.assertEqual(self.start()["status"], "PLAN")
        self.cli("check", error=True)

    def test_configured_checks_and_ordered_shared_files(self):
        self.job["tasks"][0]["check"] = "unit"
        self.job["tasks"][1]["owns"].append("src/f.py")
        self.job["tasks"][1]["after"] = []
        self.cli("start", body=self.job, error=True)
        self.job["tasks"][1]["after"] = ["a"]
        self.both()
        self.assertEqual(self.cli("check", "--short")["task_checks"]["a"], "passing")
        self.assertEqual(self.cli("evidence")["steps"]["a"]["report"]["check"], "unit")

    def test_retains_failed_attempt_without_advancing(self):
        self.plan()
        self.math()
        self.file("tests/math_case.py", "from src.f import add\nassert add(1)==9")
        self.cli("step", "a", error=True)
        ev = self.cli("evidence")
        self.assertFalse(ev["steps"])
        self.assertEqual(ev["step_failure"]["report"]["state"], "failing")

    def test_reopening_cannot_erase_a_rejection(self):
        self.both()
        self.cli("check")
        p = self.cli("review")
        self.cli("decide", body=dict(self.approve(p), verdict="fail"))
        self.cli("reopen", "b")
        self.cli("step", "b")
        self.cli("check", error=True)

    def test_multiple_anchors_and_integration_requirements(self):
        self.job["requirements"] = [
            dict(quote=q, expect=q) for q in ["Double inputs", "inputs", "Combine them"]
        ]
        self.job["tasks"][0]["covers"] = ["R3"]
        self.job["integration"]["covers"] = ["R4"]
        p = self.start()
        self.assertIn("R3", p["required"])
        self.assertIn("R4", p["required"])
        self.assertEqual(p["tasks"][0]["covers"], ["R3"])

    def test_unknown_requirement_cannot_be_covered(self):
        self.job["tasks"][0]["covers"] = ["R99"]
        self.cli("start", body=self.job, error=True)

    def test_distinct_checks_cannot_be_copies(self):
        self.plan()
        self.math()
        self.cli("step", "a")
        self.render()
        self.file(
            "tests/format_case.py", (self.root / "tests/math_case.py").read_text()
        )
        self.cli("step", "b", error=True)

    def test_task_scope_contributes_risks_before_approval(self):
        self.job["tasks"][1]["owns"].append("src/auth.py")
        p = self.start()
        self.assertIn("auth", p["risks"])
        self.assertIn("denied", p["required"])

    def test_reopening_does_not_skip_unstarted_task(self):
        self.job["tasks"][1]["check"] = "unit"
        self.plan()
        self.math()
        self.cli("step", "a")
        self.cli("reopen", "a")
        self.cli("step", "a")
        self.cli("step", "b", error=True)

    def test_check_assertions_inside_class_methods(self):
        self.plan()
        self.math()
        self.file(
            "tests/math_case.py",
            "from src.f import add\nclass Case:\n def run(self):\n  assert add(2)==4\nCase().run()",
        )
        self.cli("step", "a")
        self.assertEqual(self.cli("status")["active"], "b")

    def test_reviewer_instrumentation_keeps_user_names(self):
        self.both()
        self.cli("check")
        self.cli(
            "witness",
            "external",
            body="from src.f import add\n_chimera_hits=None\nclass Probe:\n def run(self):\n  assert add(5)==10\nProbe().run()",
        )
        self.cli("decide", body=self.approve(self.cli("review")))
        self.assertEqual(self.cli("finish")["status"], "VERIFIED")

    def test_off_preserves_order_and_integration(self):
        p = self.root / "chimera.yml"
        p.write_text(
            p.read_text().replace("independent_review: auto", "independent_review: off")
        )
        self.assertEqual(self.start()["status"], "BUILD")
        self.cli("permit", "src/g.py", error=True)
        self.math()
        self.cli("step", "a")
        self.render(False)
        self.cli("step", "b")
        self.cli("check", error=True)
        self.cli("finish", error=True)
        self.cli("reopen", "b")
        self.render()
        self.cli("step", "b")
        self.assertEqual(self.cli("check")["status"], "CHECKED")
        self.assertEqual(self.cli("finish")["status"], "CHECKED")
        self.assertFalse(self.cli("evidence")["decisions"])
