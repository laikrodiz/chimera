"""One local plan's raw check measurements. Never cache a decision, waiver or task status."""

from __future__ import annotations

import functools
import os
from pathlib import Path

from . import board_reads, builtin
from .fingerprint import engine_hash, operands, request_checks
from .records import Project, digest, matches
from .verify import Attempt, CheckResult


def serialized(action):
    """Wait for a concurrent check of this same plan, then read the updated inputs."""

    @functools.wraps(action)
    def run(project, task_ids, **options):
        with board_reads.reuse_reads(board_reads.BoardReads(project.root, names_only=True)):
            return locked(project, task_ids, **options)

    def locked(project, task_ids, **options):
        from . import planning

        if os.name != "posix" or not task_ids or not any(c.get("reusable") for c in project.policy.checks.values()):
            return action(project, task_ids, **options)
        import fcntl

        file = planning.path(project, project.task(task_ids[0]).id)
        if not file.is_file():
            return action(project, task_ids, **options)
        plan = planning.saved_plan(file)
        anchor = planning.path(project, min(plan["tasks"]))
        if not anchor.is_file():
            return action(project, task_ids, **options)  # Normal plan validation will report the missing member.
        with anchor.open("rb") as handle:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                fcntl.flock(handle, fcntl.LOCK_EX)
                project = Project(project.root, today=project.today)
            return action(project, task_ids, **options)

    return run


def specifications(project, plan):
    names = request_checks(project.policy, (project.task(tid) for tid in plan["tasks"]), plan["integration"])
    return [project.policy.checks.get(n, {}) for n in names]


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
    if not plan or not any(c.get("reusable") for c in project.policy.checks.values()):
        return "execution_inputs" not in report and "outputs" not in report
    specs = specifications(project, plan)
    if not any(s.get("reusable") for s in specs):
        return "execution_inputs" not in report and "outputs" not in report
    paths = {p for s in specs for p in s.get("outputs", [])}
    return report.get("execution_inputs") == inputs(project, plan, files) and report.get(
        "outputs", {}
    ) == generated(project.root, paths)


class Runs(dict):
    """In-memory sharing within one invocation, plus one sealed success per eligible check."""

    def __init__(self, project, plan, files, stage):
        from . import local_work as work

        super().__init__()
        self.stage = stage
        self.project = project
        self.files = files.copy()
        self.plan = plan
        self.reasons = {}
        self.used = {}
        self.pending = {}
        self.before = {}
        self.evidence = {}
        self.defer_integration = False
        self.executed = 0
        self.rows = {}
        self.path = None
        self.commands = False
        self.outputs = {}
        if not plan:
            return
        specs = specifications(project, plan)
        self.commands = any(s.get("reusable") is True for s in specs)
        self.outputs = generated(project.root, {p for s in specs for p in s.get("outputs", [])})
        if not self.commands and not any("builtin" in s for s in specs):
            return
        self.path = work.state_dir(project) / min(plan["tasks"]) / "runs.json"
        if self.commands:
            self.tree = inputs(project, plan, files)
        self.scope = digest(
            [
                str(project.root.resolve()),
                engine_hash(),
                plan,
                {tid: work.observation_signature(work.state_dir(project) / tid) for tid in plan["tasks"]},
            ]
        )
        try:
            previous = work.load(self.path)
            if isinstance(previous, dict) and isinstance(previous.get("rows"), dict):
                if previous.get("seal") == digest(previous["rows"]):
                    self.rows = previous["rows"]
        except (OSError, ValueError):
            pass  # A missing or unreadable cache cannot attest to a pass.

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
        if any(h.startswith("link:") for h in self.files.values()):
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
        return self.tree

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
        entry = dict(scope=self.scope, inputs=binding, environment=self._environment(item), outputs=self.outputs)
        self.used[key] = entry
        old = self.rows.get(token)
        if not isinstance(old, dict):
            self.reasons[key] = "first_run"
        elif old.get("scope") != self.scope or old.get("inputs") != binding:
            self.reasons[key] = "inputs_changed"
        elif old.get("environment") != entry["environment"]:
            self.reasons[key] = "environment_changed"
        elif old.get("outputs") != self.outputs:
            self.reasons[key] = "outputs_changed"
        elif old.get("unstable"):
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
        if value.execution.get("reason") != "unchanged":
            self.executed += 1
            if key in self.reasons:
                value.execution["reason"] = self.reasons[key]
            if self.stage == "collect":
                value.execution["scope"] = "installed_copy"
            produced = self.project.policy.checks.get(value.check, {}).get("outputs")
            if produced and value.state == "passing":
                self.outputs = {**self.outputs, **generated(self.project.root, produced)}
                if key in self.used:
                    self.used[key]["outputs"] = self.outputs
        super().__setitem__(key, value)

    def changed_outputs(self):
        current = generated(self.project.root, self.outputs)
        return [name for name, old in self.outputs.items() if current[name] != old]

    def directory_drift(self, project, files):
        return self.commands and self.tree != inputs(project, self.plan, files)

    def publish(self, stable, unstable=()):
        """Only first-pass raw results on unchanged inputs can be carried forward."""
        from . import local_work as work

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
                or result.check in unstable
                or "always/" + result.check in unstable
            ):
                self.rows[token] = dict(entry, unstable=True)
            elif result.execution.get("reason") != "unchanged":
                self.rows[token] = dict(entry, source=self.stage, attempt=vars(result.attempts[0]))
        self.used.clear()
        if (seal := digest(self.rows)) != before:
            work.save(self.path, {"rows": self.rows, "seal": seal})
