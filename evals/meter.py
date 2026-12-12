import json
from collections import Counter
from pathlib import Path

from bench import b


def read_rows(p):
    for line in p.open():
        if not line.endswith("\n"):
            continue
        try:
            yield json.loads(line)
        except json.JSONDecodeError:
            continue


def meter():
    sessions = {}
    # Only read telemetry from the sessions created for these specific temporary projects.
    for p in (Path.home() / ".codex/sessions").glob("*/*/*/rollout-*.jsonl"):
        if p.stat().st_mtime < (b / "logs").stat().st_birthtime - 5:
            continue
        rows = read_rows(p)
        first = next(rows, {})
        meta = first.get("payload", {})
        d = Path(meta.get("cwd", ""))
        if d.parent != b / "runs" or not (b / "logs" / (d.name + ".jsonl")).exists():
            continue
        tid = meta.get("id")
        usage = None
        models = set()
        entries = 0
        cmds = 0
        spawns = []
        calls = []
        for row in rows:
            q = row.get("payload", {})
            if q.get("type") == "custom_tool_call" and q.get("name") == "exec":
                calls.append(q.get("input", ""))
            if row["type"] == "turn_context":
                models.add((q.get("model"), q.get("effort")))
            if row["type"] == "event_msg":
                if q.get("type") == "token_count" and q.get("info"):
                    usage = q["info"].get("total_token_usage")
                    entries += 1
                if q.get("type") == "exec_command_end":
                    cmds += 1
                if q.get("type") == "collab_agent_spawn_end":
                    spawns.append(q.get("new_thread_id"))
        sessions.setdefault(d.name, []).append(
            dict(
                thread=tid,
                models=list(models),
                usage=usage,
                entries=entries,
                commands=cmds,
                spawns=spawns,
                actions=[
                    name
                    for name in ("review", "witness", "decide")
                    if any("chimera.py " + name in c for c in calls)
                ],
                exec_calls=len(calls),
            )
        )
    results = {}
    for f in sorted((b / "logs").glob("*.jsonl")):
        events = list(read_rows(f))
        if not events:
            continue
        tid = events[0].get("thread_id")
        done = f.with_suffix(".json").is_file()
        stats = json.loads(f.with_suffix(".json").read_text()) if done else {}
        records = sessions.get(f.stem, [])
        lead = next((r for r in records if r["thread"] == tid), None)
        children = [r for r in records if r["thread"] != tid]
        tools = Counter(
            e.get("item", {}).get("type")
            for e in events
            if e["type"] == "item.completed"
        )
        results[f.stem] = dict(stats=stats, lead=lead, children=children, tools=tools)
        print(
            f.stem,
            stats.get("elapsed"),
            (stats.get("usage") or {}).get("input_tokens"),
            tools.get("command_execution", 0),
            [
                (
                    r["models"],
                    (r["usage"] or {}).get("input_tokens"),
                    r["entries"],
                    len(r["spawns"]),
                )
                for r in ([lead] if lead else []) + children
            ],
        )
    (b / "meter.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    meter()
