"""Deterministic generated faults. No model or reviewer simulation."""

import copy
import hashlib
import json
import os
import random
import sys
import tempfile
import zipfile
from pathlib import Path
from unittest.mock import Mock, patch

with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp).resolve()
    with zipfile.ZipFile(sys.argv[1]) as z:
        z.extractall(home)
    sys.path.insert(0, str(home / "chimera/scripts/engine"))
    from chimera_engine import contract, install, workflow
    from chimera_engine.journal import snapshot
    from chimera_engine.records import ChimeraError, Project

    root = home / "project"
    install.init(root, "software", False, home / "spec")
    project = Project(root)
    rng = random.Random(33027)
    counters = {}
    original, spec = home / "original", home / "spec"
    with patch.dict(
        os.environ, CHIMERA_REQUEST_FILE=str(original), CHIMERA_CONTRACT_FILE=str(spec)
    ):
        for i in range(320):
            path = f"{rng.getrandbits(52):x}.txt"
            target = root / path
            target.write_bytes(b"old")
            quantity = rng.randrange(2, 9999)
            text = f"{rng.choice(['≤', '≥', '<', '>'])} {quantity} µs\n{rng.getrandbits(32):x}\n"
            original.write_text(
                json.dumps(
                    dict(operation="replace-text", path=path, before="old", after=text)
                )
            )
            spec.write_text(
                json.dumps(
                    dict(
                        request_sha256=hashlib.sha256(
                            original.read_bytes()
                        ).hexdigest(),
                        work=["document"],
                        impact="bounded",
                        scope=[path],
                        baseline=hashlib.sha256(
                            json.dumps(
                                snapshot(project),
                                sort_keys=True,
                                ensure_ascii=False,
                                separators=(",", ":"),
                            ).encode()
                        ).hexdigest(),
                        audit=False,
                    )
                )
            )
            j = Mock(job=None, seq=0)
            initial = contract.start(
                project, j, dict(route="document", owns=[path]), snapshot(project)
            )
            assert initial["verification"]["candidate"] == "V1"
            mode = target.stat().st_mode & 0o777
            for kind, value in dict(
                sign=text.translate(str.maketrans("≤≥<>", "≥≤><")),
                boundary=text.replace(str(quantity), str(quantity + 1), 1),
                unit=text.replace("µs", "ms"),
                omitted=text.splitlines()[0] + "\n",
                extra=text + "x",
                newline=text.replace("\n", "\r\n"),
                permission=text,
                scope=text,
                deleted=None,
                correct=text,
            ).items():
                job = copy.deepcopy(initial)
                if value is not None:
                    target.write_bytes(value.encode())
                    target.chmod(mode if kind != "permission" else mode | 0o100)
                else:
                    target.unlink()
                side = root / "elsewhere.txt"
                if kind == "scope":
                    side.write_bytes(b"other")
                try:
                    workflow.check(project, j, job, snapshot(project))
                except ChimeraError as e:
                    assert kind == "scope" and "out of scope" in str(e)
                if kind == "correct":
                    audit = (
                        int(hashlib.sha256(original.read_bytes()).hexdigest(), 16) % 10
                        == 0
                    )
                    if audit:
                        assert job["status"] == "REVIEW" and job["verification"][
                            "would_skip"
                        ] == ["REVIEW"]
                    else:
                        assert job["status"] == "AUTO_VERIFIED" and job["verification"][
                            "skipped"
                        ] == ["REVIEW"]
                    kind = "audited" if audit else "automatic"
                else:
                    assert (
                        job["status"] in {"BUILD", "FAILED"}
                        and not job["proof"]
                        and not job["verification"]["would_skip"]
                    )
                counters[kind] = counters.get(kind, 0) + 1
                side.unlink(missing_ok=True)
            target.unlink()
    print(json.dumps(counters, indent=2))
