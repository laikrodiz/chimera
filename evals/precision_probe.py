"""Separate Sol-only paired instruction test. A batched probe, not an engine run."""

import json
import random
import subprocess
import sys
import tempfile
import time
from pathlib import Path

root = Path(__file__).resolve().parent
RULES = [
    "Keep all enabled rows with cost at most 5 unless marked hold. For group A only, hold does not exclude a row. Sort by cost ascending, keeping input order on ties.",
    "Pick the earliest enabled row per group in input order. Then remove any picked rows on hold. Never backfill. Return the survivors in input order.",
    "Exclude hold rows. For each group take the two greatest costs among its remaining rows, counting repeated costs as separate rows. Break ties in favor of later rows. Return all selected IDs in original input order.",
    "Take rows whose cost is in [3,8) and either enabled or on hold, but never both. Order by group ascending, then by cost descending, then by input order.",
    "Keep rows with cost below their own group's mean cost. Include all rows when computing each mean. Ignore the hold flag. Remove disabled rows only after computing the mean. Preserve order.",
    "For each group choose its last row, including disabled rows. Keep this row only if an earlier row of the same group has strictly lower cost. Order selected rows by their position, latest first.",
    "Return the first three eligible rows in input order. Enabled rows qualify unless on hold. Correction: change first three to LAST three. Return the selected rows in their original order.",
    "Return every row immediately following a hold row in the original sequence, except those that are themselves on hold. Do not remove any rows before checking adjacency.",
    "Drop disabled rows. For each remaining group omit its first row and then keep every second one starting with its second row (positions 2,4,6). Preserve overall input order.",
    "Group rows by cost alone, irrespective of flags. Among costs seen exactly twice, return the second occurrence of each. Sort by cost descending.",
    "Choose one row from every group containing an enabled row. Select the cheapest enabled row, preferring the first on ties. Order the chosen rows by the first appearance of their groups in the ORIGINAL data, including disabled rows.",
    "Keep rows with either group C or cost greater than 6. Exception: if both conditions hold, exclude the row unless enabled. Return the IDs in reverse input order.",
]


def select(i, rows):
    groups = {r[1]: [t for t in rows if t[1] == r[1]] for r in rows}
    en = lambda g: [r for r in g if r[3]]
    if i == 0:
        return sorted(
            [r for r in rows if r[3] and r[2] <= 5 and (not r[4] or r[1] == "A")],
            key=lambda r: r[2],
        )
    if i == 1:
        return sorted(
            [en(g)[0] for g in groups.values() if en(g) and not en(g)[0][4]],
            key=rows.index,
        )
    if i == 2:
        return sorted(
            [
                t
                for g in groups.values()
                for t in sorted(
                    [r for r in g if not r[4]],
                    key=lambda r: (r[2], rows.index(r)),
                    reverse=True,
                )[:2]
            ],
            key=rows.index,
        )
    if i == 3:
        return sorted(
            [r for r in rows if 3 <= r[2] < 8 and r[3] != r[4]],
            key=lambda r: (r[1], -r[2]),
        )
    if i == 4:
        return [
            r
            for r in rows
            if r[3] and r[2] * len(groups[r[1]]) < sum(t[2] for t in groups[r[1]])
        ]
    if i == 5:
        return sorted(
            [g[-1] for g in groups.values() if min(t[2] for t in g) < g[-1][2]],
            key=rows.index,
            reverse=True,
        )
    if i == 6:
        return [r for r in en(rows) if not r[4]][-3:]
    if i == 7:
        return [r for p, r in zip(rows, rows[1:]) if p[4] and not r[4]]
    if i == 8:
        return sorted([t for g in groups.values() for t in en(g)[1::2]], key=rows.index)
    if i == 9:
        return [
            g[-1]
            for c in sorted({r[2] for r in rows}, reverse=True)
            if len(g := [r for r in rows if r[2] == c]) == 2
        ]
    if i == 10:
        return [min(en(g), key=lambda r: r[2]) for g in groups.values() if en(g)]
    if i == 11:
        return [
            r
            for r in reversed(rows)
            if (r[1] == "C" or r[2] > 6) and (r[1] != "C" or r[2] <= 6 or r[3])
        ]


def instance(seed):
    rng = random.Random(seed)
    alphabet = (
        "abcdefghjkmnpqrstuvwxy"
        if seed < 3203
        else "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    )
    rows = [
        [
            key,
            rng.choice("ABC"),
            rng.randrange(1, 10),
            rng.choice([0, 1, 1]),
            rng.choice([0, 0, 1]),
        ]
        for key in rng.sample(list(alphabet), 18 if seed < 3203 else 48)
    ]
    answers = ["".join(r[0] for r in select(i, rows)) for i in range(len(RULES))]
    return rows, answers


def call(dest, name, prompt):
    path = dest / (name + ".json")
    if path.exists():
        return json.loads(path.read_text())["answers"]
    with tempfile.TemporaryDirectory() as d:
        cmd = [
            "codex",
            "exec",
            "--ephemeral",
            "--json",
            "--ignore-user-config",
            "--sandbox",
            "read-only",
            "--skip-git-repo-check",
            "--disable",
            "plugins",
            "--model",
            "gpt-6.2-sol",
            "-c",
            'model_reasoning_effort="medium"',
            "-c",
            "agents.max_depth=0",
            "-C",
            d,
            prompt,
        ]
        t = time.monotonic()
        result = subprocess.run(cmd, cwd=d, capture_output=True, text=True, timeout=420)
        events = [json.loads(line) for line in result.stdout.splitlines()]
        elapsed = round(time.monotonic() - t, 2)
        replies = [
            e["item"]["text"]
            for e in events
            if e["type"] == "item.completed" and e["item"]["type"] == "agent_message"
        ]
        if result.returncode or not replies:
            raise RuntimeError(result.stderr[-400:])
        data = json.loads(
            replies[-1]
            .strip()
            .removeprefix("\x60\x60\x60json")
            .removeprefix("\x60\x60\x60")
            .removesuffix("\x60\x60\x60")
        )
        assert (
            isinstance(data, list)
            and len(data) == len(RULES)
            and all(isinstance(s, str) for s in data)
        ), data
        row = dict(
            answers=data,
            seconds=elapsed,
            usage=next(e["usage"] for e in events if e["type"] == "turn.completed"),
            tools=sum(
                e["type"] == "item.completed"
                and e["item"]["type"] in ("command_execution", "collab_tool_call")
                for e in events
            ),
        )
        path.write_text(json.dumps(row, indent=2))
        print(dest.name, name, elapsed, row["tools"], flush=True)
        return data


def run(seed):
    dest = root / str(seed)
    dest.mkdir(exist_ok=True)
    rows, key = instance(seed)
    schema = (
        "The rows are [id, group, cost, enabled, hold]. Flags use 1 for true and 0 for false. IDs are single lowercase letters. Each request applies independently to the same original ordered table. Do not run tools, use files or delegate. Return only a JSON array of 12 strings in request order. Requests in order: "
        + json.dumps(RULES)
    )
    if seed >= 3203:
        schema = schema.replace(
            "single lowercase letters",
            "single case-sensitive letters. Preserve capitalization",
        )
    plan = call(
        dest,
        "plan",
        "Write a concise implementation plan of at most 18 words per request, without solving the data. "
        + schema,
    )
    inspected = call(
        dest,
        "plan_review",
        "Independently verify and correct these proposed plans against the original instructions. Keep each plan under 18 words. Preserve accurate plans unchanged. "
        + schema
        + " Proposed plans: "
        + json.dumps(plan),
    )
    inputs = (
        schema
        + " Data: "
        + json.dumps(rows)
        + ". For each request return the selected IDs concatenated without spaces or separators. Use an empty string if none."
    )
    for label, ideas in [("raw", plan), ("planned", inspected)][
        :: 1 if seed % 2 else -1
    ]:
        draft = call(
            dest,
            label,
            "Apply each request carefully. Self-check the result. The request controls if a plan is wrong. "
            + inputs
            + " Plans: "
            + json.dumps(ideas),
        )
        call(
            dest,
            label + "_review",
            "Independently check each draft against the original data and instructions. Return the corrected list. Keep correct entries unchanged. "
            + inputs
            + " Draft: "
            + json.dumps(draft),
        )
    (dest / "fixture.json").write_text(
        json.dumps(dict(rows=rows, expected=key, rules=RULES), indent=2)
    )


if __name__ == "__main__":
    for seed in sys.argv[1:]:
        run(int(seed))
