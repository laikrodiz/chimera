"""Combined finish runs a built-in check over task records unless acceptance could change its answer.

Also: a status change keeps the rest of the record byte for byte. Real CLI, isolated projects.
Checks that need `status: active` are covered in tests/test_v2120.py.
"""

import inspect
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "engine")]
import test_v2120  # noqa: E402  Import the module, so its tests are not discovered twice.
from chimera_engine import builtin, records  # noqa: E402

GUARD = "names a changing task input"
TARGET = ".chimera/local/target"  # A link target that can break without an unowned edit.
LINKS = dict(builtin="links", files=["knowledge/**"])
# Stop dead right after the first task is accepted, before the second one is.
KILL = """import os, runpy, sys
from pathlib import Path
tool = sys.argv[1]
sys.path.insert(0, sys.argv[2])
from chimera_engine import local_work
real = local_work.set_field
def once(path, key, value):
    real(path, key, value)
    if (key, value) == ("status", "accepted"): os.kill(os.getpid(), 9)
local_work.set_field = once
sys.argv = [tool, *sys.argv[3:]]
runpy.run_path(tool, run_name="__main__")
"""


def crlf(raw, count=-1):
    return raw.replace(b"\n", b"\r\n", count)


def size_check(least):
    return dict(builtin="exists", files=["knowledge/T-?.md"], min_bytes=least)


class Guard(unittest.TestCase):
    ids = ("T-A", "T-B")

    def request(self, *, always=None, own=None, joint=None, link=TARGET, sizes=(), edit=None):
        """Start two tasks. The named built-ins run project-wide, for T-B only, or as the combined check."""
        self.g = g = test_v2120.Verification()
        self.addCleanup(g.doCleanups)
        g.setUp()
        g.software()
        checks = yaml.safe_load((g.root / "chimera.yml").read_text())["checks"]
        for name, body in {
            "verify-a": "assert 'value=1' in Path('src/a.py').read_text()",
            "verify-b": "",
            "together": "",
        }.items():
            g.put(
                f"tests/{name}.py",
                "from pathlib import Path\nwith open('.chimera/local/started', 'a') as f: "
                f"f.write('{name}\\n')\n{body}\n",
            )
        always = always or {}
        checks.update(always, **({"own": own} if own else {}), **({"joint": joint} if joint else {}))
        g.put(TARGET, "x")
        feature = g.root / "knowledge/F-A.md"
        feature.write_text(feature.read_text() + f"\n[evidence](../{link})\n")
        if own:
            g.change("knowledge/T-B.md", acceptance=[g.criterion("B"), g.criterion("B", id="AC-2", check="own")])
        for tid in self.ids:
            path = self.path(tid)
            path.write_bytes(path.read_bytes() + "\nCaf\u00e9 \u4e2d\u6587\n".encode())
        for tid, size in zip(self.ids, sizes):  # Bytes once active, which is two fewer than proposed.
            path = self.path(tid)
            path.write_bytes(path.read_bytes() + b"\n")
            path.write_bytes(path.read_bytes() + b"x" * (size + 1 - path.stat().st_size) + b"\n")
        g.change(
            "chimera.yml",
            checks=checks,
            always=list(always),
            independent_review="off",
            **({"coverage": {"code_requires_command_check": False}} if joint else {}),
        )
        self.declared = (g.root / "chimera.yml").read_bytes()
        g.cli("plan", "product", *self.ids, "--integration", "joint" if joint else "together", stdin=g.request)
        g.cli("start", *self.ids)
        for tid, size in zip(self.ids, sizes):
            self.assertEqual(self.path(tid).stat().st_size, size)
        for key in "ab":
            g.put(f"src/{key}.py", "value=1")
        for tid, change in (edit or {}).items():
            self.path(tid).write_bytes(change(self.path(tid).read_bytes()))

    def path(self, tid):
        return self.g.root / "knowledge" / (tid + ".md")

    def raw(self):
        return [self.path(t).read_bytes() for t in self.ids]

    def states(self):
        return [yaml.safe_load(r.decode().split("---")[1])["status"] for r in self.raw()]

    def finish(self):
        """Return the output and the commands started by this run."""
        log = self.g.root / ".chimera/local/started"
        log.write_text("")
        p = subprocess.run(
            [sys.executable, "-B", str(self.g.tool), "finish", *self.ids],
            cwd=self.g.root,
            text=True,
            capture_output=True,
        )
        self.assertNotIn("Traceback", p.stdout + p.stderr)
        self.assertEqual((self.g.root / "chimera.yml").read_bytes(), self.declared)
        return p.stdout + p.stderr, log.read_text().split()

    def receipt(self):
        return (self.g.folder("T-A") / "request.json").is_file()

    def accepted(self):
        out, ran = self.finish()
        self.assertIn("REQUEST VERIFIED", out)
        self.assertTrue(self.receipt())
        self.assertEqual(self.states(), ["accepted"] * 2)
        return ran

    def rejected(self, reason):
        """The check itself found the problem. Nothing is approved and the combined check does not start."""
        out, ran = self.finish()
        self.assertNotIn(GUARD, out)
        self.assertIn(reason, out)
        self.assertNotIn("REQUEST VERIFIED", out)
        self.assertNotIn("together", ran)
        self.assertFalse(self.receipt())
        self.assertEqual(self.states(), ["active"] * 2)

    def stopped(self):
        """The guard refused before any command started."""
        out, ran = self.finish()
        self.assertIn(GUARD, out)
        self.assertEqual(ran, [])
        self.assertFalse(self.receipt())
        self.assertEqual(self.states(), ["active"] * 2)

    # Broad checks that acceptance cannot affect

    def test_broad_checks_accept_valid_work(self):
        self.request(
            own=dict(LINKS, files=["**/*.md"]),
            always={
                "links": LINKS,
                "present": dict(builtin="exists", files=["knowledge/**"]),
                "no-todo": dict(builtin="phrases", files=["**/*.md"], forbid=["TODO"]),
            },
        )
        self.assertEqual(sorted(self.accepted()), ["together", "verify-a", "verify-b"])

    def test_broad_check_can_be_the_combined_check(self):
        self.request(joint=LINKS)
        self.accepted()

    def test_broken_link_is_rejected_by_the_check_and_records_stay_untouched(self):
        self.request(always={"links": LINKS}, link="missing.md", edit={"T-A": crlf})
        before = self.raw()
        self.rejected("broken link")
        self.assertEqual(self.raw(), before)

    def test_size_check_already_met_by_another_record(self):
        # T-A crosses the limit when accepted, but T-B satisfies the check before and after.
        self.request(always={"size": size_check(1000)}, sizes=(999, 3000))
        self.accepted()

    # Answers that acceptance would change

    def test_answer_that_acceptance_changes_stops_before_any_command(self):
        spaces = {
            t: lambda raw: raw.replace(b"\nstatus: active\n", b"\nstatus: active            \n") for t in self.ids
        }
        for name, check, more in (
            ("forbids the new status", dict(builtin="phrases", files=["**/*.md"], forbid=["status: accepted"]), {}),
            ("only match grows", size_check(1000), dict(sizes=(999, 900))),
            # Accepting either record alone keeps the answer. Accepting both changes it.
            ("both shrink", size_check(1005), dict(sizes=(1000, 1000), edit=spaces)),
            # Right before and right after, but wrong while only T-A is accepted.
            ("one shrinks, one grows", size_check(1005), dict(sizes=(1000, 1004), edit={"T-A": spaces["T-A"]})),
        ):
            with self.subTest(name):
                self.request(always={"rule": check}, **more)
                self.stopped()

    # Interruption

    @unittest.skipUnless(hasattr(signal, "SIGKILL"), "needs SIGKILL")
    def test_kill_between_acceptances_never_approves(self):
        self.request(always={"links": LINKS}, edit={"T-A": crlf, "T-B": crlf})
        engine = Path(records.__file__).resolve().parents[1]
        p = subprocess.run(
            [sys.executable, "-B", "-c", KILL, str(self.g.tool), str(engine), "finish", *self.ids],
            cwd=self.g.root,
            text=True,
            capture_output=True,
        )
        self.assertEqual(p.returncode, -signal.SIGKILL, p.stdout + p.stderr)
        self.assertEqual(self.states(), ["accepted", "active"])
        self.assertFalse(self.receipt())
        (self.g.root / TARGET).unlink()
        self.rejected("broken link")
        self.g.put(TARGET, "x")
        self.accepted()

    # Record bytes

    def test_comments_survive_acceptance_and_reopening(self):
        def annotate(raw):
            return crlf(raw.replace(b"status: active\n", "status: active\n  # 保留这条说明\n".encode(), 1))

        def inline(raw):
            return raw.replace(b"status: active\n", "status: active  # 仅修改状态\n".encode(), 1)

        self.request(
            always={"links": LINKS, "safe": dict(builtin="phrases", files=["knowledge/**"], forbid=["rejected"])},
            edit={"T-A": annotate, "T-B": inline},
        )
        before = self.raw()
        after = [r.replace(b"\nstatus: active", b"\nstatus: accepted", 1) for r in before]
        self.assertEqual(sorted(self.accepted()), ["together", "verify-a", "verify-b"])
        self.assertEqual(self.raw(), after)
        self.g.put("src/a.py", "value=2")
        self.rejected("verify-a")
        self.assertEqual(self.raw(), before)
        self.g.put("src/a.py", "value=1")
        self.accepted()
        self.assertEqual(self.raw(), after)

    def test_inline_status_on_first_task_matches_review_and_body_is_untouched(self):
        def edit(raw):
            return crlf(raw.replace(b"status: active\n", b"status: active  # keep\n", 1) + b"status: active\n")

        self.request(always={"links": LINKS}, edit={"T-A": edit})
        before = self.raw()
        self.accepted()
        self.assertEqual(self.raw(), [r.replace(b"\nstatus: active", b"\nstatus: accepted", 1) for r in before])

    def test_status_changes_touch_only_the_status_word(self):
        self.request()
        for tid, count in (("T-A", -1), ("T-B", 6)):  # T-B has mixed endings.
            self.path(tid).write_bytes(crlf(self.path(tid).read_bytes(), count))
        active = self.raw()
        done = [r.replace(b"\nstatus: active", b"\nstatus: accepted", 1) for r in active]
        self.accepted()  # In one finish.
        self.assertEqual(self.raw(), done)
        self.g.put("src/a.py", "value=2")
        self.rejected("verify-a")
        self.assertEqual(self.raw(), active)
        self.g.put("src/a.py", "value=1")
        self.accepted()
        self.assertEqual(self.raw(), done)

    def test_replacing_a_field_does_not_depend_on_line_endings(self):
        text = "---\nid: T\nstatus:\n  active\nmode: standard\nowns:\n  - a\n---\n\nCaf\u00e9\nstatus: active\n"
        path = Path("T.md")
        for key, value in (
            ("status", "accepted"),
            ("mode", "rigorous"),
            ("claimed_by", "Zo\u00eb"),
            ("owns", ["x" * 700, "y" * 700]),
        ):
            with self.subTest(key):
                plain = records.replace_field(path, text, key, value)
                self.assertNotEqual(plain, text)
                self.assertEqual(
                    records.replace_field(path, text.replace("\n", "\r\n"), key, value), plain.replace("\n", "\r\n")
                )

    def test_proposed_text_is_judged_exactly_as_if_it_were_written(self):
        self.assertIn("texts", inspect.signature(builtin.run).parameters)
        texts = ["# One\r\n\r\n[a](b.md)\r\n", "# Two\nTODO [a](gone.md)\n", 'a,b\r\n1,"x\r\ny"\r\n', "\u00e9" * 40]
        specs = [
            dict(builtin="links"),
            dict(builtin="sections", require=["One"]),
            dict(builtin="words", max=3),
            dict(builtin="phrases", forbid=["TODO"]),
            dict(builtin="table", columns=["a"], nonempty=["b"]),
            dict(builtin="exists", min_bytes=60),
        ]
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(builtin, "MAX_BYTES", 70),
        ):  # The last text is too large.
            root = Path(tmp).resolve()
            (root / "b.md").write_text("b")
            for text in texts:
                for spec in specs:
                    spec = dict(spec, files=["r.md"])
                    (root / "r.md").write_text("old")
                    asked = builtin.run(root, spec, {"r.md": text})
                    self.assertEqual((root / "r.md").read_text(), "old")
                    (root / "r.md").write_bytes(text.encode())
                    self.assertEqual(asked, builtin.run(root, spec), (spec, text))


if __name__ == "__main__":
    unittest.main()
