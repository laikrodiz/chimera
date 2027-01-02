"""The joint check starts only after every task's own checks pass. Real processes, isolated projects.

Each check appends its name to a log outside the project, so the order and count come from actual launches.
Review identities are synthetic. Nothing is deployed.
"""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest

import yaml

ROOT = Path(os.environ.get("CHIMERA_TARGET_225", Path(__file__).resolve().parents[2])).resolve()
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "engine")]
import test_v2110  # noqa: E402  Import the module, so its tests are not discovered twice.

KEYS = "ABC"
OWN = ["own-a", "own-b", "own-c"]
IDS = ["T-A", "T-B", "T-C"]
WITNESS = "from pathlib import Path\nassert 'value' in Path('src/a.py').read_text()"


class Order(unittest.TestCase):
    def setUp(self):
        self.g = test_v2110.Executions()
        self.addCleanup(self.g.doCleanups)
        self.g.setUp()
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.side = Path(temp.name).resolve()  # Never a project input.
        self.log = self.side / "launches"
        self.work = self.g.root / ".chimera/local/work"

    # Fixture

    def check(self, name, **spec):
        self.g.put(f"tests/{name}.py", "import os, sys, time\nfrom pathlib import Path\n"
                   f"side = Path({str(self.side)!r})\n"
                   f"with open(side / 'launches', 'a') as f: f.write('{name}\\n')\n"
                   f"if (side / '{name}.hang').exists():\n"
                   f"    (side / 'tmp').write_text(str(os.getpid())); (side / 'tmp').rename(side / '{name}.pid')\n"
                   "    time.sleep(60)\n"
                   f"if (side / '{name}.fail').exists(): sys.exit('{name} found a defect')\n"
                   # A defect trial must report exactly this signal and exit 1.
                   f"if '{name}' == 'defect' and not (side / 'defect.missed').exists():\n"
                   "    print('CHIMERA_SENSITIVITY AC-1'); raise SystemExit(1)\n")
        return dict(dict(command=[sys.executable, "-B", f"tests/{name}.py"], covers=["src/**"], reusable=False), **spec)

    def request(self, *, always=("lint",), depends=(), extra=(), review=False, **spec):
        """Three tasks with a check each, one joint check and the given project checks."""
        g = self.g
        g.software()
        names = [*OWN, *always, "whole", *(["defect"] if "defect" in str(extra) else [])]
        g.change("chimera.yml", independent_review="auto" if review else "off", always=list(always), checks={
            n: self.check(n, **(spec if n in OWN else {})) for n in names})
        extra, depends = dict(extra), dict(depends)
        for i, key in enumerate(KEYS):
            tid = "T-" + key
            g.record("F-" + key, type="feature", status="active")
            first = g.criterion(source=["F-" + key], lines=[i + 1], check="own-" + key.lower(),
                                expect=f"Outcome {key} is correct")
            more = extra.get(tid, {})
            first.update({k: v for k, v in more.items() if k != "also"})
            g.record(tid, type="task", status="proposed", owner="lead", mode="standard", outcome=f"Deliver outcome {key}",
                     owns=[f"src/{key.lower()}.py"], depends_on=depends.get(tid, []), acceptance=[
                         first, *([dict(first, id="AC-2", check=more["also"], expect=f"{key} works with the others")]
                                  if "also" in more else [])])
        g.cli("plan", "feature", *IDS, "--integration", "whole", *(["--review"] if review else []),
              stdin="Deliver outcome A.\nDeliver outcome B.\nDeliver outcome C.")
        if review:
            g.decide("plan")
        for tid in IDS:
            if not depends.get(tid):
                g.cli("start", tid)
        for key in KEYS:
            if not depends.get("T-" + key):
                g.put(f"src/{key.lower()}.py", "value=1")

    def flag(self, name, on=True):
        (self.side / name).touch() if on else (self.side / name).unlink()

    def finish(self, *ids, ok=True):
        """Return the output and only the checks launched by this command, in order."""
        before = len(self.launched())
        out = self.g.cli("finish", *(ids or IDS), ok=ok)
        return out, self.launched()[before:]

    def launched(self):
        return self.log.read_text().split() if self.log.exists() else []

    def report(self, tid):
        return json.loads((self.work / tid / "finish.json").read_text())

    def statuses(self):
        return [yaml.safe_load((self.g.root / f"knowledge/{t}.md").read_text().split("---")[1])["status"] for t in IDS]

    def unclaimed(self, out=""):
        self.assertNotIn("REQUEST VERIFIED", out)
        self.assertFalse((self.work / "T-A/request.json").exists())
        for tid in IDS:
            self.g.cli("move", tid, "delivered", ok=False)

    def approve(self, who):
        info = self.g.inspect("result")
        self.g.cli("witness", "T-A", "--by", who, "--revision", info["revision"], stdin=WITNESS)
        self.g.decide("result", who=who, info=info)

    # A failure in any task stops the joint check, and every other finding is still reported

    def fails(self, *broken, order=IDS):
        for name in broken:
            self.flag(name + ".fail")
        out, ran = self.finish(*order, ok=False)
        for name in OWN:
            self.assertEqual(ran.count(name), 1, f"{name} must still report its own finding: {ran}")
        for name in broken:
            self.assertIn(f"{name} found a defect", json.dumps(self.report("T-" + name[-1].upper())))
            self.assertRegex(out, rf"{name}\b.*(failing|failed)")
        self.unclaimed(out)
        self.assertNotIn("whole", ran, "the joint check started although a task check fails")
        return out

    def test_first_task_failure_stops_the_joint_check(self):
        self.request()
        self.fails("own-a")

    def test_middle_task_failure_stops_the_joint_check(self):
        self.request()
        self.fails("own-b")

    def test_last_task_failure_stops_the_joint_check(self):
        self.request()
        self.fails("own-c")

    def test_command_order_does_not_change_the_result(self):
        self.request()
        self.fails("own-a", order=IDS[::-1])

    def test_two_failures_are_reported_together(self):
        self.request()
        self.fails("own-b", "own-c")

    def test_parallel_reusable_checks_follow_the_same_rule(self):
        self.request(always=(), reusable=True, parallel_safe=True)
        self.fails("own-c")

    def test_project_check_failure_stops_the_joint_check(self):
        self.request()
        self.flag("lint.fail")
        out, ran = self.finish(ok=False)
        self.assertEqual([ran.count(n) for n in (*OWN, "lint")], [1, 1, 1, 1])
        self.unclaimed(out)
        self.assertNotIn("whole", ran)

    def test_a_defect_trial_that_misses_its_defect_stops_the_joint_check(self):
        self.request(extra={"T-C": {"sensitivity": "defect"}})
        self.flag("defect.missed")
        out, ran = self.finish(ok=False)
        self.assertEqual([ran.count(n) for n in (*OWN, "defect")], [1, 1, 1, 1])
        self.assertIn("does not detect", out)
        self.unclaimed(out)
        self.assertNotIn("whole", ran)

    def test_a_fixed_failure_runs_everything_again(self):
        self.request()
        self.flag("own-c.fail")
        self.finish(ok=False)
        self.flag("own-c.fail", False)
        out, ran = self.finish()
        self.assertIn("REQUEST VERIFIED", out)
        self.assertEqual(sorted(ran), sorted([*OWN, "lint", "whole"]))

    # A joint check that one task also needs is that task's own proof

    def test_joint_check_that_is_also_a_task_proof_is_not_called_deferred(self):
        self.request(extra={"T-B": {"also": "whole"}})
        self.flag("own-a.fail")
        out, ran = self.finish(ok=False)
        self.assertEqual(ran.count("whole"), 1, "T-B still needs its own proof")
        self.assertEqual(self.report("T-B")["checks"]["whole"]["state"], "passing")
        self.unclaimed(out)
        self.assertNotRegex(out, r"whole[^\n]*deferred")

    def test_joint_check_that_is_also_a_task_proof_runs_once_on_success(self):
        self.request(extra={"T-B": {"also": "whole"}})
        out, ran = self.finish()
        self.assertIn("REQUEST VERIFIED", out)
        self.assertEqual(ran.count("whole"), 1)

    # Success keeps every check, once

    def test_success_runs_the_joint_check_last(self):
        self.request()
        _, ran = self.finish()
        self.assertEqual(ran[-1], "whole", ran)

    def test_success_runs_each_required_check_once_and_records_it_for_every_task(self):
        self.request(extra={"T-C": {"sensitivity": "defect"}})
        out, ran = self.finish()
        self.assertIn("REQUEST VERIFIED", out)
        self.assertEqual(sorted(ran), sorted([*OWN, "lint", "whole", "defect"]))
        for tid in IDS:
            with self.subTest(task=tid):
                report = self.report(tid)
                self.assertEqual(report["integration"], "whole")
                for name in ("lint", "whole"):
                    self.assertEqual(report["checks"]["always/" + name]["state"], "passing")
        self.assertEqual(self.statuses(), ["accepted"] * 3)

    def test_one_task_alone_never_starts_the_joint_check(self):
        self.request()
        out, ran = self.finish("T-A")
        self.assertIn("REQUEST PENDING", out)
        self.assertEqual(sorted(ran), ["lint", "own-a"])

    # No claim may be published before the joint check passes

    def test_joint_failure_accepts_no_task(self):
        self.request()
        self.flag("whole.fail")
        out, ran = self.finish(ok=False)
        self.assertEqual(ran.count("whole"), 1)
        self.assertNotIn("accepted", self.statuses())
        self.unclaimed(out)

    @unittest.skipUnless(os.name == "posix", "uses process signals")
    def test_a_crash_during_the_joint_check_leaves_no_claim(self):
        self.request()
        self.flag("whole.hang")
        pid = self.side / "whole.pid"
        p = subprocess.Popen([sys.executable, str(self.g.tool), "finish", *IDS], cwd=self.g.root,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            end = time.monotonic() + 30
            while not pid.exists():
                self.assertTrue(p.poll() is None and time.monotonic() < end, "the joint check never started")
                time.sleep(.02)
        finally:
            p.kill()
            out = p.communicate(timeout=30)[0]
            if pid.exists():  # Checks have their own session and survive the engine.
                os.killpg(int(pid.read_text()), signal.SIGKILL)
        self.assertNotIn("accepted", self.statuses())
        self.unclaimed(out)
        self.flag("whole.hang", False)
        self.assertIn("REQUEST VERIFIED", self.finish()[0])

    def test_earlier_approval_does_not_survive_a_later_task_failure(self):
        self.request(review=True)
        self.finish(ok=False)
        self.approve("Bob")
        self.assertIn("REQUEST VERIFIED", self.finish()[0])
        self.flag("own-c.fail")
        out, _ = self.finish(ok=False)
        self.unclaimed(out)
        self.flag("own-c.fail", False)
        out, _ = self.finish(ok=False)
        self.assertIn("review result", out)
        self.unclaimed(out)

    # Dependencies

    def dependent(self):
        self.request(depends={"T-C": ["T-A"]})
        self.finish("T-A")
        self.g.cli("start", "T-C")
        self.g.put("src/c.py", "value=1")

    def test_dependent_tasks_finish_after_their_prerequisite(self):
        self.dependent()
        out, ran = self.finish("T-C", "T-B", "T-A")
        self.assertIn("REQUEST VERIFIED", out)
        self.assertLess(ran.index("own-a"), ran.index("own-c"))
        self.assertEqual(sorted(ran), sorted([*OWN, "lint", "whole"]))

    def test_failed_prerequisite_skips_its_dependent_but_not_independent_work(self):
        self.dependent()
        self.flag("own-a.fail")
        out, ran = self.finish(ok=False)
        self.assertEqual([ran.count(n) for n in OWN], [1, 1, 0], ran)
        self.assertNotIn("whole", ran)
        self.unclaimed(out)


if __name__ == "__main__":
    unittest.main()
