"""Migration preview and the target repository's actual Git visibility."""

import json
import os
import subprocess
import unittest
from unittest.mock import patch

import test_v290
from chimera_engine import install
from chimera_engine.records import ChimeraError, Project


class MigrationVisibility(unittest.TestCase):
    fixture = test_v290.Adoption
    put = fixture.put
    call = fixture.call
    proposal = fixture.proposal
    preview = fixture.preview
    tool = fixture.tool
    decide = fixture.decide
    record = "knowledge/rules/RULE-001.md"

    def setUp(self):
        self.fixture.setUp(self)
        env = patch.dict(os.environ, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=str(self.base / "gitconfig"))
        env.start()
        self.addCleanup(env.stop)
        self.git("init", "-q")
        self.git("add", ".github/workflows/test.yml")
        self.excludes = self.root / ".git/info/exclude"

    def git(self, *args):
        return subprocess.check_output(["git", "--no-optional-locks", *args], cwd=self.root, text=True)

    def spec_with_rule(self):
        spec = self.proposal()
        spec["records"][0].update(id="RULE-001", type="rule", authority="Owner", source="Policy", paths=["src/**"])
        return spec

    def blocked(self, spec, *hints):
        before = test_v290.files(self.root)
        message = self.preview(spec, ok=False)
        self.assertIn("Git", message)
        for hint in hints:
            self.assertIn(hint, message)
        self.assertNotIn("DO_NOT_SHOW", message)
        self.assertEqual(test_v290.files(self.root), before)
        self.assertFalse(self.tool().pending_path(self.root).exists())
        self.assertFalse((self.root / "old sdlc").exists())
        return message

    def test_root_deny_reports_the_rule_and_cause_before_consent(self):
        self.excludes.write_text("# local only\n/*\n!/public/\n")
        message = self.blocked(
            self.spec_with_rule(),
            self.record,
            "/*",
            "info/exclude:2",
            ".agents/",
            ".claude/",
            ".chimera/",
            "tests/",
            "src/",
            "PROJECT.md",
            "chimera.yml",
        )
        self.assertIn("exception", message.lower())
        self.assertIn("private", message.lower())
        self.assertLess(len(message), 1600)

    def test_global_ignore_and_nested_ignore_use_the_actual_sources(self):
        rules = self.base / "global ignore"
        rules.write_text("**/RULE-*.md\n")
        self.git("config", "--global", "core.excludesFile", str(rules))
        self.blocked(self.spec_with_rule(), self.record, "global ignore:1", "**/RULE-*.md")
        rules.write_text("")
        self.put("knowledge/.gitignore", "rules/\n")
        self.blocked(self.spec_with_rule(), self.record, "knowledge/.gitignore:1")

    def test_every_shared_component_is_checked(self):
        spec = self.spec_with_rule()
        for path in (
            ".chimera/chimera.py",
            ".chimera/chimera_engine/records.py",
            ".chimera/install.json",
            ".agents/skills/chimera/references/build.md",
            ".claude/skills/chimera/SKILL.md",
            "chimera.yml",
            "CLAUDE.md",
            "PROJECT.md",
            "AGENTS.md",
        ):
            with self.subTest(path=path):
                self.excludes.write_text("/" + path + "\n")
                self.blocked(spec, path)

    def test_builtin_command_and_mixed_glob_cannot_hide_a_check_input(self):
        self.put("src/other file.py", "pass")
        self.put("tools/run.py", "raise RuntimeError('preview ran project code')")
        spec = self.spec_with_rule()
        spec["checks"]["unit"]["covers"] = ["src/*.py", "tests/test_main.py"]
        spec["checks"]["unit"]["command"] = ["python3", "-B", "./tools/run.py"]
        spec["checks"]["docs"] = dict(builtin="exists", files=["docs/PROJECT.md"])
        for name in ("src/other file.py", "tests/test_main.py", "tools/run.py", "docs/PROJECT.md"):
            with self.subTest(name=name):
                self.excludes.write_text("/" + name + "\n")
                self.blocked(spec, name, "docs" if name.startswith("docs/") else "unit")

    def test_tracked_inputs_and_negated_patterns_remain_visible(self):
        self.git("add", "src/main.py")
        self.excludes.write_text("/src/\n/tests/*\n!/tests/test_main.py\n/ledger.csv\n")
        before = test_v290.files(self.root)
        ticket = self.preview(self.spec_with_rule())["id"]
        self.assertEqual(before, test_v290.files(self.root))
        self.decide(ticket)
        self.assertIn("RULE-001", Project(self.root).records)
        self.assertTrue(self.git("check-ignore", "old sdlc/originals.zip", ".chimera/local/test-inputs.json"))
        self.decide(json.loads(self.call("--rollback"))["id"], rollback=True)
        self.assertEqual(before, test_v290.files(self.root))

    def test_ignored_existing_record_is_not_an_input_to_the_staged_project(self):
        self.excludes.write_text("/knowledge/rules/private.md\n")
        self.put("knowledge/rules/private.md", "Private notes without any front matter")
        self.decide(self.preview(self.spec_with_rule())["id"])
        self.assertEqual(list(Project(self.root).records), ["RULE-001"])

    def test_real_negation_overrides_simplified_staging_rules(self):
        self.put(".gitignore", ".env\n/knowledge/rules/*.md\n")
        self.put("knowledge/.gitignore", "!rules/*.md\n")
        self.decide(self.preview(self.spec_with_rule())["id"])
        self.assertIn("RULE-001", Project(self.root).records)

    def test_required_input_hidden_after_preview_blocks_before_any_project_write(self):
        ticket = self.preview(self.spec_with_rule())["id"]
        self.excludes.write_text("tests/test_main.py\n")
        before = test_v290.files(self.root)
        with patch.object(install, "replace", side_effect=AssertionError("started installation")):
            with self.assertRaisesRegex(ChimeraError, "tests/test_main.py"):
                self.decide(ticket)
        self.assertEqual(test_v290.files(self.root), before)
        self.excludes.write_text("")
        with self.assertRaisesRegex(ChimeraError, "no pending preview"):
            self.decide(ticket)
        self.decide(self.preview(self.spec_with_rule())["id"])

    def test_visibility_change_without_an_edit_also_invalidates_the_preview(self):
        self.excludes.write_text("docs/PROJECT.md\n")
        ticket = self.preview(self.spec_with_rule())["id"]
        self.excludes.write_text("")
        before = test_v290.files(self.root)
        self.assertIn("changed", self.call("--plan", self.spec, "--reply", ticket, "Yes", ok=False))
        self.assertEqual(test_v290.files(self.root), before)

    def test_comment_only_git_change_does_not_invalidate_consent(self):
        ticket = self.preview(self.spec_with_rule())["id"]
        self.excludes.write_text("# no visibility change\n/unused-path\n")
        self.decide(ticket)
        self.assertIn("RULE-001", Project(self.root).records)

    def test_subproject_uses_parent_repository_rules_with_project_relative_paths(self):
        project = self.root / "manual"
        project.mkdir()
        for path in self.root.iterdir():
            if path.name != ".git" and path != project:
                path.rename(project / path.name)
        self.root = project
        self.excludes.write_text("/manual/knowledge/\n")
        self.blocked(self.spec_with_rule(), self.record, "info/exclude:1")
        self.excludes.write_text("/another-project/knowledge/\n")
        self.decide(self.preview(self.spec_with_rule())["id"])
        self.assertIn("RULE-001", Project(self.root).records)

    def test_hidden_unrelated_tests_stay_out_of_public_check_baseline(self):
        self.put("tests/test_personal.py", "excluded work")
        self.excludes.write_text("/tests/test_personal.py\n")
        self.decide(self.preview(self.spec_with_rule())["id"])
        saved = json.loads((self.root / ".chimera/local/test-inputs.json").read_text())
        self.assertIn("tests/test_main.py", saved)
        self.assertNotIn("tests/test_personal.py", saved)

    def test_root_ignore_names_the_line_instead_of_reporting_unknown_record(self):
        self.put(".gitignore", ".env\n/knowledge/rules/\n")
        message = self.blocked(self.spec_with_rule(), self.record, ".gitignore:2")
        self.assertNotIn("unknown record", message)

    def test_broken_git_metadata_is_not_treated_as_an_unversioned_project(self):
        spec = self.spec_with_rule()
        (self.root / ".git/index").write_bytes(b"corrupt")
        self.blocked(spec)

    def test_existing_check_scripts_use_their_project_relative_path(self):
        self.put("tools/check.py", "raise RuntimeError('preview ran project code')")
        self.put("vendor/check.py", "raise RuntimeError('preview ran project code')")
        self.excludes.write_text("/tools/\n/vendor/\n")
        for arg in ("src/../tools/check.py", str(self.root / "tools/check.py"), "vendor/check.py"):
            with self.subTest(arg=arg):
                spec = self.spec_with_rule()
                spec["checks"]["unit"]["command"] = ["python3", arg]
                self.blocked(spec, "unit", "vendor/check.py" if arg.startswith("vendor") else "tools/check.py")

    def test_record_inside_an_embedded_repository_is_not_shared(self):
        self.git("init", "-q", "knowledge")
        self.blocked(self.spec_with_rule(), self.record, "nested")

    def test_explicit_private_or_linked_script_never_silently_disappears(self):
        self.put("tools/test_password.py", "DO_NOT_SHOW")
        self.put("tools/check.py", "raise RuntimeError('preview ran project code')")
        (self.root / "alias.py").symlink_to("tools/check.py")
        (self.root / "runners").symlink_to("tools", target_is_directory=True)
        self.excludes.write_text("tools/\n")
        for arg, hint in [
            ("tools/test_password.py", "private"),
            ("alias.py", "link"),
            ("runners/check.py", "link"),
        ]:
            with self.subTest(arg=arg):
                spec = self.spec_with_rule()
                spec["checks"]["unit"]["command"] = ["python3", arg]
                before = test_v290.files(self.root)
                self.assertIn(hint, self.preview(spec, ok=False).lower())
                self.assertEqual(test_v290.files(self.root), before)
                self.assertFalse(self.tool().pending_path(self.root).exists())

    def test_explicit_script_outside_normal_inventory_is_bound_to_approval(self):
        self.put("vendor/check.py", "pass")
        self.excludes.write_text("vendor/\n")
        self.git("add", "-f", "vendor/check.py")
        spec = self.spec_with_rule()
        spec["checks"]["unit"]["command"] = ["python3", "vendor/check.py"]
        ticket = self.preview(spec)["id"]
        self.put("vendor/check.py", "raise RuntimeError('changed')")
        before = test_v290.files(self.root)
        self.assertIn("changed", self.call("--plan", self.spec, "--reply", ticket, "Yes", ok=False))
        self.assertEqual(test_v290.files(self.root), before)
        self.decide(self.preview(spec)["id"])
        self.assertIn("RULE-001", Project(self.root).records)

    def test_private_recovery_paths_must_not_already_be_tracked(self):
        for name in ("old sdlc/originals.zip", ".chimera/local/test-inputs.json"):
            with self.subTest(name=name):
                self.put(name, "tracked placeholder")
                self.git("add", "-f", "--", name)
                path = self.root / name
                path.unlink()
                path.parent.rmdir()
                if path.parent.parent != self.root:
                    path.parent.parent.rmdir()
                self.blocked(self.spec_with_rule(), name, "private")
                self.git("rm", "--cached", "-f", "--", name)

    def test_visibility_change_during_installation_rolls_back(self):
        ticket = self.preview(self.spec_with_rule())["id"]
        before = test_v290.files(self.root)
        change = install.write

        def intervene(path, body, *args):
            change(path, body, *args)
            if path == self.root / "chimera.yml" and body is not None:
                self.excludes.write_text("/tests/\n")

        with patch.object(install, "write", side_effect=intervene):
            with self.assertRaisesRegex(ChimeraError, "tests/test_main.py"):
                self.decide(ticket)
        before[".git/info/exclude"] = (b"/tests/\n", before[".git/info/exclude"][1])
        self.assertEqual(test_v290.files(self.root), before)
