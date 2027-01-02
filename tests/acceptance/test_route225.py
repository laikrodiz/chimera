"""Check the read-only path in the actual installed skill inputs."""
from pathlib import Path

root = Path(__file__).resolve().parents[2]
refs = root / ".agents/skills/chimera/references"
guide = (refs / "check.md").read_text()
assert "(references/check.md)" in (refs.parent / "SKILL.md").read_text()
assert "No finish or formal approval" in guide
if not any("`check TASK-ID ...`" in line and "once" in line and "provisional" in line
           and "Skip manual reruns" in line for line in guide.splitlines()):
    print("CHIMERA_REGRESSION AC-1")
    raise SystemExit(1)
