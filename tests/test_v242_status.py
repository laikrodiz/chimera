"""One local status board may reuse reads. It must never hide a change or outlive the command."""
import contextlib
import copy
import io
import json
import os
import time
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import test_v240
from chimera_engine import builtin, cli, local_work as work
from chimera_engine.records import ChimeraError, Project, WorkTree


class StatusReads(unittest.TestCase):
    fixture = test_v240.Release
    setUp = fixture.setUp
    cli = fixture.cli
    put = fixture.put
    focus = fixture.focus
    change = fixture.change
    decide = fixture.decide
    inspect = fixture.inspect
    reviewed = fixture.reviewed
    plan = fixture.plan
    task = fixture.task
    record = fixture.record
    criterion = fixture.criterion

    def finished(self):
        self.cli("finish", *self.reviewed(True))
        return self.root / ".chimera/local/work/T-A/finish.json"

    def settled(self):
        """Fixture files are seconds old. Treat them as settled instead of sleeping."""
        from chimera_engine import board_reads
        return patch.object(board_reads, "SETTLED_NS", 0)

    def board(self, project=None):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli._print_run_board(project or Project(self.root))
        return code, out.getvalue()

    def uncached(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli._render_run_board(Project(self.root))
        return code, out.getvalue()

    @contextlib.contextmanager
    def counted(self):
        reads, listings = Counter(), []
        read_text, files = Path.read_text, WorkTree.files

        def reading(path, *args, **kwargs):
            if path.suffix == ".json":
                reads[str(path)] += 1
            return read_text(path, *args, **kwargs)

        def listing(tree, dirs):
            listings.append(dirs)
            return files(tree, dirs)

        with patch.object(Path, "read_text", reading), patch.object(WorkTree, "files", listing):
            yield reads, listings

    def test_board_reads_each_json_once_and_lists_a_fixed_number_of_times(self):
        self.finished()
        project = Project(self.root)
        with self.settled_if_available(), self.counted() as (reads, listings):
            self.board(project)
        self.assertTrue(reads)
        self.assertEqual(set(reads.values()), {1}, reads.most_common(3))
        # The hashed snapshot, one selection listing and its recheck.
        self.assertLessEqual(len(listings), 3)

    def settled_if_available(self):
        try:
            return self.settled()
        except ImportError:
            return contextlib.nullcontext()

    def test_output_matches_direct_reads_in_each_state(self):
        def same(fragment):
            with self.settled():
                self.assertEqual(self.board(), self.uncached())
            self.assertIn(fragment, self.board()[1])

        report = self.finished()
        same("No active or open tasks")
        self.put("deliverables/T-A.md", "Edited.")
        same("STALE")
        self.change("knowledge/T-B.md", status="active")
        same("T-B")
        data = json.loads(report.read_text())
        report.write_text(json.dumps(dict(data, result="failed", unverified=["drift: sample"])))
        same("drift: sample")

    def test_json_changed_during_the_board_is_read_again(self):
        report = self.finished()
        from chimera_engine.board_reads import reuse_reads, BoardReads
        for replace in (True, False):
            with self.subTest(replace=replace), self.settled(), reuse_reads(BoardReads(self.root)):
                first = work.load(report)
                self.assertIs(work.load(report), first)
                changed = dict(first, result="failed!" if replace else "failed?!")
                if replace:
                    work.save(report, changed)
                else:
                    report.write_text(json.dumps(changed))
                self.assertEqual(work.load(report)["result"], changed["result"])
                report.unlink()
                with self.assertRaises(FileNotFoundError):
                    work.load(report)
                work.save(report, first)
                self.assertEqual(work.load(report), first)

    def test_same_size_edit_with_restored_mtime_is_read_again(self):
        from chimera_engine.board_reads import reuse_reads, BoardReads
        path = self.root / ".chimera/local/sample.json"
        work.save(path, {"v": 1})
        info = path.stat()
        with self.settled(), reuse_reads(BoardReads(self.root)):
            self.assertEqual(work.load(path), {"v": 1})
            time.sleep(0.02)
            path.write_text(path.read_text().replace("1", "2"))
            os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns))
            if os.name != "nt":  # Windows has no change time.
                self.assertEqual(work.load(path), {"v": 2})

    def test_recent_file_is_never_reused(self):
        """A coarse clock can give two quick writes the same metadata."""
        from chimera_engine.board_reads import reuse_reads, BoardReads
        path = self.root / ".chimera/local/sample.json"
        work.save(path, {"v": 1})
        with reuse_reads(BoardReads(self.root)):
            self.assertIsNot(work.load(path), work.load(path))

    def test_file_added_or_removed_during_the_board_is_not_reported_current(self):
        self.finished()
        extra = "evidence/late.md"
        for name, prepare, act in (
            ("added", lambda: None, lambda: self.put(extra, "# Late\n")),
            ("removed", lambda: None, lambda: (self.root / "deliverables/T-B.md").unlink()),
        ):
            with self.subTest(name), self.settled():
                self.cli("status")
                assess, calls = work._assess, []

                def interrupted(*args, **kwargs):
                    result = assess(*args, **kwargs)
                    calls.append(1)
                    if len(calls) == 1:
                        act()
                    return result

                with patch.object(work, "_assess", interrupted):
                    during = self.board()
                self.assertEqual(during, self.uncached())
                self.assertGreater(len(calls), 2)  # The first rendering was discarded.
        self.assertIn("STALE", during[1])

    def test_failed_recheck_discards_the_rendering(self):
        self.finished()
        from chimera_engine import board_reads
        with patch.object(board_reads, "visible", side_effect=[["a"], ChimeraError("git failed")]):
            reads = board_reads.BoardReads(self.root)
            reads.select(["*"])
            self.assertFalse(reads.unchanged())

    def test_no_reuse_after_the_board_or_after_an_error(self):
        report = self.finished()
        project = Project(self.root)

        def failing(*args, **kwargs):
            print("partial")
            work.load(report)
            raise ChimeraError("stopped")

        with self.settled():
            self.board(project)
            self.assertIsNot(work.load(report), work.load(report))
            out = io.StringIO()
            with patch.object(cli, "_render_run_board", failing), contextlib.redirect_stdout(out):
                with self.assertRaisesRegex(ChimeraError, "stopped"):
                    cli._print_run_board(project)
            self.assertEqual(out.getvalue(), "partial\n")
            self.assertIsNot(work.load(report), work.load(report))
            self.put("deliverables/T-A.md", "Edited.")
            self.assertIn("STALE", self.board()[1])

    def test_only_the_board_reuses_reads(self):
        from chimera_engine import board_reads
        with patch.object(board_reads.BoardReads, "__init__", side_effect=AssertionError("unexpected reuse")):
            self.finished()
            self.cli("status", "T-A")
            self.cli("status", "--handoff")
            self.cli("move", "T-A", "delivered")

    def test_rendering_never_changes_a_reused_value(self):
        self.finished()
        self.change("knowledge/T-B.md", status="active")
        from chimera_engine import board_reads
        original, seen = board_reads.BoardReads.load, []

        def recording(reads, path, parse):
            value = original(reads, path, parse)
            seen.append((value, copy.deepcopy(value)))
            return value

        with self.settled(), patch.object(board_reads.BoardReads, "load", recording):
            self.board()
        self.assertTrue(seen)
        for value, before in seen:
            self.assertEqual(value, before)

    def test_selection_is_exact_private_and_limited_to_its_root(self):
        from chimera_engine.board_reads import reuse_reads, BoardReads
        patterns = ["deliverables/**", "knowledge/*.md", "missing/**"]
        self.put("deliverables/T-A.md", "Sample.")
        expected = builtin.select(self.root, patterns)
        other = self.root / "deliverables"
        nested = builtin.select(other, ["*"])
        with reuse_reads(BoardReads(self.root)):
            found = builtin.select(self.root, patterns)
            self.assertEqual(found, expected)
            found["deliverables/**"].clear()
            self.assertEqual(builtin.select(self.root, patterns), expected)
            self.assertEqual(builtin.select(other, ["*"]), nested)


if __name__ == "__main__":
    unittest.main()
