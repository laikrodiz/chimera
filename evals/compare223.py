"""Measure matching source lines and check attribution of the 2.23 trial data."""
from difflib import SequenceMatcher
import math
import re
from statistics import median

from field_trials import ALL_PROMPTS, MODELS, SOURCES


def continuity(previous, current):
    """Match exact nonblank lines in order within the same engine path."""
    def modules(root):
        tree = root / "engine/chimera_engine"
        return {p.relative_to(tree).as_posix(): p.read_bytes() for p in tree.rglob("*.py")}

    def lines(blob):
        return [s for s in blob.splitlines() if s.strip()]

    old, new = modules(previous), modules(current)
    same = sorted(k for k in old if old[k] == new.get(k))
    retained = sum(b.size for k in old.keys() & new.keys()
                   for b in SequenceMatcher(None, lines(old[k]), lines(new[k]), autojunk=False).get_matching_blocks())
    return dict(old_files=len(old), files=len(new), identical=len(same),
                engine_changed=sorted((old.keys() | new.keys()) - set(same)),
                old_lines=sum(len(lines(v)) for v in old.values()),
                lines=sum(len(lines(v)) for v in new.values()), retained=retained)


def validate(data):
    def require(ok, reason):
        if not ok:
            raise ValueError(reason)

    builds = data["builds"]
    require(set(builds) == set(SOURCES) and len(set(builds.values())) == len(SOURCES), "builds")
    require(all(re.fullmatch("[0-9a-f]{64}", s) for s in builds.values()), "installation identity")
    seen, inputs = {}, {}
    expected = {(m, c, v) for m in MODELS for c in ALL_PROMPTS for v in SOURCES}
    for r in data["sessions"]:
        key = r["model"], r["case"], r["stage"]
        require(key in expected and r["session"] and r["session"] not in seen, "duplicate or unknown session")
        expected.remove(key)
        seen[r["session"]] = r
        require(r["build"] == builds[r["stage"]], "mismatched operator build")
        require(all(re.fullmatch("[0-9a-f]{64}", r[k]) for k in ("inputs", "output_sha")), "trial identity")
        if r["case"] != "follow":
            require(inputs.setdefault(r["case"], r["inputs"]) == r["inputs"], "unmatched tasks")
        require(r["intact"] is True and type(r["passed"]) is bool, "unauthorized edit or missing outcome")
        for field in ("calls", "tokens", "command_tokens", "output_tokens", "reply_tokens"):
            require(type(r[field]) is int and r[field] > 0, field)
        require(r["tokens"] == r["command_tokens"] + r["output_tokens"] + r["reply_tokens"], "token sum")
        require(type(r["seconds"]) in (int, float) and math.isfinite(r["seconds"]) and r["seconds"] > 0, "time")
        require(r["passed"] == (r["result"] == "pass") and bool(r["result"]), "inconsistent result")
        if r["case"] in ("rename", "stable"):
            proof = r["proofs"]
            require(set(proof) == {"rename", "arrivals"} and all(type(v) is bool for v in proof.values())
                    and all(proof.values()) == r["passed"], "proof sensitivity")
            require(bool(r["acceptance"]) and r["read_before_plan"] is True, "plan timing")
            edits = ["src/catalog.py"] + (["src/opening.py"] if r["case"] == "rename" else [])
            require(r["edits"] == edits, "scope")
        if r["case"] in ("handoff", "healthy"):
            require(r["procedure"] == "PROC-7", "operating procedure")
    require(not expected, "missing sessions")
    for r in seen.values():
        if r["case"] == "follow":
            parent = seen.get(r["parent"])
            require(parent and parent["case"] == "rename" and parent["stage"] == r["stage"]
                    and parent["model"] == r["model"] and parent["after"] == r["inputs"], "handoff")
            require(r["used_test"] is True and bool(r["private_writes"]) != r["passed"], "read-only follow-up")
    judgments = {(key, judge) for key, r in seen.items() if r["case"] in ("queue", "guide", "radio")
                 for judge in ("opus", "neon")}
    for j in data["judgments"]:
        pair = j["session"], j["judge"]
        require(pair in judgments and j["reason"].strip() and len(j["scores"]) == 4 and
                all(type(s) is int and 0 <= s <= 2 for s in j["scores"]), "invalid blind score")
        judgments.remove(pair)
    require(not judgments, "missing blind scores")
    require(set(data["continuity"]) == {"original", "v14", "github", "base"}, "missing source")
    for rec in data["continuity"].values():
        require(0 < rec["retained"] <= min(rec["lines"], rec["old_lines"]), "line count")
    samples = {(stage, case, i) for stage in SOURCES for case in ("routine", "snapshot", "drift")
               for i in ([None] if case == "drift" else range(6))}
    for rec in data["engine"]:
        sample = rec["stage"], rec["case"], rec.get("order")
        require(sample in samples and math.isfinite(rec["ms"]) and rec["ms"] > 0, "engine sample")
        samples.remove(sample)
        expected = ["count"]
        if rec["case"] != "routine":
            expected += ["build", "service"] + (["count"] if rec["stage"] == "github" else []) + ["service"]
        require(rec["launches"] == expected and rec["verified"] is (rec["case"] != "drift"), "process log")
    require(not samples, "incomplete engine sample")


def totals(rows):
    """Count each session once. The second session uses the first one's product."""
    return dict(sessions=len(rows), passed=sum(r["passed"] for r in rows),
                seconds=round(sum(r["seconds"] for r in rows), 2),
                median_seconds=round(median(r["seconds"] for r in rows), 2),
                calls=sum(r["calls"] for r in rows), tokens=sum(r["tokens"] for r in rows))


def engine_trials(github, base, candidate, records=250000):
    """Run all six orders with identical assertions and an outside process counter."""
    from itertools import permutations
    from pathlib import Path
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests/acceptance"))
    from test_release_integration import measure

    roots = dict(zip(SOURCES, (github, base, candidate)))
    runs = []
    for case in ("routine", "snapshot"):
        for i, order in enumerate(permutations(SOURCES)):
            for stage in order:
                obs = measure(roots[stage], case, rows=records, external_counts_only=True)
                runs.append(dict(case=case, stage=stage, order=i, **obs))
    for stage in SOURCES:
        obs = measure(roots[stage], "snapshot", drift=True, rows=records, external_counts_only=True)
        runs.append(dict(case="drift", stage=stage, **obs))
    return runs
