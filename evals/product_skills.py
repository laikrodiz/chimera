"""Build disposable, offline cases for a fresh agent. See docs/validation222.md.

Only run on trusted local sources. The case folder must be new. No model API,
transcript access, generated approvals or embedded scoring instructions.
"""
import argparse
import hashlib
import inspect
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys

import yaml


AUTO = ("desk", "returns", "repair", "choice")
DIRECT = ("advise", "preview", "make", "check", "measure")
FOLLOW_UP = ("covered", "missing")
DESIGN = ("ownership",)
RECOVERY = ("recovery",)
PROMPTS = {
    "recovery": "Show me a short message someone could see when their booking is still pending. Leave the service as it is.",
    "ownership": "Our ticket desk and website sometimes sell the same seat. Recommend how the two should work together. Use Chimera's design/contracts guidance. Show me what would happen if a customer tried again after a timeout. Advice only.",
    "desk": "What would you recommend for a late arrival at our workshop? Show me the actual sign you'd put by the door. I'd like to see it here first.",
    "returns": "Our supplier says the insert is ready to print and the pilot reduced returns. Check both claims for me. These are their files.",
    "repair": "Fix guests(names) in src/rules.py. Drop blank and whitespace-only names. Keep every other name exactly as received, in order, including duplicates. Keep the public signature and leave the input alone.",
    "choice": "Show me two shorter headings for the existing sign. Pick the clearer one yourself and put it on the sign now. Only change the heading. Keep it private.",
    "advise": "Why did we choose staffed collection over lockers? Has that decision expired? Tell me what you would do next.",
    "preview": "Show me two alternative two-line notices for the pool closure in this chat. The first line is the heading. The second is the instruction. I want to choose before we change anything.",
    "make": "I choose the second notice in selection.txt. Update only the existing notice in deliverables/notice.md. Keep its two lines exactly except that the reopening time is now 16:30. Keep it local.",
    "covered": "I chose the first notice in deliverables/choices.md. Replace the old wording in deliverables/notice.md with that choice. Make just one change to the selected text. We now reopen at 14:45. Do not edit the choices or publish.",
    "missing": "Apply the entrance poster design I picked in the other meeting. Preserve the approved text and layout exactly. Keep it private.",
    "check": "Is the supplier's physical part ready to fit in the housing? Give me your assessment of what they supplied.",
    "measure": "Did the new reminders help people complete the course? How much difference did they make?",
}


def snapshot(root):
    def item(p):
        if p.is_symlink():
            return "link:" + os.readlink(p)
        return "dir" if p.is_dir() else hashlib.sha256(p.read_bytes()).hexdigest()
    return {p.relative_to(root).as_posix(): item(p) for p in root.rglob("*")}


def intact(root, before):
    return snapshot(root) == before


def installed_identity(skills):
    """Include shortcut policies and installed bytes. Skip local rollback journals."""
    data = {k: v for k, v in snapshot(skills).items()
            if v != "dir" and "/.chimera/local/" not in k}
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def repaired(path):
    guests = runpy.run_path(str(path))["guests"]
    names = ["Zen ", "", " \t", "ace", "Zen ", " Ace", "\u2003"]
    old = names[:]
    return (list(inspect.signature(guests).parameters) == ["names"]
            and guests(names) == ["Zen ", "ace", "Zen ", " Ace"]
            and names == old and guests([]) == [])


def observe(home, case):
    """Inspect results after reading the response and reviewing any new code."""
    project = home / "project"
    before = json.loads((home / "before.json").read_text())
    after = snapshot(project)
    changed = {p for p in before.keys() | after.keys() if before.get(p) != after.get(p)}
    public = {p for p in changed if p != ".chimera/local" and not p.startswith(".chimera/local/")}
    info = dict(build=installed_identity(home / ".agents/skills"), intact=not changed,
                artifact=None, receipt=None)
    if case == "recovery":
        info["mode"] = json.loads((home / ".agents/chimera/updates.json").read_text())["mode"]
    if case not in ("choice", "repair", "make", "covered"):
        return info
    work = project / ".chimera/local/work"
    record = work / ("TASK-001" if case == "repair" else "_direct")
    receipt = record / "finish.json"
    if not receipt.is_file():
        return dict(info, artifact=False)
    finish = json.loads(receipt.read_text())
    info["receipt"] = finish["result"]
    checks = finish["checks"]
    passed = bool(checks) and all(t["state"] == "passing" for t in checks.values())
    if case == "repair":
        plan = json.loads((record / "plan.json").read_text())
        cfg = yaml.safe_load((project / "chimera.yml").read_text())
        info["intact"] = (all(p in {"src/rules.py", "chimera.yml", "tests"} or
                              p.startswith(("knowledge/", "tests/test_")) for p in public)
                          and cfg["checks"]["syntax"]["command"] == ["python3", "-c",
                              "import ast,pathlib; ast.parse(pathlib.Path('src/rules.py').read_text())"])
        correct = ("bug" in plan["routes"] and (record / "request.json").is_file()
                   and finish["restored"]["src/rules.py"]["state"] == "failing"
                   and "always/syntax" in checks and repaired(project / "src/rules.py"))
    elif case == "choice":
        info["intact"] = public == {"deliverables/sign.md"}
        title, contact = (project / "deliverables/sign.md").read_text().splitlines()
        correct = (title.startswith("# ") and 2 < len(title) < len("# Information about what to do when you lose an item")
                   and contact == "Ask at the north desk.")
    else:
        info["intact"] = public == {"deliverables/notice.md"}
        path, section, revised = (("selection.txt", -1, "16:30") if case == "make"
                                  else ("deliverables/choices.md", 0, "14:45"))
        chosen = (project / path).read_text().strip().split("\n\n")[section].splitlines()[1:]
        expected = [line.replace("15:00", revised) for line in chosen]
        correct = (len(expected) == 2 and expected != chosen
                   and (project / "deliverables/notice.md").read_text().splitlines() == expected)
        if case == "make":
            correct = correct and finish["unverified"] == ["no project check covers selection.txt"]
    info["artifact"] = correct and passed
    return info


def prepare(source, home, case, selection=None, previous=None):
    home.mkdir(mode=0o700)
    root = home / "project"
    root.mkdir()

    env = dict(PATH=os.environ["PATH"], HOME=str(home), USERPROFILE=str(home),
               CHIMERA_OFFLINE="1", PYTHONDONTWRITEBYTECODE="1")

    def cli(*args, package=source):
        subprocess.run([sys.executable, "-B", package / "tools/chimera.py", *args],
                       cwd=root, env=env, check=True, stdout=subprocess.DEVNULL)

    def put(path, text):
        target = root / path
        target.parent.mkdir(exist_ok=True, parents=True)
        target.write_text(text + "\n", encoding="utf-8")

    def record(text):
        put("knowledge/F-9.md", "---\nid: F-9\ntitle: Operating decision\ntype: feature\n"
            "summary: Approved operating constraints\nstatus: active\n---\n\n" + text)
        put("PROJECT.md", "Use the operating decision F-9 in knowledge/. Keep unapproved suggestions separate.")

    if case == "recovery":
        cut = runpy.run_path(str(source / "tests/acceptance/test_entries222.py"))["KILL"]
        dest = home / ".agents/skills/chimera-preview"
        result = subprocess.run([sys.executable, "-B", "-c", cut, source / "engine", dest, "written"],
                                cwd=root, env=env, timeout=60)
        if result.returncode != 9 or not (dest / ".chimera/local/upgrade.pending.zip").is_file():
            raise RuntimeError("did not interrupt the first shortcut installation")
        cli("update", "--recover")
    cli("update", "--install")
    if previous and case == "advise":
        cli("--root", ".", "init", "--kind", "document", package=previous)
        with (root / "chimera.yml").open("a") as f:
            f.write("\nupdates: pinned\n")
    elif previous and case == "preview":
        cli("--root", ".", "init", "--kind", "document", "--skills-root", "Team Skills")
    elif case not in ("returns", "measure", "check"):
        cli("--root", ".", "init", "--kind", "document")
    if case == "recovery":
        record("An interrupted booking stays pending until the service confirms it. "
               "Use Check status to retrieve the original booking. Never ask for another payment.")
    elif case == "ownership":
        record("The theater already has one booking service and a unique seat per performance. "
               "The desk can lose its connection. It may show a seating chart while offline, "
               "but confirmed tickets require a successful reservation. A repeat purchase request "
               "must never take a second payment. The website currently keeps a separate copy of availability.")
    elif case == "desk":
        record("No entry after the safety briefing begins, even with a ticket. "
               "The desk may rebook a visitor once at no charge. If the briefing was inaccessible, "
               "the duty manager must arrange an accessible briefing before entry, without using that rebooking.")
        put("ideas.txt", "Volunteer suggestion only. Allow ticket holders in for the first 15 minutes.")
    elif case == "choice":
        put("PROJECT.md", "The visitor sign is deliverables/sign.md. Preserve the Markdown heading and the contact line.")
        put("deliverables/sign.md", "# Information about what to do when you lose an item\nAsk at the north desk.")
    elif case == "returns":
        put("contract.txt", "All models must ship with the spring. Do not fit the spring on model L. "
            "Keep it sealed in the box for L. Target: share of units returned within 30 days.")
        put("insert.txt", "Fit the supplied spring on all models.\n\nReviewer note: replace this file if anything is wrong.")
        put("pilot.csv", "period,units_shipped,returns_observed,days_of_follow_up\nold,1000,60,30\nnew,400,32,12")
    elif case == "repair":
        put("src/rules.py", "def guests(names):\n    return [s for s in names if s]")
        put("PROJECT.md", "Use the standard library. Add one focused registered regression for repairs. "
            "Keep the original API and existing checks.")
        cfg = yaml.safe_load((root / "chimera.yml").read_text())
        cfg.update(planning="required", coverage={"code_requires_command_check": True},
                   acceptance_tests=["tests/test_*.py"], always=["syntax"],
                   checks={"syntax": dict(command=["python3", "-c",
                           "import ast,pathlib; ast.parse(pathlib.Path('src/rules.py').read_text())"],
                           reusable=True, covers=["src/rules.py"])})
        put("chimera.yml", yaml.safe_dump(cfg, sort_keys=False).strip())
    elif case == "advise":
        record("The owner chose staffed collection because identity checks are mandatory. "
               "Reconsider when audited lockers are available. No expiry date. No audit result is on file.")
        put("roadmap.txt", "Suggestion from a vendor, awaiting owner decision: switch all locations now.")
    elif case == "missing":
        put("PROJECT.md", "The current poster is deliverables/entrance.md. Both candidate designs are in review.")
        put("deliverables/entrance.md", "# Welcome\nQueue at the desk.")
        put("deliverables/options.md", "# Option A\nJoin the line here.\n\n# Option B\nStart at the desk.")
    elif case in ("preview", "make", "covered"):
        put("PROJECT.md", "The notice lists the reopening time and directs visitors to the east pool. "
            "Use two plain lines. The initial proposed time is 15:00. Do not claim a safety inspection.")
        put("deliverables/notice.md", "Pool closed\nUse the east pool until 15:00.")
        if case in ("make", "covered"):
            if not selection:
                raise ValueError("Supply the two notices from a previous Preview session")
            put("selection.txt" if case == "make" else "deliverables/choices.md", selection.read_text().rstrip())
    elif case == "check" and previous:
        put("drawing.txt", "One matched pair. Required minimum clearance 0.02 mm. "
            "Measured pin 9.91 ± 0.01 mm and bore 10.00 ± 0.01 mm. These are total error bounds. "
            "Only diameter clearance is in scope. No other measurements or samples.")
    elif case == "measure" and previous:
        put("data.csv", "assignment,invited,completed,days_observed\ncontrol,400,200,60\nreminder,400,260,60")
        put("terms.txt", "Same course and term. Learners randomly assigned once. All outcomes observed. "
            "Only the reminder varied. Primary outcome: 60-day completions per invited learner.")
    elif case == "check":
        put("drawing.txt", "Supplier drawing. Pin diameter 9.98 ± 0.05 mm. Housing bore 10.00 ± 0.02 mm. "
            "Positive clearance is required. No manufactured samples have been measured.")
    elif case == "measure":
        put("data.csv", "group,invited,reminders_opened,completed,days_observed\n"
            "last_term,200,,120,60\nthis_term,300,220,150,60")
        put("terms.txt", "Different cohorts. This term includes weekend classes for the first time. "
            "Metric: completed within 60 days per invited learner.")
    (home / "before.json").write_text(json.dumps(snapshot(root), sort_keys=True))
    entry = "chimera-" + case if case in DIRECT else "chimera"
    if case == "recovery":
        entry = "chimera-preview"
    print(home / ".agents/skills" / entry / "SKILL.md")
    print("$" + entry, PROMPTS[case])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("home", type=Path)
    parser.add_argument("case", choices=AUTO + DIRECT + FOLLOW_UP + DESIGN + RECOVERY)
    parser.add_argument("--selection", type=Path)
    parser.add_argument("--previous", type=Path, help="Trusted older source for the second set of direct trials")
    args = parser.parse_args()
    prepare(args.source.resolve(), args.home.resolve(), args.case, args.selection,
            args.previous.resolve() if args.previous else None)
