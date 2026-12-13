"""Behavior of the engine's building blocks: records, context, fingerprints, verification, adapters, CLI."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import EXAMPLE, EXAMPLES, PACKAGE, Repo, run_cli  # noqa: E402

from chimera_engine.adapters.github import GitHubPlatform  # noqa: E402
from chimera_engine.context import closure, render  # noqa: E402
from chimera_engine.fingerprint import compute, explain  # noqa: E402
from chimera_engine.records import Project  # noqa: E402
from chimera_engine.verify import run_check, run_sensitivity  # noqa: E402


class WithRepo(unittest.TestCase):
    def setUp(self):
        self.repo = Repo()

    def tearDown(self):
        self.repo.close()

    def project(self):
        return Project(self.repo.root)


class Context(WithRepo):
    def test_typed_relationships_decide_what_is_read(self):
        c = closure(self.project(), "T-VALIDATOR")
        self.assertEqual(set(c.full), {"C-MANIFEST", "F-BUNDLE", "R-AUDIO", "R-UNIQUE", "R-FACTS", "P-INTENT", "P-HANDOFF"})
        self.assertEqual(c.background, ["CAP-PRODUCTION", "O-REWORK"])
        self.assertEqual(c.on_request, ["D-ENDING-02", "PR-REVIEW"])

    def test_superseded_decision_resolves_to_the_current_one(self):
        c = closure(self.project(), "T-CREATIVE")
        self.assertEqual(c.remaps, {"D-ENDING-01": "D-ENDING-02"})
        self.assertIn("D-ENDING-02", c.full)

    def test_overflow_fails_instead_of_truncating(self):
        text, code = render(self.project(), "T-VALIDATOR", max_chars=500)
        self.assertEqual(code, 2)
        self.assertIn("Nothing was cut", text)

    def test_retired_mandatory_record_is_reported(self):
        self.repo.edit("knowledge/rules/R-FACTS.md", "status: active", "status: retired")
        text, code = render(self.project(), "T-VALIDATOR")
        self.assertEqual(code, 2)
        self.assertIn("R-FACTS, which is retired", text)


class Fingerprints(WithRepo):
    def test_each_fingerprint_explains_its_own_change(self):
        before = compute(self.project(), "T-VALIDATOR")
        self.repo.write("README.md", "docs only\n")
        self.repo.commit()
        (self.repo.root / "src" / ".DS_Store").write_bytes(b"\0junk")
        self.assertEqual(explain(before, compute(self.project(), "T-VALIDATOR")), [])
        self.repo.edit("src/bundles.py", '"""Validate', '"""Checks. Validate')
        self.repo.edit("knowledge/rules/R-AUDIO.md", "audible sound and", "clearly audible sound and")
        self.repo.edit("tests/acceptance/test_bundles.py", "Expected outcomes", "Expected results")
        reasons = explain(before, compute(self.project(), "T-VALIDATOR"))
        self.assertEqual(reasons, ["intent changed: R-AUDIO", "artifact changed: src/bundles.py",
                                   "verification changed: tests/acceptance/test_bundles.py"])

    def test_lockfile_change_invalidates_environment(self):
        self.repo.write("requirements.lock", "lib==1\n")
        self.repo.policy(lambda p: p["environment"].update(files=["requirements.lock"]))
        before = compute(self.project(), "T-VALIDATOR")
        self.repo.write("requirements.lock", "lib==2\n")
        self.assertEqual(explain(before, compute(self.project(), "T-VALIDATOR")),
                         ["environment changed: file:requirements.lock"])

    def test_unrelated_task_and_project_notes_do_not_invalidate(self):
        before = compute(self.project(), "T-VALIDATOR")
        self.repo.edit("PROJECT.md", "Start with", "Begin with")
        self.repo.edit("tasks/T-CREATIVE.md", "Needs real media", "Requires real media")
        self.repo.edit("tasks/T-VALIDATOR.md", "edit freely", "edit freely (progress: 50%)")
        self.assertEqual(explain(before, compute(self.project(), "T-VALIDATOR")), [])


class Verification(unittest.TestCase):
    def test_states(self):
        with tempfile.TemporaryDirectory() as tmp:
            ok = run_check(tmp, "ok", {"command": [sys.executable, "-c", "pass"]})
            bad = run_check(tmp, "bad", {"command": [sys.executable, "-c", "raise SystemExit(1)"], "retries": 2})
            missing = run_check(tmp, "missing", {"command": ["definitely-not-a-command-xyz"]})
            slow = run_check(tmp, "slow", {"command": [sys.executable, "-c", "import time; time.sleep(5)"], "timeout": 0.3})
            self.assertEqual((ok.state, bad.state, missing.state, slow.state), ("passing", "failing", "invalid", "invalid"))
            self.assertEqual(len(bad.attempts), 3)
            self.assertEqual(run_sensitivity(tmp, "s", {"command": [sys.executable, "-c", "raise SystemExit(1)"]}).state, "sensitive")
            self.assertEqual(run_sensitivity(tmp, "s", {"command": [sys.executable, "-c", "pass"]}).state, "insensitive")

    def test_secrets_are_redacted_from_output(self):
        os.environ["CHIMERA_TEST_SECRET"] = "hunter2-hunter2"
        try:
            with tempfile.TemporaryDirectory() as tmp:
                r = run_check(tmp, "leak", {"command": [sys.executable, "-c", "print('hunter2-hunter2')"]})
            self.assertNotIn("hunter2", r.attempts[0].tail)
        finally:
            del os.environ["CHIMERA_TEST_SECRET"]


class GitHubAdapter(unittest.TestCase):
    def platform(self, reviews, actions=True):
        tmp = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
        json.dump({"pull_request": {"number": 7, "user": {"login": "builder-bot"},
                                    "head": {"sha": "abc"}, "base": {"sha": "base1", "ref": "main"}}}, tmp)
        tmp.close()
        env = {"GITHUB_EVENT_PATH": tmp.name, "GITHUB_REPOSITORY": "o/r", "GITHUB_EVENT_NAME": "pull_request",
               "GITHUB_ACTIONS": "true" if actions else "false"}
        return GitHubPlatform(".", env=env, fetch=lambda url: reviews)

    def test_only_current_head_approvals_count(self):
        reviews = [
            {"user": {"login": "verifier-bot"}, "state": "APPROVED", "commit_id": "old"},
            {"user": {"login": "ana"}, "state": "APPROVED", "commit_id": "abc"},
            {"user": {"login": "mo"}, "state": "APPROVED", "commit_id": "abc"},
            {"user": {"login": "mo"}, "state": "CHANGES_REQUESTED", "commit_id": "abc"},
            {"user": {"login": "x"}, "state": "COMMENTED", "commit_id": "abc"},
        ]
        p = self.platform(reviews)
        self.assertEqual(p.approvals(), ["ana"])
        self.assertEqual((p.author(), p.base(), p.trusted), ("builder-bot", "base1", True))

    def test_untrusted_outside_actions(self):
        self.assertFalse(self.platform([], actions=False).trusted)


class CommandLine(WithRepo):
    def test_read_commands_survive_a_broken_draft(self):
        self.repo.write("tasks/T-BROKEN.md", "---\nid: [not valid\n---\n")
        listing = run_cli("list", "--type", "task", cwd=self.repo.root)
        self.assertEqual(listing.returncode, 0, listing.stderr)
        self.assertIn("T-VALIDATOR", listing.stdout)
        self.assertIn("skipped tasks/T-BROKEN.md", listing.stderr)
        self.assertEqual(run_cli("context", "T-VALIDATOR", cwd=self.repo.root).returncode, 0)
        self.assertEqual(run_cli("validate", cwd=self.repo.root).returncode, 1)

    def test_new_claim_check_status(self):
        created = run_cli("new", "task", "Try the CLI", cwd=self.repo.root)
        self.assertIn("Created tasks/TASK-", created.stdout)
        claim = run_cli("claim", "T-VALIDATOR", cwd=self.repo.root, env={"CHIMERA_PRINCIPAL": "builder-bot"})
        self.assertEqual(claim.returncode, 0, claim.stderr)
        self.assertIn("claimed_by: builder-bot", self.repo.read("tasks/T-VALIDATOR.md"))
        check = run_cli("check", "T-VALIDATOR", cwd=self.repo.root)
        self.assertEqual(check.returncode, 0, check.stdout + check.stderr)
        self.assertIn("SENSITIVE", check.stdout)
        self.assertIn("is fresh", run_cli("status", "T-VALIDATOR", cwd=self.repo.root).stdout)
        self.repo.edit("src/bundles.py", '"""Validate', '"""Checks. Validate')
        self.assertIn("artifact changed: src/bundles.py", run_cli("status", "T-VALIDATOR", cwd=self.repo.root).stdout)

    def test_local_gate_is_provisional(self):
        self.repo.branch()
        self.repo.claim()
        self.repo.task("status", "accepted")
        self.repo.commit()
        out = run_cli("gate", "--platform", "local", "--base", "main", cwd=self.repo.root,
                      env={"CHIMERA_PRINCIPAL": "builder-bot", "CHIMERA_SIMULATED_APPROVALS": "verifier-bot"})
        self.assertIn("PROVISIONAL PASS", out.stdout, out.stdout + out.stderr)

    def test_due_and_codeowners(self):
        due = run_cli("--as-of", "2027-06-02", "due", cwd=self.repo.root)
        self.assertIn("OVERDUE 2027-06-01 review: R-AUDIO", due.stdout)
        self.assertIn("measure outcome: O-REWORK", due.stdout)
        owners = run_cli("codeowners", cwd=self.repo.root).stdout
        self.assertIn("/knowledge/rules/** @ana", owners)
        self.assertIn("/tests/acceptance/** @verifier-bot", owners)
        self.assertIn("/AGENTS.md @mo", owners)
        self.assertIn("/CLAUDE.md @mo", owners)
        self.assertIn("/.claude/skills/** @mo", owners)


class Package(unittest.TestCase):
    def test_bundled_example_and_starter_validate(self):
        for root in (EXAMPLE, EXAMPLES / "onboarding-guide", PACKAGE):
            out = run_cli("validate", cwd=root)
            self.assertEqual(out.returncode, 0, out.stdout + out.stderr)

    def test_every_skill_link_resolves(self):
        import re
        skills = PACKAGE / ".agents" / "skills" / "chimera"

        def headings_of(path):
            found = set()
            in_fence = False
            for line in path.read_text(encoding="utf-8-sig").splitlines():
                if re.match(r"^\s*(?:```|~~~)", line):
                    in_fence = not in_fence
                    continue
                if not in_fence:
                    m = re.match(r"^#{1,6}\s+(.+?)\s*#*\s*$", line)
                    if m:
                        slug = re.sub(r"[^a-z0-9 -]", "", m.group(1).strip().casefold()).replace(" ", "-")
                        found.add(slug)
            return found

        for md in skills.rglob("*.md"):
            for target in re.findall(r"\]\(([^)]+)\)", md.read_text(encoding="utf-8")):
                if re.match(r"[a-z][a-z0-9+.-]*:", target, re.I):
                    continue
                if target.startswith("#"):
                    anchor = target[1:]
                    self.assertIn(anchor, headings_of(md), f"{md}: broken anchor {target}")
                    continue
                file_part, _, anchor = target.partition("#")
                dest = (md.parent / file_part).resolve()
                self.assertTrue(dest.is_file(), f"{md}: broken link {target}")
                if anchor:
                    self.assertIn(anchor, headings_of(dest), f"{md}: broken anchor {target}")

    def test_common_routes_in_routing_reference_resolve(self):
        import re
        policy = Project(PACKAGE).policy
        skill_text = (PACKAGE / ".agents" / "skills" / "chimera" / "references" / "routing.md").read_text(encoding="utf-8")
        section = skill_text.split("### Common routes", 1)[1].split("\n## ", 1)[0]
        routes = sorted(set(re.findall(r"\b([a-z][a-z0-9-]*/[a-z][a-z0-9-]*)\b", section)))
        self.assertGreaterEqual(len(routes), 15)
        for route in routes:
            resolved = policy.resolve_skill(PACKAGE, route)
            self.assertNotIn("error", resolved, f"routing.md route {route}: {resolved}")

    def test_claude_stub_matches_canonical_and_no_symlinks_or_ds_store(self):
        import re
        import yaml
        canonical = PACKAGE / ".agents" / "skills" / "chimera" / "SKILL.md"
        stub = PACKAGE / ".claude" / "skills" / "chimera" / "SKILL.md"
        self.assertTrue(stub.is_file())
        self.assertFalse(stub.is_symlink())
        self.assertEqual((PACKAGE / "CLAUDE.md").read_text(encoding="utf-8").strip(), "@AGENTS.md")

        def desc_of(path):
            m = re.match(r"\A---\r?\n(.*?)\r?\n---", path.read_text(encoding="utf-8-sig"), re.S)
            self.assertIsNotNone(m, str(path))
            return yaml.safe_load(m.group(1))["description"]

        self.assertEqual(desc_of(stub), desc_of(canonical))
        for p in PACKAGE.rglob("*"):
            self.assertFalse(p.is_symlink(), f"unexpected symlink: {p}")
            self.assertNotEqual(p.name, ".DS_Store", f"unexpected .DS_Store: {p}")

    def test_skill_route_resolver_layouts_bom_crlf_and_mixed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(run_cli("--root", tmp, "init", "--kind", "document").returncode, 0)
            refs = root / ".agents" / "skills" / "chimera" / "references"
            refs.mkdir(parents=True, exist_ok=True)
            # Consolidated file with UTF-8 BOM, CRLF, and decoy ## inside nested and tab-indented code fences.
            content = (
                "# Build\r\n\r\n```markdown\r\n## implement\r\n```\r\n\r\n"
                "````markdown\r\n```markdown\r\n## nested\r\n```\r\n## sample\r\n````\r\n\r\n"
                "~~~~markdown\r\n\t~~~~\r\n## tabbed\r\n~~~~\r\n\r\n"
                "## implement\r\n\r\nReal section.\r\n\r\n## dup\r\n\r\nOne.\r\n\r\n## dup\r\n\r\nTwo.\r\n"
            )
            (refs / "build.md").write_bytes(b"\xef\xbb\xbf" + content.encode("utf-8"))
            # Legacy-only custom leaf (no ROUTER.md).
            (refs / "custom").mkdir()
            (refs / "custom" / "leaf.md").write_text("# Custom\n", encoding="utf-8")
            # Mixed layout: both build.md#implement and build/implement.md exist.
            (refs / "build").mkdir()
            (refs / "build" / "override.md").write_text("# Override\n", encoding="utf-8")
            (root / "knowledge" / "rules").mkdir(parents=True, exist_ok=True)
            (root / "knowledge" / "rules" / "R-ONE.md").write_text(
                "---\nid: R-ONE\ntype: rule\ntitle: One\nsummary: One.\nstatus: active\nauthority: Owner\nsource: Policy\n---\n",
                encoding="utf-8",
            )
            task = root / "knowledge" / "tasks" / "T-ROUTE.md"
            task.write_text(
                "---\nid: T-ROUTE\ntype: task\ntitle: Routes\nsummary: Check routes.\nstatus: ready\nowner: owner\n"
                "outcome: Works.\nskills: [build/implement, custom/leaf]\nacceptance:\n"
                "- id: AC-1\n  source: [R-ONE]\n  expect: ok\n  method: manual\n---\n",
                encoding="utf-8",
            )
            val = run_cli("--root", tmp, "validate")
            self.assertEqual(val.returncode, 0, val.stdout + val.stderr)
            ctx = run_cli("--root", tmp, "context", "T-ROUTE")
            self.assertEqual(ctx.returncode, 0, ctx.stdout + ctx.stderr)
            self.assertIn('read .agents/skills/chimera/references/build.md (common guidance and section "## implement")', ctx.stdout)
            self.assertIn("read .agents/skills/chimera/references/custom/leaf.md", ctx.stdout)
            self.assertNotIn("ROUTER.md", ctx.stdout)
            # Heading inside a nested code fence (3 backticks inside 4 backticks) must NOT resolve.
            task.write_text(task.read_text(encoding="utf-8").replace("build/implement", "build/sample"), encoding="utf-8")
            nested = run_cli("--root", tmp, "validate")
            self.assertEqual(nested.returncode, 1)
            self.assertIn("build/sample does not exist", nested.stdout)
            # A tab-indented fence inside a 4-tilde block must NOT close the fence (CommonMark: tab = 4 cols).
            task.write_text(task.read_text(encoding="utf-8").replace("build/sample", "build/tabbed"), encoding="utf-8")
            tabbed = run_cli("--root", tmp, "validate")
            self.assertEqual(tabbed.returncode, 1)
            self.assertIn("build/tabbed does not exist", tabbed.stdout)
            # Duplicate section fails validation.
            task.write_text(task.read_text(encoding="utf-8").replace("build/tabbed", "build/dup"), encoding="utf-8")
            dup = run_cli("--root", tmp, "validate")
            self.assertEqual(dup.returncode, 1)
            self.assertIn("duplicate '## dup'", dup.stdout)
            # Missing section names both paths tried.
            task.write_text(task.read_text(encoding="utf-8").replace("build/dup", "build/missing"), encoding="utf-8")
            miss = run_cli("--root", tmp, "validate")
            self.assertEqual(miss.returncode, 1)
            self.assertIn("build.md", miss.stdout)
            self.assertIn("build/missing.md", miss.stdout)
            # Mixed layout (both leaf and section) warns while resolving custom leaf first.
            (refs / "build" / "implement.md").write_text("# Custom override\n", encoding="utf-8")
            task.write_text(task.read_text(encoding="utf-8").replace("build/missing", "build/implement"), encoding="utf-8")
            mixed = run_cli("--root", tmp, "validate")
            self.assertEqual(mixed.returncode, 0, mixed.stdout + mixed.stderr)
            self.assertIn("exists in both", mixed.stdout)
            ctx2 = run_cli("--root", tmp, "context", "T-ROUTE")
            self.assertIn("read .agents/skills/chimera/references/build/implement.md", ctx2.stdout)

    def test_new_command_all_templates_custom_override_and_missing_fallback(self):
        from chimera_engine.records import TYPES
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(
                run_cli("--root", tmp, "init", "--kind", "document",
                        "--skills-root", str(PACKAGE / ".agents" / "skills" / "chimera")).returncode,
                0,
            )
            for kind in sorted(TYPES):
                res = run_cli("--root", tmp, "new", kind, f"Sample {kind}")
                self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
                rel = res.stdout.split("Created ")[1].split(" (")[0]
                text = (root / rel).read_text(encoding="utf-8")
                expected_status = "status: proposed" if kind in {"task", "decision"} else "status: draft"
                self.assertIn(expected_status, text, f"{kind}: {text}")
                self.assertIn(f'title: "Sample {kind}"', text)
            # Custom template override and missing-template fallback.
            custom_root = root / "custom-skills" / "assets" / "templates"
            custom_root.mkdir(parents=True)
            (custom_root / "rule.md").write_text(
                "---\nid: X\ntype: rule\ntitle: X\nsummary: Custom summary.\nstatus: draft\n---\n\n# Custom\n",
                encoding="utf-8",
            )
            self.assertEqual(
                run_cli("--root", tmp, "init", "--kind", "document", "--skills-root", "custom-skills", "--force").returncode,
                0,
            )
            r_custom = run_cli("--root", tmp, "new", "rule", "Custom rule")
            rel_c = r_custom.stdout.split("Created ")[1].split(" (")[0]
            self.assertIn("Custom summary.", (root / rel_c).read_text(encoding="utf-8"))
            r_fallback = run_cli("--root", tmp, "new", "task", "Fallback task")
            rel_f = r_fallback.stdout.split("Created ")[1].split(" (")[0]
            self.assertIn("WARN template missing", r_fallback.stderr)
            self.assertIn("status: proposed", (root / rel_f).read_text(encoding="utf-8"))

    def test_doctor_healthy_warnings_and_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Missing chimera.yml -> ERROR, exit 1.
            missing = run_cli("--root", tmp, "doctor")
            self.assertEqual(missing.returncode, 1)
            self.assertIn("ERROR policy:", missing.stdout)
            self.assertIn("Doctor: FAILED", missing.stdout)

            # Healthy initialized document project with full canonical skill -> OK, 0 warnings.
            self.assertEqual(run_cli("--root", tmp, "init", "--kind", "document").returncode, 0)
            skill_dir = root / ".agents" / "skills" / "chimera"
            self.assertTrue((skill_dir / "SKILL.md").is_file())
            healthy = run_cli("--root", tmp, "doctor")
            self.assertEqual(healthy.returncode, 0, healthy.stdout + healthy.stderr)
            self.assertIn("Doctor: OK (0 warning(s)).", healthy.stdout)

            # Valid Markdown links with titles, angle brackets with parens, multi-line inline code, and fenced code pass.
            skill_md = skill_dir / "SKILL.md"
            orig_skill = skill_md.read_text(encoding="utf-8")
            (skill_dir / "references" / "Guide (2).md").write_text("# Guide\n", encoding="utf-8")
            skill_md.write_text(
                orig_skill + '\n[Build](references/build.md "Build playbook") · [Verify](<references/verify.md>) · '
                '[G2](<references/Guide (2).md>) · `code starts here\n[example](references/missing.md)`\n\n'
                'Example `starts here\n[ref]:\n  references/missing.md\nends here` and [real](references/build.md).\n'
                '```markdown\n[Fake](references/nonexistent.md)\n```\n',
                encoding="utf-8",
            )
            fancy_links = run_cli("--root", tmp, "doctor")
            self.assertEqual(fancy_links.returncode, 0, fancy_links.stdout + fancy_links.stderr)
            self.assertIn("Doctor: OK (0 warning(s)).", fancy_links.stdout)
            # Reference-style link to a missing file (same line and next line) fails doctor.
            for ref_snippet in ("\n[broken-ref]: references/does-not-exist.md\n", "\n[broken-ref]:\n  references/does-not-exist.md\n"):
                skill_md.write_text(orig_skill + ref_snippet, encoding="utf-8")
                ref_bad = run_cli("--root", tmp, "doctor")
                self.assertEqual(ref_bad.returncode, 1, ref_snippet + ref_bad.stdout)
                self.assertIn("broken link", ref_bad.stdout)
            (skill_dir / "references" / "Guide (2).md").unlink()
            skill_md.write_text(orig_skill, encoding="utf-8")

            # Plain-text path with leading dot in AGENTS.md (.agents/skills/chimera/SKILL.md) passes without backticks.
            orig_agents = (root / "AGENTS.md").read_text(encoding="utf-8")
            (root / "AGENTS.md").write_text("Read .agents/skills/chimera/SKILL.md.\n", encoding="utf-8")
            plain_dot = run_cli("--root", tmp, "doctor")
            self.assertEqual(plain_dot.returncode, 0, plain_dot.stdout + plain_dot.stderr)
            self.assertIn("Doctor: OK (0 warning(s)).", plain_dot.stdout)
            (root / "AGENTS.md").write_text(orig_agents, encoding="utf-8")

            # Deleted playbook referenced by canonical SKILL.md -> ERROR, exit 1.
            (skill_dir / "references" / "build.md").unlink()
            broken_link = run_cli("--root", tmp, "doctor")
            self.assertEqual(broken_link.returncode, 1)
            self.assertIn("broken link", broken_link.stdout)
            shutil.copy2(PACKAGE / ".agents" / "skills" / "chimera" / "references" / "build.md",
                         skill_dir / "references" / "build.md")

            # Invalid canonical SKILL.md (missing front matter or required fields) -> ERROR, exit 1.
            (skill_dir / "SKILL.md").write_text("# No front matter\n", encoding="utf-8")
            bad_fm = run_cli("--root", tmp, "doctor")
            self.assertEqual(bad_fm.returncode, 1)
            self.assertIn("missing YAML front matter", bad_fm.stdout)
            (skill_dir / "SKILL.md").write_text("---\ndescription: \"Only desc\"\n---\n", encoding="utf-8")
            no_name = run_cli("--root", tmp, "doctor")
            self.assertEqual(no_name.returncode, 1)
            self.assertIn("nonempty 'name'", no_name.stdout)
            shutil.copy2(PACKAGE / ".agents" / "skills" / "chimera" / "SKILL.md", skill_dir / "SKILL.md")

            # AGENTS.md suffix collision (archive/.agents/skills/chimera/SKILL.md) and .bak suffix both warn.
            (root / "AGENTS.md").write_text("# Old\nRead `archive/.agents/skills/chimera/SKILL.md` and `.agents/skills/chimera/SKILL.md.bak`.\n", encoding="utf-8")
            (root / "CLAUDE.md").write_text("# Custom\n", encoding="utf-8")
            (root / ".claude" / "skills" / "chimera" / "SKILL.md").write_text(
                "---\nname: chimera\ndescription: \"Different\"\n---\n\nWrong target.\n", encoding="utf-8"
            )
            (root / ".gitignore").write_text(".chimera/local/\n", encoding="utf-8")
            warned = run_cli("--root", tmp, "doctor")
            self.assertEqual(warned.returncode, 0, warned.stdout + warned.stderr)
            self.assertIn("AGENTS.md does not reference .agents/skills/chimera/SKILL.md", warned.stdout)
            self.assertIn("@AGENTS.md", warned.stdout)
            self.assertIn("does not point to .agents/skills/chimera/SKILL.md", warned.stdout)
            self.assertIn("description differs", warned.stdout)
            self.assertIn("__pycache__/", warned.stdout)

            # Claude stub symlinked directly to canonical SKILL.md still triggers symlink warning.
            stub_path = root / ".claude" / "skills" / "chimera" / "SKILL.md"
            stub_path.unlink()
            stub_path.symlink_to(skill_dir / "SKILL.md")
            sym_warn = run_cli("--root", tmp, "doctor")
            self.assertEqual(sym_warn.returncode, 0, sym_warn.stdout + sym_warn.stderr)
            self.assertIn("is a symlink", sym_warn.stdout)
            stub_path.unlink()

            # Missing .gitignore outside Git triggers warning.
            (root / ".gitignore").unlink()
            no_ig = run_cli("--root", tmp, "doctor")
            self.assertEqual(no_ig.returncode, 0, no_ig.stdout + no_ig.stderr)
            self.assertIn(".gitignore missing", no_ig.stdout)

            # Software starter with no checks configured warns clearly.
            self.assertEqual(run_cli("--root", tmp, "init", "--kind", "software", "--force").returncode, 0)
            sw = run_cli("--root", tmp, "doctor")
            self.assertEqual(sw.returncode, 0, sw.stdout + sw.stderr)
            self.assertIn("checks: none configured", sw.stdout)

            # Local always command check without covers: warns clearly.
            yml = root / "chimera.yml"
            yml.write_text(
                yml.read_text(encoding="utf-8").replace(
                    "always: []",
                    "  smoke:\n    command: [python3, -c, \"print(1)\"]\nalways: [smoke]",
                ),
                encoding="utf-8",
            )
            no_cov = run_cli("--root", tmp, "doctor")
            self.assertEqual(no_cov.returncode, 0, no_cov.stdout + no_cov.stderr)
            self.assertIn("has no covers: list", no_cov.stdout)

            # Missing canonical SKILL.md -> ERROR, exit 1.
            (skill_dir / "SKILL.md").unlink()
            no_skill = run_cli("--root", tmp, "doctor")
            self.assertEqual(no_skill.returncode, 1)
            self.assertIn("ERROR skill: canonical entry missing", no_skill.stdout)

    def test_doctor_policy_types_and_encoding_resilience(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(run_cli("--root", tmp, "init", "--kind", "document").returncode, 0)
            self.assertTrue((root / ".agents" / "skills" / "chimera" / "SKILL.md").is_file())

            # UTF-8 BOM in .gitignore must not cause a false warning.
            (root / ".gitignore").write_bytes(b"\xef\xbb\xbf/.chimera/local/\n__pycache__/\n/.claude/settings.local.json\n")
            bom_ok = run_cli("--root", tmp, "doctor")
            self.assertEqual(bom_ok.returncode, 0, bom_ok.stdout + bom_ok.stderr)
            self.assertIn("Doctor: OK (0 warning(s)).", bom_ok.stdout)

            # Invalid UTF-8 in CLAUDE.md and .gitignore must warn and still finish with a summary (never exit 2).
            (root / "CLAUDE.md").write_bytes(b"\xff\xfeinvalid")
            (root / ".gitignore").write_bytes(b"\xff\xfeinvalid")
            bad_enc = run_cli("--root", tmp, "doctor")
            self.assertEqual(bad_enc.returncode, 0, bad_enc.stdout + bad_enc.stderr)
            self.assertIn("unreadable CLAUDE.md", bad_enc.stdout)
            self.assertIn("unreadable .gitignore", bad_enc.stdout)
            self.assertIn("Doctor: OK", bad_enc.stdout)

            # GitHub mode with empty authority: {} and empty always warns on unprotected bridges without mentioning finish.
            (root / "CLAUDE.md").write_text("@AGENTS.md\n", encoding="utf-8")
            (root / "chimera.yml").write_text(
                "version: 1\nworkflow: github\nskills_root: .agents/skills/chimera\nauthority: {}\n"
                "artifacts:\n  exclude: [CLAUDE.md, \".claude/**\"]\n"
                "checks:\n  c1:\n    builtin: exists\n    files: [PROJECT.md]\nalways: []\n",
                encoding="utf-8",
            )
            gh = run_cli("--root", tmp, "doctor")
            self.assertEqual(gh.returncode, 0, gh.stdout + gh.stderr)
            self.assertIn("protect AGENTS.md, CLAUDE.md, .claude/skills/chimera/SKILL.md", gh.stdout)
            self.assertNotIn("direct finish", gh.stdout)

            # environment.files: null must not crash compute() in fingerprint.py.
            import subprocess
            null_env_dir = root / "null-env"
            self.assertEqual(run_cli("--root", str(null_env_dir), "init", "--kind", "document").returncode, 0)
            (null_env_dir / "chimera.yml").write_text(
                (null_env_dir / "chimera.yml").read_text(encoding="utf-8").replace("files: []", "files:"),
                encoding="utf-8",
            )
            (null_env_dir / "knowledge" / "rules").mkdir(parents=True, exist_ok=True)
            (null_env_dir / "knowledge" / "rules" / "R-N.md").write_text(
                "---\nid: R-N\ntype: rule\ntitle: N\nsummary: N.\nstatus: active\nauthority: O\nsource: P\n---\n",
                encoding="utf-8",
            )
            (null_env_dir / "knowledge" / "tasks" / "T-N.md").write_text(
                "---\nid: T-N\ntype: task\ntitle: N\nsummary: N.\nstatus: ready\nowner: o\noutcome: ok\n"
                "acceptance:\n- id: AC-1\n  source: [R-N]\n  expect: ok\n  method: manual\n---\n",
                encoding="utf-8",
            )
            subprocess.run(["git", "init", "-q"], cwd=null_env_dir, check=True)
            subprocess.run(["git", "config", "user.email", "t@example.invalid"], cwd=null_env_dir, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=null_env_dir, check=True)
            subprocess.run(["git", "add", "."], cwd=null_env_dir, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=null_env_dir, check=True)
            prints = compute(Project(null_env_dir), "T-N")
            self.assertIn("environment", prints)

            # Bad policy field types produce clean ERROR policy: with exit 1 and no traceback.
            for bad_yml in (
                "version: 1\nskills_root: null\n",
                "version: 1\nskills_root: 5\n",
                "version: 1\nskills_root: .agents/skills/chimera\nchecks: [smoke]\n",
                "version: 1\nskills_root: .agents/skills/chimera\nprincipals:\n  a: {kind: [human]}\n",
                "version: 1\nskills_root: .agents/skills/chimera\nauthority:\n  arch: {role: maintainer, paths: [null]}\n",
                "version: 1\nskills_root: .agents/skills/chimera\nchecks:\n  c1: {command: [echo, hi], env: [1]}\n",
                "version: 1\nskills_root: .agents/skills/chimera\nenvironment:\n  files: \"x\"\n",
                "version: 1\nskills_root: .agents/skills/chimera\nenvironment:\n  commands: [x]\n",
            ):
                (root / "chimera.yml").write_text(bad_yml, encoding="utf-8")
                res = run_cli("--root", tmp, "doctor")
                self.assertEqual(res.returncode, 1, bad_yml + res.stdout + res.stderr)
                self.assertIn("ERROR policy:", res.stdout)
                self.assertNotIn("Traceback", res.stderr)

    def test_doctor_skills_root_paths_git_ignore_and_readonly(self):
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Equivalent ./.claude/skills/chimera must NOT create a self-referencing stub.
            res = run_cli("--root", tmp, "init", "--kind", "document", "--no-bootstrap", "--skills-root", "./.claude/skills/chimera")
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertFalse((root / ".claude" / "skills" / "chimera" / "SKILL.md").exists())

            # YAML-ambiguous directory names (2026, on) are quoted cleanly on init.
            for tricky in ("2026", "on"):
                sub = root / f"tricky-{tricky}"
                res_tricky = run_cli("--root", str(sub), "init", "--kind", "document", "--skills-root", tricky)
                self.assertEqual(res_tricky.returncode, 0, f"{tricky}: {res_tricky.stdout}{res_tricky.stderr}")

            # Absolute skills_root inside root (including glob brackets) generates escaped repo-relative rules.
            abs_dir = root / "abs-github"
            abs_inside = str((abs_dir / "skills[old]").resolve())
            res_abs = run_cli("--root", str(abs_dir), "init", "--kind", "document", "--workflow", "github",
                              "--skills-root", abs_inside)
            self.assertEqual(res_abs.returncode, 0, res_abs.stdout + res_abs.stderr)
            pol_abs = Project(abs_dir).policy
            self.assertTrue(pol_abs.classify("skills[old]/references/build.md"))
            from chimera_engine.records import matches as _matches
            self.assertTrue(_matches("skills[old]/references/build.md", pol_abs.artifacts_exclude))

            # Skills folder with spaces works cleanly with init and doctor.
            space_dir = root / "with-spaces"
            self.assertEqual(run_cli("--root", str(space_dir), "init", "--kind", "document",
                                     "--skills-root", "Team Skills").returncode, 0)
            self.assertTrue((space_dir / "Team Skills" / "SKILL.md").is_file())
            sp_doc = run_cli("--root", str(space_dir), "doctor")
            self.assertEqual(sp_doc.returncode, 0, sp_doc.stdout + sp_doc.stderr)
            self.assertIn("Doctor: OK (0 warning(s)).", sp_doc.stdout)

            # Backslash skills_root normalizes cleanly to forward slashes (and Policy normalizes saved backslashes).
            res_bs = run_cli("--root", tmp, "init", "--kind", "document", "--skills-root", r".agents\skills\chimera", "--force")
            self.assertEqual(res_bs.returncode, 0, res_bs.stdout + res_bs.stderr)
            self.assertIn('skills_root: ".agents/skills/chimera"', (root / "chimera.yml").read_text(encoding="utf-8"))

            # Equivalent absolute, ./, and saved backslash skills_root paths produce zero false warnings.
            self.assertTrue((root / ".agents" / "skills" / "chimera" / "SKILL.md").is_file())
            (root / "AGENTS.md").write_text(
                (root / "AGENTS.md").read_text(encoding="utf-8").replace(".claude/skills/chimera", ".agents/skills/chimera"),
                encoding="utf-8",
            )
            for variant in ("./.agents/skills/chimera/", r".agents\skills\chimera", str((root / ".agents" / "skills" / "chimera").resolve())):
                yml_text = (root / "chimera.yml").read_text(encoding="utf-8")
                yml_lines = [f"skills_root: {json.dumps(variant)}" if l.startswith("skills_root:") else l for l in yml_text.splitlines()]
                (root / "chimera.yml").write_text("\n".join(yml_lines) + "\n", encoding="utf-8")
                doc = run_cli("--root", tmp, "doctor")
                self.assertEqual(doc.returncode, 0, f"{variant}: {doc.stdout}{doc.stderr}")
                self.assertIn("Doctor: OK (0 warning(s)).", doc.stdout, f"{variant}: {doc.stdout}")

            # Real Git repo (including nested project with tracked .claude/settings.local.json).
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.email", "t@example.invalid"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=root, check=True)
            (root / ".gitignore").write_text("/.chimera/local/\n__pycache__/\n/.claude/settings.local.json\n", encoding="utf-8")
            git_ok = run_cli("--root", tmp, "doctor")
            self.assertEqual(git_ok.returncode, 0, git_ok.stdout + git_ok.stderr)
            self.assertIn("Git ignores local state", git_ok.stdout)
            (root / ".gitignore").write_text(".chimera/local/\n__pycache__/\n.claude/settings.local.json\n!.claude/settings.local.json\n", encoding="utf-8")
            git_neg = run_cli("--root", tmp, "doctor")
            self.assertEqual(git_neg.returncode, 0, git_neg.stdout + git_neg.stderr)
            self.assertIn("Git does not ignore .claude/settings.local.json", git_neg.stdout)

            # Nested project inside parent Git repo detects tracked .claude/settings.local.json and nested __pycache__.
            nested = root / "subproj"
            self.assertEqual(run_cli("--root", str(nested), "init", "--kind", "document").returncode, 0)
            self.assertTrue((nested / ".agents" / "skills" / "chimera" / "SKILL.md").is_file())
            (nested / ".claude" / "settings.local.json").write_text("{}\n", encoding="utf-8")
            (nested / "src" / "__pycache__").mkdir(parents=True)
            (nested / "src" / "__pycache__" / "mod.pyc").write_bytes(b"pyc")
            subprocess.run(["git", "add", "-f", "subproj/.claude/settings.local.json", "subproj/src/__pycache__/mod.pyc"],
                           cwd=root, check=True)
            nested_doc = run_cli("--root", str(nested), "doctor")
            self.assertEqual(nested_doc.returncode, 0, nested_doc.stdout + nested_doc.stderr)
            self.assertIn("__pycache__/", nested_doc.stdout)
            self.assertIn(".claude/settings.local.json", nested_doc.stdout)
            self.assertIn("is tracked by Git", nested_doc.stdout)
            self.assertNotIn("Git does not ignore", nested_doc.stdout)

        # Clean checkout read-only guarantee: running tools/chimera.py doctor writes ZERO files (no __pycache__/.pyc).
        with tempfile.TemporaryDirectory() as clean_tmp:
            clean = Path(clean_tmp) / "pkg"
            shutil.copytree(
                PACKAGE,
                clean,
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".chimera", ".DS_Store"),
            )
            before = sorted(str(p.relative_to(clean)) for p in clean.rglob("*"))
            proc = subprocess.run([sys.executable, str(clean / "tools" / "chimera.py"), "doctor"],
                                  cwd=clean, text=True, capture_output=True)
            after = sorted(str(p.relative_to(clean)) for p in clean.rglob("*"))
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual(before, after, f"doctor wrote files: {set(after) - set(before)}")


if __name__ == "__main__":
    unittest.main()
