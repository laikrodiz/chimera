"""Status edits must preserve other values. Completion verifies the actual transition."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "engine")]
import test_v2120
from chimera_engine import records

LOST_WRITE = """import runpy, sys
sys.path.insert(0,sys.argv[2])
from chimera_engine import local_work
orig = local_work.set_field
def omit(path, key, value):
    if (key,value)==("status","accepted"):
        return
    orig(path,key,value)
local_work.set_field = omit
sys.argv = [sys.argv[1],*sys.argv[3:]]
runpy.run_path(sys.argv[0],run_name="__main__")
"""


class Acceptance(unittest.TestCase):
    def fixture(self, *, count=1, sensitive=False, own=False, legacy=False, names_self=False):
        g = self.g = test_v2120.Verification()
        self.addCleanup(g.doCleanups)
        g.setUp()
        g.software()
        self.path = g.root / "knowledge/T-A.md"
        self.launch = g.root / ".chimera/local/started"
        self.receipt = g.folder("T-A") / "request.json"
        cfg = yaml.safe_load((g.root / "chimera.yml").read_text())
        cfg["independent_review"] = "auto" if count == 1 else "off"
        cfg["checks"]["rule"] = dict(
            builtin="phrases", files=["knowledge/T-*.md"],
            forbid=["status: accepted" if sensitive else "status: blocked"])
        cfg["always"] = [] if own else ["rule"]
        if names_self:
            cfg["checks"]["verify-a"]["command"].append("knowledge/T-A.md")
        if own:
            g.change("knowledge/T-A.md", acceptance=[g.criterion(), g.criterion(id="AC-2", check="rule")])
        if count == 3:
            g.record("F-C", type="feature", status="active")
            g.task("T-C", "Receive reminder", [3])
            g.change("knowledge/T-C.md", owns=["src/c.py"], acceptance=[g.criterion("C", lines=[3])])
            g.put("tests/verify-c.py", "from pathlib import Path\nassert Path('src/c.py').read_text()=='value=1'\n")
            cfg["checks"]["verify-c"] = dict(command=[sys.executable, "-B", "tests/verify-c.py"],
                                               covers=["src/c.py"], reusable=False)
        if legacy:
            cfg.pop("planning", None)
        g.put("chimera.yml", yaml.safe_dump(cfg))
        g.put("tests/verify-a.py", "from pathlib import Path\nPath('.chimera/local/started').touch()\n"
              "assert Path('src/a.py').read_text()=='value=1'\n")
        ids = ("T-A", "T-B", "T-C")[:count]
        if count == 3:
            g.cli("plan", "product", *ids, "--integration", "together", stdin=g.request + "\nReceive reminder.")
        elif not legacy:
            g.focus()
        g.cli("start", *ids)
        for tid in ids:
            g.put("src/" + tid[-1].lower() + ".py", "value=1")

    def finish(self, *ids, lost=False):
        cmd = [sys.executable, "-B"]
        if lost:
            cmd.extend(["-c", LOST_WRITE, str(self.g.tool), str(ROOT / "engine")])
        else:
            cmd.append(str(self.g.tool))
        p = subprocess.run([*cmd, "finish", *(ids or ("T-A",))], cwd=self.g.root, text=True,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30)
        self.assertNotIn("Traceback", p.stdout)
        return p.returncode, p.stdout

    def quoted(self):
        self.fixture()
        raw = self.path.read_text().split("---\n")[1]
        doc = yaml.safe_load(raw)
        doc.pop("summary")
        text = ('---\nsummary: "Verify\nstatus: active\nbehavior"\n' + yaml.safe_dump(doc, sort_keys=False)
                + "---\n# 状态\nstatus: active\n")
        self.path.write_bytes(text.replace("\n", "\r\n").encode())
        self.g.cli("validate")
        return self.path.read_bytes()

    def status(self, name="A"):
        return yaml.safe_load(self.path.with_name(f"T-{name}.md").read_text().split("---\n")[1])["status"]

    def test_only_top_level_status_changes_and_roundtrips(self):
        before = self.quoted()
        expected = before.replace(b"\nstatus: active\r\n", b"\nstatus: accepted\r\n", 2)
        expected = expected.replace(b"Verify\r\nstatus: accepted", b"Verify\r\nstatus: active", 1)
        rc, out = self.finish()
        self.assertEqual(rc, 0, out)
        self.assertIn("REQUEST VERIFIED", out)
        self.assertEqual(self.status(), "accepted")
        self.assertEqual(self.path.read_bytes(), expected)
        self.g.put("src/a.py", "value=2")
        self.assertNotEqual(self.finish()[0], 0)
        self.assertFalse(self.receipt.exists())
        self.assertEqual(self.path.read_bytes(), before)

    def test_only_the_yaml_scalar_changes(self):
        for nl in ("\n", "\r\n"):
            for status in ("active", "'active'", '"active"', "!!str active", "|- # active\n  active",
                           ">- # keep\n  active", "|\n  active", ">\n  active", "\n  active"):
                with self.subTest(nl=nl, status=status):
                    text = ("---\nsummary: 'check\nstatus: active\nagain'\nstatus: " + status +
                            "\nowner: Zoë\n  # 保留\n---\nstatus: active\n").replace("\n", nl)
                    result = records.replace_field("row.md", text, "status", "accepted")
                    self.assertEqual(result.replace("accepted", "active"), text)
                    data = yaml.safe_load(result.split("---")[1])
                    self.assertEqual(data["summary"], "check status: active again")
                    self.assertEqual(data["status"].strip(), "accepted")
                    self.assertEqual(data["owner"], "Zoë")

    def test_shared_anchor_cannot_change_another_value(self):
        with tempfile.TemporaryDirectory() as td:
            for lines in ("status: &st active\nsummary: *st", "summary: &st active\nstatus: *st"):
                p = Path(td) / "record.md"
                original = "---\nid: TASK-001\ntype: task\n" + lines + "\n---\n"
                records.parse(p, original)
                p.write_text(original)
                with self.assertRaises(records.ChimeraError):
                    records.set_field(p, "status", "accepted")
                self.assertEqual(p.read_text(), original)

    def test_status_sensitive_rules_hold_before_launch(self):
        for kind in ("single", "task", "legacy", "partial", "complete"):
            with self.subTest(kind=kind):
                count = 3 if kind in ("partial", "complete") else 1
                self.fixture(count=count, sensitive=True, own=kind=="task", legacy=kind=="legacy")
                ids = ("T-A", "T-B", "T-C")[:2 if kind == "partial" else count]
                before = self.path.read_bytes()
                rc, out = self.finish(*ids)
                self.assertNotEqual(rc, 0, out)
                self.assertIn("changing task input", out)
                self.assertFalse(self.launch.exists())
                self.assertFalse(self.receipt.exists())
                self.assertEqual(self.path.read_bytes(), before)
                self.assertTrue(all(self.status(x)=="active" for x in "ABC"[:count]))

    def test_harmless_partial_then_complete(self):
        self.fixture(count=3)
        rc, out = self.finish("T-A", "T-B")
        self.assertEqual(rc, 0, out)
        self.assertFalse(self.receipt.exists())
        self.assertEqual([self.status(k) for k in "ABC"], ["accepted", "accepted", "active"])
        rc, out = self.finish("T-A", "T-B", "T-C")
        self.assertEqual(rc, 0, out)
        self.assertTrue(self.receipt.is_file())

    def test_self_check_and_mixed_line_endings(self):
        self.fixture(names_self=True)
        original = self.path.read_bytes() + b"\nProgress 10%\rProgress 20%\n"
        self.path.write_bytes(original)
        rc, out = self.finish()
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.path.read_bytes(), original.replace(b"status: active", b"status: accepted", 1))

    def test_lost_status_write_cannot_issue_receipt(self):
        self.fixture()
        rc, out = self.finish(lost=True)
        self.assertFalse(self.receipt.exists())
        self.assertNotIn("REQUEST VERIFIED", out)
        self.assertNotEqual(rc, 0)
        self.assertEqual(self.status(), "active")
        self.assertEqual(self.finish()[0], 0)
        self.assertEqual(self.status(), "accepted")
        self.assertTrue(self.receipt.exists())


def probe(which):
    t = Acceptance()
    try:
        if which == "record":
            t.quoted()
            rc, out = t.finish()
            if b"Verify\r\nstatus: accepted" in t.path.read_bytes() and t.status() == "active":
                print("CHIMERA_REGRESSION AC-1")
                return 1
            t.assertEqual(rc, 0, out)
            t.assertEqual(t.status(), "accepted")
        else:
            t.fixture(sensitive=True)
            rc, out = t.finish()
            if rc == 0 and t.status() == "accepted" and t.receipt.exists() and "REQUEST VERIFIED" in out:
                print("CHIMERA_REGRESSION AC-2")
                return 1
            t.assertNotEqual(rc, 0, out)
            t.assertIn("changing task input", out)
            t.assertFalse(t.launch.exists())
    finally:
        t.doCleanups()
    return 0


if __name__ == "__main__":
    if sys.argv[1:] in (["record"], ["state"]):
        raise SystemExit(probe(sys.argv[1]))
    unittest.main()
