"""Focused acceptance contracts for Chimera 2.23 preview choice discipline."""

from __future__ import annotations

import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


def _slug(title: str) -> str:
    return re.sub(r"[^a-z0-9 -]", "", title.strip().lower()).replace(" ", "-")


def _headings(text: str) -> set[str]:
    return {_slug(m.group(1)) for m in re.finditer(r"^#{1,6}\s+(.+?)\s*$", text, re.M)}


class Preview223(unittest.TestCase):
    """Distinguish open choices from settled previews while keeping boundaries intact."""

    def _init_temp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        home, proj = base / "_home", base / "proj"
        home.mkdir()
        proj.mkdir()
        env = dict(os.environ, HOME=str(home), USERPROFILE=str(home),
                   CHIMERA_OFFLINE="1", PYTHONDONTWRITEBYTECODE="1")
        subprocess.run(
            [sys.executable, "-B", str(ROOT / "tools/chimera.py"), "--root", ".", "init", "--kind", "document"],
            cwd=proj, env=env, check=True, capture_output=True, text=True,
        )
        return proj, env

    def test_01_installed_preview_separates_open_choice_settled_request_and_explicit_count(self):
        proj, _ = self._init_temp()
        preview = proj / ".agents/skills/chimera/references/preview.md"
        text = preview.read_text(encoding="utf-8")
        lower = text.lower()

        # Keep the procedure small enough for selective use.
        self.assertGreaterEqual(len(text), 200)
        self.assertLessEqual(len(text), 1800)

        # Core 2.23 choice discipline: open contrast + recommendation, settled single sample, explicit count.
        self.assertRegex(lower, r"(two|2).{0,35}(contrast|different|distinct)")
        self.assertRegex(lower, r"recommend")
        self.assertRegex(lower, r"(settled|fixed|specified|chosen).{0,45}(one|single|faithful)")
        self.assertRegex(lower, r"(explicit|requested|asked).{0,30}(count|number)")

        # Preserved protections: product/live isolation, authority, approved handoff to Make.
        self.assertRegex(lower, r"untouched|do not (edit|change)|separate")
        self.assertRegex(lower, r"live|customer")
        self.assertRegex(lower, r"exception|recovery")
        self.assertRegex(lower, r"permission")
        self.assertIn("(make.md)", text)
        self.assertIn("(knowledge.md#retrieve)", text)

    def test_02_links_resolve_and_missing_preview_breaks_doctor(self):
        proj, env = self._init_temp()
        preview = proj / ".agents/skills/chimera/references/preview.md"
        for raw in LINK_RE.findall(preview.read_text(encoding="utf-8")):
            if raw.startswith(("http://", "https://")):
                continue
            file_part, _, anchor = raw.partition("#")
            target = (preview.parent / file_part).resolve() if file_part else preview
            self.assertTrue(target.is_file(), f"missing link target {raw}")
            if anchor:
                self.assertIn(anchor.lower(), _headings(target.read_text(encoding="utf-8")))

        ok = subprocess.run([sys.executable, "-B", ".chimera/chimera.py", "doctor"],
                            cwd=proj, env=env, capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("Doctor: OK", ok.stdout)

        # Negative control: removing preview.md must fail doctor.
        preview.unlink()
        bad = subprocess.run([sys.executable, "-B", ".chimera/chimera.py", "doctor"],
                             cwd=proj, env=env, capture_output=True, text=True)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("preview.md", bad.stdout + bad.stderr)


if __name__ == "__main__":
    unittest.main()
