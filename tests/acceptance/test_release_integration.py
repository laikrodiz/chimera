"""Check the real handoff between a complete plan and the installed skill."""
import argparse
import time
import os
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import yaml
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "evals"), str(ROOT / "tests")]
import test_v260  # noqa: E402
import release  # noqa: E402


# The observation is one real concurrent handoff. Either producer can win.
# The receipt covers this sample only. Future verifications need a new sample.
TRANSFER = """import queue, threading
channel = queue.Queue(maxsize=256)
count = 160000
def post(sender):
    for i in range(count):
        channel.put((sender, i))
workers = [threading.Thread(target=post, args=(sender,)) for sender in (0, 1)]
for worker in workers:
    worker.start()
next_index = [0, 0]
for _ in range(2 * count):
    sender, index = channel.get()
    assert index == next_index[sender]
    next_index[sender] += 1
for worker in workers:
    worker.join()
assert next_index == [count, count] and channel.empty()
"""


def command(root, *args, body=None, code=0):
    script = root / ".chimera/chimera.py"
    proc = subprocess.run([sys.executable, "-B", script, *args], cwd=root,
                          input=json.dumps(body) if body else None, capture_output=True, text=True, check=False,
                          env=dict(os.environ, HOME=str(root.parent), CHIMERA_OFFLINE="1",
                                   PYTHONDONTWRITEBYTECODE="1"), timeout=90)
    if proc.returncode != code:
        raise RuntimeError(f"{args} returned {proc.returncode}: {proc.stdout} {proc.stderr}")
    return proc.stdout + proc.stderr if code else proc.stdout


def approve(root, stage):
    """Fixed fixture decisions. No people, real agents or external services are involved."""
    args = ["review", stage, "TASK-001"]
    packet = json.loads(command(root, *args))
    command(root, *args, "--by", "Test " + stage, "--approve", "--revision", packet["revision"],
            body={name: "Synthetic evidence for " + name for name in packet["required"]})
    return packet


def start(root, primary, reviewed=True):
    (root / "knowledge/F-A.md").write_text("---\nid: F-A\ntype: feature\nstatus: active\n"
                                           "title: Order report\nsummary: Publish order count\n---\n")
    task = dict(outcome="Publish accepted count", lines=[1], source=["F-A"],
                owns=["deliverables/count.md"], check=primary)
    command(root, "plan", "document", "--submit", *(["--review"] if reviewed else []),
            body=dict(request="Report the accepted order count.", tasks=[task]))
    if reviewed:
        approve(root, "plan")
    command(root, "start", "TASK-001")
    (root / "deliverables").mkdir(exist_ok=True)
    (root / "deliverables/count.md").write_text("7\n")


# A complete validation of a generated batch, then one real build-to-service handoff.
# The same assertions run in the same order with both layouts.
BATCH = """import json
limit = int(Path('deliverables/count.md').read_text())
assert limit == 7
for i in range({rows}):
    record = dict(order=i, units=i % limit + 1)
    payload = json.dumps(record, sort_keys=True)
    assert json.loads(payload) == record
"""
BUILD = """out = Path('dist/count.txt')
out.parent.mkdir(exist_ok=True)
out.write_bytes(Path('deliverables/count.md').read_bytes())
assert out.read_text() == '7\\n'
"""
HANDOFF = """assert Path('../external').read_text() == 'ready'
assert int(Path('dist/count.txt').read_text()) == 7
"""


def measure(source, case="mixed", drift=False, rows=250000, *, external_counts_only=False):
    routine = case == "routine"
    with tempfile.TemporaryDirectory() as td:
        home = Path(td).resolve()
        root = home / "example"
        root.mkdir()
        subprocess.run([sys.executable, "-B", source / "tools/chimera.py", "--root", ".", "init",
                        "--kind", "document"], cwd=root, env=dict(os.environ, HOME=td, CHIMERA_OFFLINE="1"),
                       capture_output=True, check=True)
        config = root / "chimera.yml"
        policy = yaml.safe_load(config.read_text())
        checks = {"count": (True, "assert Path('deliverables/count.md').read_text() == '7\\n'")}
        state = home / "external"
        state.write_text("ready")
        if case in ("snapshot", "joined"):
            (root / ".gitignore").write_text("dist/\n.chimera/local/\n")
            batch = BATCH.format(rows=rows)
            checks = (dict(count=(True, batch), build=(True, BUILD), service=(False, HANDOFF))
                      if case == "snapshot" else dict(count=(False, batch + BUILD + HANDOFF)))
        elif not routine:
            checks.update(transfer=(False, TRANSFER),
                          service=(False, "assert Path('../external').read_text() == 'ready'"))
        policy["checks"] = {}
        for name, (mode, script) in checks.items():
            path = "checks/" + name + ".py"
            (root / path).parent.mkdir(exist_ok=True)
            (root / path).write_text("from pathlib import Path\n"
                                     f"with open({str(home / 'launches')!r},'a') as log: print('{name}',file=log)\n" + script)
            policy["checks"][name] = dict(command=["python3", path], reusable=mode, covers=["deliverables/count.md"])
        if case == "snapshot":
            policy["checks"]["count"]["snapshot"] = ["checks/count.py", "deliverables/count.md"]
            policy["checks"]["build"]["outputs"] = ["dist/count.txt"]
        policy["always"] = list(checks)[1:]
        config.write_text(yaml.safe_dump(policy))
        start(root, "count", reviewed=not routine)
        started = time.monotonic()
        out = command(root, "finish", "TASK-001", code=0 if routine else 1)
        if not routine:
            assert "review result" in out
            approve(root, "result")
            if drift:
                state.write_text("unavailable")
            out = command(root, "finish", "TASK-001", code=int(drift))
        ms = round(1000 * (time.monotonic() - started), 2)
        assert ("REQUEST VERIFIED" in out) == (not drift)
        assert (root / ".chimera/local/work/TASK-001/request.json").exists() == (not drift)
        if drift:
            report = json.loads((root / ".chimera/local/work/TASK-001/finish.json").read_text())
            name = "count" if case == "joined" else "always/service"
            assert report["checks"][name]["state"] == "failing", report["result"]
        calls = (home / "launches").read_text().splitlines()
        if case == "snapshot":
            # 2.18 rechecked an isolated input after a later build. Do not mask either trace.
            assert calls[:3] == ["count", "build", "service"] and calls[3:] in (["service"], ["count", "service"]), calls
        elif case == "joined":
            assert calls == ["count", "count"]
        elif routine:
            assert calls == ["count"]
        else:
            assert calls == ["count", "transfer", "service", "transfer", "service"], calls
        # A cross-version benchmark can use the same external launch log
        # on older installations that predate status --stats.
        if external_counts_only:
            return dict(ms=ms, launches=calls, verified=not drift)
        stats = json.loads(command(root, "status", "TASK-001", "--stats"))
        assert stats["totals"]["attempts"] == len(calls)
        return dict(ms=ms, launches=calls, decisions=stats["totals"]["decisions"], verified=not drift)


class Integration(unittest.TestCase):
    @unittest.skipUnless(os.name == "posix", "uses process signals")
    def test_installed_split_and_interrupted_delivery(self):
        """One reviewed request. Every feature has a distinct check, including the shared exclusion."""
        with tempfile.TemporaryDirectory() as td:
            home = Path(td).resolve()
            root = home / "operator"
            root.mkdir()
            release.skill_archive(ROOT, home / "skill.zip")
            with ZipFile(home / "skill.zip") as artifact:
                artifact.extractall(home)
            tool = home / "chimera/scripts/tools/chimera.py"
            env = dict(os.environ, HOME=td, CHIMERA_OFFLINE="1", PYTHONDONTWRITEBYTECODE="1")
            subprocess.run([sys.executable, "-B", tool, "--root", ".", "init", "--kind", "document"],
                           cwd=root, env=env, capture_output=True, check=True)
            config = root / "chimera.yml"
            policy = yaml.safe_load(config.read_text())
            checks, tasks = {}, []
            (root / "checks").mkdir()
            for name in ("guide", "terms", "help"):
                key = "F-" + name.upper()
                (root / "knowledge" / f"{key}.md").write_text(
                    f"---\nid: {key}\ntype: feature\nstatus: active\ntitle: {name}\nsummary: Show {name}\n---\n")
                path = f"deliverables/{name}.md"
                script = f"checks/{name}.py"
                (root / script).write_text(
                    f"from pathlib import Path\nassert Path('{path}').read_text() == '{name}'\n")
                checks[name] = dict(command=["python3", script], reusable=True, covers=[path])
                tasks.append(dict(outcome=f"Show {name}", source=[key], lines=[1, 2],
                                  owns=[path], check=name, delivery={"ref": "sample"}))
            (root / "checks/combined.py").write_text(
                "import time\nfrom pathlib import Path\n"
                "if Path('../pause').exists():\n"
                "    Path('../began').touch()\n"
                "    time.sleep(20)\n"
                "assert sorted(p.read_text() for p in Path('deliverables').glob('*.md')) == ['guide','help','terms']\n")
            checks["combined"] = dict(command=["python3", "checks/combined.py"], reusable=False,
                                      covers=["deliverables/**"])
            policy.update(checks=checks, always=[])
            config.write_text(yaml.safe_dump(policy))
            ids = ["TASK-001", "TASK-002", "TASK-003"]
            body = dict(request="Prepare all three documents.\nExclude private information.", tasks=tasks)
            command(root, "plan", "product", "--submit", "--integration", "combined", body=body)
            approve(root, "plan")
            command(root, "start", *ids)
            (root / "deliverables").mkdir(exist_ok=True)
            for task in tasks:
                (root / task["owns"][0]).write_text(task["check"])
            self.assertIn("review result", command(root, "finish", *ids, code=1))
            approve(root, "result")
            self.assertIn("REQUEST VERIFIED", command(root, "finish", *ids))
            (home / "pause").touch()
            proc = subprocess.Popen([sys.executable, "-B", root / ".chimera/chimera.py", "finish", *ids],
                                    cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            try:
                end = time.monotonic() + 15
                while not (home / "began").exists() and proc.poll() is None and time.monotonic() < end:
                    time.sleep(.02)
                self.assertTrue((home / "began").exists())
            finally:
                proc.terminate()
                proc.communicate(timeout=25)
            (home / "pause").unlink()
            self.assertIn("finish", command(root, "move", ids[-1], "delivered", code=2))
            self.assertIn("REQUEST VERIFIED", command(root, "finish", *reversed(ids)))
            command(root, "move", ids[-1], "delivered")

    def test_one_run_per_unchanged_suite_on_approved_handoff(self):
        # Count real subprocess executions across review. The log lives outside the checked tree.
        config = yaml.safe_load((ROOT / "chimera.yml").read_text())
        self.assertTrue({"git", "node"} <= set(config["environment"]["commands"]))
        for check in ("doctor", "prepare-release", "release-integration"):
            self.assertFalse(config["checks"][check]["reusable"])
        g = test_v260.Amendments()
        self.addCleanup(g.doCleanups)
        g.setUp()
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        log = Path(home.name) / "calls"
        checks = yaml.safe_load((g.root / "chimera.yml").read_text())["checks"]
        suites = ["unit-tests", "adversarial-tests"]
        for name in suites:
            spec = config["checks"][name]
            self.assertTrue(spec["reusable"])
            self.assertIn("evals/regress.py", spec["command"])
            self.assertIn("evals", spec["snapshot"])
            g.put(name + ".py", f"with open({str(log)!r},'a') as f: print({name!r},file=f)\n")
            checks[name] = dict(spec, command=[sys.executable, "-B", name + ".py"], covers=["deliverables/**"],
                                snapshot=[name + ".py", "deliverables"])
        g.change("chimera.yml", checks=checks, always=suites)
        task = {"outcome": "Prepare guide", "source": ["F-A"], "owns": ["deliverables/guide.md"],
                "delivery": {"ref": "preview"}, "check": "no-placeholders", "proves": ["readiness", "authorization"]}
        g.cli("plan", "release", "--submit", stdin=json.dumps({"request": "Prepare a guide.", "tasks": [task]}))
        tid = "TASK-001"

        def approve(stage, person):
            info = json.loads(g.cli("review", stage, tid))
            g.cli("review", stage, tid, "--approve", "--by", person, "--revision", info["revision"],
                  stdin=json.dumps({key: f"Fixture {stage} observation for {key}" for key in info["required"]}))

        approve("plan", "Violet")
        g.cli("start", tid)
        g.put("deliverables/guide.md", "Terms apply.\n")
        self.assertIn("review result", g.cli("finish", tid, ok=False))
        self.assertCountEqual(log.read_text().splitlines(), suites)
        approve("result", "Clover")
        self.assertIn("REQUEST VERIFIED", g.cli("finish", tid))
        report = json.loads(g.cli("status", tid, "--stats"))
        self.assertEqual(report["events"][-1]["outcome"], "verified")
        self.assertEqual(report["totals"]["attempts"], 3)  # Built-in plus both real suites.
        self.assertEqual(report["totals"]["reused"], 3)
        self.assertEqual(report["totals"]["decisions"], 2)
        release.completed(g.root, tid)
        self.assertCountEqual(log.read_text().splitlines(), suites)
        g.put("deliverables/guide.md", "Changed terms.\n")
        with self.assertRaises(release.ChimeraError):
            release.completed(g.root, tid)
        g.cli("move", tid, "delivered", ok=False)
        g.cli("finish", tid, ok=False)
        self.assertCountEqual(log.read_text().splitlines(), suites * 2)

    def test_partial_and_changed_requests_stop_before_packaging(self):
        # The fixture has its own engine, review identities and evidence.
        g = test_v260.Amendments()
        self.addCleanup(g.doCleanups)
        g.setUp()
        g.split()
        g.put("deliverables/guide.md", "Find.")
        g.cli("finish", "T-A")
        with self.assertRaises(release.ChimeraError):
            release.completed(g.root, "T-A")
        g.put("deliverables/book.md", "Book.")
        g.cli("finish", "T-A", "T-B", ok=False)
        with self.assertRaises(release.ChimeraError):
            release.completed(g.root, "T-A")
        g.decide("result", who="Birch")
        g.cli("finish", "T-A", "T-B")
        files = release.completed(g.root, "T-B")
        self.assertIn("deliverables/guide.md", files)
        g.put("deliverables/guide.md", "New instructions.")
        with self.assertRaises(release.ChimeraError):
            release.completed(g.root, "T-B")

    def test_isolated_approved_handoff_and_revocation_during_upload(self):
        """Install both sides of the CLI. Keep the provider outside the checkout."""
        import hashlib
        import test_candidate224 as fixture

        g = fixture.Isolated()
        self.addCleanup(g.doCleanups)
        g.setUp()
        src = g.root / fixture.GUIDE
        original = src.read_bytes()
        with tempfile.TemporaryDirectory() as provider:
            receipt = Path(provider) / "provider.json"
            version = hashlib.sha256(original).hexdigest()
            for n in (1, 2):
                label = f"copy{n}"
                copy = g.prepare(label)
                g.at = copy
                prior = set(fixture.Project(copy).records)
                spec = dict(outcome="Deliver reviewed version", source=["F-A"], owns=[fixture.GUIDE],
                            delivery={"ref": "desk", "artifact": fixture.GUIDE}, check="no-placeholders",
                            proves=["readiness", "authorization"])
                g.call("plan", "release", "--submit",
                       stdin=json.dumps(dict(request="Deliver the approved version.", tasks=[spec])))
                tid, = set(fixture.Project(copy).records) - prior
                g.decide("plan", tid)
                g.put("tests/parallel.py", f"phase={n}1")
                g.call("start", tid)
                self.assertIn("review result", g.call("finish", tid, ok=False))
                g.decide("result", tid)
                g.put("tests/parallel.py", f"phase={n}2")
                self.assertIn("REQUEST VERIFIED", g.call("finish", tid))
                info = json.loads(g.call("status", tid, "--delivery"))
                self.assertEqual(info["sha256"], version)
                # Exactly one effect for this version. No remote call is made.
                sent = (copy / fixture.GUIDE).read_bytes()
                self.assertEqual(sent, original)
                receipt.write_text(json.dumps(dict(fixture.RECEIPT, sha256=hashlib.sha256(sent).hexdigest())))
                g.put("tests/parallel.py", f"phase={n}3")
                if n == 1:
                    g.call("move", tid, "delivered", "--receipt", str(receipt))
                    kept = g.root / ".chimera/local/deliveries" / label
                    self.assertEqual(json.loads((kept / "delivery.json").read_text())["receipt"]["sha256"], version)
                    g.at = None
                    if copy.exists():
                        g.cli("scratch", "--released", label)
                    self.assertFalse(copy.exists())
                else:
                    g.change("chimera.yml", independent_review="off")
                    g.call("status", tid, "--delivery", ok=False)
                    msg = g.call("move", tid, "delivered", "--receipt", str(receipt), ok=False)
                    self.assertIn("reconciliation", msg)
                    seen = copy / ".chimera/local/work" / tid / "delivery-observed.json"
                    self.assertEqual(json.loads(seen.read_text())["sha256"], version)
                    self.assertEqual(fixture.Project(copy).task(tid).status, "accepted")
                    self.assertFalse((g.root / ".chimera/local/deliveries" / label).exists())

    def test_current_package_matches_its_validation(self):
        import product_skills
        import release
        data = json.loads((ROOT / "docs/trials2261.json").read_text())
        self.assertEqual(data["version"], release.VERSION)
        self.assertEqual(data["baseline"], "2.26.0")
        upgrade = data["upgrade"]
        self.assertEqual(upgrade["from"], "2.26.0")
        self.assertIs(upgrade["repeat"], True)
        self.assertIs(upgrade["fresh"], True)
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "skill.zip"
            home = path.parent.resolve()
            release.invoke(home, home, ROOT / "tools/chimera.py", "update", "--install")
            self.assertEqual(product_skills.installed_identity(home / ".agents/skills"),
                             data["builds"]["final"])
            release.skill_archive(ROOT, path)
            with ZipFile(path) as artifact:
                # Compression and ZIP metadata can vary by platform.
                self.assertEqual(release.digest({n: release.digest(artifact.read(n)) for n in artifact.namelist()}),
                                 upgrade["contents"])

    def test_installable_guidance_from_skill_archive(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            project = root / "new project"
            project.mkdir()
            zip_path = root / "skill.zip"
            release.skill_archive(ROOT, zip_path)
            with ZipFile(zip_path) as z:
                z.extractall(root)
            tool = root / "chimera/scripts/tools/chimera.py"
            env = dict(os.environ, HOME=td, CHIMERA_OFFLINE="1", PYTHONDONTWRITEBYTECODE="1")
            def cmd(*args):
                return subprocess.check_output([sys.executable, "-B", *args], env=env, cwd=project, text=True)
            cmd(tool, "--root", ".", "init", "--kind", "document")
            checker = project / ".chimera/chimera.py"
            self.assertEqual(cmd(checker, "--version").strip(), "2.26.1")
            self.assertIn("plan ROUTE --submit", cmd(checker, "plan", "--help"))
            self.assertIn("delivery.ref", cmd(checker, "move", "--help"))
            self.assertIn("Doctor: OK", cmd(checker, "doctor"))
            self.assertIn("build/automate", cmd(checker, "impact", "--situation", "repetition"))
            self.assertNotIn("build/automate", cmd(checker, "impact", "--situation", "Manual approval required"))
            refs = Path(".agents/skills/chimera/references")
            for name in ("principles.md", "build.md", "coordinate.md", "verify.md",
                         "advise.md", "preview.md", "make.md", "check.md", "measure.md",
                         "cli.md", "plan.md", "routing.md", "deliver.md", "amend.md", "setup.md"):
                self.assertEqual((project / refs / name).read_bytes(), (ROOT / refs / name).read_bytes())
            self.assertIn("](build.md#automate)", (project / refs / "principles.md").read_text())
            # Negating a guard must fail even if all the expected nouns survive.
            build = (project / refs / "build.md").read_text().split("## implement\n")[1].split("\n## ")[0]
            self.assertIn("Never skip required checks, rereads on recovery or independent review.", build)
            effort = (project / refs / "product.md").read_text().split("## prioritize\n")[1].split("\n## ")[0]
            self.assertIn("Time never changes required checks, review or approval.", effort)
            self.assertFalse((project / "evals").exists())
            for drift in (False, True):
                result = measure(tool.parents[1], "snapshot", drift)
                self.assertEqual(result["launches"], ["count", "build", "service", "service"])
                self.assertEqual(result["decisions"], 2)
                self.assertEqual(result["verified"], not drift)


if __name__ == "__main__" and sys.argv[1:2] == ["--measure"]:
    parser = argparse.ArgumentParser(description="Measure offline review with fixed fixture decisions.")
    parser.add_argument("--measure", type=Path, required=True, help="Local source root")
    parser.add_argument("--case", choices=["mixed", "snapshot", "routine", "joined"], default="mixed")
    parser.add_argument("--rows", type=int, default=250000, help="Record count for snapshot and joined cases")
    parser.add_argument("--drift", action="store_true")

    args = parser.parse_args()
    if args.rows < 1:
        parser.error("Use a positive number of rows")
    if args.case == "routine" and args.drift:
        parser.error("Use --drift only on a reviewed run")
    print(json.dumps(measure(args.measure.resolve(), args.case, args.drift, args.rows)))
elif __name__ == "__main__":
    unittest.main()
