#!/usr/bin/env python3
"""Run the Chimera engine: python3 .chimera/chimera.py --help (in the Chimera source checkout: tools/chimera.py)."""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
_here = Path(__file__).resolve().parent
# .chimera/chimera_engine next to this file (projects, 1.4+), else ../engine/chimera_engine (source checkout, older installs).
for _base in (_here, _here.parent / "engine"):
    if (_base / "chimera_engine").is_dir():
        sys.path.insert(0, str(_base))
        break

if __name__ == "__main__" and sys.argv[1:] == ["--version"]:
    from chimera_engine import VERSION
    print(VERSION)
    raise SystemExit(0)

try:
    from chimera_engine.cli import main  # noqa: E402
except ModuleNotFoundError as exc:
    if exc.name == "yaml":
        print(
            "ERROR: PyYAML is not installed for this Python interpreter.\n"
            "Create a virtual environment and install it:\n"
            "  python3 -m venv .venv && .venv/bin/python -m pip install \"PyYAML>=6.0,<7.0\"\n"
            f"Then run: .venv/bin/python {Path(sys.argv[0]).as_posix()} ...",
            file=sys.stderr,
        )
        raise SystemExit(2)
    raise

if __name__ == "__main__":
    raise SystemExit(main())
