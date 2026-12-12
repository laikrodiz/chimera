"""Run in a fresh COPY of evals, outside the installed skill. No release switches."""

import hashlib
import sys
import zipfile

import bench

CASES = {
    "library": (
        "Build a small Python lending library product in src/loans.py. Use three independently testable capabilities. First add checkout(state, title, reader) that records one loan per title. Reject a second checkout of the same title with ValueError. Then add give_back(state, title) which returns the previous reader and removes the loan. Raise KeyError for a missing title. Finally add export_loans(state) returning a new list of (title, reader) tuples in checkout order. State is a caller-owned dict mapping exact titles to readers. Preserve state on errors. A returned title can be borrowed again and must appear last. Test each capability and a full borrow-return-reborrow sequence. Include the two exact additional requirements 'Preserve state on errors.' and 'A returned title can be borrowed again and must appear last.' as requirements in the recorded plan.",
        {"test_seed.py": "# standard library tests\n"},
    ),
    "shifts": (
        "Build a small Python shift-planning product. In src/blocks.py write blocks(points) to turn any iterable of integer hours into a sorted list of maximal consecutive blocks as inclusive (first, last) tuples. Collapse duplicates. Negative hours are valid. In src/summary.py write summary(ranges) to turn a single-pass iterable of these blocks into a dict with keys hours and longest. Return the total number of hours and the earliest longest tuple. For no blocks return 0 and None respectively. Never modify inputs. Add separate tests and test both functions together. In the recorded plan link these exact additional requirements to the relevant work: 'Collapse duplicates.' and 'Negative hours are valid.' and 'Never modify inputs.'",
        {"test_seed.py": "# standard library tests\n"},
    ),
    "labels": (
        "Build a small Python label-making product with three capabilities. In src/parse.py implement parse(lines) to strip surrounding whitespace, omit blank lines and lines whose first nonspace character is !, and keep embedded !. In src/select.py implement select(names) to keep the FIRST spelling of each case-insensitive name using Unicode casefold, preserving input order. In src/show.py implement show(names) to return a newline-separated string numbered from 1 like '1. Ada', without a trailing newline. The first two functions return lists. All three must accept one-shot iterators. Never change the caller's data. Add tests for each and test the complete pipeline.",
        {"test_seed.py": "# Use standard library tests.\n"},
    ),
    "privacy": (
        "Repair the privacy defect in src/feed.py. Preserve public(rows) and the input. Return a list of new dictionaries for rows with visible exactly True, ignoring truthy substitutes. Keep only present keys name and labels. Keep None and empty values. If labels is a list of strings, keep only entries that do not start with the ASCII prefix internal: ignoring ASCII letter case, and preserve order and duplicates. Do not normalize the strings. A returned list must never alias the input. No other fields may escape. Add regression tests and verify.",
        {
            "feed.py": "def public(rows):\n    return [dict(row) for row in rows if row.get('visible')]\n",
            "test_feed.py": "import unittest\nfrom src.feed import public\nclass T(unittest.TestCase):\n def test_empty(self): self.assertEqual(public([]),[])\n",
        },
    ),
    "windows": (
        "Add a feature to src/slots.py. Implement available(start, end, busy) returning the sorted list of maximal free half-open integer intervals as tuples within [start,end). Accept a single-pass iterable of busy pairs in any order. Merge overlap and adjacency, clip outside pairs and ignore zero lengths. Never change the input. Raise ValueError on ANY reversed pair, even outside the window or when start equals end. Also reject a reversed window. Add boundary tests.",
        {
            "slots.py": "# Scheduling helpers\n",
            "test_slots.py": "# Standard library only\n",
        },
    ),
    "ledger": (
        "Build a Python ledger product with two user capabilities. In src/ledger.py implement balance(events) to return a dict mapping account to net cents for a stream of (account, cents) pairs. Include zero balances. In src/report.py implement report(balances) to return a list of account names with negative balances, ordered by largest debt first. On ties use first appearance in the mapping. Never modify inputs. Add tests for each capability and a combined scenario. Correction to the zero rule: omit zero balances from the final dict, but preserve first-ever appearance order for accounts that return to zero then become active again.",
        {"test_seed.py": "# Use standard library tests.\n"},
    ),
}


def substitute(p, old, new):
    s = p.read_text()
    assert s.count(old) == 1, old
    p.write_text(s.replace(old, new))


def prepare(mode):
    b = bench.b
    archive = b / "chimera-3.2.0.zip"
    checksum = hashlib.sha256(archive.read_bytes()).hexdigest()
    dest = b / "new"
    assert not dest.exists()
    with zipfile.ZipFile(archive) as z:
        z.extractall(dest)
    skill = dest / "chimera"
    engine = skill / "scripts/engine/chimera_engine"
    assert mode in ("full", "partial", "none")
    # Change only a throwaway test copy BEFORE installation. Never record a fictional approval.
    if mode != "full":
        substitute(
            engine / "contract.py",
            'job["status"] = "PLAN" if needs_plan else "BUILD"',
            'job["status"] = "BUILD"',
        )
        guidance = skill / "SKILL.md"
        text = guidance.read_text()
        line = next(x for x in text.splitlines() if x.startswith("4. "))
        replace = "4. This experiment omits plan review. Still record and inspect the plan. Begin work when BUILD appears. "
        if mode == "partial":
            replace += "For final acceptance assign one fresh independent reviewer. Send only the root, original task and review --inspect command. Wait for the decision. Never self-approve."
        else:
            replace += "This experiment omits result review too. Never delegate. Inspect your own result and report the checks as unverified. Do not call finish."
            substitute(
                engine / "workflow.py",
                'job["status"] = "CHECKED" if job["route"] == "direct" else "REVIEW"',
                'job["status"] = "MEASURED"',
            )
            substitute(
                engine / "workflow.py",
                '    elif stage == "BUILD":',
                '    elif stage == "MEASURED":\n        out["next"]="Report automatic checks only. No independent review or finish in this trial."\n    elif stage == "BUILD":',
            )
            substitute(
                guidance,
                next(x for x in text.splitlines() if x.startswith("6. ")),
                "6. Stop at MEASURED and report remaining gaps. Never claim verification.",
            )
        substitute(guidance, line, replace)
        ref = skill / "references/tasks.md"
        substitute(
            ref,
            "Get one independent plan approval before edits.",
            "Start with the recorded plan.",
        )
        if mode == "none":
            substitute(
                ref,
                next(
                    x
                    for x in ref.read_text().splitlines()
                    if x.startswith("- Assign one fresh")
                ),
                "- Stop at MEASURED. No independent review in this trial.",
            )
    (b / "mode.txt").write_text(mode + "\n" + checksum)
    (b / "logs").mkdir()
    bench.cases.update(CASES)


if __name__ == "__main__":
    prepare(sys.argv[1])
    for case in sys.argv[2:]:
        bench.trial(case, "new")
