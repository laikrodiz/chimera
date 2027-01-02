"""Consistent improve qualification across finish, cache, raw history, repeats, and shared checks."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "engine")]

import test_v160  # noqa: E402
import test_v2120  # noqa: E402

LATENCY_GOAL = {"metric": "latency_ms", "direction": "lower", "condition": "large"}
RAM_GOAL = {"metric": "ram_mb", "direction": "lower", "condition": "large"}


def _metric(before, after, condition="large", status="met"):
    return {
        "before": before,
        "after": after,
        "baseline_condition": condition,
        "candidate_condition": condition,
        "status": status,
    }


def _bench_script(counter_rel=".chimera/local/bench_calls", data_rel="deliverables/guide.md"):
    return (
        "from pathlib import Path\n"
        f"p = Path({counter_rel!r})\n"
        "p.parent.mkdir(parents=True, exist_ok=True)\n"
        "n = int(p.read_text()) if p.exists() else 0\n"
        "p.write_text(str(n + 1))\n"
        f"payload = Path({data_rel!r}).read_text().strip()\n"
        "print('CHIMERA_COMPARE ' + payload)\n"
    )


def _run_cli(root, tool, *args, stdin=None):
    env = os.environ.copy()
    env["CHIMERA_OFFLINE"] = "1"
    p = subprocess.run(
        [sys.executable, "-B", str(tool), *args],
        cwd=root,
        input=stdin,
        text=True,
        capture_output=True,
        env=env,
    )
    out = p.stdout + p.stderr
    if "Traceback" in out:
        raise AssertionError(f"unexpected traceback:\n{out}")
    return p.returncode, out


class Metrics2261(unittest.TestCase):
    def _single_task(self, *, reusable=False, reviewed=False, criteria=None, data_rel="deliverables/guide.md"):
        g = test_v160.Gates()
        g.setUp()
        self.addCleanup(g.doCleanups)
        g.put("check_bench.py", _bench_script(data_rel=data_rel))
        cfg = yaml.safe_load((g.root / "chimera.yml").read_text())
        cfg["independent_review"] = "on" if reviewed else "off"
        cfg["checks"]["bench"] = {
            "command": [sys.executable, "-B", "check_bench.py"],
            "covers": ["deliverables/guide.md"],
            "reusable": reusable,
        }
        cfg["always"] = []
        g.change("chimera.yml", **cfg)
        if criteria is None:
            criteria = [{
                "id": "AC-1",
                "expect": "Cut latency at large setting.",
                "method": "automated",
                "check": "bench",
                "source": ["F-A"],
                "lines": [1],
                "proves": ["baseline", "comparison"],
                "improve": LATENCY_GOAL,
            }]
        g.change("knowledge/T-A.md", outcome="Cut latency at large setting.", acceptance=criteria)
        g.cli("plan", "performance", "T-A", stdin="Cut latency at large setting.")
        if reviewed:
            g.decide("plan")
        g.cli("start", "T-A")
        g.put("deliverables/guide.md", "updated\n")
        return g

    def _two_tasks(
        self,
        *,
        reusable=False,
        parallel_safe=False,
        bench_in_always=False,
        ta_goal=LATENCY_GOAL,
        tb_goal=RAM_GOAL,
        extra_bench_b=False,
        benchmark=None,
    ):
        g = test_v2120.Verification()
        g.setUp()
        self.addCleanup(g.doCleanups)
        g.software()
        g.put("tests/bench.py", benchmark or _bench_script(data_rel=".chimera/local/metrics.json"))
        g.put("tests/t_a.py", "pass\n")
        g.put("tests/t_b.py", "pass\n")
        g.put("tests/joint.py", "pass\n")
        cfg = yaml.safe_load((g.root / "chimera.yml").read_text())
        cfg["independent_review"] = "off"
        bench_spec = {
            "command": [sys.executable, "-B", "tests/bench.py"],
            "covers": ["src/*.py"],
            "reusable": reusable,
        }
        if parallel_safe:
            bench_spec["parallel_safe"] = True
        checks = {
            "bench": bench_spec,
            "t-a": {"command": [sys.executable, "-B", "tests/t_a.py"], "covers": ["src/a.py"], "reusable": reusable,
                    **({"parallel_safe": True} if parallel_safe else {})},
            "t-b": {"command": [sys.executable, "-B", "tests/t_b.py"], "covers": ["src/b.py"], "reusable": reusable,
                    **({"parallel_safe": True} if parallel_safe else {})},
            "joint": {"command": [sys.executable, "-B", "tests/joint.py"], "covers": ["src/*.py"], "reusable": False},
        }
        if extra_bench_b:
            checks["bench-b"] = {
                "command": [sys.executable, "-B", "tests/t_b.py"],
                "covers": ["src/b.py"],
                "reusable": reusable,
                **({"parallel_safe": True} if parallel_safe else {}),
            }
        cfg["checks"] = checks
        cfg["always"] = ["bench"] if bench_in_always else []
        g.change("chimera.yml", **cfg)

        ac_a = [{
            "id": "AC-1",
            "expect": "Cut latency on A.",
            "method": "automated",
            "check": "bench",
            "source": ["F-A"],
            "lines": [1],
            "proves": ["baseline", "comparison"],
            "improve": ta_goal,
        }]
        if ta_goal is None:
            ac_a[0].pop("improve")
            ac_a[0].pop("proves")
        if not parallel_safe:
            ac_a.append({
                "id": "AC-2",
                "expect": "A passes unit check.",
                "method": "automated",
                "check": "t-a",
                "source": ["F-A"],
                "lines": [1],
            })
        if tb_goal is not None:
            ac_b = [{
                "id": "AC-1",
                "expect": "Cut RAM on B.",
                "method": "automated",
                "check": "bench",
                "source": ["F-B"],
                "lines": [2],
                "proves": ["baseline", "comparison"],
                "improve": tb_goal,
            }]
            if not parallel_safe:
                ac_b.append({
                    "id": "AC-2",
                    "expect": "B passes unit check.",
                    "method": "automated",
                    "check": "t-b",
                    "source": ["F-B"],
                    "lines": [2],
                })
        else:
            ac_b = [{
                "id": "AC-1",
                "expect": "B passes unit check.",
                "method": "automated",
                "check": "bench-b" if extra_bench_b else "t-b",
                "source": ["F-B"],
                "lines": [2],
            }]
        g.change("knowledge/T-A.md", acceptance=ac_a)
        g.change("knowledge/T-B.md", acceptance=ac_b)
        g.cli("plan", "performance", "T-A", "T-B", "--integration", "joint", stdin=g.request)
        g.cli("start", "T-A", "T-B")
        g.put("src/a.py", "value=1\n")
        g.put("src/b.py", "value=1\n")
        return g

    def _calls(self, g):
        p = g.root / ".chimera/local/bench_calls"
        return int(p.read_text()) if p.exists() else 0

    def _write_metrics(self, g, payload, rel="deliverables/guide.md"):
        p = g.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(payload))

    def test_reusable_tie_not_cached_and_hits_repeat_blocker(self):
        g = self._single_task(reusable=True)
        self._write_metrics(g, {"latency_ms": _metric(42, 42)})

        rc1, out1 = _run_cli(g.root, g.tool, "finish", "T-A")
        self.assertNotEqual(rc1, 0, out1)
        self.assertIn("latency_ms", out1)
        self.assertEqual(self._calls(g), 1)

        runs = json.loads((g.root / ".chimera/local/work/T-A/runs.json").read_text())
        self.assertEqual(len(runs["rows"]), 1)
        row = next(iter(runs["rows"].values()))
        self.assertTrue(row.get("unstable"), runs)
        self.assertEqual(row.get("failures"), 1, runs)
        self.assertNotIn("attempt", row)

        stats = json.loads(g.cli("status", "T-A", "--stats"))
        fin_events = [e for e in stats["events"] if e["action"] == "finish"]
        self.assertEqual(fin_events[-1]["checks"][0]["state"], "failing")

        rc2, out2 = _run_cli(g.root, g.tool, "finish", "T-A")
        self.assertNotEqual(rc2, 0, out2)
        self.assertEqual(self._calls(g), 2)
        self.assertIn("repeated failure", out2)

        rc3, out3 = _run_cli(g.root, g.tool, "finish", "T-A")
        self.assertNotEqual(rc3, 0, out3)
        self.assertEqual(self._calls(g), 2)
        self.assertIn("failed twice on the same inputs", out3)

    def test_nonreusable_tie_to_gain_marks_stats_changed_and_unstable(self):
        # Store metrics outside tracked inputs so both finishes share identical revision.
        g2 = self._single_task(reusable=False, data_rel=".chimera/local/metrics.json")

        self._write_metrics(g2, {"latency_ms": _metric(42, 42)}, rel=".chimera/local/metrics.json")
        rc1, out1 = _run_cli(g2.root, g2.tool, "finish", "T-A")
        self.assertNotEqual(rc1, 0, out1)

        self._write_metrics(g2, {"latency_ms": _metric(42, 35)}, rel=".chimera/local/metrics.json")
        rc2, out2 = _run_cli(g2.root, g2.tool, "finish", "T-A")
        self.assertEqual(rc2, 0, out2)
        self.assertIn("REQUEST VERIFIED", out2)

        fin = json.loads((g2.root / ".chimera/local/work/T-A/finish.json").read_text())
        self.assertIn("bench", fin.get("unstable", []))
        stats = json.loads(g2.cli("status", "T-A", "--stats"))
        fin_events = [e for e in stats["events"] if e["action"] == "finish"]
        self.assertEqual([e["checks"][0]["state"] for e in fin_events], ["failing", "passing"])
        self.assertEqual(stats["repeat"]["check"], "bench")
        self.assertEqual(stats["repeat"]["runs"], 1)
        self.assertTrue(stats["repeat"]["changed"], stats["repeat"])

    def test_reusable_passing_gain_reuses_without_extra_launch(self):
        g = self._single_task(reusable=True, reviewed=True)
        self._write_metrics(g, {"latency_ms": _metric(45, 33)})

        rc1, out1 = _run_cli(g.root, g.tool, "finish", "T-A")
        self.assertNotEqual(rc1, 0, out1)
        self.assertIn("review result", out1)
        self.assertEqual(self._calls(g), 1)

        info = g.inspect("result")
        notes = {k: "Inspected " + k for k in info["required"]}
        notes["comparison"] = {"T-A/AC-1": {"status": "met", "evidence": "bench improved 45 to 33 ms at large."}}
        g.cli(
            "review", "result", "T-A",
            "--by", "Verifier Ash",
            "--revision", info["revision"],
            "--approve",
            stdin=json.dumps(notes),
        )
        rc2, out2 = _run_cli(g.root, g.tool, "finish", "T-A")
        self.assertEqual(rc2, 0, out2)
        self.assertIn("REQUEST VERIFIED", out2)
        self.assertEqual(self._calls(g), 1)
        fin = json.loads((g.root / ".chimera/local/work/T-A/finish.json").read_text())
        self.assertEqual(fin["checks"]["bench"]["execution"]["reason"], "unchanged")

    def test_distinct_goals_on_shared_check_same_task_no_extra_launch(self):
        criteria = [
            {
                "id": "AC-1",
                "expect": "Cut latency.",
                "method": "automated",
                "check": "bench",
                "source": ["F-A"],
                "lines": [1],
                "proves": ["baseline", "comparison"],
                "improve": LATENCY_GOAL,
            },
            {
                "id": "AC-2",
                "expect": "Cut RAM.",
                "method": "automated",
                "check": "bench",
                "source": ["F-A"],
                "lines": [1],
                "proves": ["baseline", "comparison"],
                "improve": RAM_GOAL,
            },
        ]
        g = self._single_task(reusable=True, criteria=criteria)
        self._write_metrics(g, {"latency_ms": _metric(45, 33), "ram_mb": _metric(100, 100)})

        rc1, out1 = _run_cli(g.root, g.tool, "finish", "T-A")
        self.assertNotEqual(rc1, 0, out1)
        self.assertIn("ram_mb", out1)
        self.assertEqual(self._calls(g), 1)

        runs = json.loads((g.root / ".chimera/local/work/T-A/runs.json").read_text())
        row = next(iter(runs["rows"].values()))
        self.assertTrue(row.get("unstable"), runs)
        self.assertEqual(row.get("failures"), 1, runs)

        # Fix RAM so both goals pass; then unchanged reuse must succeed with 0 extra launches.
        self._write_metrics(g, {"latency_ms": _metric(45, 33), "ram_mb": _metric(100, 80)})
        rc2, out2 = _run_cli(g.root, g.tool, "finish", "T-A")
        self.assertEqual(rc2, 0, out2)
        self.assertEqual(self._calls(g), 2)

        rc3, out3 = _run_cli(g.root, g.tool, "finish", "T-A")
        self.assertEqual(rc3, 0, out3)
        self.assertEqual(self._calls(g), 2)

    def test_distinct_goals_on_shared_check_across_tasks_no_extra_launch(self):
        g = self._two_tasks(reusable=False, bench_in_always=False, ta_goal=LATENCY_GOAL, tb_goal=RAM_GOAL)
        self._write_metrics(g, {"latency_ms": _metric(45, 33), "ram_mb": _metric(100, 100)}, rel=".chimera/local/metrics.json")

        rc1, out1 = _run_cli(g.root, g.tool, "finish", "T-A", "T-B")
        self.assertNotEqual(rc1, 0, out1)
        self.assertIn("ram_mb", out1)
        self.assertEqual(self._calls(g), 1)

        f_a = json.loads((g.root / ".chimera/local/work/T-A/finish.json").read_text())
        f_b = json.loads((g.root / ".chimera/local/work/T-B/finish.json").read_text())
        self.assertEqual(f_a["checks"]["bench"]["state"], "passing")
        self.assertEqual(f_b["checks"]["bench"]["state"], "failing")

        stats1 = json.loads(g.cli("status", "T-A", "--stats"))
        fin1 = [e for e in stats1["events"] if e["action"] == "finish"][-1]
        bench_rows = [c for c in fin1["checks"] if c["name"] == "bench"]
        self.assertEqual(sum(c["attempts"] for c in bench_rows), 1, fin1["checks"])
        self.assertEqual(bench_rows[0]["state"], "failing", fin1["checks"])

        # Now flip RAM to gain on identical inputs: repeat.changed must be True and bench launches once more.
        self._write_metrics(g, {"latency_ms": _metric(45, 33), "ram_mb": _metric(100, 80)}, rel=".chimera/local/metrics.json")
        rc2, out2 = _run_cli(g.root, g.tool, "finish", "T-A", "T-B")
        self.assertEqual(rc2, 0, out2)
        self.assertIn("REQUEST VERIFIED", out2)
        self.assertEqual(self._calls(g), 2)

        stats2 = json.loads(g.cli("status", "T-A", "--stats"))
        self.assertEqual(stats2["repeat"]["check"], "bench")
        self.assertEqual(stats2["repeat"]["runs"], 1)
        self.assertTrue(stats2["repeat"]["changed"], stats2["repeat"])

    def test_distinct_goals_cached_pass_on_ta_never_passes_tb(self):
        g = self._two_tasks(reusable=True, bench_in_always=False, ta_goal=LATENCY_GOAL, tb_goal=RAM_GOAL)
        self._write_metrics(g, {"latency_ms": _metric(45, 33), "ram_mb": _metric(100, 100)}, rel=".chimera/local/metrics.json")

        # T-A alone passes its latency goal and caches its goal-specific pass.
        rc_a, out_a = _run_cli(g.root, g.tool, "finish", "T-A")
        self.assertEqual(rc_a, 0, out_a)
        self.assertEqual(self._calls(g), 1)

        # T-B alone on identical files must NOT reuse T-A's pass as a pass for ram_mb.
        rc_b1, out_b1 = _run_cli(g.root, g.tool, "finish", "T-B")
        self.assertNotEqual(rc_b1, 0, out_b1)
        self.assertIn("ram_mb", out_b1)
        self.assertEqual(self._calls(g), 2)

        # T-A alone still reuses its own passing goal with 0 extra launches.
        rc_a2, out_a2 = _run_cli(g.root, g.tool, "finish", "T-A")
        self.assertEqual(rc_a2, 0, out_a2)
        self.assertEqual(self._calls(g), 2)

        # Second T-B failure hits repeated failure; third T-B hits root-cause blocker.
        rc_b2, out_b2 = _run_cli(g.root, g.tool, "finish", "T-B")
        self.assertNotEqual(rc_b2, 0, out_b2)
        self.assertEqual(self._calls(g), 3)
        rc_b3, out_b3 = _run_cli(g.root, g.tool, "finish", "T-B")
        self.assertNotEqual(rc_b3, 0, out_b3)
        self.assertEqual(self._calls(g), 3)
        self.assertIn("failed twice on the same inputs", out_b3)

    def test_shared_always_benchmark_failure_never_passes_sibling_or_cache(self):
        g = self._two_tasks(reusable=True, bench_in_always=True, ta_goal=LATENCY_GOAL, tb_goal=None)
        self._write_metrics(g, {"latency_ms": _metric(42, 42)}, rel=".chimera/local/metrics.json")

        rc1, out1 = _run_cli(g.root, g.tool, "finish", "T-A", "T-B")
        self.assertNotEqual(rc1, 0, out1)
        self.assertEqual(self._calls(g), 1)

        f_a = json.loads((g.root / ".chimera/local/work/T-A/finish.json").read_text())
        f_b = json.loads((g.root / ".chimera/local/work/T-B/finish.json").read_text())
        self.assertEqual(f_a["checks"]["always/bench"]["state"], "failing")
        self.assertEqual(f_b["checks"]["always/bench"]["state"], "failing")

        # runs.json must mark both bench tokens (improve and plain always) unstable with no cached attempt.
        runs = json.loads((g.root / ".chimera/local/work/T-A/runs.json").read_text())
        for row in runs["rows"].values():
            if "attempt" in row:
                self.assertNotIn("CHIMERA_COMPARE", row["attempt"].get("tail", ""), runs)
        failed_rows = [r for r in runs["rows"].values() if r.get("unstable") and r.get("failures") == 1]
        self.assertEqual(len(failed_rows), 2, runs)

        # Subset finish T-B must NOT reuse a cached pass from the failed tie.
        rc_sub, out_sub = _run_cli(g.root, g.tool, "finish", "T-B")
        self.assertEqual(rc_sub, 0, out_sub)  # T-B alone has no latency target.
        self.assertEqual(self._calls(g), 2)
        f_b2 = json.loads((g.root / ".chimera/local/work/T-B/finish.json").read_text())
        self.assertNotEqual(f_b2["checks"]["always/bench"].get("execution", {}).get("reason"), "unchanged")

    def test_plain_consumer_first_cannot_buy_a_better_second_sample(self):
        tie = json.dumps({"ram_mb": _metric(10, 10)})
        gain = json.dumps({"ram_mb": _metric(10, 8)})
        script = ("from pathlib import Path\n"
                  "p = Path('.chimera/local/bench_calls')\n"
                  "n = int(p.read_text()) if p.exists() else 0\n"
                  "p.write_text(str(n+1))\n"
                  f"print('CHIMERA_COMPARE ' + ({tie!r} if not n else {gain!r}))\n")
        for reuse in (True, False):
            with self.subTest(reusable=reuse):
                g = self._two_tasks(reusable=reuse, ta_goal=None, benchmark=script)
                rc, out = _run_cli(g.root, g.tool, "finish", "T-A", "T-B")
                self.assertNotEqual(rc, 0, out)
                self.assertIn("ram_mb", out)
                self.assertEqual(self._calls(g), 1)
                self.assertFalse((g.root / ".chimera/local/work/T-A/request.json").exists())

    def test_shared_gate_check_reports_the_missed_goal(self):
        from chimera_engine.records import Project
        from chimera_engine.verify import run_required, verify_task
        g = self._single_task(reusable=True)
        self._write_metrics(g, {"latency_ms": _metric(30, 30)})
        project, cache = Project(g.root), {}
        self.assertFalse(verify_task(project, "T-A", shared_cache=cache).ok)
        self.assertEqual(run_required(g.root, project.policy, ["bench"], cache)["bench"].state, "failing")
        self.assertEqual(self._calls(g), 1)

    def test_parallel_scheduled_improve_tie_not_logged_as_pass(self):
        g = self._two_tasks(
            reusable=True,
            parallel_safe=True,
            bench_in_always=False,
            ta_goal=LATENCY_GOAL,
            tb_goal=None,
            extra_bench_b=True,
        )
        self._write_metrics(g, {"latency_ms": _metric(42, 42)}, rel=".chimera/local/metrics.json")

        rc1, out1 = _run_cli(g.root, g.tool, "finish", "T-A", "T-B")
        self.assertNotEqual(rc1, 0, out1)
        self.assertEqual(self._calls(g), 1)

        stats = json.loads(g.cli("status", "T-A", "--stats"))
        fin = [e for e in stats["events"] if e["action"] == "finish"][-1]
        bench_rows = [c for c in fin["checks"] if c["name"] == "bench"]
        self.assertEqual(len(bench_rows), 1, fin["checks"])
        self.assertEqual(bench_rows[0]["state"], "failing", fin["checks"])

        runs = json.loads((g.root / ".chimera/local/work/T-A/runs.json").read_text())
        bench_failed = [r for r in runs["rows"].values() if r.get("unstable") and r.get("failures") == 1]
        self.assertTrue(bench_failed, runs)

    def test_general_non_improve_command_behavior_unchanged(self):
        g = test_v160.Gates()
        g.setUp()
        self.addCleanup(g.doCleanups)
        g.put("check_plain.py", (
            "from pathlib import Path\n"
            "p = Path('.chimera/local/plain_calls')\n"
            "p.parent.mkdir(parents=True, exist_ok=True)\n"
            "p.write_text(str((int(p.read_text()) if p.exists() else 0) + 1))\n"
        ))
        cfg = yaml.safe_load((g.root / "chimera.yml").read_text())
        cfg["independent_review"] = "off"
        cfg["checks"]["plain"] = {
            "command": [sys.executable, "-B", "check_plain.py"],
            "covers": ["deliverables/guide.md"],
            "reusable": True,
        }
        cfg["always"] = []
        g.change("chimera.yml", **cfg)
        g.change("knowledge/T-A.md", outcome="Update guide.", acceptance=[{
            "id": "AC-1",
            "expect": "Guide check passes.",
            "method": "automated",
            "check": "plain",
            "source": ["F-A"],
            "lines": [1],
        }])
        g.cli("plan", "feature", "T-A", stdin="Update guide.")
        g.cli("start", "T-A")
        g.put("deliverables/guide.md", "updated\n")
        self.assertIn("REQUEST VERIFIED", g.cli("finish", "T-A"))
        self.assertIn("REQUEST VERIFIED", g.cli("finish", "T-A"))
        self.assertEqual(int((g.root / ".chimera/local/plain_calls").read_text()), 1)


def _probe():
    """Detect baseline or single-file restoration of verify.py, reuse.py, or activity.py."""
    case = Metrics2261()
    try:
        # 1) Reusable tie: catches baseline / restored verify.py.
        g1 = case._single_task(reusable=True)
        case._write_metrics(g1, {"latency_ms": _metric(42, 42)})
        rc1, _ = _run_cli(g1.root, g1.tool, "finish", "T-A")
        rc2, _ = _run_cli(g1.root, g1.tool, "finish", "T-A")
        rc3, out3 = _run_cli(g1.root, g1.tool, "finish", "T-A")
        runs1 = json.loads((g1.root / ".chimera/local/work/T-A/runs.json").read_text())
        if (
            rc1 == 0
            or case._calls(g1) != 2
            or "failed twice on the same inputs" not in out3
            or any("attempt" in row for row in runs1["rows"].values())
        ):
            print("CHIMERA_REGRESSION AC-1")
            raise SystemExit(1)

        # 2) Shared always + improve tie: catches baseline / restored verify.py / restored reuse.py.
        g2 = case._two_tasks(reusable=True, bench_in_always=True, ta_goal=LATENCY_GOAL, tb_goal=None)
        case._write_metrics(g2, {"latency_ms": _metric(42, 42)}, rel=".chimera/local/metrics.json")
        rc_ab, _ = _run_cli(g2.root, g2.tool, "finish", "T-A", "T-B")
        fb = json.loads((g2.root / ".chimera/local/work/T-B/finish.json").read_text())
        # A caller can report a failed goal even when the shared check lost its
        # failure record. Both consumers need the first failure for the retry limit.
        rows = json.loads((g2.root / ".chimera/local/work/T-A/runs.json").read_text())["rows"].values()
        failures = [r for r in rows if r.get("unstable") and r.get("failures") == 1]
        if (rc_ab == 0 or case._calls(g2) != 1 or fb["checks"]["always/bench"]["state"] != "failing"
                or len(failures) != 2 or any("CHIMERA_COMPARE" in r.get("attempt", {}).get("tail", "") for r in rows)):
            print("CHIMERA_REGRESSION AC-1")
            raise SystemExit(1)

        # 3) Distinct goals on shared non-reusable check (tie -> gain):
        #    catches baseline / restored verify.py / restored reuse.py / restored activity.py.
        g3 = case._two_tasks(reusable=False, bench_in_always=False, ta_goal=LATENCY_GOAL, tb_goal=RAM_GOAL)
        case._write_metrics(
            g3,
            {"latency_ms": _metric(45, 33), "ram_mb": _metric(100, 100)},
            rel=".chimera/local/metrics.json",
        )
        rc_d1, _ = _run_cli(g3.root, g3.tool, "finish", "T-A", "T-B")
        stats_d1 = json.loads(g3.cli("status", "T-A", "--stats"))
        fin_d1 = [e for e in stats_d1["events"] if e["action"] == "finish"][-1]
        bench_d1 = [c for c in fin_d1["checks"] if c["name"] == "bench"]
        case._write_metrics(
            g3,
            {"latency_ms": _metric(45, 33), "ram_mb": _metric(100, 80)},
            rel=".chimera/local/metrics.json",
        )
        rc_d2, _ = _run_cli(g3.root, g3.tool, "finish", "T-A", "T-B")
        stats_d2 = json.loads(g3.cli("status", "T-A", "--stats"))
        repeat = stats_d2.get("repeat") or {}
        if (
            rc_d1 == 0
            or rc_d2 != 0
            or case._calls(g3) != 2
            or sum(c["attempts"] for c in bench_d1) != 1
            or bench_d1[0]["state"] != "failing"
            or repeat.get("check") != "bench"
            or repeat.get("changed") is not True
        ):
            print("CHIMERA_REGRESSION AC-1")
            raise SystemExit(1)
    finally:
        case.doCleanups()


if __name__ == "__main__":
    if sys.argv[1:] == ["--probe"]:
        _probe()
    else:
        unittest.main()
