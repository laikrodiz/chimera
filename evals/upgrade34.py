"""Black box upgrade from the previous distribution, with saved user content."""

import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    tools = []
    for i, archive in enumerate(sys.argv[1:]):
        with zipfile.ZipFile(archive) as z:
            folder = root / str(i)
            z.extractall(folder)
            tools.append(folder / "chimera/scripts/tools/chimera.py")

    def cli(version, *args, body=None, ok=True):
        result = subprocess.run(
            [sys.executable, "-B", tools[version], "--root", d, *args],
            text=True,
            input=json.dumps(body),
            capture_output=True,
        )
        assert (result.returncode == 0) == ok, (args, result.stdout, result.stderr)
        return json.loads(result.stdout if ok else result.stderr)

    expected = subprocess.check_output(
        [sys.executable, "-B", tools[1], "--version"], text=True
    ).strip()
    for kind in ("general", "document", "software", "process", "research"):
        d = root / kind
        cli(0, "init", "--kind", kind)
        (d / "PROJECT.md").write_text("Local notes\n")
        saved = {
            p: (d / p).read_bytes() for p in ["chimera.yml", "PROJECT.md", "AGENTS.md"]
        }
        cli(
            0,
            "start",
            body=dict(route="document", request="Record a note.", owns=["note.txt"]),
        )
        assert "pending" in cli(1, "init", "--upgrade", ok=False)["error"]
        cli(0, "cancel", "Change withdrawn")
        history = cli(0, "history")
        for _ in range(2):
            cli(1, "init", "--upgrade")
            assert cli(1, "doctor")["version"] == expected
            assert history == cli(1, "history")
            assert all((d / k).read_bytes() == v for k, v in saved.items())
            assert (d / "AGENTS.md").read_text().count(
                "# Chimera 3 project workflow"
            ) == 1
        print(kind, "OK")

    # CHECKED meant pending review under 3.4. A new installer must not accept it.
    if expected == "3.5.0":
        d = root / "pending"
        cli(0, "init", "--kind", "software")
        policy = d / "chimera.yml"
        check = """checks:
  note:
    command: [python3, -B, -c, "assert open('note.txt').read() == 'fixed'"]
    covers: ['note.txt']
"""
        policy.write_text(policy.read_text().replace("checks:\n", check, 1))
        note = d / "note.txt"
        note.write_text("broken")
        cli(
            0,
            "start",
            body=dict(
                route="direct",
                request="Correct the note.",
                owns=["note.txt"],
                checks=["note"],
            ),
        )
        note.write_text("fixed")
        assert cli(0, "check")["status"] == "CHECKED"
        cli(1, "finish", ok=False)
        assert "pending" in cli(1, "init", "--upgrade", ok=False)["error"]
        print("Pending direct review preserved.")
