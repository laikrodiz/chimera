"""Public CLI regression cases for dependency-driven isolated builds."""

import subprocess
import unittest
from pathlib import Path

import test_product


class Waves(unittest.TestCase):
    cli = test_product.Product.cli
    file = test_product.Product.file
    start = test_product.Product.start
    plan = test_product.Product.plan
    approve = test_product.Product.approve
    math = test_product.Product.math
    render = test_product.Product.render

    def git(self, *args, root=None):
        return subprocess.check_output(
            ["git", "-c", "core.hooksPath=/dev/null", *args],
            cwd=root or self.root,
            text=True,
        ).strip()

    def setUp(self):
        test_product.Product.setUp(self)
        # These tests exercise waves in a project that opted into auto.
        policy = self.root / "chimera.yml"
        policy.write_text(
            policy.read_text().replace("parallelism: off", "parallelism: auto")
        )
        self.job["tasks"][1]["after"] = []
        self.job["plan"] = (
            "Build doubling and formatting independently. Test them together."
        )
        self.git("init", "-q")
        self.git("add", "-A")
        self.git(
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "-c",
            "commit.gpgsign=false",
            "commit",
            "-qm",
            "Initial",
        )

    def workers(self, *ids):
        return {
            k: Path(v["root"]) for k, v in self.cli("wave", *ids)["workers"].items()
        }

    def write(self, folder, function, *args, **kwargs):
        lead = self.root
        try:
            self.root = folder
            function(*args, **kwargs)
        finally:
            self.root = lead

    def test_out_of_order_and_integrated_review(self):
        self.plan()
        self.assertEqual(self.cli("status")["ready"], ["a", "b"])
        head = self.git("rev-parse", "HEAD")
        w = self.workers()
        self.assertEqual(set(w), {"a", "b"})
        self.assertEqual(len(set(w.values())), 2)
        for folder in w.values():
            self.assertEqual(
                Path(self.git("rev-parse", "--show-toplevel", root=folder)), folder
            )
        self.write(w["b"], self.render)
        self.write(w["a"], self.math)
        self.assertFalse((self.root / "src/g.py").exists())
        self.cli("integrate", "b")
        self.assertFalse(w["b"].exists())
        self.assertTrue(w["a"].exists())
        self.cli("check", error=True)
        self.cli("integrate", "a")
        self.assertEqual(self.git("rev-parse", "HEAD"), head)
        self.assertFalse(self.git("diff", "--cached", "--name-only"))
        self.assertEqual(self.cli("check")["status"], "REVIEW")
        self.cli("finish", error=True)
        self.cli(
            "witness",
            "external",
            body="from src.f import add\nfrom src.g import render\nassert render(add(3))=='#6'",
        )
        self.cli("decide", body=self.approve(self.cli("review")))
        self.assertEqual(self.cli("finish")["status"], "VERIFIED")
        self.file("src/g.py", "pass")
        self.cli("finish", error=True)

    def test_five_ready_plus_immediate_successor_and_join(self):
        for name, needs in zip("cdefg", [[], [], [], ["a"], ["b", "c"]]):
            self.job["tasks"].insert(
                -1 if not needs else len(self.job["tasks"]),
                dict(
                    id=name,
                    feature=name,
                    after=needs,
                    quote="Double inputs",
                    expect="Write " + name,
                    owns=[f"src/{name}1.py", f"tests/{name}1.py"],
                    check=f"tests/{name}1.py",
                ),
            )
        self.job["tasks"][-1]["owns"].append(self.job["tasks"][4]["owns"].pop())
        self.plan()
        self.cli("wave", "f", error=True)
        w = self.workers()
        self.assertEqual(set(w), set("abcde"))
        self.write(w["a"], self.math)
        self.assertEqual(self.cli("integrate", "a")["ready"], ["f"])
        f = self.workers("f")["f"]
        self.assertIn("2*x", (f / "src/f.py").read_text())
        self.cli("wave", "g", error=True)
        self.write(w["b"], self.file, "src/g.py", "def render(x):return '#'+str(x)")
        self.write(
            w["b"],
            self.file,
            "tests/format_case.py",
            "from src.g import render\nassert render(2)=='#2'",
        )
        self.cli("integrate", "b")
        self.cli("wave", "g", error=True)
        self.write(w["c"], self.file, "src/c1.py", "v=1")
        self.write(
            w["c"], self.file, "tests/c1.py", "from src.c1 import v\nassert v==1"
        )
        self.assertEqual(self.cli("integrate", "c")["ready"], ["g"])

    def test_review_and_duplicate_dispatch_gates(self):
        p = self.start()
        self.cli("wave", error=True)
        self.cli("decide", body=self.approve(p, "planner"))
        self.cli("wave", "a", "a", error=True)
        self.workers("a")
        self.cli("wave", "a", error=True)
        self.cli("permit", "src/f.py", error=True)
        self.cli("step", "a", error=True)
        self.cli("integrate", "b", error=True)

    def test_bad_check_and_foreign_edits_never_land(self):
        self.plan()
        a = self.workers("a")["a"]
        self.write(a, self.math)
        extra = a / "src/rogue.py"
        extra.write_text("bad")
        self.cli("integrate", "a", error=True)
        extra.unlink()
        (a / "tests/math_case.py").write_text("from src.f import add\nassert add(1)==7")
        self.cli("integrate", "a", error=True)
        self.assertIn("return x\n", (self.root / "src/f.py").read_text())
        self.assertFalse(self.cli("evidence")["steps"])
        self.assertEqual(
            self.cli("evidence")["step_failure"]["report"]["state"], "failing"
        )
        self.write(a, self.math)
        self.cli("integrate", "a")

    def test_concurrent_edit_not_overwritten(self):
        self.plan()
        a = self.workers("a")["a"]
        self.write(a, self.math)
        self.file("src/f.py", "other work")
        self.cli("integrate", "a", error=True)
        self.assertEqual((self.root / "src/f.py").read_text(), "other work")
        self.assertTrue(a.exists())

    def test_cancel_rejects_late_result(self):
        self.plan()
        a = self.workers("a")["a"]
        self.write(a, self.math)
        self.cli("cancel", "stop now")
        self.cli("integrate", "a", error=True)
        self.assertTrue(a.exists())

    def test_release_preserves_work_and_allows_sequential_fallback(self):
        self.plan()
        a = self.workers("a")["a"]
        self.write(a, self.math)
        self.cli("release", "a")
        self.cli("integrate", "a", error=True)
        self.assertTrue((a / "tests/math_case.py").is_file())
        self.math()
        self.cli("step", "a", "--serial-reason", "Isolation unavailable")
        self.render()
        self.cli("step", "b")
        self.assertEqual(self.cli("check")["status"], "REVIEW")

    def test_reopen_and_amend_require_retiring_active_workers(self):
        self.plan()
        w = self.workers()
        self.write(w["a"], self.math)
        self.cli("integrate", "a")
        self.cli("reopen", "a", error=True)
        self.cli(
            "amend", body=dict(reason="New plan", plan="Separate tasks"), error=True
        )
        self.cli("release", "b")
        self.cli("reopen", "a")
        self.cli("integrate", "b", error=True)

    def test_combined_failure_still_blocks_finish(self):
        self.plan()
        w = self.workers()
        self.write(w["a"], self.math)
        self.write(w["b"], self.render, False)
        for name in w:
            self.cli("integrate", name)
        self.cli("check", error=True)
        self.cli("finish", error=True)

    def test_no_git_sequential_fallback(self):
        self.git("status", "--short")
        (self.root / ".git").rename(self.root / ".chimera/local-git")
        self.plan()
        self.cli("wave", error=True)
        self.math()
        self.cli("step", "a", "--serial-reason", "Isolation unavailable")

    def test_idle_ignored_output_is_preserved(self):
        self.plan()
        a = self.workers("a")["a"]
        self.write(a, self.math)
        ignored = a / ".chimera/local/keep.txt"
        ignored.parent.mkdir(parents=True)
        ignored.write_text("untracked notes")
        result = self.cli("integrate", "a")
        self.assertEqual(result["preserved"], str(a))
        self.assertEqual(ignored.read_text(), "untracked notes")
        self.assertIn("a", result["completed"])

    def test_stage_and_head_drift_stop_integration(self):
        self.plan()
        a = self.workers("a")["a"]
        self.write(a, self.math)
        self.git("add", "src/f.py", root=a)
        self.cli("integrate", "a", error=True)
        self.git("restore", "--staged", "src/f.py", root=a)
        self.git(
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "-c",
            "commit.gpgsign=false",
            "commit",
            "-qm",
            "Moved",
            "--allow-empty",
        )
        self.cli("integrate", "a", error=True)
        self.assertTrue(a.exists())
        self.assertFalse(self.cli("evidence")["steps"])

    def test_preexisting_edits_and_index_survive(self):
        self.file("src/draft.py", "note = 8")
        self.git("add", "src/draft.py")
        self.file("src/draft.py", "note = 9")
        self.plan()
        a = self.workers("a")["a"]
        self.assertEqual((a / "src/draft.py").read_text(), "note = 9")
        self.write(a, self.math)
        self.cli("integrate", "a")
        self.assertEqual(self.git("show", ":src/draft.py"), "note = 8")
        self.assertEqual((self.root / "src/draft.py").read_text(), "note = 9")

    def test_sibling_result_is_measured_against_latest_checkpoint(self):
        self.plan()
        w = self.workers()
        self.write(w["b"], self.render)
        (w["b"] / "tests/format_case.py").write_text(
            "from src.f import add\nfrom src.g import render\nassert render(add(2))=='#2'"
        )
        self.write(w["a"], self.math)
        self.cli("integrate", "a")
        self.cli("integrate", "b", error=True)
        self.assertFalse((self.root / "src/g.py").exists())
        self.assertIn("2*x", (self.root / "src/f.py").read_text())
        self.assertTrue(w["b"].exists())

    def test_shared_files_wait_for_parent(self):
        self.job["tasks"][1]["after"] = ["a"]
        self.job["tasks"][1]["owns"].append("src/f.py")
        self.plan()
        a = self.workers()["a"]
        self.cli("wave", "b", error=True)
        self.write(a, self.math)
        self.cli("integrate", "a")
        b = self.workers()["b"]
        self.assertIn("2*x", (b / "src/f.py").read_text())
        self.write(b, self.render)
        self.cli("integrate", "b")
        self.assertEqual(self.cli("check")["status"], "REVIEW")

    def test_no_aliases_or_nested_file_claims_in_same_wave(self):
        self.job["tasks"][1]["owns"].append("src/F.py")
        self.plan()
        self.cli("wave", error=True)
        self.assertEqual(
            self.git("worktree", "list", "--porcelain").count("worktree "), 1
        )

    def test_worker_must_not_start_an_independent_workflow(self):
        self.plan()
        a = self.workers("a")["a"]
        self.write(a, self.cli, "start", body=self.job, error=True)

    def test_wave_does_not_need_main_git_metadata_writes(self):
        self.plan()
        before = self.git("worktree", "list", "--porcelain")
        w = self.workers()
        self.assertEqual(self.git("worktree", "list", "--porcelain"), before)
        for folder in w.values():
            self.assertEqual(
                Path(
                    self.git(
                        "rev-parse",
                        "--path-format=absolute",
                        "--git-common-dir",
                        root=folder,
                    )
                ),
                self.root.resolve() / ".chimera/local/engineers.git",
            )
        self.write(w["b"], self.render)
        self.cli("integrate", "b")
        self.assertFalse(w["b"].exists())
        self.assertTrue(w["a"].exists())

    def test_worker_cannot_override_git_metadata(self):
        self.plan()
        self.env["GIT_COMMON_DIR"] = str(self.root / ".git")
        self.assertIn("project Git environment", self.cli("wave", error=True))

    def test_routing_cannot_be_bypassed_by_parallel_launch(self):
        self.plan()
        self.env["CHIMERA_INTENT"] = "discuss"
        self.cli("wave", error=True)

    def test_ownership_also_applies_to_deleted_files(self):
        self.plan()
        a = self.workers("a")["a"]
        self.write(a, self.math)
        (a / "tests/test_f.py").unlink()
        self.cli("integrate", "a", error=True)
        self.assertTrue((self.root / "tests/test_f.py").is_file())
        self.assertTrue(a.exists())

    def test_worker_symlink_does_not_replace_main_files(self):
        self.plan()
        a = self.workers("a")["a"]
        self.write(a, self.math)
        (a / "src/f.py").unlink()
        (a / "src/f.py").symlink_to(self.root / "src/f.py")
        self.cli("integrate", "a", error=True)
        self.assertFalse((self.root / "src/f.py").is_symlink())
        self.assertFalse(self.cli("evidence")["steps"])

    def test_multiple_dispatches_share_ready_set(self):
        self.plan()
        a = self.workers("a")["a"]
        self.assertEqual(self.cli("status")["ready"], ["b"])
        b = self.workers()["b"]
        self.assertEqual(self.cli("status")["workers"], {"a": str(a), "b": str(b)})
        self.cli("wave", error=True)
        self.write(b, self.render)
        self.cli("integrate", "b")
        self.write(a, self.math)
        self.cli("integrate", "a")
        self.assertEqual(self.cli("check")["status"], "REVIEW")

    def test_worker_brief_distinguishes_assertions_and_configured_checks(self):
        self.job["tasks"][1]["check"] = "unit"
        self.plan()
        packet = self.cli("wave")
        self.assertIn("implementation", packet["next"])
        self.assertIn("top-level", packet["workers"]["a"]["instructions"])
        self.assertIn("configured", packet["workers"]["b"]["instructions"])
        self.assertNotIn("top-level", packet["workers"]["b"]["instructions"])
