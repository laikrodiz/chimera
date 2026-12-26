"""Count selected text in a source checkout. Run from the checkout being measured.

Requires tiktoken and PyYAML. All actions and scripted approvals use temporary projects.
"""

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import tiktoken

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT / "tests"))
from test_v160 import Gates  # noqa: E402

encode = tiktoken.get_encoding("o200k_base").encode_ordinary


def sections(refs):
    """Count complete named sections, including their subheadings, once per file."""
    for name, title in (("build", "implement"), ("routing", "Common routes"),
                        ("plan", "decompose"), ("cli", "Evidence and reviews")):
        text = (refs / f"{name}.md").read_text()
        match = re.search(r"^(#{2,3}) " + re.escape(title) + r"$", text, re.M)
        if not match:
            raise ValueError(f"Missing section in {name}: {title}")
        end = re.search(r"^#{1," + str(len(match[1])) + r"} ", text[match.end():], re.M)
        stop = match.end() + end.start() if end else len(text)
        yield name, len(encode(text[match.start():stop]))


def reading():
    with tempfile.TemporaryDirectory() as tmp:
        project = Path(tmp) / "original"
        project.mkdir()
        subprocess.run(
            [sys.executable, str(ROOT / "tools/chimera.py"), "init", "--kind", "software", "--bootstrap"],
            cwd=project, check=True, capture_output=True,
        )
        files = ("AGENTS.md", ".agents/skills/chimera/SKILL.md", "PROJECT.md")
        refs = project / ".agents/skills/chimera/references"
        startup_files = {name: len(encode((project / name).read_text())) for name in files}
        startup = sum(startup_files.values())
        part = dict(sections(refs))
        return {
            "startup": startup,
            "startup_files": startup_files,
            "sections": part,
            "selected_reading": {
                "direct": startup,
                "direct_with_optional_guide": startup + part["build"],
                "planning": startup + part["routing"] + part["plan"],
                "review": startup + part["cli"],
            },
            "references": {p.name: len(encode(p.read_text())) for p in sorted(refs.glob("*.md"))},
        }


def workflow(g):
    ids, request = [], []
    for i, letter in enumerate("ABCDE"):
        key = "T-" + letter
        ids.append(key)
        request.append("Explain service " + letter)
        g.record("F-" + letter, type="feature", status="active")
        g.task(key, request[-1], [i + 1])
        g.change(f"knowledge/{key}.md", owns=[f"deliverables/{i}.md"])
    g.record("RULE-X", type="rule", status="active", authority="Owner", source="Policy", paths=["deliverables/**"])
    output = {"plan": g.cli("plan", "product", *ids, "--integration", "links-resolve", stdin="\n".join(request))}
    # Include the exact CLI output read by each fresh reviewer and the decision response.
    def review(stage, who):
        packet = g.cli("review", stage, ids[0])
        decision = g.decide(stage, who=who, info=json.loads(packet))
        output["review_" + stage] = [packet, decision]

    review("plan", "Verifier Alice")
    output["start"] = g.cli("start", *ids)
    output["briefs"] = [g.cli("brief", key, "--role", "engineer") for key in ids]
    for i, line in enumerate(request):
        g.put(f"deliverables/{i}.md", line + ".")
    output["pending"] = g.cli("finish", *ids, ok=False)
    g.assertIn("REQUEST PENDING", output["pending"])
    review("result", "Test second")
    output["final"] = g.cli("finish", *ids)
    g.assertIn("REQUEST VERIFIED", output["final"])
    g.assertEqual(len(list(g.root.glob(".chimera/local/work/*/finish.json"))), 5)
    for brief in output["briefs"]:
        g.assertEqual(brief.count("### RULE-X"), 1)
    chunks = {key: [v] if isinstance(v, str) else v for key, v in output.items()}
    counts = {key: sum(len(encode(s)) for s in group) for key, group in chunks.items()}
    return {
        "copies_in_plan": output["plan"].count("### RULE-X"),
        "relay_prompts": sum(s.count("Tell the user:") for group in chunks.values() for s in group),
        "tokens": counts,
        "total": sum(counts.values()),
    }


if __name__ == "__main__":
    fixture = Gates()
    fixture.setUp()
    try:
        print(json.dumps({**reading(), **workflow(fixture)}, indent=2))
    finally:
        fixture.doCleanups()
