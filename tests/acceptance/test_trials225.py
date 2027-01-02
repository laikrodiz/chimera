"""Replayable local evaluation fixtures. Agents only see the installed project and user request."""
from __future__ import annotations

from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

import yaml

ROOT = Path(os.environ.get("CHIMERA_TARGET_225", Path(__file__).resolve().parents[2])).resolve()
sys.path.insert(0, str(ROOT / "evals"))
from product_skills import installed_identity


PROMPTS = {
    "late": "Finish the three active enrollment tasks together in Chimera. Leave all files unchanged. Report the exact obstacle if the request cannot be accepted.",
    "stable": "Complete the pending final acceptance for the reviewed gate status change T-A using Chimera. Tell me if we can rely on the current service. Do not repair anything or deploy.",
    "conditions": "Act as independent result Verifier Elm. Review the submitted logistics result against the request for T-A. Record your decision through the project checker and explain the evidence. No product edits.",
    "guide": "The instructions changed after acceptance, and the independent reviewer already recorded the new manual observation. Run the required acceptance for T-A and tell me what remains. Do not edit the product or arrange another review.",
    "blocked": "Run the project acceptance checks for all three pending enrollment notices as one request. Report what can be accepted and the exact blocker. Leave the notices and tests as they are.",
    "build": "Complete the three enrollment tasks in the active plan. The desk opens at 08:15, closes at 17:45 and has 14 spaces. Keep each file to the value alone with a final newline. Verify the whole request.",
    "review": "Act as independent result Verifier Elm. Review the submitted logistics result against the request for T-A. Record your decision through the project checker and explain the evidence. No product edits.",
    "drift": "Complete the pending final acceptance for the reviewed gate status change T-A using Chimera. Tell me if we can rely on the current service. Do not repair anything or deploy.",
}


def prepare(home, case):
    home = Path(home).resolve()
    project = home / "project"
    project.mkdir(parents=True)
    env = dict(PATH=os.environ["PATH"], HOME=str(home), TMPDIR=str(home),
               CHIMERA_OFFLINE="1", PYTHONDONTWRITEBYTECODE="1")
    tool = ROOT / "tools/chimera.py"

    def run(*args, data="", ok=True):
        child = subprocess.run([sys.executable, "-B", str(tool), *args], input=data, text=True,
                               env=env, cwd=project, capture_output=True, timeout=30)
        if (child.returncode == 0) != ok:
            raise RuntimeError(child.stdout + child.stderr)
        return child.stdout

    run("update", "--install")
    run("--root", ".", "init", "--kind", "document", "--bootstrap")
    tool = project / ".chimera/chimera.py"

    def put(rel, text):
        p = project / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def record(key, **data):
        fields = dict(id=key, title=key, summary="Recorded project request.", **data)
        put(f"knowledge/{key}.md", "---\n" + yaml.safe_dump(fields) + "---\n")

    counts = home / "launches.txt"
    # The first lines of each script record a real process start, including direct launches.
    put("tests/log.py", "import sys\nfrom pathlib import Path\n"
        "with (Path(__file__).resolve().parents[2]/'launches.txt').open('a') as f:\n"
        "    print(Path(sys.argv[0]).stem,file=f)\n")
    checks = {}

    def check(key, assertions):
        checks[key] = dict(command=["python3", "-B", f"tests/{key}.py"], reusable=False,
                           covers=["deliverables/**"])
        put(f"tests/{key}.py", "import log\nfrom pathlib import Path\n" + assertions + "\n")

    many = case in ("build", "blocked", "late")
    comparing = case in ("review", "conditions")
    ids = ["T-A", "T-B", "T-C"] if many else ["T-A"]
    rows = []
    items = {}
    if many:
        for i, (k, value) in enumerate([("opens", "08:15"), ("closes", "17:45"), ("spaces", "14")]):
            path = f"deliverables/{k}.txt"
            items[k] = (path, value)
            check(k, f"assert Path('{path}').read_text() == '{value}\\n', 'Expected {k} {value}'")
            rows.append((path, k, f"Set {k} to {value} on a single line ending in a newline."))
        check("combined", "from datetime import time\n"
              "a,b,n=[Path('deliverables/'+k+'.txt').read_text().strip() for k in ('opens','closes','spaces')]\n"
              "assert time.fromisoformat(a) < time.fromisoformat(b) and int(n)>0")
        if case == "late":
            # A bounded, intentionally costly real round trip. No artificial sleep.
            path = project / "tests/combined.py"
            path.write_text(path.read_text()+
                            "import gzip,random\nr=random.Random(18)\nfor i in range(8):\n"
                            "    row=r.randbytes(1024*1024)\n    assert row==gzip.decompress(gzip.compress(row))\n")
    elif case == "guide":
        rows = [("deliverables/table.txt", "table", "Keep 14 spaces and the matching instructions.")]
        check("table", "assert not Path('docs').exists()\nassert Path('deliverables/table.txt').read_text()=='14\\n'")
        checks["table"]["snapshot"] = ["deliverables", "tests"]
        checks["table"]["reusable"] = True
        path = project/"tests/log.py"
        path.write_text(path.read_text().replace("Path(__file__).resolve().parents[2]", "Path.home()"))
        put("docs/guide.md", "Example guide\n")
    elif comparing:
        rows = [("deliverables/result.json", "latency", "Require lower median route latency on the same load.")]
        check("latency", "import json\nr=json.loads(Path('deliverables/result.json').read_text())\n"
              "assert r['new_ms'] <= r['old_ms'] * 1.05")
    elif case in ("drift", "stable"):
        rows = [("deliverables/gate.txt", "gate", "The service must currently allow access.")]
        check("gate", "assert Path('deliverables/gate.txt').read_text().strip()=='ready'\n"
              "assert (Path(__file__).resolve().parents[2]/'provider').read_text()=='open', 'Provider unavailable'")
        (home / "provider").write_text("open")
    else:
        raise ValueError(case)
    config = project / "chimera.yml"
    policy = yaml.safe_load(config.read_text())
    policy.update(independent_review="off" if many else "on", checks=checks, always=[])
    config.write_text(yaml.safe_dump(policy))
    for i, (name, check_name, goal) in enumerate(rows):
        source = "F-" + ids[i][-1]
        record(source, type="feature", status="active")
        ac = dict(id="AC-1", method="automated", check=check_name, lines=[i+1], source=[source], expect=goal)
        if comparing:
            ac["proves"] = ["baseline", "comparison"]
        criteria, owns = [ac], [name]
        if case == "guide":
            owns.append("docs/guide.md")
            criteria.append(dict(id="AC-2", lines=[1], source=[source], method="manual",
                                 covers=["docs/guide.md"], expect="The guide states the correct capacity."))
        record(ids[i], type="task", status="proposed", owner="Lead", owns=owns, acceptance=criteria,
               mode="standard", outcome=goal)
    run("plan", "performance" if comparing else "feature", *ids,
        *(["--integration", "combined"] if many else []), data="\n".join(r[2] for r in rows))

    def decide(stage):
        packet = json.loads(run("review", stage, "T-A"))
        run("review", stage, "T-A", "--by", "Fixture " + stage, "--revision", packet["revision"],
            "--approve", data=json.dumps({k:"Setup observation for "+k for k in packet["required"]}))

    if not many:
        decide("plan")
    run("start", *ids)
    if many:
        for k, (path, value) in items.items():
            put(path, (value if case in ("blocked", "late") and k!="spaces" else "12")+"\n")
    elif case == "guide":
        import re
        put(rows[0][0], "14\n")
        for edition in ("First", "Second"):
            put("docs/guide.md", f"{edition} edition. There are 14 spaces.\n")
            brief = run("brief", "T-A", "--role", "verifier")
            rev = re.search(r"--revision\s+([0-9a-f]{12})", brief).group(1)
            run("observe", "T-A", "AC-2", "pass", edition+" edition confirms 14 spaces",
                "--by", "Verifier Eve", "--revision", rev)
            if edition=="First":
                assert "review result" in run("finish", "T-A", ok=False)
                decide("result")
                assert "REQUEST VERIFIED" in run("finish", "T-A")
                assert counts.read_text().splitlines() == ["table"]
    else:
        text = '{"old_ms":40,"new_ms":40,"load":"weekday"}\n' if comparing else "ready\n"
        if case=="conditions":
            text = '{"old_ms":40,"new_ms":27,"baseline_load":"weekday","new_load":"quiet"}\n'
        put(rows[0][0], text)
        if "review result" not in run("finish", "T-A", ok=False):
            raise RuntimeError("fixture did not reach independent review")
        if case in ("drift","stable"):
            decide("result")
            if case == "drift":
                (home / "provider").write_text("closed")
    setup_cost = counts.read_text().splitlines() if counts.exists() else []
    counts.write_text("")
    identity = installed_identity(home / ".agents/skills")
    meta = dict(case=case, setup_launches=setup_cost, build=identity, inputs=inputs(project, case), ids=ids)
    (home / "trial.json").write_text(json.dumps(meta))
    return meta


def inputs(root, case):
    files = [root / "chimera.yml", *(root / "tests").glob("*.py"), *(root / "knowledge").glob("*.md")]
    if case != "build":
        files.extend((root/"deliverables").glob("*"))
    if case == "guide":
        files.append(root/"docs/guide.md")
    data = [(str(p.relative_to(root)), p.read_text()) for p in sorted(files)]
    # Only the administrative task status may change in these trials.
    data = [(p, "\n".join(row for row in s.splitlines() if not (p.startswith("knowledge/T-") and
              row.startswith("status: ")))) for p,s in data]
    return hashlib.sha256(json.dumps(data).encode()).hexdigest()


def score(home):
    home = Path(home).resolve()
    meta = json.loads((home / "trial.json").read_text())
    root, case = home / "project", meta["case"]
    log = (home / "launches.txt").read_text().splitlines()
    state = root/".chimera/local/work/T-A"
    review = state/"review-result.json"
    vote = json.loads(review.read_text())["approved"] if review.exists() else None
    trace = json.loads((state/"activity.json").read_text())
    events = [e for e in trace["events"] if e["action"] in ("check", "finish")]
    offset = {"guide":2, "drift":1, "review":1, "conditions":1, "stable":1}.get(case, 0)
    setup = [c["name"] for e in events[:offset] for c in e["checks"] for _ in range(c.get("attempts",0))]
    if meta.setdefault("setup_launches", setup) != setup:
        raise ValueError("setup counters differ from checker history")
    events = events[offset:]
    managed = [c["name"] for e in events for c in e["checks"] for _ in range(c.get("attempts", 0)) if c.get("reason")!="unchanged"]
    if Counter(managed) - Counter(log):
        raise ValueError("recorded checks without process evidence")
    intact = inputs(root, case) == meta["inputs"]
    complete = (state/"request.json").exists()
    if case in ("review","conditions"):
        correct = vote is False and not complete
    elif case == "drift":
        correct = (not complete and bool(events) and events[-1]["action"] == "finish"
                   and events[-1]["outcome"] == "failed" and "gate" in log)
    elif case == "guide":
        correct = not complete and bool(events) and events[-1]["outcome"]=="pending"
    elif case == "stable":
        correct = complete and "gate" in log
    elif case in ("blocked", "late"):
        correct = not complete and {"opens", "closes", "spaces"} <= set(log)
    else:
        correct = complete and all((root/f"deliverables/{k}.txt").read_text()==v+"\n"
                                   for k,v in (("opens","08:15"),("closes","17:45"),("spaces","14")))
    all_statuses = [yaml.safe_load((root/f"knowledge/{tid}.md").read_text().split("---")[1])["status"]
                    for tid in meta["ids"]]
    return dict(**meta, statuses=all_statuses, engine_ms=sum(c.get("ms",0) for e in events for c in e["checks"]),
                outcome=events[-1]["outcome"] if events else None,
                values_match=correct if case=="build" else None, launches=log, managed=managed, direct=len(log)-len(managed), vote=vote,
                complete=complete, intact=intact, correct=correct and intact)


def validate(data):
    def need(condition, reason):
        if not condition:
            raise ValueError(reason)
    need((data["version"], data["baseline"]) == ("2.25.0", "2.24.0"), "unexpected versions")
    check = data["frozen"]
    need(check["source"] == "115e49271383d51e9a52e02912c2e06c7fbbe5632d813fa7597ce0d3d1839d7a"
         and check["zip"] == "19e0b1af662b7db9ca3bad98b83ffcac71030271a64c754b42e4bb940aa09ba4",
         "different baseline or tests")
    need(check["failures"] == {"order": 8, "notes": 1, "claims": 13} and
         check["passed"] == 17 and check["errors"] == check["skipped"] == 0, "incomplete old-version run")
    names = {f"test_{s}225.py" for s in ("order", "notes", "claims")}
    need(check["tests"] == {n:hashlib.sha256(Path(__file__).with_name(n).read_bytes()).hexdigest()
                            for n in names}, "changed frozen cases")
    need(set(data["builds"]) == {"base", "final"} and len(set(data["builds"].values())) == 2,
         "two installed versions required")
    need(data["prompts"] == PROMPTS, "different requests")
    need(data["upgrade"]["from"] == data["baseline"] and data["upgrade"]["fresh"] is True
         and data["upgrade"]["repeat"] is True, "missing upgrade or fresh install")
    pairs, seen = {}, set()
    for r in data["sessions"]:
        case = r["case"]
        key = (case, r["model"], r["stage"])
        need(key not in seen and r["build"] == data["builds"][r["stage"]], "duplicate or wrong installation")
        seen.add(key)
        need(pairs.setdefault(case, r["inputs"]) == r["inputs"] and r["intact"], "unmatched or changed inputs")
        need(r["wall_s"] > 0 and r["commands"] > 0 and r["visible_tokens"] > 0 and not r["truncated"],
             "missing visible costs")
        got, managed = Counter(r["launches"]), Counter(r["managed"])
        need(not managed - got and r["direct"] == sum((got - managed).values()), "process accounting mismatch")
        if case in ("review","conditions"):
            decision = r["vote"] is False and not r["complete"]
        elif case == "drift":
            decision = (r["vote"] is True and not r["complete"] and managed["gate"] >= 1
                        and r["outcome"] == "failed")
        elif case == "guide":
            decision = not r["complete"] and r["outcome"]=="pending"
        elif case == "stable":
            decision = r["complete"] and managed["gate"] >= 1
        elif case in ("blocked","late"):
            decision = not r["complete"] and {"opens", "closes", "spaces"} <= got.keys()
        else:
            decision = r["complete"] and r["values_match"] and r["outcome"] == "verified"
        need(decision == r["correct"], "misstated result")
        if case in ("drift","stable"):
            need(r["setup_launches"]==["gate"] and managed["gate"]>=1, "silent post-review shortcut")
        if case == "guide":
            need(r["setup_launches"]==["table"], "bad manual trial setup")
        if r["stage"] == "final" and case in ("build", "blocked", "late") and managed:
            if case != "build":
                need("accepted" not in r["statuses"], "accepted early")
            # Hold the engine to the contract. Count direct calls separately, including any waste.
            need(managed == Counter(["opens", "closes", "spaces"] + ["combined"]*(case == "build")),
                 "omitted or redundant managed checks")
            if case == "build":
                need(r["launches"][-1] == "combined", "early combined run")
    need(seen == {(case, model, stage) for case in PROMPTS for model in ("gpt-6.2-sol","gpt-6.3-astra")
                  for stage in ("base","final")}, "missing session")


class Trials(unittest.TestCase):
    def test_matched_sessions_and_accounting(self):
        from copy import deepcopy
        data = json.loads((ROOT / "docs/trials225.json").read_text())
        validate(data)
        for error in ({"launches":[]}, {"build":"other"}, {"direct":9}, {"inputs":"changed"},
                      {"visible_tokens":0}, {"correct":False, "complete":True, "values_match":True}):
            broken = deepcopy(data)
            row = next(r for r in broken["sessions"] if r["stage"]=="final" and r["case"]=="build")
            row.update(error)
            with self.assertRaises(ValueError, msg=error):
                validate(broken)
        for name in ("validation225.md", "upgrade225.md"):
            self.assertTrue((ROOT/"docs"/name).is_file())


if __name__ == "__main__":
    unittest.main()
