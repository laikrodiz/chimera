"""One local plan's raw check measurements. Never cache a decision, waiver or task status."""

from __future__ import annotations

import functools
import os
from contextlib import contextmanager
from pathlib import Path

from . import activity, board_reads, builtin
from .fingerprint import engine_hash, operands, request_checks
from .records import ChimeraError, Project, digest, git, matches
from .verify import Attempt, CheckResult


def serialized(action):
    """Wait for a concurrent check of this same plan, then read the updated inputs."""

    @functools.wraps(action)
    def run(project, task_ids, **options):
        name = "check" if action.__name__ == "preview" else options.get("stage", "finish")
        with activity.operation(project, name, task_ids) as event:
            with board_reads.reuse_reads(board_reads.BoardReads(project.root, names_only=True)):
                with claim_lock(project, task_ids) as current:
                    code = action(current, task_ids, **options)
                if event["outcome"] == "blocked":
                    event["outcome"] = "failed" if code else "passed"
                return code

    return run


@contextmanager
def claim_lock(project, ids):
    """A fresh-only plan can also race another finish or delivery."""
    from . import planning

    file = planning.path(project, project.task(ids[0]).id) if ids else None
    if not file or not file.is_file() or os.name != "posix":
        yield project
        return
    import fcntl
    anchor = planning.path(project, min(planning.saved_plan(file)["tasks"]))
    if not anchor.is_file():
        yield project  # Normal plan validation reports the missing member.
        return
    with anchor.open("rb") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            fcntl.flock(handle, fcntl.LOCK_EX)
            project = Project(project.root, today=project.today)
        yield project


def incomplete(project, plan):
    from .planning import path
    return path(project, min(plan["tasks"])).with_name("incomplete.json")


def specifications(project, plan):
    names = request_checks(project.policy, (project.task(tid) for tid in plan["tasks"]), plan["integration"])
    return [project.policy.checks.get(n, {}) for n in names]


def _unlisted(root, files, pattern):
    """Bound discovery of hidden matches. Never silently accept a partial scan."""
    from .records import PRUNE_DIRS

    prefix = pattern[:min(i for i, c in enumerate(pattern) if c in "*?[")].rpartition("/")[0]
    base = root / prefix
    if not base.is_dir():
        return
    if base.resolve() != base:
        raise ChimeraError(f"cannot track linked check directory {prefix}")

    def failed(error):
        raise error

    remaining = 10000
    for folder, dirs, names in os.walk(base, onerror=failed):
        dirs[:] = [n for n in dirs if n not in PRUNE_DIRS]
        for name in names:
            path = (Path(folder) / name).relative_to(root).as_posix()
            if path not in files and matches(path, [pattern]):
                remaining -= 1
                if remaining < 0:
                    raise ChimeraError(f"too many hidden inputs under {pattern}. Narrow covers or declare outputs.")
                yield path


def extra_inputs(project, plan, files):
    """Keep shell dependencies separate from task ownership and cache eligibility."""
    from .local_work import _hash_path
    from .review import task_status_files
    from .records import patterns_overlap

    specs = [s for s in specifications(project, plan) if "command" in s]
    if not specs:
        return {}
    root = project.root
    outputs = {p for spec in specs for p in spec.get("outputs", [])}
    names = {p for spec in specs for p in spec.get("covers", [])}
    for spec in specs:
        for arg in operands(spec["command"]):
            if (not Path(arg).is_absolute() and ".." not in Path(arg).parts and len(arg) < 240
                    and (root / arg).is_file()):
                names.add(arg.removeprefix("./"))
    fixed, discovered, uncertain = {}, {}, False
    if not any(s.get("reusable") for s in specs):
        # Reusable commands already bind the whole visible tree via inputs().
        # Never infer the read set of an arbitrary program from its coverage.
        visible = task_status_files(project, plan, files, executing=True)
        fixed["workspace"] = digest({p: h for p, h in visible.items()
                                     if not (p.startswith("evidence/") and matches(p, project.policy.artifacts_exclude)
                                             and (plan.get("review") or not matches(p, names)))})
    for folder in getattr(files, "nested", ()):
        base = root / folder
        if (not (base / ".git").exists() or base.resolve() != base
                or git(base, "status", "--porcelain", "--ignore-submodules=none", "--untracked-files=normal").strip()):
            if patterns_overlap([folder, folder + "/**"], names):
                raise ChimeraError(f"unavailable or dirty submodule input {folder}. Verify a clean revision.")
            uncertain = True
        else:
            fixed[folder] = git(base, "rev-parse", "HEAD").strip()
    for pat in names:
        if Path(pat).is_absolute() or ".." in Path(pat).parts:
            raise ChimeraError("use project-relative check paths")
        wildcard = any(c in pat for c in "*?[")
        for name in _unlisted(root, files, pat) if wildcard else [pat]:
            if name in files or name in outputs:
                continue
            path = root / name
            if path.is_file():
                if path.resolve() != path:
                    raise ChimeraError(f"cannot track linked hidden input {name}")
                (discovered if wildcard else fixed)[name] = _hash_path(root, name)
    result = {}
    if fixed:
        result["inputs"] = digest(fixed)
    if discovered:
        result["hidden"] = digest(discovered)
    if uncertain:
        result["unavailable"] = True
    return result


def inputs(project, plan, files):
    from .review import task_status_files

    # File content alone does not establish access to a private directory.
    parents = {Path(p).parent for p in files}
    for spec in specifications(project, plan):
        if spec.get("reusable"):
            for pattern in spec.get("covers", []):
                path = Path(pattern.removesuffix("/**"))
                if not path.is_absolute() and ".." not in path.parts and (project.root / path).is_dir():
                    parents.add(path)
    roots = parents | {ancestor for p in parents for ancestor in p.parents}
    modes = {str(p): (project.root / p).lstat().st_mode for p in roots}
    return digest([task_status_files(project, plan, files, executing=True), modes])


def generated(root, paths):
    """Measure exact products, including files excluded from source control."""
    from .local_work import _hash_path

    root = Path(root).resolve()
    result = {}
    for name in paths:
        path = root / name
        try:
            valid = path.is_relative_to(root) and path.resolve() == path and path.is_file()
            result[name] = _hash_path(root, name) if valid else None
        except (OSError, RuntimeError):
            result[name] = None
    return result


def current(project, plan, files, report):
    if plan and "policy" in plan:
        try:
            if report.get("external_inputs", {}) != extra_inputs(project, plan, files):
                return False
        except (ChimeraError, OSError):
            return False
    if not plan or not any(c.get("reusable") for c in project.policy.checks.values()):
        return "execution_inputs" not in report and "outputs" not in report
    specs = specifications(project, plan)
    if not any(s.get("reusable") for s in specs):
        return "execution_inputs" not in report and "outputs" not in report
    if any("snapshot" in s and _snapshot_binding(project.root, s, files) is None for s in specs):
        return False
    paths = {p for s in specs for p in s.get("outputs", [])}
    return report.get("execution_inputs") == inputs(project, plan, files) and report.get(
        "outputs", {}
    ) == generated(project.root, paths)


def _snapshot_binding(root, spec, files):
    """Treat a partial snapshot as stale, even if an unlisted input is outside covers."""
    from .snapshot import select
    try:
        selected = select(root, spec, files)
        directories = {d for n in selected for d in Path(n).parents}
        modes = {str(d): (root / d).lstat().st_mode for d in directories}
        return selected, modes
    except (ChimeraError, OSError):
        return None  # The execution path reports the invalid check.


def _bound_outputs(root, spec, outputs):
    """Only independent snapshot checks may ignore unrelated generated products."""
    if not outputs or "snapshot" not in spec or spec.get("env"):
        return outputs
    from .fingerprint import _executable
    from .snapshot import _inside

    # A configured tool, import path or project virtualenv can reach the original
    # build from inside a copy. Keep the full dependency whenever that is possible.
    command = spec["command"]
    try:
        exe = _executable(root, command)
        # Resolve the parent separately: a virtualenv interpreter may link outside
        # the project even though its package directory belongs to this project.
        paths = [exe, exe.parent, *map(Path, os.get_exec_path())]
        if any(not p.is_absolute() or p.is_relative_to(root) or p.resolve().is_relative_to(root) for p in paths):
            return outputs
    except (OSError, RuntimeError, ValueError):
        return outputs
    args = {arg.removeprefix("./") for arg in operands(command)}
    return {p: value for p, value in outputs.items() if p in args or _inside(p, spec["snapshot"])}


class Runs(dict):
    """In-memory sharing within one invocation, plus one sealed success per eligible check."""

    def __init__(self, project, plan, files, stage, *, reassess=None):
        from . import local_work as work

        super().__init__()
        self.stage = stage
        self.project = project
        self.interrupted = set()
        self.marker = None
        self.files = files.copy()
        self.plan = plan
        self.reasons = {}
        self.failures = {}
        self.reassess = reassess
        self.used = {}
        self.hidden_changed = False
        self.pending = {}
        # A shared measurement can have multiple independent acceptance conditions.
        self.raw = {}
        self.goals = {}
        self.before = {}
        self.evidence = {}
        self.defer_integration = False
        self.executed = 0
        self.rows = {}
        self.path = None
        self.commands = False
        self.outputs = {}
        self.external = extra_inputs(project, plan, files) if plan and "policy" in plan else {}
        if not plan:
            return
        from .review import task_status_files
        self.review_snapshot = digest(task_status_files(project, plan, files, executing=True))
        specs = specifications(project, plan)
        self.commands = any(s.get("reusable") is True for s in specs)
        self.outputs = generated(project.root, {p for s in specs for p in s.get("outputs", [])})
        if not self.commands and not any("builtin" in s for s in specs):
            return
        self.path = work.state_dir(project) / min(plan["tasks"]) / "runs.json"
        if self.commands:
            self.tree = inputs(project, plan, files)
        common = [str(project.root.resolve()), engine_hash(), plan]
        self.snapshot_scope = digest(common)
        self.scope = digest([*common, {
            tid: work.observation_signature(work.state_dir(project) / tid) for tid in plan["tasks"]
        }])
        try:
            previous = work.load(self.path)
            if isinstance(previous, dict) and isinstance(previous.get("rows"), dict):
                if previous.get("seal") == digest(previous["rows"]):
                    self.rows = previous["rows"]
        except (OSError, ValueError):
            pass  # A missing or unreadable cache cannot attest to a pass.

    def begin(self, ids):
        """Suspend the whole claim before dispatch, including on a subset refresh."""
        from . import local_work as work

        for tid in ids:
            for c in self.project.task(tid).meta["acceptance"]:
                if "improve" in c and c["check"] in self.project.policy.always:
                    self.goals.setdefault(c["check"], []).append(c["improve"])
        self.marker = incomplete(self.project, self.plan)
        self.recovering = self.marker.exists()
        self.unsettled = set(ids)
        if self.recovering:
            try:
                previous = work.load(self.marker)
                failed = previous.get("failed") if isinstance(previous, dict) else None
                scope = previous.get("tasks") if isinstance(previous, dict) else None
                if (not isinstance(failed, list) or not all(isinstance(n, str) for n in failed)
                        or not isinstance(scope, list) or not scope
                        or not all(isinstance(t, str) and t in self.plan["tasks"] for t in scope)):
                    raise ValueError
                self.interrupted.update(failed)
                self.unsettled.update(scope)
            except (OSError, ValueError):
                # The missing history cannot attest that a refresh was clean.
                self.interrupted.update(self.project.policy.checks)
                self.unsettled.update(t for t in self.plan["tasks"]
                                      if (work.state_dir(self.project) / t / "start.json").is_file())
                print("Unreadable interruption record. Remeasuring all required checks.")
            # Never revive an older success. Keep the existing retry limits.
            self.rows = {k: v for k, v in self.rows.items() if isinstance(v, dict) and v.get("unstable")}
        self.failed = self.interrupted.copy()
        self._checkpoint()
        self.marker.with_name("request.json").unlink(missing_ok=True)

    def _checkpoint(self):
        from . import local_work as work
        work.save(self.marker, {"tasks": sorted(self.unsettled), "failed": sorted(self.failed)})

    def observed(self, result):
        """Persist negative observations even if another member of the group hangs."""
        if self.marker and result.state not in {"passing", "sensitive"} and result.check not in self.failed:
            self.failed.add(result.check)
            self._checkpoint()

    def end(self, ids, passed):
        # A recovered prerequisite can unlock local development. Only a complete
        # finish can reissue the request receipt. A sibling cannot clear this marker.
        if not self.recovering or (passed and self.unsettled.issubset(ids)):
            self.marker.unlink()

    def _binding(self, item):
        spec = item.spec
        root = self.project.root
        if "builtin" in spec:
            selected = builtin.select(root, spec["files"])
            paths = {p for group in selected.values() for p in group}
            if not paths <= self.files.keys():
                return None
            links = {p: builtin.link_targets(root, p) for p in paths} if spec["builtin"] == "links" else {}
            return digest([selected, {p: self.files[p] for p in paths}, links])
        # Do not silently drop symlink targets, ignored scripts or explicit task-file inputs.
        if (self.external.get("unavailable") or self.external.get("hidden")
                or any(h.startswith("link:") for h in self.files.values())):
            return None
        records = {self.project.task(tid).path for tid in self.plan["tasks"]}
        if any(matches(path, spec.get("covers", [])) for path in records):
            return None
        for arg in operands(spec["command"]):
            path = root / arg
            try:
                if arg not in self.outputs and path.is_file():
                    if not path.is_relative_to(root):
                        return None
                    name = path.relative_to(root).as_posix()
                    if name not in self.files or name in records:
                        return None
            except OSError:
                return None
        if "snapshot" in spec:
            binding = _snapshot_binding(root, spec, self.files)
            if binding is None or records.intersection(binding[0]):
                return None  # Missing inputs or live task records.
            return digest(["snapshot-v1", binding, self.external])
        return digest([self.tree, self.external]) if self.external else self.tree

    def can_advance(self, item):
        return item.spec.get("reusable") is True and self._binding(item) is not None

    def schedule(self, items, durations):
        """Run independent primary checks together. Only the owning task may publish its evidence."""
        from .verify import _run_items

        self.runtime = {k: v for runtime in self.before.values() for k, v in runtime.items()}
        _run_items(self.project.root, items, self, self.project.policy, durations)
        self.defer_integration = any(result.state != "passing" for result in self.values())
        # Consume in normal task order. Each task still checks for drift and instability
        # and applies its own coverage, waiver, review and reporting rules.
        self.pending = {key: (result, self.used.pop(key, None)) for key, result in self.items()}
        self.clear()
        self.executed = 0

    def lookup(self, key, item):
        if key in self.pending:
            result, entry = self.pending.pop(key)
            if entry is not None:
                self.used[key] = entry
            return result
        if not self.path or item.sensitivity or not (item.spec.get("reusable") is True or "builtin" in item.spec):
            return
        token = key[-1]
        binding = self._binding(item)
        if not binding or (item.spec.get("command") and not self.runtime.get("tool:" + item.check)):
            self.reasons[key] = "unknown_inputs"
            return
        outputs = _bound_outputs(self.project.root, item.spec, self.outputs)
        # A successful snapshot binding already excludes links, private state and
        # operands outside the copy. Explicit environment variables can point back
        # into the project. Observations always stay in the acceptance fingerprint.
        isolated = "snapshot" in item.spec and not item.spec.get("env")
        scope = self.snapshot_scope if isolated else self.scope
        entry = dict(scope=scope, inputs=binding, environment=self._environment(item), outputs=outputs)
        self.used[key] = entry
        old = self.rows.get(token)
        if not isinstance(old, dict):
            self.reasons[key] = "first_run"
        elif old.get("scope") != scope or old.get("inputs") != binding:
            self.reasons[key] = "inputs_changed"
        elif old.get("environment") != entry["environment"]:
            self.reasons[key] = "environment_changed"
        elif old.get("outputs") != entry["outputs"]:
            self.reasons[key] = "outputs_changed"
        elif old.get("unstable"):
            count = old.get("failures", 0)
            if type(count) is int and count > 0:
                self.failures[key] = count
                if count >= 2 and not self.reassess:
                    raise ChimeraError(f"{item.check} failed twice on the same inputs. Diagnose the root cause. "
                                       "Correct the inputs or supply --reassess with a new diagnostic reason.")
            self.reasons[key] = "prior_failure"
        else:
            try:
                attempt = Attempt(**old["attempt"])
                if attempt.code == 0 and attempt.kind == "pass" and old["source"] in ("check", "finish", "collect"):
                    return CheckResult(
                        item.check, "passing", [attempt], execution={"reason": "unchanged", "source": old["source"]}
                    )
            except (TypeError, KeyError):
                pass
            self.reasons[key] = "invalid_receipt"

    def _environment(self, item):
        # A combined run can include more tools than its preview. Compare the selected one
        # and the common runtime, independent of which task or alias requested it.
        tools = ("executable:", "tool:", "variables:", "packages:")
        common = {
            k: v
            for k, v in self.runtime.items()
            if not k.startswith(tools) or k.endswith(":<Chimera>") or k.startswith("executable:probe:")
        }
        return digest([common, [self.runtime.get(prefix + item.check) for prefix in tools]])

    def __setitem__(self, key, value):
        if value.execution.get("reason") not in ("unchanged", "shared"):
            self.executed += 1
            if key in self.reasons:
                value.execution["reason"] = self.reasons[key]
            if self.stage == "collect":
                value.execution["scope"] = "installed_copy"
            spec = self.project.policy.checks.get(value.check, {})
            if "snapshot" in spec and value.state != "passing" and key[-1] in self.rows:
                # A selection error has no binding. Retire its earlier success too.
                self.used.setdefault(key, {})
            produced = spec.get("outputs")
            if produced and value.state == "passing":
                self.outputs = {**self.outputs, **generated(self.project.root, produced)}
                if key in self.used:
                    self.used[key]["outputs"] = self.outputs
        super().__setitem__(key, value)

    def changed_outputs(self):
        current = generated(self.project.root, self.outputs)
        return [name for name, old in self.outputs.items() if current[name] != old]

    def directory_drift(self, project, files, *, measured=False):
        if self.commands and self.tree != inputs(project, self.plan, files):
            return True
        if not self.plan or "policy" not in self.plan:
            return False
        for name in {result.check for result in self.values() if result.state == "passing"}:
            spec = project.policy.checks.get(name, {})
            if "snapshot" in spec and _snapshot_binding(project.root, spec, files) is None:
                return True
        now = extra_inputs(project, self.plan, files)
        # A fresh execution can create ignored build logs under a broad glob.
        # Do not publish that measurement for reuse. Never forgive literal drift.
        if measured and now.get("hidden") != self.external.get("hidden"):
            self.used.clear()
            self.hidden_changed = True
            self.external = {k: v for k, v in self.external.items() if k != "hidden"}
            if "hidden" in now:
                self.external["hidden"] = now["hidden"]
        return self.external != now

    def publish(self, stable, unstable=()):
        """Only first-pass raw results on unchanged inputs can be carried forward."""
        from . import local_work as work

        if self.hidden_changed:
            # Even a transient hidden file invalidates all older command passes.
            self.used.clear()
            if self.rows and self.path:
                self.rows.clear()
                self.path.unlink(missing_ok=True)
            return
        if not self.used:
            return
        before = digest(self.rows)
        for key, entry in self.used.items():
            token = key[-1]
            result = self[key]
            if not stable:
                self.rows.pop(token, None)
            elif (
                result.state != "passing"
                or len(result.attempts) != 1
                or result.execution.get("reason") == "prior_failure"
                or self.reasons.get(key) == "prior_failure"
                or result.check in unstable
                or "always/" + result.check in unstable
            ):
                row = self.rows[token] = dict(entry, unstable=True)
                # Count stable, reproducible failures per binding, never retries
                # inside a check. A reassessment cannot convert a failure to a pass.
                if result.state == "failing" and all(a.kind == "fail" for a in result.attempts):
                    row["failures"] = 1 + self.failures.get(key, 0)
                    if row["failures"] == 2:
                        print(f"{result.check}: repeated failure. Diagnose the root cause before another run.")
            elif result.execution.get("reason") != "unchanged":
                self.rows[token] = dict(entry, source=self.stage, attempt=vars(result.attempts[0]))
        self.used.clear()
        if (seal := digest(self.rows)) != before:
            work.save(self.path, {"rows": self.rows, "seal": seal})
