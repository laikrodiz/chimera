"""Create independent paired prose cases before changing the implementation."""

import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parent
prompt = """Create 6 original pairs of unambiguous English text-only review cases from unrelated industries. Return ONLY JSON, an array of 6 arrays of exactly 3 strings: [request,correct prose,incorrect prose]. Each request asks for a very short written notice with exactly two single-action instructions. Use two sentences ending with periods. Avoid commas, semicolons and conjunctions within the request. First case contains an exclusion, second a numerical bound with unit, third an exception, fourth a required ordering, fifth a role-specific permission, sixth a correction superseding a prior date. Use these six new contexts in order: library shelving, textile workshops, community gardens, gallery installation, travel approvals, grant submissions. Do not copy examples from another prompt. Paraphrases must be logically equivalent even for exceptions. Use no code or file names. The correct notice paraphrases the request. The incorrect one subtly reverses or omits exactly one duty. No tools or delegation."""
with tempfile.TemporaryDirectory() as tmp:
    r = subprocess.run(
        [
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
            tmp,
            prompt,
        ],
        cwd=tmp,
        capture_output=True,
        text=True,
        check=True,
        timeout=300,
    )
    events = [json.loads(line) for line in r.stdout.splitlines()]
    response = [
        e["item"]["text"]
        for e in events
        if e["type"] == "item.completed" and e["item"]["type"] == "agent_message"
    ][-1]
    rows = json.loads(response.strip().removeprefix("```json").removesuffix("```"))
    assert len(rows) == 6 and all(
        len(row) == 3 and all(isinstance(s, str) and s.strip() for s in row)
        for row in rows
    )
    data = json.dumps(rows, ensure_ascii=False, indent=2).encode()
    with (root / "sealed.json").open("xb") as f:
        f.write(data)
    sha = hashlib.sha256(data).hexdigest()
    (root / "sealed.sha256").write_text(sha)
    print("Sealed", len(rows), "pairs", sha)
