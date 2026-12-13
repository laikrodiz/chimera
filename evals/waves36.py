"""Exercise a fan-out, a single parent and a join with five simultaneous file writers."""

import os
import sys
import threading
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory


def build(name, path, gate, hold):
    if gate:
        gate.wait(timeout=30)
    if name in "de":
        assert hold.wait(timeout=60)
    inputs = {"f": "a", "g": "bc"}.get(name, "")
    source = "".join(f"from src.unit_{c} import value as {c}\n" for c in inputs)
    expression = "+".join(inputs) if inputs else str(ord(name) - 96)
    (path / f"src/unit_{name}.py").write_text(source + "value=" + expression + "\n")
    expected = {"f": 1, "g": 5}.get(name, ord(name) - 96)
    (path / f"tests/{name}.py").write_text(
        f"from src.unit_{name} import value\nassert value=={expected}\n"
    )
    if name == "g":
        (path / "tests/combo.py").write_text(
            "from src.unit_f import value as f\nfrom src.unit_g import value as g\n"
            "from src.unit_d import value as d\nfrom src.unit_e import value as e\nassert f+g+d+e==15\n"
        )


def main(archive):
    with TemporaryDirectory() as folder:
        with zipfile.ZipFile(archive) as z:
            z.extractall(folder)
        os.environ["TEST_CHIMERA_TOOL"] = str(
            Path(folder) / "chimera/scripts/tools/chimera.py"
        )
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
        from test_waves import Waves

        trial = Waves()
        hold = threading.Event()
        gate = threading.Barrier(5)
        trial.setUp()
        try:
            trial.job.update(
                request="Produce values for a b c d e f g",
                plan="Compute independent values, copy a to f and sum b and c in g. Check combined output.",
                tasks=[
                    dict(
                        id=n,
                        feature="Value " + n,
                        quote=n,
                        expect="Compute " + n,
                        after={"f": ["a"], "g": ["b", "c"]}.get(n, []),
                        owns=[f"src/unit_{n}.py", f"tests/{n}.py"]
                        + (["tests/combo.py"] if n == "g" else []),
                        check=f"tests/{n}.py",
                    )
                    for n in "abcdefg"
                ],
                integration=dict(
                    expect="Compute the combined sum", check="tests/combo.py"
                ),
            )
            trial.plan()
            with ThreadPoolExecutor(max_workers=5) as pool:
                work = trial.workers()
                assert set(work) == set("abcde")
                jobs = {
                    n: pool.submit(build, n, path, gate, hold)
                    for n, path in work.items()
                }
                try:
                    for n in "afbcg":
                        jobs[n].result(timeout=30)
                        receipt = trial.cli("integrate", n)
                        assert not jobs["d"].done() and not jobs["e"].done()
                        for child in receipt["ready"]:
                            path = trial.workers(child)[child]
                            jobs[child] = pool.submit(build, child, path, None, hold)
                        print("integrated", n, "newly ready", receipt["ready"])
                finally:
                    hold.set()
                for n in "ed":
                    jobs[n].result(timeout=30)
                results = list(pool.map(lambda n: trial.cli("integrate", n), "ed"))
                assert sorted(len(r["completed"]) for r in results) == [6, 7]
            result = trial.cli("check", "--short")
            assert result["status"] == "REVIEW" and len(result["task_checks"]) == 8
            trial.cli(
                "witness",
                "external",
                body="from src.unit_g import value\nassert value==5",
            )
            trial.cli("decide", body=trial.approve(trial.cli("review")))
            assert trial.cli("finish", "--short")["status"] == "VERIFIED"
            assert not list((trial.root / ".chimera/local/worktrees").iterdir())
            print(
                "Seven steps, combined check and simulated review passed. No worker directories remain."
            )
        finally:
            trial.doCleanups()


if __name__ == "__main__":
    main(sys.argv[1])
