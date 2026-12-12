"""Independent host facts, cumulative controls, and review selection."""

import json
import os
from pathlib import Path

from . import evidence, routes
from .journal import require, valid_name
from .records import digest, matches

IMPACT = ("bounded", "uncertain", "controlled")


def strict(pairs):
    out = {}
    for k, v in pairs:
        require(k not in out, f"duplicate JSON key {k}")
        out[k] = v
    return out


def prepare(project, message, data, tree):
    """Produce the host envelope. Only a protected external launcher can install it."""
    require(
        os.getenv("CHIMERA_REQUEST_FILE")
        and set(data) - {"audit"} == {"work", "impact", "scope"},
        "prepare requires original file, work, impact, scope and optional audit",
    )
    result = dict(
        data,
        request_sha256=digest(message.encode()),
        baseline=digest(tree),
        audit=data.get("audit", False),
    )
    validate(result, message)
    return result


def validate(data, message):
    keys = {"request_sha256", "work", "impact"}
    require(
        isinstance(data, dict)
        and set(data) in (keys, keys | {"baseline", "scope", "audit"})
        and data["request_sha256"] == digest(message.encode())
        and data["impact"] in IMPACT
        and isinstance(data["work"], list)
        and data["work"],
        "invalid host contract or request digest",
    )
    routes.validate_work(data["work"])
    if "scope" in data:
        paths = data["scope"]
        require(
            type(data["audit"]) is bool
            and isinstance(paths, list)
            and paths
            and all(valid_name(p) and not any(c in p for c in "*?[") for p in paths)
            and len(set(paths)) == len(paths),
            "host scope needs distinct literal paths and audit must be boolean",
        )


def host(message, root):
    name = os.environ.get("CHIMERA_CONTRACT_FILE")
    manifest = root / ".chimera/precision-manifest.json"
    pin = (
        json.loads(manifest.read_text()).get("host_contract")
        if manifest.exists()
        else None
    )
    if pin:
        require(
            name and str(Path(name).resolve()) == pin,
            "pinned host contract missing or substituted",
        )
    if not name:
        return None
    path = Path(name).resolve()
    require(
        os.environ.get("CHIMERA_REQUEST_FILE") and not path.is_relative_to(root),
        "host contract needs a separate external file and CHIMERA_REQUEST_FILE",
    )
    data = json.loads(path.read_bytes(), object_pairs_hook=strict)
    validate(data, message)
    if "scope" in data:
        require(
            pin
            and not Path(os.environ["CHIMERA_REQUEST_FILE"])
            .resolve()
            .is_relative_to(root),
            "active contracts need a pinned external path and external original",
        )
    elif pin:
        require(False, "pinned host must supply a prepared contract")
    return data


def bind(project, job):
    spec = host(job["messages"][-1], project.root)
    require(spec or not job.get("host"), "host contract missing on correction")
    if spec and "scope" in spec:
        require(
            spec["baseline"] == digest(job["before"]),
            "host baseline changed. Prepare before editing",
        )
    job["host"] = spec
    if spec:
        job["also"].extend(spec["work"])
        job["controlled"] = job.get("controlled", False) or spec["impact"] != "bounded"


def confirm(project, job, *, amending=False):
    """Check bound inputs on every action that relies on an existing contract."""
    name = os.environ.get("CHIMERA_REQUEST_FILE")
    if job["origin"][-1] == "file" or name or os.getenv("CHIMERA_CONTRACT_FILE"):
        require(
            name
            and Path(name).read_bytes() == job["messages"][-1].encode()
            and host(job["messages"][-1], project.root) == job.get("host"),
            "host inputs changed. Amend with the current original before continuing",
        )
    if amending:
        return
    if os.getenv("CHIMERA_REQUIRE_TASKS") == "1":
        require(job.get("tasks"), "host requires tasks. Amend first")
    if os.getenv("CHIMERA_INTENT") == "release":
        require("release" in job.get("work", []), "host requires release review")


def collect(job):
    if os.getenv("CHIMERA_INTENT") == "release":
        job["also"].append("release")
    routes.validate_work(job["also"])
    job["also"] = list(dict.fromkeys(job["also"]))
    job["work"] = list(dict.fromkeys([job["route"], *job["also"], *job["risks"]]))
    job["risks"] = sorted(
        set(job["risks"]) | set(job["also"]).intersection(routes.RISKS)
    )
    require(
        job["route"] != "direct" or job["work"] == ["direct"],
        "direct needs a single low-risk work type",
    )
    if "product" in job["work"]:
        job["require_tasks"] = True


def exact(job):
    """Only a complete machine-readable original can define this obligation."""
    if not job.get("host") or job["requirements"][0].get("superseded_by"):
        return None
    try:
        data = json.loads(job["messages"][0], object_pairs_hook=strict)
    except json.JSONDecodeError:
        return None
    if (
        not isinstance(data, dict)
        or set(data) != {"operation", "path", "before", "after"}
        or data["operation"] != "replace-text"
    ):
        return None
    path = valid_name(data["path"])
    require(
        all(isinstance(data[k], str) for k in ("before", "after"))
        and data["before"] != data["after"],
        "replace-text needs distinct original and new text",
    )
    entry = job["before"].get(path)
    require(
        entry and entry[0] == digest(data["before"].encode()),
        "replace-text baseline mismatch",
    )
    return dict(path=path, after=digest(data["after"].encode()), mode=entry[1])


def checked(job):
    """Old direct jobs used CHECKED for a pending review. Never accept those."""
    return (
        job["status"] == "CHECKED"
        and job.get("proof") is not None
        and job.get("verification", {}).get("enforced") == "CHECKS"
    )


def select(project, job, needs_plan, review, sensitive):
    prior = job.get("verification", {}).get("candidate", "V1")
    spec = job.get("host") or {}
    if "scope" in spec:
        require(
            sorted(job["owns"]) == sorted(spec["scope"]), "use exactly the host scope"
        )
    level = "V3" if needs_plan else "V2"
    reason = "mandatory plan" if needs_plan else "independent judgment"
    job["exact"] = exact(job)
    # A host contract retains its scope, audits and verification floor.
    # A feature may need a written plan without independent approval.
    if review == "on":
        level, reason = "V3", "independent review requested"
    elif not spec and (review == "off" or not sensitive):
        level = "CHECKS"
        reason = "independent review off" if review == "off" else "routine work"
    elif (
        job["host"]
        and job["host"]["impact"] == "bounded"
        and job["generation"] == 1
        and not job.get("controlled")
        and not job.get("tasks")
        and not job["risks"]
        and not job["policies"]
        and not job.get("dispute")
    ):
        if job["work"] == ["feature"] and all(
            not any(c in p for c in "*?[") for p in job["owns"]
        ):
            level, reason = "V2", "host-bounded feature"
        spec = job["exact"]
        if spec and job["work"] == ["document"] and not needs_plan:
            path = spec["path"]
            if (
                job["owns"] == [path]
                and not any(c in path for c in "*?[")
                and Path(path).suffix.lower() == ".txt"
                and not spec["mode"] & 0o111
                and not evidence.is_test(path, project.policy)
                and len(job["requirements"]) == 1
            ):
                level, reason = "V1", "host literal replacement"
    if level != "CHECKS" and prior in ("V2", "V3") and prior > level:
        level, reason = prior, "prior review floor"
    job["verification"] = dict(
        candidate=level,
        enforced="CHECKS" if level == "CHECKS" else ("V3" if needs_plan else "V2"),
        independent_review=review,
        reason=reason,
        would_skip=["PLAN"] if needs_plan and level == "V2" else [],
    )

    if "scope" in (job["host"] or {}):
        activate(project, job)


def activate(project, job):
    v = job["verification"]
    spec = job["host"]
    v["skipped"] = []
    v["audit"] = spec["audit"] or int(spec["request_sha256"], 16) % 10 == 0
    if v["candidate"] == v["enforced"]:
        return
    if v["candidate"] == "V2":
        # A new module plus tests can be judged together. Existing callers, data,
        # project configuration and existing tests cannot be edited on this path.
        files = job["owns"]
        tests = [f for f in files if evidence.is_test(f, project.policy)]
        sources = set(files) - set(tests)
        if not (
            sources
            and tests
            and all(
                f not in job["before"]
                and Path(f).suffix.lower() in evidence.CODE
                and any(
                    "command" in check and matches(f, check.get("covers", []))
                    for check in project.policy.checks.values()
                )
                for f in files
            )
        ):
            v.update(
                candidate="V3",
                reason="existing or uncovered feature inputs",
                would_skip=[],
            )
            return
    if not v["audit"]:
        v.update(enforced=v["candidate"], would_skip=[])
        if v["enforced"] == "V2":
            v["skipped"] = ["PLAN"]


def measure(job, tree, changed):
    if "PLAN" in job.get("verification", {}).get("skipped", []):
        require(
            sorted(changed) == sorted(job["owns"])
            and all(f in tree and not tree[f][1] & 0o111 for f in changed),
            "bounded feature requires all authorized source and test files without executable mode",
        )
    spec = job.get("exact")
    if spec:
        path = spec["path"]
        require(
            changed == [path] and tree.get(path) == [spec["after"], spec["mode"]],
            "replace-text requires exactly the requested bytes, path and original mode",
        )


def measured(job):
    v = job["verification"]
    if v["enforced"] == "V1":
        v["skipped"] = ["REVIEW"]
    elif v["candidate"] == "V1":
        v["would_skip"] = ["REVIEW"]


def failed(job):
    v = job.get("verification")
    if v and v["enforced"] == "V1":
        v.update(enforced="V2", skipped=[])
    if v and v["candidate"] < v["enforced"]:
        v.update(
            candidate=v["enforced"],
            reason="previous failure or uncertainty",
            would_skip=[],
        )


def observe(job, phase, verdict):
    """Retain the prediction made before an independent decision, including objections."""
    v = job.get("verification")
    if v and phase in v["would_skip"]:
        job.setdefault("shadow", []).append(
            dict(
                phase=phase,
                verdict=verdict,
                revision=job["revision"],
                candidate=v["candidate"],
            )
        )
