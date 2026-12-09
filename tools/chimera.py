#!/usr/bin/env python3
"""Run the Chimera engine from this checkout: python3 tools/chimera.py --help"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))

try:
    from chimera_engine.cli import main  # noqa: E402
except ModuleNotFoundError as exc:
    if exc.name == "yaml":
        print(
            "ERROR: PyYAML is not installed for this Python interpreter.\n"
            "Create a virtual environment and install it:\n"
            "  python3 -m venv .venv && .venv/bin/python -m pip install \"PyYAML>=6.0,<7.0\"\n"
            "Then run: .venv/bin/python tools/chimera.py ...",
            file=sys.stderr,
        )
        raise SystemExit(2)
    raise

if __name__ == "__main__":
    raise SystemExit(main())
