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
            assert cli(1, "doctor")["version"] == "3.4.0"
            assert history == cli(1, "history")
            assert all((d / k).read_bytes() == v for k, v in saved.items())
            assert (d / "AGENTS.md").read_text().count(
                "# Chimera 3 project workflow"
            ) == 1
        print(kind, "OK")
