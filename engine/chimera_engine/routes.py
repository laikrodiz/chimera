"""One source for local routing, risk cues and required proof. No project I/O."""
# Combine work and risk routes using existing playbook sections.
ROUTES = {
    "product": "product/intent product/business product/features product/experience design/explore design/contracts plan/decompose plan/acceptance build/implement verify/tests verify/runtime knowledge/maintain",
    "feature": "knowledge/retrieve product/features design/contracts plan/decompose plan/acceptance build/implement verify/tests knowledge/maintain",
    "bug": "knowledge/retrieve diagnose/root-cause build/implement verify/tests",
    "performance": "knowledge/retrieve diagnose/measure build/implement verify/tests",
    "rule": "knowledge/decisions design/rules plan/acceptance build/implement verify/tests",
    "security": "security/threat-model design/contracts build/implement verify/review",
    "migration": "design/state security/threat-model build/migrate verify/runtime deliver/release",
    "incident": "operate/incident diagnose/root-cause build/implement operate/postmortem improve/enforce",
    "document": "knowledge/retrieve plan/acceptance build/produce verify/review deliver/communicate",
    "process": "knowledge/retrieve design/processes plan/acceptance build/produce verify/review deliver/communicate",
    "research": "knowledge/retrieve plan/acceptance build/produce verify/review deliver/communicate",
    "privacy": "security/privacy verify/review",
    "secrets": "security/secrets verify/review",
    "release": "operate/readiness deliver/release operate/outcomes",
    "critical": "verify/review",
    "dependency": "security/supply-chain verify/tests",
    "refactor": "build/refactor verify/tests",
}
RIGOROUS = {"security", "migration", "incident"}


# Evidence is attached to existing acceptance criteria. Prose alone cannot satisfy a criterion.
CONTROLS = {
    "bug": "reproduction cause regression",
    "performance": "baseline comparison",
    "rule": "allowed denied",
    "security": "allowed denied",
    "privacy": "exclusion",
    "secrets": "exposure",
    "dependency": "dependency-review",
    "migration": "preservation recovery",
    "incident": "containment recovery prevention",
    "process": "normal exception pilot",
    "research": "sources method findings",
    "release": "readiness authorization",
    "refactor": "equivalence",
}
RISKS = {"security", "privacy", "secrets", "dependency", "migration"}
DECLARABLE = RISKS | {"sequence"}
PATHS = {
    "security": {"auth", "permissions", "authentication", "authorization"},
    "privacy": {"privacy", "personal_data"},
    "migration": {"migration", "migrations"},
    "secrets": {"secret", "secrets", ".env"},
}
MANIFESTS = {
    "package.json",
    "package-lock.json",
    "requirements.txt",
    "pyproject.toml",
    "cargo.toml",
    "go.mod",
    "go.sum",
    "gemfile",
    "composer.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "uv.lock",
}


SKILL_ROUTES = {
    "security/privacy": "privacy", "security/threat-model": "security",
    "security/secrets": "secrets", "security/supply-chain": "dependency",
    "build/migrate": "migration", "operate/incident": "incident",
}


def controls(routes):
    return sorted({key for route in routes for key in CONTROLS.get(route, "").split()})


def evidence_table():
    rows = {}
    for route, keys in CONTROLS.items():
        rows.setdefault(keys, []).append(route)
    return "\n".join(["| Route | Required evidence |", "| --- | --- |", *(
        f"| {' or '.join(routes)} | {', '.join(keys.split())} |" for keys, routes in rows.items()
    )])
