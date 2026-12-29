"""Acceptance contracts for Chimera 2.22 modular product skills and automatic front door."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "engine")]
import test_v160  # noqa: E402

JOBS = ("advise", "preview", "make", "check", "measure")
LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


def _slug(title: str) -> str:
    return re.sub(r"[^a-z0-9 -]", "", title.strip().lower()).replace(" ", "-")


def _headings(text: str) -> set[str]:
    return {
        _slug(m.group(1))
        for m in re.finditer(r"^#{1,6}\s+(.+?)\s*$", text, re.M)
    }


def _check_links(source_file: Path) -> list[str]:
    """Verify every relative markdown link and section anchor in source_file resolves."""
    errors = []
    text = source_file.read_text(encoding="utf-8")
    for raw in LINK_RE.findall(text):
        if raw.startswith(("http://", "https://", "mailto:")):
            continue
        file_part, _, anchor = raw.partition("#")
        target = (source_file.parent / file_part).resolve() if file_part else source_file
        if not target.is_file():
            errors.append(f"{source_file.name}: missing link target {raw}")
            continue
        if anchor and anchor.lower() not in _headings(target.read_text(encoding="utf-8")):
            errors.append(f"{source_file.name}: missing anchor #{anchor} in {target.name}")
    return errors


class ProductSkills222(unittest.TestCase):
    """Five independently readable job procedures behind one automatic front door."""

    def _init_project(self, kind="software", extra=()):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        home = root / "_home"
        proj = root / "proj"
        home.mkdir()
        proj.mkdir()
        env = dict(
            os.environ,
            HOME=str(home),
            USERPROFILE=str(home),
            CHIMERA_OFFLINE="1",
            PYTHONDONTWRITEBYTECODE="1",
        )
        subprocess.run(
            [sys.executable, "-B", str(ROOT / "tools/chimera.py"), "--root", ".", "init", "--kind", kind, *extra],
            cwd=proj,
            env=env,
            check=True,
            capture_output=True,
            text=True,
        )
        return proj, env

    def test_01_front_door_reaches_all_five_jobs_and_preserves_installer_and_budget(self):
        """SKILL.md routes automatically to all 5 jobs, stays installer-compatible, and keeps startup lean."""
        proj, _ = self._init_project("software", ("--bootstrap",))
        skill_dir = proj / ".agents/skills/chimera"
        entry = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
        agents = (proj / "AGENTS.md").read_text(encoding="utf-8")

        # Installer compatibility: frontmatter name and canonical H1 header used by updates.py.
        self.assertRegex(entry, r"(?m)^name:\s*chimera\s*$")
        self.assertIn("\n# Chimera\n", entry)

        # Direct reachability of all five modular procedures from automatic entry.
        for job in JOBS:
            with self.subTest(job=job):
                self.assertIn(f"references/{job}.md", entry)
                self.assertTrue((skill_dir / "references" / f"{job}.md").is_file())

        # Preserves low-cost direct path without adding new required ceremony.
        self.assertIn("unchanged checks", entry)
        self.assertIn("finish", entry)
        self.assertIn("status --handoff", entry)
        self.assertIn("explicit permission", entry)

        # Compact startup output bound (character bound + exact o200k bound when tiktoken is installed).
        self.assertLess(len(entry + agents), 2600)
        try:
            import tiktoken
            enc = tiktoken.get_encoding("o200k_base").encode_ordinary
            startup = sum(len(enc((proj / p).read_text(encoding="utf-8")))
                          for p in ("AGENTS.md", ".agents/skills/chimera/SKILL.md", "PROJECT.md"))
            self.assertLessEqual(startup, 460, f"bootstrap startup tokens {startup} > 460")
        except ImportError:
            pass

    def test_02_each_job_defines_distinct_output_stop_boundary_and_safeguards(self):
        """All five job procedures are independently usable, bounded, and enforce strict stop ceilings."""
        proj, _ = self._init_project("software", ("--bootstrap",))
        refs = proj / ".agents/skills/chimera/references"

        texts = {}
        for job in JOBS:
            path = refs / f"{job}.md"
            self.assertTrue(path.is_file(), f"missing bundled references/{job}.md")
            body = path.read_text(encoding="utf-8")
            # Keep each job procedure concise and self-contained.
            self.assertLessEqual(len(body), 2400, f"{job}.md is oversized ({len(body)} chars)")
            self.assertGreaterEqual(len(body), 200, f"{job}.md is too terse ({len(body)} chars)")
            texts[job] = body.lower()

        # Advise: recommendation, reasons, open questions; read-only stop; works without a project; no auto-policy.
        adv = texts["advise"]
        self.assertRegex(adv, r"recommend")
        self.assertRegex(adv, r"read-only|do not edit|leaves? the product unchanged|no product (edits|changes)")
        self.assertRegex(adv, r"without a (chimera )?project|no project|cold")
        self.assertRegex(adv, r"(never|not) promot|suggestion stays a suggestion|tentative|accept")

        # Preview: concrete sample/walkthrough; separate from product & live systems; reference preserved without promoting.
        prv = texts["preview"]
        self.assertRegex(prv, r"sample|walkthrough|prototype")
        self.assertRegex(prv, r"scratch|separate|throwaway|do not (edit|change) the product|keep the original")
        self.assertRegex(prv, r"live|customer|external")
        self.assertRegex(prv, r"exception|edge")

        # Make: finished checked change; small direct path; carries approved sample & diffs; delivery permission separate.
        mak = texts["make"]
        self.assertRegex(mak, r"finish")
        self.assertRegex(mak, r"small|direct")
        self.assertRegex(mak, r"(selected|approved|chosen).{0,35}(sample|preview|reference)")
        self.assertRegex(mak, r"permission|authoriz")
        self.assertRegex(mak, r"untested|gap|limit")

        # Check: independent read-only assessment of any artifact (even someone else's/no project); checks real medium.
        chk = texts["check"]
        self.assertRegex(chk, r"read-only|without editing|do not edit|leaves? the product alone")
        self.assertRegex(chk, r"someone else|external|without a (chimera )?project|cold")
        self.assertRegex(chk, r"medium|physical|fit|drawing|real")
        self.assertRegex(chk, r"self-approv|independent")

        # Measure: actual observed outcomes or unknown; distinguishes impact from usage/skips/readiness; read-only default.
        msr = texts["measure"]
        self.assertRegex(msr, r"actual|observed")
        self.assertRegex(msr, r"unknown|still need to learn|insufficient")
        self.assertRegex(msr, r"(usage|skips|readiness|technical).{0,50}(impact|outcome|helped|value)")
        self.assertRegex(msr, r"read-only|do not edit|without permission")

    def test_03_composition_sequence_sample_handoff_and_local_workflow_boundaries(self):
        """Composition stops at requested ceilings, hands off approved samples safely, and keeps delivery separate."""
        proj, _ = self._init_project("document")
        refs = proj / ".agents/skills/chimera/references"
        routing = (refs / "routing.md").read_text(encoding="utf-8").lower()
        make_md = (refs / "make.md").read_text(encoding="utf-8").lower()
        preview_md = (refs / "preview.md").read_text(encoding="utf-8").lower()
        advise_md = (refs / "advise.md").read_text(encoding="utf-8").lower()

        # Sequence & composition rules: compose only requested outcomes, stop at user ceiling, carry approved sample.
        combined = routing + "\n" + advise_md + "\n" + preview_md + "\n" + make_md
        self.assertRegex(combined, r"compos|combin")
        self.assertRegex(combined, r"stop")
        self.assertRegex(make_md, r"(compar|differenc).{0,45}(sample|preview|reference)")
        self.assertRegex(make_md, r"(user|owner).{0,35}(limit|restriction|exception)")

        # Behavioral sequence check in an isolated local project: read-only status/handoff never writes or certifies,
        # and verified readiness remains separate from delivery.
        g = test_v160.Gates()
        g.setUp()
        self.addCleanup(g.doCleanups)
        g.record("F-SKIP", type="feature", status="active")
        g.put("deliverables/skip.md", "# Skip a box\n\nEarly skips stop billing.\n")
        g.change("chimera.yml", independent_review="off")
        task = {
            "outcome": "Document 48h skip cutoff",
            "source": ["F-SKIP"],
            "owns": ["deliverables/skip.md"],
            "delivery": {"ref": "help-center"},
            "lines": [1],
            "check": "no-placeholders",
        }
        g.cli(
            "plan", "document", "--submit", "--start",
            stdin=json.dumps({"request": "Document the 48h skip cutoff. Do not publish yet.", "tasks": [task]}),
        )
        before_bytes = (g.root / "deliverables/skip.md").read_bytes()
        handoff_pending = g.cli("status", "TASK-001", "--handoff")
        self.assertIn("REQUEST PENDING", handoff_pending)
        self.assertEqual((g.root / "deliverables/skip.md").read_bytes(), before_bytes)
        self.assertFalse((g.root / ".chimera/local/work/TASK-001/request.json").exists())

        g.put("deliverables/skip.md", "# Skip a box\n\nCutoff is 48 hours before packing.\n")
        fin = g.cli("finish", "TASK-001")
        self.assertIn("REQUEST VERIFIED", fin)
        # Verification alone never marks the task delivered.
        from chimera_engine.records import Project
        self.assertEqual(Project(g.root).task("TASK-001").status, "accepted")

    def test_04_engineering_principles_and_optional_probe_bounds(self):
        """Guides teach alternative-hypothesis checks, subtraction, user experience/ownership, and non-ritual probes."""
        proj, _ = self._init_project("software", ("--bootstrap",))
        refs = proj / ".agents/skills/chimera/references"

        diagnose = (refs / "diagnose.md").read_text(encoding="utf-8").lower()
        design = (refs / "design.md").read_text(encoding="utf-8").lower()
        build = (refs / "build.md").read_text(encoding="utf-8").lower()
        plan = (refs / "plan.md").read_text(encoding="utf-8").lower()
        make_md = (refs / "make.md").read_text(encoding="utf-8").lower()
        check_md = (refs / "check.md").read_text(encoding="utf-8").lower()

        # Diagnose: test competing/alternative explanation before committing to a fix.
        self.assertRegex(diagnose, r"(alternative|competing).{0,35}(explanation|hypothesis|cause)")
        # Design/Build: subtract before adding; user experience and clear ownership.
        self.assertRegex(design + "\n" + build, r"subtract|simplest|remove")
        self.assertRegex(design + "\n" + make_md + "\n" + check_md, r"owner")
        self.assertRegex(design + "\n" + make_md + "\n" + check_md, r"user|experience|journey")
        # Optional read-only / in-memory probe before planning only when answer matters — never a ritual.
        probe_text = plan + "\n" + make_md + "\n" + build
        self.assertRegex(probe_text, r"optional.{0,45}(read-only|in-memory)|(?:read-only|in-memory).{0,45}optional")
        self.assertRegex(probe_text, r"(not a ritual|only (when|if)|never.{0,25}ritual|skip when)")

    def test_05_installed_links_and_doctor_pass_across_kinds(self):
        """All bundled links resolve to real files and anchors, and doctor passes on fresh installs."""
        for kind in ("software", "document"):
            with self.subTest(kind=kind):
                proj, env = self._init_project(kind, ("--bootstrap",) if kind == "software" else ())
                skill_dir = proj / ".agents/skills/chimera"
                targets = [skill_dir / "SKILL.md", skill_dir / "references/routing.md"] + [
                    skill_dir / "references" / f"{job}.md" for job in JOBS
                ]
                errors = []
                for path in targets:
                    errors.extend(_check_links(path))
                self.assertEqual(errors, [], "\n".join(errors))

                proc = subprocess.run(
                    [sys.executable, "-B", ".chimera/chimera.py", "doctor"],
                    cwd=proj,
                    env=env,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                self.assertIn("Doctor: OK", proc.stdout)

    def test_06_negative_controls_missing_job_and_preserved_boundaries(self):
        """Negative controls: removing a job guide fails doctor; human-only helpers stay excluded."""
        proj, env = self._init_project("software", ("--bootstrap",))
        skill_dir = proj / ".agents/skills/chimera"

        # Human-only helpers stay strictly out of SKILL.md and all five job procedures.
        all_entry = [skill_dir / "SKILL.md"] + [skill_dir / "references" / f"{j}.md" for j in JOBS]
        for path in all_entry:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("chimera-clean", text, path.name)
            self.assertNotIn("chimera-migrate", text, path.name)

        # Negative control: deleting a linked job file must make doctor fail visibly.
        broken = skill_dir / "references/preview.md"
        self.assertTrue(broken.is_file())
        broken.unlink()
        proc = subprocess.run(
            [sys.executable, "-B", ".chimera/chimera.py", "doctor"],
            cwd=proj,
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(proc.returncode, 0, "doctor must fail when a linked job guide is missing")
        self.assertIn("preview.md", proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
