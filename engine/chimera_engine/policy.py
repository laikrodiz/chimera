"""chimera.yml: the protected project policy.

In the gate, this file is always read from the protected base revision, never from the
change under review. A change to it takes effect only after an authorized merge.
"""
from __future__ import annotations

import copy
import os
import posixpath
import re
from pathlib import Path

from . import builtin
from .records import MACHINERY, RECORD_FOLDERS, ChimeraError, as_date, is_text, load_yaml, matches

ROUTE_RE = re.compile(r"[a-z][a-z0-9-]*/[a-z][a-z0-9-]*")


def _fence_transition(line, fence_char, fence_len):
    """Track CommonMark fenced code blocks so nested fences do not leak headings."""
    if fence_char is None:
        m = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", line)
        if m:
            marker, info = m.group(1), m.group(2)
            if marker[0] == "`" and "`" in info:
                return None, 0
            return marker[0], len(marker)
        return None, 0
    if re.match(rf"^ {{0,3}}{re.escape(fence_char)}{{{fence_len},}}[ \t]*$", line):
        return None, 0
    return fence_char, fence_len


DEFAULTS = {
    "version": 1,
    "knowledge_dirs": ["knowledge", "tasks"],
    "skills_root": ".agents/skills/chimera",
    "base": "main",
    "principals": {},
    "authority": {},
    "contract_role": "product-owner",
    "acceptance": {
        "lightweight": {"reviews": 0},
        "standard": {"reviews": 1},
        "rigorous": {"reviews": 1, "human_role": "product-owner"},
    },
    "artifacts": {"exclude": []},
    "acceptance_tests": [],
    "environment": {"files": [], "commands": {}},
    "checks": {},
    "waivers": [],
    "context": {"max_chars": 16000},
    "coverage": {"code_requires_command_check": False},
}


class Policy:
    def guard(self, *, start=False):
        """Freeze authority and scope. Check definitions and environment have separate locks."""
        from .records import digest
        return digest({k: self.data.get(k) for k in (
            "planning", "independent_review", "acceptance_tests", "authority",
            "knowledge_dirs", "skills_root", "coverage", "principals", "contract_role",
            "acceptance", "waivers", "workflow", *(() if start else ("artifacts",)),
        )})

    def __init__(self, data, origin="chimera.yml"):
        if not isinstance(data, dict) or not data:
            raise ChimeraError(f"{origin}: chimera.yml must be a nonempty mapping")
        ver = data.get("version")
        if ver != 1:
            raise ChimeraError(
                f"{origin}: unsupported chimera.yml policy schema version {ver!r} "
                "(this engine supports version: 1; upgrade Chimera or set version: 1)"
            )
        merged = copy.deepcopy(DEFAULTS)
        merged.update(data)
        # Policies that omit `workflow` default conservatively to GitHub rules.
        self.workflow = merged.get("workflow", "github")
        if self.workflow not in ("local", "github"):
            raise ChimeraError("workflow must be local or github")
        if "planning" in data and data["planning"] != "required":
            raise ChimeraError("planning must be required")
        self.independent_review = merged.get("independent_review", "auto")
        if self.independent_review not in ("auto", "on", "off"):
            raise ChimeraError('independent_review must be auto, "on" or "off"')
        self.origin = origin
        self.data = merged
        self.knowledge_dirs = self._strings("knowledge_dirs")
        raw_skills = merged["skills_root"]
        if not is_text(raw_skills):
            raise ChimeraError("chimera.yml: skills_root must be a nonempty path string")
        self.skills_root = posixpath.normpath(raw_skills.replace("\\", "/"))
        self.base = merged["base"]
        if not is_text(self.base):
            raise ChimeraError("chimera.yml: base must be a nonempty string")
        self.principals = self._mapping("principals")
        self.authority = self._mapping("authority")
        self.contract_role = merged["contract_role"]
        if not is_text(self.contract_role):
            raise ChimeraError("chimera.yml: contract_role must be a nonempty string")
        self.acceptance = self._mapping("acceptance", allow_none=False)
        artifacts = self._mapping("artifacts")
        exclude = artifacts.get("exclude", [])
        if not isinstance(exclude, list) or not all(isinstance(v, str) for v in exclude):
            raise ChimeraError("chimera.yml: artifacts.exclude must be a list of strings")
        self.artifacts_exclude = list(exclude) + [m for m in MACHINERY if m not in exclude]
        # The .chimera/ runtime is the checker itself: it inherits the authority class that protects
        # the policy or the pre-1.4 runtime paths, so a migrated project keeps its approvals.
        for spec in self.authority.values():
            if isinstance(spec, dict) and isinstance(spec.get("paths"), list):
                held = [p for p in spec["paths"] if isinstance(p, str)]
                if any(h in {"chimera.yml", "tools/**", "tools/chimera.py", "engine/**", "engine/chimera_engine/**"} for h in held):
                    spec["paths"] = held + [m for m in MACHINERY if m not in held]
        self.acceptance_tests = self._strings("acceptance_tests")
        self.updates = data.get("updates", "inherit")
        if self.updates not in ("inherit", "pinned"):
            raise ChimeraError("chimera.yml: updates must be pinned or inherit")
        self.environment = self._mapping("environment")
        self.checks = self._mapping("checks")
        self.archived_checks = self._mapping("archived_checks")
        for name, spec in self.archived_checks.items():
            if not is_text(name) or not isinstance(spec, dict) or not spec or name in self.checks:
                raise ChimeraError(f"archived_checks: {name} needs a separate, nonempty historical definition")
        self.always = self._strings("always") if "always" in merged else []
        waivers = merged["waivers"]
        if waivers is None:
            waivers = []
        elif not isinstance(waivers, list):
            raise ChimeraError("chimera.yml: waivers must be a list")
        self.waivers = waivers
        coverage_cfg = self._mapping("coverage")
        self.component_paths = coverage_cfg.get("component_paths", [])
        if not isinstance(self.component_paths, list) or not all(is_text(p) for p in self.component_paths):
            raise ChimeraError("coverage.component_paths must list project path patterns")
        flag = coverage_cfg.get("code_requires_command_check", False)
        if not isinstance(flag, bool):
            raise ChimeraError("chimera.yml: coverage.code_requires_command_check must be true or false")
        self.code_requires_command_check = flag
        context = self._mapping("context")
        raw_max = context.get("max_chars", 16000)
        if isinstance(raw_max, bool) or not isinstance(raw_max, int) or raw_max <= 0:
            raise ChimeraError("chimera.yml: context.max_chars must be a positive integer")
        self.max_chars = raw_max
        workers = data.get("check_workers", 4)
        if isinstance(workers, bool) or not isinstance(workers, int) or not 1 <= workers <= 8:
            raise ChimeraError("chimera.yml: check_workers must be an integer from 1 to 8")
        self.check_workers = workers
        self._validate()
        self.checks = {name: builtin.resolve(spec, self.checks) for name, spec in self.checks.items()}

    @classmethod
    def load(cls, source):
        text = source.read("chimera.yml")
        if text is None:
            raise ChimeraError(f"chimera.yml is missing in {source.label}")
        return cls(load_yaml(text, "chimera.yml"), source.label)

    def _mapping(self, key, allow_none=True):
        value = self.data.get(key)
        if value is None and allow_none:
            return {}
        if not isinstance(value, dict):
            raise ChimeraError(f"chimera.yml: {key} must be a mapping")
        return value

    def _strings(self, key):
        value = self.data.get(key)
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise ChimeraError(f"chimera.yml: {key} must be a list of strings")
        return value

    def _validate(self):
        for login, p in self.principals.items():
            if not isinstance(p, dict) or not isinstance(p.get("kind"), str) or p.get("kind") not in {"human", "agent"}:
                raise ChimeraError(f"chimera.yml: principal {login} needs kind: human or agent")
            roles = p.get("roles", [])
            if not isinstance(roles, list) or not all(is_text(r) for r in roles):
                raise ChimeraError(f"chimera.yml: principal {login} roles must be a list of strings")
        for name, spec in self.authority.items():
            paths = spec.get("paths") if isinstance(spec, dict) else None
            if not isinstance(spec, dict) or not isinstance(paths, list) or not all(is_text(p) for p in paths) or not is_text(spec.get("role")):
                raise ChimeraError(f"chimera.yml: authority class {name} needs paths (list of strings) and role")
        env_files = self.environment.get("files", [])
        if env_files is not None and (not isinstance(env_files, list) or not all(is_text(f) for f in env_files)):
            raise ChimeraError("chimera.yml: environment.files must be a list of strings")
        env_cmds = self.environment.get("commands", {})
        if env_cmds is not None:
            if not isinstance(env_cmds, dict):
                raise ChimeraError("chimera.yml: environment.commands must be a mapping")
            for k, cmd in env_cmds.items():
                if not is_text(k) or not isinstance(cmd, list) or not cmd or not all(is_text(a) for a in cmd):
                    raise ChimeraError(f"chimera.yml: environment.commands.{k} must be a nonempty list of strings")
        for mode, rules in self.acceptance.items():
            if not isinstance(rules, dict):
                raise ChimeraError(f"chimera.yml: acceptance.{mode} must be a mapping")
            reviews = rules.get("reviews", 0)
            if not isinstance(reviews, int) or isinstance(reviews, bool) or reviews < 0:
                raise ChimeraError(f"chimera.yml: acceptance.{mode}.reviews must be a nonnegative integer")
            if "human_role" in rules and not is_text(rules["human_role"]):
                raise ChimeraError(f"chimera.yml: acceptance.{mode}.human_role must be a role name")
            if not isinstance(rules.get("author_may_fill", False), bool):
                raise ChimeraError(f"chimera.yml: acceptance.{mode}.author_may_fill must be true or false")
        for name, check in self.checks.items():
            if not isinstance(check, dict):
                raise ChimeraError(f"chimera.yml: check {name} must be a mapping")
            if "builtin" in check or "against" in check:
                builtin.validate(name, check, self.checks)
            else:
                cmd = check.get("command")
                if not isinstance(cmd, list) or not cmd or not all(is_text(a) for a in cmd):
                    raise ChimeraError(f"chimera.yml: check {name} needs command (a list of arguments) or builtin")
            timeout, retries = check.get("timeout", 60), check.get("retries", 0)
            if not isinstance(timeout, (int, float)) or isinstance(timeout, bool) or timeout <= 0:
                raise ChimeraError(f"chimera.yml: check {name} timeout must be positive")
            if not isinstance(retries, int) or isinstance(retries, bool) or not 0 <= retries <= 5:
                raise ChimeraError(f"chimera.yml: check {name} retries must be 0..5")
            safe = check.get("parallel_safe", False)
            if not isinstance(safe, bool):
                raise ChimeraError(f"chimera.yml: check {name} parallel_safe must be true or false")
            if safe and ("command" not in check or "builtin" in check or "against" in check):
                raise ChimeraError(f"chimera.yml: check {name} parallel_safe applies only to command checks")
            if not isinstance(check.get("reusable", False), bool):
                raise ChimeraError(f"chimera.yml: check {name} reusable must be true or false")
            if "reusable" in check and ("builtin" in check or "against" in check):
                raise ChimeraError(f"chimera.yml: check {name} reusable applies only to command checks")
            if "outputs" in check:
                outputs = check["outputs"]
                if (not check.get("reusable") or safe or not isinstance(outputs, list) or not outputs
                        or any(not is_text(p) or p.startswith("/") or re.search(r"[\\*?\[\]:]", p)
                               or set(p.split("/")) & {"", ".", "..", ".git", ".chimera"} for p in outputs)):
                    raise ChimeraError(f"chimera.yml: check {name} outputs require a serial reusable command "
                                       "and exact project-relative file paths")
            env = check.get("env", [])
            if not isinstance(env, list) or not all(is_text(v) for v in env):
                raise ChimeraError(f"chimera.yml: check {name} env must list variable names to pass through")
            if "covers" in check:
                covers = check["covers"]
                if not isinstance(covers, list) or not covers or not all(is_text(p) for p in covers):
                    raise ChimeraError(f"chimera.yml: check {name} covers must be a nonempty list of path patterns")
            if "snapshot" in check:
                from . import snapshot
                if self.workflow != "local":
                    raise ChimeraError(f"chimera.yml: check {name} snapshot requires local workflow")
                try:
                    snapshot.validate(check)
                except ChimeraError as exc:
                    raise ChimeraError(f"chimera.yml: check {name}: {exc}") from exc
        for name in self.always:
            if name not in self.checks:
                raise ChimeraError(f"chimera.yml: always check {name!r} is not defined under checks")
        for w in self.waivers:
            if not isinstance(w, dict) or not all(is_text(w.get(k)) for k in ("check", "reason", "approved_by", "expires")):
                raise ChimeraError("chimera.yml: waivers need check, reason, approved_by and expires")
            as_date(w["expires"])

    def reuse_notice(self, names=None):
        """Missing decisions are safe to run fresh. Require them only when planning new work."""
        if self.workflow != "local":
            return
        selected = self.checks if names is None else names
        missing = sorted(str(k) for k in selected if (spec := self.checks.get(k))
                         and "command" in spec and "builtin" not in spec and "reusable" not in spec)
        if not missing:
            return
        shown = ", ".join(missing[:6])
        if len(missing) > 6:
            shown += f" (+{len(missing) - 6} more)"
        noun = "command" if len(missing) == 1 else "commands"
        return (f"Classify {len(missing)} {noun} ({shown}). Inspect wrappers and inputs. Separate stable work from live tests. "
                "Set reusable: true for deterministic checks with fully tracked inputs. "
                "Set reusable: false for changing, external or uncertain inputs and side effects.")

    # -- authority --------------------------------------------------------------
    def classify(self, path, record_types=()):
        """Authority classes a changed path belongs to, as (class, required role)."""
        paths = {path} | {f"{RECORD_FOLDERS[kind]}/{Path(path).name}" for kind in record_types}
        if "task" in record_types:
            paths.add(f"knowledge/tasks/{Path(path).name}")
        return [(name, spec["role"]) for name, spec in self.authority.items()
                if any(matches(p, spec["paths"]) for p in paths)]

    def roles(self, who):
        p = self.principals.get(who)
        return set(p.get("roles", [])) if p else set()

    def is_human(self, who):
        return (self.principals.get(who) or {}).get("kind") == "human"

    def mode_rules(self, mode):
        return self.acceptance.get(mode, self.acceptance.get("standard", {}))

    def fills(self, who, role, mode):
        """True if a human author's own work counts as `role`'s sign-off in this mode (solo work)."""
        return bool(self.mode_rules(mode).get("author_may_fill")) and self.is_human(who) and role in self.roles(who)

    # -- verification -------------------------------------------------------------
    def waiver(self, check_id, task_id, today):
        """Return (waiver, expired?) for the newest matching waiver, or (None, False)."""
        found = [w for w in self.waivers if w["check"] == check_id and w.get("task") in (None, task_id)]
        if not found:
            return None, False
        w = max(found, key=lambda x: x["expires"])
        return w, as_date(w["expires"]) < today

    def skill_path(self, root, route):
        return Path(root) / self.skills_root / "references" / f"{route}.md"

    def branch_path(self, root, route):
        return Path(root) / self.skills_root / "references" / f"{route.split('/')[0]}.md"

    def router_path(self, root, route):
        return Path(root) / self.skills_root / "references" / route.split("/")[0] / "ROUTER.md"

    def resolve_skill(self, root, route):
        """Resolve a branch/leaf route across consolidated playbooks and legacy split leaves."""
        root = Path(root).resolve()
        branch, leaf = route.split("/", 1)
        leaf_path = self.skill_path(root, route)
        branch_path = self.branch_path(root, route)
        router_path = self.router_path(root, route)
        leaf_rel = os.path.relpath(leaf_path, root)
        branch_rel = os.path.relpath(branch_path, root)

        section_hits = 0
        if branch_path.is_file():
            text = branch_path.read_text(encoding="utf-8-sig")
            fence_char, fence_len = None, 0
            for line in text.splitlines():
                new_char, new_len = _fence_transition(line, fence_char, fence_len)
                if (new_char, new_len) != (fence_char, fence_len):
                    fence_char, fence_len = new_char, new_len
                    continue
                if fence_char is None:
                    m = re.match(r"^##\s+(.+?)\s*#*\s*$", line)
                    if m and m.group(1).strip() == leaf:
                        section_hits += 1
            if section_hits > 1:
                return {"error": f"skill route {route} has duplicate '## {leaf}' sections in {branch_rel}"}

        has_leaf = leaf_path.is_file()
        has_section = section_hits == 1
        router = router_path if router_path.is_file() else None
        if has_leaf and has_section:
            return {
                "kind": "file",
                "path": leaf_path,
                "router": router,
                "section": None,
                "warning": (
                    f"skill route {route} exists in both {leaf_rel} and {branch_rel} "
                    "(remove stale split files if upgrading)"
                ),
            }
        if has_section:
            return {"kind": "section", "path": branch_path, "router": None, "section": leaf, "warning": None}
        if has_leaf:
            return {"kind": "file", "path": leaf_path, "router": router, "section": None, "warning": None}
        return {"error": f"skill route {route} does not exist (checked {branch_rel} section '## {leaf}' and {leaf_rel})"}
