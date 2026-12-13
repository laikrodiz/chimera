"""Starter policies for `chimera init`: a project kind and a team shape.

Kinds differ in where deliverables live and which built-in checks are useful from day one.
Team shapes differ in who may sign off. Everything here is a starting point; edit chimera.yml.
"""

from __future__ import annotations

KINDS = {
    "software": {
        "about": "applications, services, scripts, automations",
        "deliverables": ["src/**"],
        "verification": ['"tests/acceptance/**"'],
        "checks": """  # Replace with your real test command; add it to `always` once it exists.
  # unit-tests:
  #   command: [python3, -m, unittest, discover, -s, tests]
  #   covers: ["src/**"]        # required for file coverage; use ["*"] for a project-wide suite
  #   env: []                   # optional: extra environment variable names to pass through
  #   timeout: 600
  #   retries: 2
""",
        "always": "[]",
        "coverage": "# Code needs a command check (a manual observation's covers: does not count).\ncoverage: {code_requires_command_check: true}\n",
    },
    "document": {
        "about": "guides, policies, courses, books, marketing copy, scripts for media",
        "deliverables": ["deliverables/**"],
        "verification": ['"checks/**"'],
        "checks": """  no-placeholders:
    builtin: phrases
    files: ["deliverables/*.md"]
    forbid: [TODO, TBD, "lorem ipsum", "[citation needed]", XXX]
    allow_none: true
  links-resolve:
    builtin: links
    files: ["deliverables/*.md"]
    allow_none: true
""",
        "always": "[no-placeholders, links-resolve]",
    },
    "process": {
        "about": "operating procedures, business workflows, team or organizational changes",
        "deliverables": ["procedures/**"],
        "verification": ['"checks/**"'],
        "checks": """  procedure-shape:
    builtin: sections
    files: ["procedures/*.md"]
    require: [Purpose, Owner, Steps, Exceptions]
    allow_none: true
  no-placeholders:
    builtin: phrases
    files: ["procedures/*.md"]
    forbid: [TODO, TBD, XXX]
    allow_none: true
""",
        "always": "[procedure-shape, no-placeholders]",
    },
    "research": {
        "about": "analyses, reports, studies, data sets, recommendations",
        "deliverables": ["deliverables/**", "data/**"],
        "verification": ['"checks/**"'],
        "checks": """  report-shape:
    builtin: sections
    files: ["deliverables/*.md"]
    require: [Question, Method, Findings, Limitations]
    allow_none: true
  no-placeholders:
    builtin: phrases
    files: ["deliverables/*.md"]
    forbid: [TODO, TBD, "[citation needed]", XXX]
    allow_none: true
  # data-shape:
  #   builtin: table
  #   files: ["data/*.csv"]
  #   columns: [id, date, value, source]
  #   nonempty: [id, source]
""",
        "always": "[report-shape, no-placeholders]",
    },
    "general": {
        "about": "anything else: events, campaigns, purchases, hardware, mixed work",
        "deliverables": ["deliverables/**"],
        "verification": ['"checks/**"'],
        "checks": """  no-placeholders:
    builtin: phrases
    files: ["deliverables/*.md"]
    forbid: [TODO, TBD, XXX]
    allow_none: true
""",
        "always": "[no-placeholders]",
    },
}

SOLO = """principals:
  {me}:{pad} {{kind: human, roles: [product-owner, maintainer, verifier, reviewer]}}
  builder-bot:{pad2} {{kind: agent, roles: [builder]}}            # your building agent's login
  verifier-bot:{pad3} {{kind: agent, roles: [verifier, reviewer]}} # a second agent identity, fresh context

# Standard and rigorous task acceptance require the human owner.
# Rigorous work also needs one independent review: yours if an agent wrote it, the verifier's if you did.
acceptance:
  lightweight: {{reviews: 0}}
  standard:    {{reviews: 0, human_role: product-owner, author_may_fill: true}}
  rigorous:    {{reviews: 1, human_role: product-owner, author_may_fill: true}}
"""

TEAM = """principals: {}
#  alex:          {kind: human, roles: [product-owner, reviewer]}
#  sam:           {kind: human, roles: [maintainer, verifier, reviewer]}
#  builder-bot:   {kind: agent, roles: [builder]}
#  verifier-bot:  {kind: agent, roles: [verifier, reviewer]}

# Team: someone other than the author reviews. Rigorous work needs a human product owner too.
acceptance:
  lightweight: {reviews: 0}
  standard:    {reviews: 1}
  rigorous:    {reviews: 1, human_role: product-owner}
"""

POLICY = """# Chimera policy ({kind}: {about}). Local completion reads the saved task requirements.
version: 1
workflow: {workflow}
knowledge_dirs: [knowledge]   # tasks live in knowledge/tasks/
skills_root: {skills_root_yaml}
base: main

{people}
# These classes identify governing files. GitHub mode also uses them for role checks.
authority:
  intent:
    role: product-owner
    paths: [PROJECT.md, "knowledge/business/**", "knowledge/product/**", "knowledge/rules/**",
            "knowledge/decisions/**", "knowledge/policies/**"]
  architecture:
    role: maintainer
    paths: ["knowledge/components/**", "knowledge/processes/**", {skills_glob},
            "AGENTS.md", "CLAUDE.md", ".claude/skills/**"]
  verification:
    role: verifier
    paths: [chimera.yml, ".github/**", ".chimera/chimera.py", ".chimera/chimera_engine/**", {verification}]
contract_role: product-owner

# Where the work itself lives: {deliverables}
acceptance_tests: [{verification}]
artifacts:
  exclude: [README.md, PROJECT.md, AGENTS.md, CLAUDE.md, ".claude/**", "evidence/**",
            {skills_glob}, ".chimera/chimera.py", ".chimera/chimera_engine/**"]
environment:
  files: []
  commands: {{}}

# Checks: `command` runs a program; `builtin` runs a file check inside the trusted engine
# (exists, sections, phrases, links, words, table). See {skills_root}/references/records.md.
checks:
{checks}always: {always}
waivers: []
context: {{max_chars: 16000}}
planning: required
{coverage}"""

PROJECT = """# {title}

## Purpose

What this project is for and who benefits. Replace this paragraph.

## Kind

{kind}: {about}. Deliverables live in {deliverables}.

## Working agreement

Agents follow `{skills_root}/SKILL.md`. Rules, decisions and acceptance contracts live in
`knowledge/` (tasks in `knowledge/tasks/`). Chimera's own runtime lives in `.chimera/`. Follow the workflow selected in `chimera.yml`. For local work use `status` to resume.
"""


SKILL_DESCRIPTION = (
    "Chimera workflow for software, documents, processes, and research with evidence-based verification "
    "(.chimera/chimera.py). Use ONLY when the user explicitly requests Chimera (for example /chimera or "
    "'use chimera') OR when chimera.yml exists in the current project. Never auto-activate in projects "
    "using another workflow or SDLC (such as lean-sdlc, superpowers, pstack, or custom AGENTS.md/CLAUDE.md "
    "workflows) unless the user explicitly asks."
)

AGENTS = """# Chimera 3 project workflow

Leads run `python3 .chimera/chimera.py brief --inspect` once first. It reads `{skills_root}/SKILL.md`, project notes, checks, status and small text inputs together. Use brief without --inspect for sensitive work. Discussion and planning are read only. Confirm current user authority after interruptions.
Assigned independent reviewers of an existing task run only `python3 .chimera/chimera.py review --inspect` first. Follow its next instruction. Never edit deliverables.
"""
CLAUDE_STUB = """---
name: chimera
description: {description}
---

Read and follow `{skills_root}/SKILL.md`. Resolve its relative links from `{skills_root}/`.
"""


def normalize_skills_root(skills_root):
    import posixpath

    return posixpath.normpath(skills_root.replace("\\", "/"))


def _yaml_scalar(value):
    import json

    return json.dumps(value, ensure_ascii=False)


def render(
    kind, me=None, skills_root=".agents/skills/chimera", workflow=None, root=None
):
    import json
    import re
    from pathlib import Path

    spec = KINDS[kind]
    workflow = workflow or ("github" if me else "local")
    skills_clean = normalize_skills_root(skills_root)
    glob_base = skills_clean
    if root is not None:
        candidate = Path(skills_clean)
        if candidate.is_absolute():
            try:
                rel = candidate.resolve().relative_to(Path(root).resolve()).as_posix()
                if rel and rel != ".":
                    glob_base = rel
            except ValueError:
                pass
    escaped_glob_base = re.sub(r"([?*\[])", r"[\1]", glob_base)
    if workflow == "local":
        people = "# Independent review for local work. Choose off, auto or on.\nindependent_review: auto\n# Parallel Engineers. Choose off, auto or on.\nparallelism: off"
    elif me:
        width = max(len(me), len("verifier-bot"))
        people = SOLO.format(
            me=me,
            pad=" " * (width - len(me)),
            pad2=" " * (width - len("builder-bot")),
            pad3=" " * (width - len("verifier-bot")),
        )
    else:
        people = TEAM
    return POLICY.format(
        workflow=workflow,
        kind=kind,
        about=spec["about"],
        skills_root=skills_clean,
        skills_root_yaml=_yaml_scalar(skills_clean),
        skills_glob=json.dumps(f"{escaped_glob_base}/**", ensure_ascii=False),
        people=people,
        verification=", ".join(spec["verification"]),
        deliverables=", ".join(spec["deliverables"]),
        checks=spec["checks"],
        always=spec["always"],
        coverage=spec.get("coverage", ""),
    )


def project_md(kind, title, skills_root=".agents/skills/chimera"):
    spec = KINDS[kind]
    return PROJECT.format(
        skills_root=normalize_skills_root(skills_root),
        title=title,
        kind=kind,
        about=spec["about"],
        deliverables=", ".join(spec["deliverables"]),
    )


def agents_md(skills_root=".agents/skills/chimera"):
    return AGENTS.format(skills_root=normalize_skills_root(skills_root))


def claude_md():
    return "@AGENTS.md\n"


def claude_skill_stub(skills_root=".agents/skills/chimera", description=None):
    import json

    desc = json.dumps(description or SKILL_DESCRIPTION, ensure_ascii=False)
    return CLAUDE_STUB.format(
        skills_root=normalize_skills_root(skills_root), description=desc
    )
