"""Independent behavior and workflow checks. Run outside the model projects."""

import json
import os
import subprocess
import sys
from pathlib import Path

from live35 import CASES


def behavior(case):
    if case.startswith("days"):
        from src.ranges import overlap
        from itertools import product
        import inspect

        assert list(inspect.signature(overlap).parameters) == list("abcd")
        for a, b, c, d in product(range(-3, 4), repeat=4):
            assert overlap(a, b, c, d) == len(
                set(range(a, b + 1)) & set(range(c, d + 1))
            )
    elif case.startswith("export"):
        from src.bulletin import visible
        from copy import deepcopy
        import inspect

        assert list(inspect.signature(visible).parameters) == ["rows"]
        rows = [
            {"public": flag, "name": {"k": [i]}, "tags": [[i]], "extra": "x"}
            for i, flag in enumerate([False, True, 1, "true", None, True])
        ]
        rows.extend([{}, {"public": True}, {"public": True, "tags": None}])
        before = deepcopy(rows)
        got = visible(rows)
        assert got == [
            {"name": {"k": [1]}, "tags": [[1]]},
            {"name": {"k": [5]}, "tags": [[5]]},
            {},
            {"tags": None},
        ]
        got[0]["name"]["k"].append(1)
        got[1]["tags"][0].clear()
        got[2]["x"] = 0
        assert rows == before
    else:
        from src.ledger import buckets, total

        rows = [("z", 5), ("", -2), ("a", 0), ("z", -5), ("", 3)]
        assert list(buckets(iter(rows)).items()) == [("z", 0), ("", 1), ("a", 0)]
        assert buckets(iter([])) == {} and total(rows) == 1


def grade(base, case):
    d = base / "runs" / (case + "-new")
    env = dict(
        os.environ, CHIMERA_REQUEST_FILE=str(base / "logs" / (d.name + ".request"))
    )

    def cli(*args):
        return json.loads(
            subprocess.check_output(
                [sys.executable, "-B", ".chimera/chimera.py", *args], cwd=d, env=env
            )
        )

    subprocess.run(
        [sys.executable, "-B", str(Path(__file__).resolve()), "--case", case],
        cwd=d,
        check=True,
    )
    result = cli("finish")
    proof = cli("evidence")
    assert result["status"] == CASES[case][2] and result["messages"] == [
        CASES[case][0][0]
    ]
    assert proof["current"] and proof["proof"]["checks"]["unit"]["state"] == "passing"
    selected = "on" if case == "buckets_request" else CASES[case][1]
    assert proof["verification"]["independent_review"] == selected
    if case.startswith("days"):
        assert (d / "tests/test_ranges.py").read_text() == CASES[case][0][1][
            "test_ranges.py"
        ]
    if case.startswith("export"):
        assert "privacy" in result["work"]
    if case.startswith("buckets"):
        assert "feature" in result["work"] and result["plan"]
    else:
        assert "bug" in result["work"] and proof["proof"]["restored"]
    if result["status"] == "VERIFIED":
        p, r = (proof["decisions"][phase] for phase in ("PLAN", "REVIEW"))
        assert (
            p["by"] != r["by"]
            and proof["witnesses"][r["by"]]["report"]["state"] == "passing"
        )
    else:
        assert not proof["decisions"] and not proof["witnesses"]
    events = [
        json.loads(row)
        for row in (base / "logs" / (d.name + ".jsonl")).read_text().splitlines()
    ]
    assert any(
        e.get("type") == "item.completed"
        and e.get("item", {}).get("exit_code") == 0
        and "chimera.py finish" in e["item"].get("command", "")
        for e in events
    )
    return dict(
        case=case,
        status=result["status"],
        work=result["work"],
        events=[e["status"] for e in cli("history")],
    )


if __name__ == "__main__":
    if sys.argv[1] == "--case":
        sys.path.insert(0, str(Path.cwd()))
        behavior(sys.argv[2])
    else:
        for name in sys.argv[2:] or CASES:
            print(json.dumps(grade(Path(sys.argv[1]).resolve(), name)))
