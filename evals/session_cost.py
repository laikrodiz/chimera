"""Compare complete, matched operator sessions without running an agent or reading its messages.

Feed JSON rows on stdin. Each (model, case) has controls A1, A2 and candidate
C1 and C2. Give repeats different case names when measuring more pairs.
IDs identify input, build and fresh session. The caller must score actual work.
"""
import json
import math
from statistics import median
import sys


def compare(rows):
    groups, sessions, builds, inputs, arms = {}, set(), {}, {}, set()
    if not isinstance(rows, list) or not rows:
        raise ValueError("Expected session rows")
    for row in rows:
        fields = ("session", "arm", "build", "model", "case", "inputs")
        if not isinstance(row, dict) or not all(isinstance(row.get(k), str) and row[k].strip() for k in fields):
            raise ValueError("Missing or invalid identity")
        model, case, arm = row["model"], row["case"], row["arm"]
        group = groups.setdefault(model, {}).setdefault(case, {})
        seconds = row.get("seconds")
        if (type(seconds) not in (int, float) or not math.isfinite(seconds) or seconds <= 0
                or type(row.get("turns")) is not int or row["turns"] < 1 or type(row.get("passed")) is not bool):
            raise ValueError("Invalid time, tool groups or verdict")
        if arm not in {"A1", "A2", "C1", "C2"} or arm in group or row["session"] in sessions:
            raise ValueError("Unexpected arm, duplicate trial or repeated session")
        if (inputs.setdefault(case, row["inputs"]) != row["inputs"]
                or builds.setdefault(arm[0], row["build"]) != row["build"]):
            raise ValueError("Different inputs or inconsistent builds")
        sessions.add(row["session"])
        arms.add(arm)
        group[arm] = row

    if arms != {"A1", "A2", "C1", "C2"} or len(set(builds.values())) != 2:
        raise ValueError("Repeat both the baseline and a different candidate")
    results = {}
    for model, cases in groups.items():
        savings, variation, turns = [], [], []
        failures = 0
        if cases.keys() != inputs.keys():
            raise ValueError("Models must attempt the same cases")
        for group in cases.values():
            if group.keys() != arms:
                raise ValueError("Missing matched trial")
            a, b = group["A1"], group["A2"]
            variation.append(100 * abs(a["seconds"] - b["seconds"]) / min(a["seconds"], b["seconds"]))
            failures += sum(not r["passed"] for r in group.values())
            for key, candidate in group.items():
                if key.startswith("C"):
                    control = group["A" + key[1]]
                    if control["passed"] and candidate["passed"]:
                        savings.append(100 * (control["seconds"] - candidate["seconds"]) / control["seconds"])
                        turns.append(control["turns"] - candidate["turns"])
        noise = median(variation)
        gain = median(savings) if savings else None
        fewer = median(turns) if turns else None
        results[model] = dict(pairs=len(savings), failures=failures, gain_pct=gain,
                              variation_pct=noise, fewer_groups=fewer,
                              target=not failures and gain >= 15 and gain > noise and fewer >= 1)
    return results


if __name__ == "__main__":
    print(json.dumps(compare(json.load(sys.stdin)), indent=2, allow_nan=False))
