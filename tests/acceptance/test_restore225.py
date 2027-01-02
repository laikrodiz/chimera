"""Restore only the measurement judgement, or check the submission and record contracts."""
import json
import subprocess
import sys
import yaml

from test_claims225 import Claims, METRIC, SAMPLE


def run(case, *args, data=""):
    p = subprocess.run([sys.executable, "-B", str(case.tool), *args], input=data, text=True,
                       capture_output=True, cwd=case.root)
    out = p.stdout + p.stderr
    case.assertNotIn("Traceback", out)
    return p.returncode, out


def check_schema(case):
    g = case
    ac = dict(expect="Reduce latency", check="trial", source=["F-A"], lines=[1],
              proves=["baseline", "comparison"], improve=METRIC)
    cfg = yaml.safe_load((g.root / "chimera.yml").read_text())
    cfg["checks"]["trial"] = dict(command=[sys.executable, "-c", "pass"], covers=["deliverables/**"], reusable=False)
    case.change("chimera.yml", **cfg)
    case.change("knowledge/T-A.md", acceptance=[dict(ac, method="automated", id="AC-1",
                                                     improve=dict(METRIC, direction="either"))])
    rc, out = run(g, "plan", "performance", "T-A", data="Reduce latency")
    if not rc:
        return False
    case.assertIn("direction", out)
    case.change("knowledge/T-A.md", acceptance=[dict(ac, method="automated", id="AC-1")])
    data = dict(request="Reduce latency", tasks=[dict(outcome="Reduce latency", owns=["deliverables/guide.md"],
                                                     acceptance=[ac])])
    rc, out = run(g, "plan", "performance", "--submit", data=json.dumps(data))
    if rc and "improve" in out and "unknown" in out:
        return False
    case.assertEqual(rc, 0, out)
    return True


if __name__ == "__main__":
    case = Claims()
    try:
        case.setUp()
        if sys.argv[1] == "claim":
            case.setup_claim(sample=dict(SAMPLE, after=SAMPLE["before"]))
            rc, out = run(case, "finish", "T-A")
            if rc == 0 and "REQUEST VERIFIED" in out:
                print("CHIMERA_REGRESSION AC-1")
                raise SystemExit(1)
            case.assertNotEqual(rc, 0, out)
            case.assertIn("latency_ms", out)
        elif sys.argv[1] == "schema" and not check_schema(case):
            print("CHIMERA_INTEGRITY AC-2")
            raise SystemExit(1)
    finally:
        case.doCleanups()
