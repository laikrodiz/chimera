"""An upgrade must not strand an approved delivery that is still usable.

Reviewers, destinations and receipts are synthetic. Everything runs offline in temporary folders.
`--probe` prints CHIMERA_REGRESSION AC-1 and exits 1 only after it observes the original loss.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile

import yaml

ROOT = Path(__file__).resolve().parents[2]
PUBLISHED = ROOT / ".chimera/local/release-inputs/2.24.0/chimera-2.24.0.zip"
PUBLISHED_SHA = "115e49271383d51e9a52e02912c2e06c7fbbe5632d813fa7597ce0d3d1839d7a"
PARTS = ("engine", "tools", ".agents/skills/chimera", "integrations", "requirements.txt")
OLD = "2.24.0"
VERSION_FILE = "engine/chimera_engine/__init__.py"
CURRENT = next(line.split('"')[1] for line in (ROOT / VERSION_FILE).read_text().splitlines()
               if line.startswith("VERSION = "))
GUIDE, INDEX = "deliverables/guide.md", "deliverables/index.md"
NOT_RECORDED = "approved delivery not recorded"


def relabelled(folder):
    """The current package under an older version, so the suite does not depend on a download."""
    for part in PARTS:
        source, target = ROOT / part, folder / part
        if source.is_dir():
            shutil.copytree(source, target, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(source, target)
    file = folder / VERSION_FILE
    file.write_text(file.read_text().replace(f'VERSION = "{CURRENT}"', f'VERSION = "{OLD}"'))
    return folder


def published(folder):
    if not PUBLISHED.is_file() or sha256(PUBLISHED.read_bytes()).hexdigest() != PUBLISHED_SHA:
        raise AssertionError(f"provide the published {OLD} archive at {PUBLISHED}")
    with zipfile.ZipFile(PUBLISHED) as z:
        z.extractall(folder)
    return folder / "chimera"


class Sandbox:
    """One project and one private home. `package` is the version the project starts on."""

    def __init__(self, folder, package):
        self.root, self.home = folder / "project", folder / "home"
        self.root.mkdir()
        self.home.mkdir()
        self.env = dict(PATH=os.environ.get("PATH", ""), HOME=str(self.home), CHIMERA_OFFLINE="1",
                        PYTHONPATH=str(Path(yaml.__file__).parent.parent), PYTHONDONTWRITEBYTECODE="1")
        self.count = self.root / ".chimera/local/launches"
        self.must(self.run(package / "tools/chimera.py", "init", "--kind", "document"))
        self.policy(independent_review="off")
        (self.root / "knowledge/F-A.md").write_text(
            "---\nid: F-A\ntype: feature\ntitle: Guide\nsummary: Current guide.\nstatus: active\n---\n")
        self.put(GUIDE, "Old guide.\n")

    def python(self, *args, text=""):
        p = subprocess.run([sys.executable, "-B", *map(str, args)], cwd=self.root, env=self.env,
                           input=text, capture_output=True, text=True)
        out = p.stdout + p.stderr
        if "Traceback" in out:
            raise AssertionError(out)
        return p.returncode, out

    run = python

    def must(self, result):
        if result[0]:
            raise AssertionError(result[1])
        return result[1]

    def cli(self, *args, text=""):
        return self.run(self.root / ".chimera/chimera.py", *args, text=text)

    def ok(self, *args, text=""):
        return self.must(self.cli(*args, text=text))

    def put(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def policy(self, **changes):
        path = self.root / "chimera.yml"
        path.write_text(yaml.safe_dump({**yaml.safe_load(path.read_text()), **changes}, sort_keys=False))

    def counted(self):
        """Any launch of a configured check or environment probe leaves a mark."""
        code = f"from pathlib import Path; Path({str(self.count)!r}).open('a').write('x'); print('v1')"
        checks = yaml.safe_load((self.root / "chimera.yml").read_text())["checks"]
        checks["counted"] = dict(command=[sys.executable, "-c", code], covers=["deliverables/**"], reusable=False)
        self.policy(checks=checks, always=["counted"],
                    environment={"commands": {"tool": [sys.executable, "-c", code]}})

    def launches(self):
        return len(self.count.read_text()) if self.count.exists() else 0

    def record(self, tid):
        return next(p for p in self.root.rglob(f"{tid}*.md") if ".chimera" not in p.parts)

    def status(self, tid):
        return yaml.safe_load(self.record(tid).read_text().split("---")[1])["status"]

    def review(self, stage, tid, who):
        packet = json.loads(self.ok("review", stage, tid))
        notes = {key: f"Synthetic {stage} finding for {key}" for key in packet["required"]}
        self.ok("review", stage, tid, "--by", who, "--approve", "--revision", packet["revision"],
                text=json.dumps(notes))

    def accept(self, *jobs, route="feature", reviewed=True, integration=None):
        """Plan, start, edit and verify one request. Each job is (owned file, delivery)."""
        before = set(self.root.rglob("TASK-*.md"))
        tasks = [dict(outcome=f"Update {name} for {target['ref']}", source=["F-A"], owns=[name], delivery=target,
                      lines=[i], check="no-placeholders",
                      **({"proves": ["readiness", "authorization"]} if route == "release" else {}))
                 for i, (name, target) in enumerate(jobs, 1)]
        request = "\n".join(t["outcome"] + "." for t in tasks)
        self.ok("plan", route, "--submit", *(["--review"] if reviewed else []), *(["--integration", integration] if integration else []),
                text=json.dumps(dict(request=request, tasks=tasks)))
        ids = sorted(p.name[:8] for p in set(self.root.rglob("TASK-*.md")) - before)
        if reviewed:
            self.review("plan", ids[0], "Pine")
        self.ok("start", *ids)
        for name, target in jobs:
            self.put(name, f"New text for {target['ref']}.\n")
        if reviewed:
            self.cli("finish", *ids)
            self.review("result", ids[0], "Slate")
        out = self.ok("finish", *ids)
        if "REQUEST VERIFIED" not in out:
            raise AssertionError(out)
        return ids

    def receipt(self, ref, name):
        path = self.root / ".chimera/local/live.json"
        path.write_text(json.dumps(dict(ref=ref, version="v1", access=True, behavior=True,
                                        sha256=sha256((self.root / name).read_bytes()).hexdigest())))
        return str(path)

    def eligible(self, tid):
        return self.cli("status", tid, "--delivery")[0] == 0

    def upgrade(self, *args, package=ROOT):
        return self.run(package / "tools/chimera.py", "--root", ".", "init", "--upgrade", *args)

    def version(self):
        return self.ok("--version").strip()

    def tree(self, private=True):
        return {p.relative_to(self.root).as_posix(): p.read_bytes() for p in sorted(self.root.rglob("*"))
                if p.is_file() and (private or ".chimera/local" not in p.as_posix())}

    def inject(self, code, *args):
        """Run the installer under test with one simulated fault."""
        return self.run("-c", "import os, sys\nsys.path.insert(0, sys.argv[1])\n"
                        "from chimera_engine import cli, install\n" + code +
                        "\nsys.exit(cli.main(['--root', '.', 'init', '--upgrade', *sys.argv[2:]]))", ROOT / "engine", *args)


class Case(unittest.TestCase):
    package = staticmethod(relabelled)

    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.old = cls.package(Path(tmp.name).resolve() / "old")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = Sandbox(Path(tmp.name).resolve(), self.old)
        self.assertEqual(self.p.version(), OLD)

    def refuses(self, tid):
        """Both the preview and the installation stop before any byte changes."""
        self.assertTrue(self.p.eligible(tid))
        before = self.p.tree()
        for args in (("--dry-run",), ()):
            code, out = self.p.upgrade(*args)
            self.assertNotEqual(code, 0, out)
            self.assertIn(NOT_RECORDED, out)
            self.assertIn(tid, out)
            self.assertEqual(self.p.tree(), before)
        self.assertTrue(self.p.eligible(tid))
        return out

    def upgrades(self):
        """Framework files change. Task records and private evidence do not."""
        def kept():
            return {k: v for k, v in self.p.tree().items()
                    if "/TASK-" in k or k.startswith((".chimera/local/work/", "deliverables/")) or k == "chimera.yml"}
        before = kept()
        self.assertEqual(self.p.upgrade("--dry-run")[0], 0)
        self.p.must(self.p.upgrade())
        self.assertEqual(self.p.version(), CURRENT)
        self.assertEqual(kept(), before)
        self.p.ok("doctor")


def deny_directory(denied, *, listable=False):
    """Raise below pathlib so glob/exists can swallow errors even on privileged runners."""
    return f"""from pathlib import Path
denied = Path({str(denied)!r})
def guarded(func, listing=False):
    def check(path, *args, **kwargs):
        if isinstance(path, (str, Path)) and (
                denied in Path(path).parents or (listing and Path(path) == denied)):
            raise PermissionError("directory access denied")
        return func(path, *args, **kwargs)
    return check
os.stat = guarded(os.stat)
if not {listable}:
    os.listdir = guarded(os.listdir, True)
    os.scandir = guarded(os.scandir, True)
Path.open = guarded(Path.open)
"""


class PendingDelivery(Case):
    def test_inaccessible_sibling_or_observations_do_not_look_absent(self):
        p = self.p
        lead, peer = "TASK-001", "TASK-002"
        tasks = [dict(outcome="Prepare the guide for the desk", source=["F-A"], owns=[GUIDE],
                      delivery={"ref": "desk"}, lines=[1], check="no-placeholders"),
                 dict(outcome="Index the guide", source=["F-A"], owns=[INDEX], acceptance=[
                     dict(expect="No placeholder text", check="no-placeholders", lines=[2]),
                     dict(expect="Index names the guide", method="manual", role="verifier", lines=[2])])]
        p.ok("plan", "feature", "--submit", "--review", "--integration", "links-resolve",
             text=json.dumps(dict(request="\n".join(t["outcome"] + "." for t in tasks), tasks=tasks)))
        p.review("plan", lead, "Pine")
        p.ok("start", lead, peer)
        p.put(GUIDE, "Guide for the desk.\n")
        p.put(INDEX, "Read the guide.\n")
        brief = p.ok("brief", peer, "--role", "verifier")
        revision = re.search(r"--revision\s+([0-9a-f]{12})", brief).group(1)
        p.ok("observe", peer, "AC-2", "pass", "The test index names the guide.",
             "--by", "Verifier Birch", "--revision", revision)
        self.assertIn("review result", p.cli("finish", lead, peer)[1])
        p.review("result", lead, "Slate")
        self.assertIn("REQUEST VERIFIED", p.ok("finish", lead, peer))
        self.assertTrue(p.eligible(lead))
        before = p.tree()
        folder = p.root / ".chimera/local/work" / peer
        self.assertTrue(list((folder / "observations").glob("*.json")))
        for denied in (folder / "observations", folder):
            fault = deny_directory(denied)
            for args in (("--dry-run",), ()):
                code, message = p.inject(fault, *args)
                self.assertNotEqual(code, 0, (denied, args, message))
                self.assertIn(lead, message)
                self.assertIn("cannot read", message)
                self.assertEqual(p.tree(), before)
            self.assertTrue(p.eligible(lead))

    def test_missing_and_inaccessible_product_folders_have_different_outcomes(self):
        p = self.p
        tid, = p.accept((GUIDE, {"ref": "desk", "artifact": GUIDE}), route="release")
        self.assertTrue(p.eligible(tid))
        before = p.tree()
        for directory in ("deliverables", "knowledge"):
            for args in (("--dry-run",), ()):
                rc, message = p.inject(deny_directory(p.root / directory), *args)
                self.assertNotEqual(rc, 0, (directory, args, message))
                self.assertIn("cannot read", message)
                self.assertEqual(p.tree(), before)
            self.assertTrue(p.eligible(tid))
        # A listable directory can still deny access to the records inside.
        listed = deny_directory(p.root / "knowledge", listable=True)
        rc, message = p.inject(listed, "--dry-run")
        self.assertNotEqual(rc, 0, message)
        self.assertEqual(p.tree(), before)
        shutil.rmtree(p.root / "deliverables")
        self.assertFalse(p.eligible(tid))
        self.upgrades()

    def test_temporary_read_denial_keeps_approved_delivery_usable(self):
        p = self.p
        tid, = p.accept((GUIDE, {"ref": "desk", "artifact": GUIDE}), route="release")
        self.assertTrue(p.eligible(tid))
        before = p.tree()
        # A simulated read denial also works when the suite runs as root.
        for name in ("start.json", "plan.json", "finish.json", "review-result.json", "request.json"):
            record = p.root / ".chimera/local/work" / tid / name
            self.assertTrue(record.is_file())
            fault = f"""from pathlib import Path
original = Path.open
def deny(path, *args, **kwargs):
    if path == Path({str(record)!r}):
        raise PermissionError("temporary read denial")
    return original(path, *args, **kwargs)
Path.open = deny
"""
            for args in (("--dry-run",), ()):
                code, message = p.inject(fault, *args)
                self.assertNotEqual(code, 0, (name, args, message))
                self.assertIn(tid, message)
                self.assertIn("cannot read", message)
                self.assertEqual(p.tree(), before)
            self.assertTrue(p.eligible(tid))
        self.refuses(tid)

    def test_reviewed_file_waits_until_its_receipt_is_recorded(self):
        p = self.p
        tid, = p.accept((GUIDE, {"ref": "desk", "artifact": GUIDE}), route="release")
        out = self.refuses(tid)
        for hint in (f"status {tid} --delivery", f"move {tid} delivered", "--receipt", "do not resend"):
            self.assertIn(hint, out)
        p.ok("move", tid, "delivered", "--receipt", p.receipt("desk", GUIDE))
        self.upgrades()
        self.assertEqual(p.status(tid), "delivered")

    def test_reference_only_waits_until_recorded(self):
        tid, = self.p.accept((GUIDE, {"ref": "desk"}))
        self.refuses(tid)
        self.p.ok("move", tid, "delivered")
        self.upgrades()

    def test_one_unrecorded_member_holds_a_combined_request(self):
        first, second = self.p.accept((GUIDE, {"ref": "desk"}), (INDEX, {"ref": "shelf"}),
                                      integration="links-resolve")
        self.p.ok("move", first, "delivered")
        self.assertNotIn(first, self.refuses(second))
        self.p.ok("move", second, "delivered")
        self.upgrades()

    def test_owner_can_abandon_a_usable_approval(self):
        tid, = self.p.accept((GUIDE, {"ref": "desk"}))
        self.refuses(tid)
        path = self.p.record(tid)
        path.write_text(path.read_text().replace("status: accepted", "status: cancelled"))
        self.upgrades()

    def test_inspection_launches_nothing_and_keeps_uncertain_approvals(self):
        p = self.p
        p.counted()
        tid, = p.accept((GUIDE, {"ref": "desk"}))
        self.assertGreater(p.launches(), 0)
        def blocked():
            count = p.launches()
            for args in (("--dry-run",), ()):
                self.assertIn(NOT_RECORDED, p.upgrade(*args)[1])
            self.assertEqual(p.launches(), count)
        blocked()
        # Another interpreter runs the installer. The project can still use its own.
        report = p.root / f".chimera/local/work/{tid}/finish.json"
        data = json.loads(report.read_text())
        data["environment"]["python"] = "3.0.0"
        report.write_text(json.dumps(data))
        blocked()


class Unaffected(Case):
    def test_approval_that_survives_the_upgrade_does_not_wait(self):
        """Without a result review, nothing binds the checker's own files."""
        first, second = self.p.accept((GUIDE, {"ref": "desk"}), (INDEX, {"ref": "shelf", "artifact": INDEX}),
                                      reviewed=False, integration="links-resolve")
        self.assertTrue(self.p.eligible(first) and self.p.eligible(second))
        self.upgrades()
        self.assertTrue(self.p.eligible(first) and self.p.eligible(second))

    def test_long_mixed_history(self):
        p = self.p
        names = [f"deliverables/{i}.md" for i in range(4)]
        for name in names:
            p.put(name, "Old.\n")
        sent, = p.accept((names[0], {"ref": "r0"}))
        p.ok("move", sent, "delivered")
        stale, = p.accept((names[1], {"ref": "r1"}))
        stale_file, = p.accept((names[2], {"ref": "r2", "artifact": names[2]}), route="release")
        for name in names[1:3]:
            p.put(name, "Later edits replaced the approved text.\n")
        damaged, = p.accept((names[3], {"ref": "r3"}))
        (p.root / f".chimera/local/work/{damaged}/finish.json").write_text("{")
        model = p.record(sent).read_text()
        for i in range(100, 250):
            state = ("delivered", "cancelled", "accepted")[i % 3]
            p.put(f"{p.record(sent).parent.relative_to(p.root)}/TASK-{i}-history.md",
                  model.replace(sent, f"TASK-{i}").replace("status: delivered", f"status: {state}")
                  .replace("Update deliverables/0.md", f"Update {i}"))
        for tid in (stale, stale_file, damaged):
            self.assertFalse(p.eligible(tid))
        self.upgrades()

    def test_approval_lost_in_an_earlier_upgrade_does_not_hold_the_next_one(self):
        p = self.p
        tid, = p.accept((GUIDE, {"ref": "desk"}))
        p.must(p.inject("install.stranded = lambda *args: []"))
        self.assertFalse(p.eligible(tid))
        file = p.root / ".agents/skills/chimera/references/plan.md"
        file.unlink()
        p.must(p.upgrade())
        self.assertTrue(file.is_file())

    def test_active_work_keeps_its_preview_and_its_message(self):
        p = self.p
        task = dict(outcome="Update guide", source=["F-A"], owns=[GUIDE], lines=[1], check="no-placeholders")
        p.ok("plan", "feature", "--submit", "--start", text=json.dumps(dict(request="Update guide.", tasks=[task])))
        self.assertEqual(p.upgrade("--dry-run")[0], 0)
        self.assertIn("active work", p.upgrade()[1])
        self.assertEqual(p.version(), OLD)

    def test_custom_bundled_edit_is_reported_and_kept(self):
        p = self.p
        p.accept((GUIDE, {"ref": "desk"}))
        file = p.root / ".agents/skills/chimera/references/plan.md"
        file.write_text(file.read_text() + "\nLocal rule.\n")
        before = p.tree()
        self.assertIn("modified bundled file", p.upgrade()[1])
        self.assertEqual(p.tree(), before)

    def test_interrupted_upgrade_recovers_and_retries(self):
        p = self.p
        tid, = p.accept((GUIDE, {"ref": "desk"}))
        p.ok("move", tid, "delivered")
        before = p.tree()
        code, _ = p.inject("write = install.write\n"
                           "def stop(path, *rest):\n"
                           "    write(path, *rest)\n"
                           "    os._exit(9)\n"
                           "install.write = stop")
        self.assertEqual(code, 9)
        self.assertNotEqual(p.tree(private=False), {k: v for k, v in before.items() if ".chimera/local" not in k})
        p.must(p.run(ROOT / "tools/chimera.py", "--root", ".", "init", "--recover"))
        self.assertEqual(p.tree(), before)
        self.upgrades()


class PublishedRelease(Case):
    """The project, its evidence and its updater all come from the public 2.24.0 archive."""
    package = staticmethod(published)

    def automatic(self):
        """What 2.24 does before new recorded work. A network lookup would fail the test."""
        code = ("import sys; from pathlib import Path; sys.path.insert(0, '.chimera')\n"
                "from chimera_engine import updates\n"
                "def offline(*a): raise SystemExit('unexpected network use')\n"
                "updates.fetch = offline\n"
                "try: print(updates.check(Path('.').resolve(), automatic=True))\n"
                "except updates.ChimeraError as exc: print('deferred:', exc)")
        return self.p.must(self.p.run("-c", code))

    def test_old_updater_defers_then_resumes(self):
        p = self.p
        p.must(p.run(ROOT / "tools/chimera.py", "update", "--install"))
        settings = p.home / ".agents/chimera/updates.json"
        settings.write_text(json.dumps(dict(mode="auto", checked=time.time(), version=OLD, digest="0" * 64)))
        tid, = p.accept((GUIDE, {"ref": "desk", "artifact": GUIDE}), route="release")
        before = p.tree()
        out = self.automatic()
        # The old updater keeps the last 500 characters. Cause, task and remedy must survive.
        for part in ("deferred:", "upgrade postponed", NOT_RECORDED, tid, "--receipt"):
            self.assertIn(part, out)
        self.assertEqual(p.tree(), before)
        self.assertTrue(p.eligible(tid))
        p.ok("move", tid, "delivered", "--receipt", p.receipt("desk", GUIDE))
        self.assertIn(f"Updated to {CURRENT}", self.automatic())
        self.assertEqual(p.version(), CURRENT)
        self.assertEqual(p.status(tid), "delivered")

    def test_direct_upgrade_judges_evidence_saved_by_the_old_release(self):
        p = self.p
        tid, = p.accept((GUIDE, {"ref": "desk"}))
        self.refuses(tid)
        p.put(GUIDE, "The next edition has started.\n")
        self.assertFalse(p.eligible(tid))
        self.upgrades()


def probe():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp).resolve()
        p = Sandbox(folder, relabelled(folder / "old"))
        tid, = p.accept((GUIDE, {"ref": "desk"}))
        if not p.eligible(tid):
            raise AssertionError("fixture: the approval was never usable")
        code, out = p.upgrade()
        usable, now = p.eligible(tid), p.version()
        if code == 0 and now == CURRENT and p.status(tid) == "accepted" and not usable:
            return True
        if code == 0 or now != OLD or not usable or NOT_RECORDED not in out:
            raise AssertionError("inconclusive: " + out)
        return False


if __name__ == "__main__":
    if sys.argv[1:] == ["--probe"]:
        try:
            lost = probe()
        except Exception as exc:  # A broken fixture is never evidence of the defect.
            print(exc, file=sys.stderr)
            raise SystemExit(2)
        if lost:
            print("CHIMERA_REGRESSION AC-1")
            raise SystemExit(1)
    else:
        unittest.main()
