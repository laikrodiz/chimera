---
name: chimera-check
description: Only on explicit chimera-check requests. Assess existing work without edits.
disable-model-invocation: true
---
# Check

Apply `SKILL.md` and `references/check.md` from the project's `skills_root` in `chimera.yml` (default `.agents/skills/chimera`). Keep its rules, version, checker and required approvals. For an older project, read only the missing procedure from `~/.agents/skills/chimera`. Without a project, read both there. Stop if unavailable. No implied setup, upgrade or delivery.
