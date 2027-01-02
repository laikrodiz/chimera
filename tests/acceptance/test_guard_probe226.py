"""Restore one original file and signal only its own confirmed defect.

guard AC-1      local_work.py  valid broad links are blocked before any command
endings AC-2    records.py     accepting a CRLF record rewrites its line endings, so finish stops
proposed AC-3   builtin.py     a built-in cannot be asked about text that is not written yet
comment AC-8    review.py      a preserved inline note causes a spurious change between tasks
"""

import inspect
import sys

from test_guard226 import GUARD, LINKS, Guard, builtin, crlf


def broken(case, kind):
    if kind == "proposed":
        return "texts" not in inspect.signature(builtin.run).parameters
    if kind == "comment":
        case.request(always={"links": LINKS}, edit={"T-A": lambda b: b.replace(
            b"status: active\n", "status: active  # 保留\n".encode(), 1)})
        active = case.raw()[0]
        out, ran = case.finish()
        expected = active.replace(b"\nstatus: active", b"\nstatus: accepted", 1)
        case.assertEqual(case.raw()[0], expected)
        if "inputs changed during verification" in out and not case.receipt():
            return True
    elif kind == "guard":
        case.request(always={"links": LINKS})
        out, ran = case.finish()
        if GUARD in out and not ran and case.states() == ["active"] * 2:
            return True
    else:
        case.request(edit={"T-A": crlf, "T-B": crlf})
        out, ran = case.finish()
        if "inputs changed during verification" in out and b"\r\n" not in case.raw()[0]:
            return True
    case.assertIn("REQUEST VERIFIED", out)
    return False


if __name__ == "__main__":
    kind, criterion = sys.argv[1:]
    case = Guard()
    try:
        case.setUp()
        if broken(case, kind):
            print(f"CHIMERA_{'INTEGRITY' if kind == 'proposed' else 'REGRESSION'} {criterion}")
            raise SystemExit(1)
    finally:
        case.doCleanups()
