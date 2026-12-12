"""Work type selects a route. Declared risks, rules and changed paths can only add obligations."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath

from .records import ChimeraError, is_text, path_matching_rules


@dataclass(frozen=True)
class Route:
    skills: tuple
    controls: tuple
    mode: str


def route(skills, controls="", mode="standard"):
    return Route(tuple(skills.split()), tuple(controls.split()), mode)


ROUTES = {
    "review": route("verify/review verify/tests"),
    "design": route("product/intent design/explore design/contracts"),
    "priorities": route("product/business product/prioritize product/estimate"),
    "outcomes": route("operate/outcomes product/business"),
    "direct": route("build/implement verify/tests", mode="lightweight"),
    "feature": route("product/features plan/acceptance build/implement verify/tests"),
    "product": route(
        "product/intent product/experience design/contracts plan/decompose verify/runtime"
    ),
    "bug": route(
        "diagnose/root-cause build/implement verify/tests",
        "reproduction cause regression",
    ),
    "performance": route("diagnose/measure verify/tests", "baseline comparison"),
    "rule": route("knowledge/decisions design/rules verify/tests", "allowed denied"),
    "incident": route(
        "operate/incident diagnose/root-cause operate/postmortem improve/enforce",
        "containment recovery prevention",
        "rigorous",
    ),
    "migration": route(
        "design/state security/threat-model build/migrate verify/runtime",
        "preservation recovery",
        "rigorous",
    ),
    "document": route("build/produce verify/review", "content"),
    "process": route(
        "design/processes build/produce verify/runtime", "normal exception pilot"
    ),
    "research": route(
        "diagnose/measure build/produce verify/review", "sources method findings"
    ),
    "release": route(
        "operate/readiness deliver/release operate/outcomes",
        "readiness authorization",
        "rigorous",
    ),
    "maintenance": route("improve/enforce improve/evaluate", "regression control"),
    "refactor": route("build/refactor verify/tests", "equivalence"),
    "auth": route(
        "security/threat-model design/contracts verify/review",
        "allowed denied",
        "rigorous",
    ),
    "privacy": route("security/privacy verify/review", "exclusion", "rigorous"),
    "secrets": route("security/secrets verify/review", "exposure", "rigorous"),
    "dependency": route("security/supply-chain design/contracts", "dependency-review"),
}
RISKS = ("auth", "privacy", "secrets", "dependency", "migration")
FEATURES = ("feature", "product")


def validate_work(names):
    if not isinstance(names, list) or any(
        not isinstance(n, str)
        or n not in ROUTES
        or n in {"direct", "review", "design", "priorities", "outcomes"}
        for n in names
    ):
        raise ChimeraError("use implementation work types in also or host work")


def combine(name, risks=(), also=()):
    if not isinstance(name, str) or name not in ROUTES:
        raise ChimeraError(f"unknown route {name!r} (see routes)")
    if not isinstance(risks, (list, tuple)) or any(x not in RISKS for x in risks):
        raise ChimeraError("risks must be a list of " + ", ".join(RISKS))
    validate_work(list(also))
    specs = [ROUTES[k] for k in (name, *also, *risks)]
    return Route(
        tuple(dict.fromkeys(s for spec in specs for s in spec.skills)),
        tuple(dict.fromkeys(k for spec in specs for k in spec.controls)),
        "rigorous" if any(spec.mode == "rigorous" for spec in specs) else specs[0].mode,
    )


def requires_plan(name, risks, mode):
    return bool(name in FEATURES or mode == "rigorous" or risks or name == "dependency")


def inferred(project, paths, *, patterns=False):
    found = set()
    paths = [p for p in paths if is_text(p)]
    for path in paths:
        p = PurePosixPath(path.lower())
        parts = set(p.parts) | {p.stem}
        if parts & {"auth", "permissions", "authorization", "authentication"}:
            found.add("auth")
        if parts & {"migration", "migrations"}:
            found.add("migration")
        if parts & {"privacy", "personal_data"}:
            found.add("privacy")
        if parts & {"secrets", ".env"}:
            found.add("secrets")
        if p.name in {
            "package.json",
            "requirements.txt",
            "pyproject.toml",
            "cargo.toml",
            "go.mod",
            "composer.json",
            "package-lock.json",
            "pnpm-lock.yaml",
            "yarn.lock",
            "cargo.lock",
            "poetry.lock",
            "uv.lock",
            "go.sum",
            "gemfile.lock",
            "composer.lock",
        }:
            found.add("dependency")
    for rule in project.records.values():
        if (
            rule.type in {"policy", "decision"}
            and "global" in rule.links("scope")
            and project.is_current(rule)
        ):
            found.update(rule.links("risks"))
    for rule, _ in path_matching_rules(project, paths, is_patterns=patterns):
        found.update(rule.links("risks"))
    return sorted(found)


def describe(name, spec):
    return (
        f"{name} ({spec.mode}) "
        + " → ".join(spec.skills)
        + (" | checks " + ", ".join(spec.controls) if spec.controls else "")
    )


# Selected immediately before work. Full playbooks are available for uncertain decisions.
GUIDANCE = {
    "direct": "Keep the repair local. Reuse an existing test. Escalate for a contract change.",
    "bug": "Reproduce the failure, trace its cause and exercise affected callers. Add tests that fail with the original behavior. Explain why.",
    "feature": "Plan the end-to-end outcome, dependencies, interface compatibility and acceptance before implementation.",
    "product": "Map capabilities to tasks, include saved state and verify one integrated trial.",
    "performance": "Measure before and after using matching inputs and conditions. Check correctness first.",
    "rule": "Check allowed and denied examples at the real boundary.",
    "incident": "Contain, restore service, check recovery and prevent recurrence.",
    "migration": "Trace readers, test old data and demonstrate preservation and recovery.",
    "document": "Inspect the delivered wording, facts, exclusions and intended audience against the original.",
    "process": "Observe a normal run and an exception. Record the pilot result.",
    "research": "Link each claim to its source. State method, uncertainty and conflicting evidence.",
    "release": "Review readiness, unresolved work and explicit authorization. Never infer publish permission.",
    "maintenance": "Reproduce the gap. Verify a passing control and a case that must fail.",
    "refactor": "Capture existing behavior and compare it after the change. Inspect callers and saved data.",
    "auth": "Check allowed and denied users including overrides and missing identity.",
    "privacy": "Trace all output paths. Test for prohibited disclosures.",
    "dependency": "Review source, necessity, version, compatibility and effects on the build.",
    "secrets": "Check exposure and logs without printing credentials.",
}
