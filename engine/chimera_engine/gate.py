"""The acceptance gate.

It decides whether a proposed change (the working tree, normally a pull request head) may
merge into the protected base. It trusts nothing written by the change itself:

  * policy (checks, principals, authority, waivers) is read from the protected base revision;
  * checks are executed here, now; evidence files in the change are ignored;
  * approvals come from the platform adapter's authenticated identities, never from files;
  * the author's approval of their own change never counts.

The result is authoritative only when the platform adapter is trusted (protected CI).
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from pathlib import Path

from .builtin import select
from .context import closure
from .fingerprint import task_checks, untracked
from .policy import Policy
from .records import CHAIN, DRAFT_STATES, GitRef, Project, ChimeraError, WorkTree, as_date, find_drift, git, is_text
from .verify import cache_key, critical_sources, run_required, verify_task

LEGAL_BACKWARD = {("verified", "active")}


def rank(status):
    return CHAIN.index(status) if status in CHAIN else -1


def transition_error(current, target):
    """Check a requested change. Unchanged records are not transitions."""
    if current == "cancelled":
        return "cancelled tasks stay cancelled; open a new task"
    if current in {"accepted", "delivered"} and (current, target) != ("accepted", "delivered"):
        return f"cannot move from {current} to {target}"
    if target != "cancelled" and (current, target) not in LEGAL_BACKWARD and rank(target) <= rank(current):
        return f"{current} → {target} is not a legal transition"


@dataclass
class GateResult:
    authoritative: bool
    platform: str
    author: str = ""
    approvers: list = field(default_factory=list)
    base: str = ""
    changed: list = field(default_factory=list)
    blocked: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    info: list = field(default_factory=list)
    verification: dict = field(default_factory=dict)
    mode_label: str = ""

    @property
    def passed(self):
        return not self.blocked

    def as_dict(self):
        return {**self.__dict__, "passed": self.passed}

    def render(self):
        if self.passed:
            if self.authoritative:
                head = "PASS"
            elif self.mode_label:
                head = f"PROVISIONAL PASS ({self.mode_label})"
            else:
                head = "PROVISIONAL PASS (local preview — not a merge decision)"
        else:
            if self.authoritative:
                head = "BLOCKED"
            elif self.mode_label:
                head = f"PROVISIONAL BLOCK ({self.mode_label})"
            else:
                head = "PROVISIONAL BLOCK (local preview)"
        lines = [f"{head} · platform {self.platform} · author {self.author} · "
                 f"approvals {', '.join(self.approvers) or 'none'} · base {self.base[:12]}"]
        lines += [f"  BLOCKED  {b}" for b in self.blocked]
        lines += [f"  WARN     {w}" for w in self.warnings]
        lines += [f"  NOTE     {i}" for i in self.info]
        return "\n".join(lines)


def changed_paths(root, since):
    names = {n for n in git(root, "diff", "--name-only", "-z", since).split("\0") if n}
    return sorted(names | set(untracked(root)))


def readiness(head, base, task, policy, *, local=False, check_stale_deps=False, files=None, pending=()):
    m, out = task.meta, []
    for key in ("owner", "outcome"):
        if not is_text(m.get(key)):
            out.append(f"needs {key}")
    if not m.get("acceptance"):
        out.append("needs at least one acceptance criterion")
    out += head.task_issues(task)
    for c in m.get("acceptance", []) or []:
        if not isinstance(c, dict):
            continue
        for s in c.get("source", []) or []:
            if s in head.records and head.get(s).type in {"rule", "policy", "feature"}:
                try:
                    s = head.resolve(s)
                except ChimeraError as exc:
                    out.append(str(exc))
                    continue
            if s in head.records and head.get(s).type != "task" and not head.effective(head.get(s)):
                out.append(f"{c.get('id')}: source {s} is {head.get(s).status}, not in effect")
        if c.get("method") == "manual" and not local and policy.principals and not any(
                c.get("role") in p.get("roles", []) for p in policy.principals.values()):
            out.append(f"{c.get('id')}: no principal holds role {c.get('role')!r}")
    snap = files
    for dep in task.links("depends_on"):
        b = base.records.get(dep)
        if local and b and b.status == "active" and dep in pending:
            continue  # Preflight only. Recheck after the earlier task has actually finished.
        if not b or b.status not in {"accepted", "delivered"}:
            if local:
                out.append(f"dependency {dep} is not accepted yet")
            else:
                out.append(f"dependency {dep} is not accepted on the protected branch")
        elif local and check_stale_deps and b.status == "accepted" and task.status in {"proposed", "ready"}:
            dep_owns = [p for p in (b.meta.get("owns") or []) if is_text(p)] if isinstance(b.meta.get("owns"), list) else []
            if dep_owns:
                from .local_work import finish_status, is_legacy_start, working_files
                from .records import matches_owns
                if not is_legacy_start(head, b):
                    if snap is None:
                        snap = working_files(head)
                    last, fresh = finish_status(head, b, files=snap, dependency=True)
                    if last is not None and not fresh:
                        evolved = False
                        b_vfiles = last.get("verified_files")
                        if isinstance(b_vfiles, dict):
                            changed_in_b = [
                                p
                                for p in (snap.keys() | b_vfiles.keys())
                                if matches_owns(p, dep_owns) and snap.get(p) != b_vfiles.get(p)
                            ]
                            if changed_in_b:
                                for other in head.records.values():
                                    if (
                                        other.type == "task"
                                        and other.status in {"accepted", "delivered"}
                                        and b.id in other.links("depends_on")
                                        and isinstance(other.meta.get("owns"), list)
                                    ):
                                        other_owns = [p for p in other.meta["owns"] if is_text(p)]
                                        if (
                                            other_owns
                                            and all(matches_owns(p, other_owns) for p in changed_in_b)
                                            and finish_status(head, other, files=snap, dependency=True)[1]
                                        ):
                                            evolved = True
                                            break
                        if not evolved:
                            out.append(f"dependency {dep} verification is stale; rerun finish {dep}")
    out += closure(head, task.id).problems
    if not out and (not local or not policy.data.get("planning")):
        from . import review
        required = review.risks(head, task.links("owns"), [task])
        if error := review.sequence_error(head, task, required):
            out.append(error)
    return out


def _shared_inputs(head, base):
    """Only take extra snapshots when multiple gate consumers can share a result."""
    from .local_work import working_files
    names = list(head.policy.always)
    for tid, task in head.records.items():
        old = base.records.get(tid)
        if task.type == "task" and rank(task.status) >= rank("verified") and (not old or old.status != task.status):
            names.extend(task_checks(task))
    keys = [cache_key(head.root, n, head.policy.checks[n]) for n in names if n in head.policy.checks]
    if len(set(keys)) < len(keys):
        return working_files(head)


def _always(head, result, shared, before):
    policy = head.policy
    checks = run_required(head.root, policy, policy.always, shared)
    for check_id in policy.always:
        spec = policy.checks.get(check_id)
        if spec is None:
            result.blocked.append(f"always-run check {check_id} is not defined")
            continue
        r = checks[check_id]
        result.verification.setdefault("always", {})[check_id] = r.as_dict()
        if r.state != "passing":
            waiver, expired = policy.waiver(check_id, None, head.today)
            if r.state in {"flaky", "invalid"} and waiver and not expired:
                result.info.append(f"always-run {check_id} is {r.state}; waived until {waiver['expires']}")
            else:
                result.blocked.append(f"always-run check {check_id} is {r.state}")
    if before is not None:
        from .local_work import working_files
        if before != working_files(head):
            result.blocked.append("project inputs changed during shared verification")


def run_gate(root, platform, base=None, today=None, run_checks=True, checks_only=False):
    root = Path(root).resolve()
    base_ref = base or platform.base()
    mode_label = ""
    if platform.trusted and not run_checks:
        mode_label = "governance only — require gate-checks alongside it"
    elif platform.trusted and checks_only:
        mode_label = "checks only — require gate-governance alongside it"
    result = GateResult(
        authoritative=platform.trusted and run_checks and not checks_only,
        platform=platform.name,
        base=base_ref,
        mode_label=mode_label,
    )
    if not run_checks:
        result.info.append("checks skipped (--no-checks): pair with gate --checks-only for full verification")
    if checks_only:
        result.info.append("checks-only run (--checks-only): pair with gate --no-checks for full governance")
    try:
        git(root, "rev-parse", "--verify", f"{base_ref}^{{commit}}")
        policy = Policy.load(GitRef(root, base_ref))
        if policy.workflow != "github":
            policy = copy.copy(policy)
            policy.workflow = "github"
        since = git(root, "merge-base", base_ref, "HEAD").strip()
        base_project = Project(root, GitRef(root, since), policy, today)
        head = Project(root, WorkTree(root), policy, today)
    except ChimeraError as exc:
        result.blocked.append(f"cannot evaluate: {exc}")
        return result
    result.base = git(root, "rev-parse", base_ref).strip()
    shared = {}  # One raw result per head and gate. Each consumer applies its own waiver.
    before_checks = _shared_inputs(head, base_project) if run_checks else None
    if checks_only:
        result.changed = changed_paths(root, since)
        for tid in sorted({i for i, r in head.records.items() if r.type == "task"}):
            b, h = base_project.records.get(tid), head.records.get(tid)
            bs, hs = (b.status if b else None), h.status
            if bs != hs and rank(hs) >= rank("verified"):
                v = verify_task(head, tid, shared_cache=shared)
                result.verification[tid] = v.results
                result.blocked += [f"{tid}: {p}" for p in v.problems]
                result.info += [f"{tid}: {n}" for n in v.notes]
        _always(head, result, shared, before_checks)
        return result
    author = platform.author()
    raw = platform.approvals()
    approvers = sorted({a for a in raw if a != author})
    result.author, result.approvers = author, approvers
    if author in raw:
        result.warnings.append(f"{author} approved their own change; self-approval does not count")
    for a in approvers:
        if a not in policy.principals:
            result.warnings.append(f"approval from {a} carries no roles: not a principal in chimera.yml")

    errors, warnings = head.issues()
    result.blocked += [f"structure: {e}" for e in errors]
    result.warnings += [f"draft: {w}" for w in warnings]

    changed = changed_paths(root, since)
    result.changed = changed
    required: dict[str, list[str]] = {}

    def need(role, reason):
        required.setdefault(role, []).append(reason)

    record_types = {}
    for project in (base_project, head):
        for record in project.records.values():
            record_types.setdefault(record.path, set()).add(record.type)
    for path in changed:
        for cls, role in policy.classify(path, record_types.get(path, ())):
            need(role, f"{cls} change: {path}")
    if "chimera.yml" in changed:
        try:
            Policy.load(WorkTree(root))
        except ChimeraError as exc:
            result.blocked.append(f"candidate chimera.yml is invalid: {exc}")
        result.info.append("chimera.yml changed: this run used the protected version; the change applies after merge")

    moving_to_verified = []
    for tid in sorted({i for i, r in head.records.items() if r.type == "task"}
                      | {i for i, r in base_project.records.items() if r.type == "task"}):
        b, h = base_project.records.get(tid), head.records.get(tid)
        if h is None:
            if b and b.status not in {"proposed", "cancelled"}:
                result.blocked.append(f"{tid}: task was deleted; set status: cancelled instead")
            continue
        if h.type != "task":
            continue
        bs, hs = (b.status if b else None), h.status
        mode = h.meta.get("mode", "standard")
        contract_changed = b is None or b.contract() != h.contract()
        if bs in {"accepted", "delivered"} and contract_changed:
            result.blocked.append(f"{tid}: accepted contracts are immutable; open a new task")
        if bs != hs and (error := transition_error(bs, hs)):
            result.blocked.append(f"{tid}: {error}")
            continue
        was_protected = b and b.meta.get("mode", "standard") != "lightweight"
        if contract_changed and (mode != "lightweight" or was_protected) and (
                bs in {"ready", "active", "verified"} or hs not in DRAFT_STATES | {"cancelled"}):
            need(policy.contract_role, f"acceptance contract of {tid} {'changed' if b else 'created'}")
        before_claim = b.meta.get("claimed_by") if b else None
        if before_claim and h.meta.get("claimed_by") != before_claim and author != before_claim:
            result.blocked.append(f"{tid}: already claimed by {before_claim}; only they can hand it over")
            continue
        if bs == hs or hs == "cancelled" or (bs, hs) in LEGAL_BACKWARD:
            continue
        if mode != "lightweight" and rank(hs) > rank("ready") and rank(bs) < rank("ready"):
            result.blocked.append(f"{tid}: merge its acceptance contract as ready before work starts "
                                  f"({mode} tasks freeze acceptance first)")
            continue
        if rank(hs) >= rank("ready"):
            result.blocked += [f"{tid}: not ready: {e}" for e in readiness(head, base_project, h, policy)]
        if rank(hs) >= rank("active"):
            who, before = h.meta.get("claimed_by"), (b.meta.get("claimed_by") if b else None)
            if not who:
                result.blocked.append(f"{tid}: active work needs claimed_by")
            elif rank(bs) < rank("active") and who != author and before != who:
                result.blocked.append(f"{tid}: claimed_by {who} but the change comes from {author}; "
                                      "claim tasks under your own identity")
        if rank(hs) >= rank("verified"):
            moving_to_verified.append(h)
            if run_checks:
                v = verify_task(head, tid, shared_cache=shared)
                result.verification[tid] = v.results
                result.blocked += [f"{tid}: {p}" for p in v.problems]
                result.info += [f"{tid}: {n}" for n in v.notes]
        if rank(hs) >= rank("accepted"):
            rules = policy.mode_rules(mode)
            known = [a for a in approvers if a in policy.principals]
            if len(known) < rules.get("reviews", 0):
                result.blocked.append(f"{tid}: {mode} acceptance needs {rules['reviews']} independent "
                                      f"review(s) from known principals; has {len(known)}")
            human_role = rules.get("human_role")
            if human_role and not any(policy.is_human(a) and human_role in policy.roles(a) for a in approvers):
                if policy.fills(author, human_role, mode):
                    result.info.append(f"{tid}: {human_role} sign-off given by the author {author} (author_may_fill)")
                else:
                    result.blocked.append(f"{tid}: {mode} acceptance needs approval from a human {human_role}")
            for c in h.meta.get("acceptance", []) or []:
                if not isinstance(c, dict) or c.get("method") != "manual":
                    continue
                cid, role = c.get("id"), c.get("role")
                critical = critical_sources(head, c)
                judges = [a for a in approvers if role in policy.roles(a) and (policy.is_human(a) or not critical)]
                if not judges:
                    if policy.fills(author, role, mode):
                        result.info.append(f"{tid}/{cid}: judged by the author {author} as {role} (author_may_fill)")
                    elif critical:
                        result.blocked.append(f"{tid}/{cid}: covers critical rule {', '.join(critical)}; "
                                              f"needs judgment from a human {role}")
                    else:
                        result.blocked.append(f"{tid}/{cid}: manual criterion needs judgment from a {role}")
                missing = [p for p, found in select(root, c.get("evidence", []) or []).items() if not found]
                if missing:
                    result.blocked.append(f"{tid}/{cid}: evidence for the judge is missing: {', '.join(missing)}")
        if rank(hs) >= rank("delivered"):
            d = h.meta.get("delivery")
            if not isinstance(d, dict) or not is_text(d.get("ref")):
                result.blocked.append(f"{tid}: delivered tasks need delivery.ref (release, deploy or handover)")
            for obj in h.links("supports"):
                o = head.records.get(obj)
                if o is not None and o.type == "objective" and o.meta.get("stage") in {None, "hypothesis", "baseline"}:
                    result.info.append(f"{tid}: delivered work supports {obj}; start measuring it (stage, measure_at)")

    # Knowledge drift: changed files that a component or process describes.
    reconciled = {r for t in moving_to_verified for r in t.links("reconciled")}
    for message in find_drift(head, changed, reconciled):
        (result.blocked if moving_to_verified else result.warnings).append(f"drift: {message}")

    # Project-wide checks that run on every change, with or without a task.
    if run_checks:
        _always(head, result, shared, before_checks)

    for w in policy.waivers:
        try:
            days =(as_date(w["expires"]) - head.today).days
        except ChimeraError:
            continue
        if days < 0:
            result.warnings.append(f"waiver for {w['check']} expired on {w['expires']}; it no longer applies")
        elif days <= 14:
            result.warnings.append(f"waiver for {w['check']} expires in {days} days")

    for role, reasons in sorted(required.items()):
        if policy.is_human(author) and role in policy.roles(author):
            result.info.append(f"{role} authority provided by the author ({author})")
            continue
        if not any(role in policy.roles(a) for a in approvers):
            shown = "; ".join(reasons[:4]) + (f"; and {len(reasons) - 4} more" if len(reasons) > 4 else "")
            result.blocked.append(f"needs approval from a {role}: {shown}")
    return result
