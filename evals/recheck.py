"""Independent, local recheck of saved outputs. No model calls or simulated approvals."""

import json
import shutil
import sqlite3
import sys
import tempfile
import zipfile
from pathlib import Path


def main():
    archive, *folders = sys.argv[1:]
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp).resolve()
        with zipfile.ZipFile(archive) as z:
            z.extractall(base)
        sys.path.insert(0, str(base / "chimera/scripts/engine"))
        from chimera_engine import install, tasks
        from chimera_engine.journal import snapshot
        from chimera_engine.records import Project
        from chimera_engine.verify import run_check

        for folder in folders:
            data = {}
            for work in sorted((Path(folder).resolve() / "runs").iterdir()):
                db = work / ".chimera/local/precision.sqlite"
                if not db.exists():
                    continue
                with sqlite3.connect(db.as_uri() + "?mode=ro", uri=True) as conn:
                    events = [
                        (kind, json.loads(raw))
                        for kind, raw in conn.execute(
                            "select kind,data from events order by seq"
                        )
                    ]
                if not events:
                    continue
                job = events[-1][1]
                target = base / Path(folder).name / work.name
                target.mkdir(parents=True)
                install.init(target, "software", False)
                for name in ("src", "tests"):
                    shutil.copytree(
                        work / name,
                        target / name,
                        dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("__pycache__"),
                    )
                shutil.copy(work / "chimera.yml", target)
                project = Project(target)
                tree = snapshot(project)
                result = run_check(target, "unit", project.policy.checks["unit"])
                summary = dict(
                    unit=result.state,
                    steps=[kind for kind, _ in events],
                    status=job["status"],
                    restored=list((job.get("proof") or {}).get("restored", {})),
                    route=job["route"],
                    risks=job["risks"],
                    rules=job["rules"],
                    requirements=job["requirements"],
                    plan=job["plan"],
                    tasks=job.get("tasks", []),
                    integration=job.get("integration"),
                    approved={k: v["verdict"] for k, v in job["decisions"].items()},
                )
                if job.get("tasks"):
                    # Validate the structure against its original snapshot. Rerun checks on final files only.
                    # Drop pre-release checkpoint metadata. Only the submitted structure is under test.
                    job.pop("replay", None)
                    job.pop("steps", None)
                    declared = {}
                    tasks.configure(project, job, job["before"], declared)
                    proof = {"checks": {"unit": result.as_dict()}}
                    tasks.combined(project, job, tree, proof)
                    summary["final_checks"] = {
                        key: report["state"] for key, report in proof["tasks"].items()
                    }
                    assert len(proof["tasks"]) == len(job["tasks"]) + 1
                assert result.state == "passing" and snapshot(project) == tree
                data[work.name] = summary
                print(
                    Path(folder).name,
                    work.name,
                    result.state,
                    len(summary.get("final_checks", {})),
                    flush=True,
                )
            (Path(folder) / "rechecked.json").write_text(
                json.dumps(data, indent=2) + "\n"
            )


if __name__ == "__main__":
    main()
