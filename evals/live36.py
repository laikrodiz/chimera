"""Run matched Sol 6.2 trials against a packaged Chimera 3.6 in disposable projects."""

import sys
import zipfile
from pathlib import Path

import bench

REQUEST = """Build a shipment reporting library in this Python project. Use these four capabilities with separate modules and tests. The first three functions are independent. Rows are (depot, units) pairs with a string depot and an integer unit count. Each function must accept a one-shot iterable, preserve the inputs, and handle empty input.
- src/balance.py: balance(rows) returns a dict of signed unit totals by depot, preserving first appearance and retaining zero totals.
- src/returns.py: returns(rows) returns a list of (depot, positive magnitude) for negative rows only, preserving order and repeats.
- src/busiest.py: busiest(rows) returns the depot with the most positive rows by count, breaking ties by first positive appearance. Return None if no positive row exists.
- src/report.py: report(rows) uses all three functions and returns their results under the keys balance, returns and busiest, respectively. Test the combined behavior.
Keep the existing code and tests unchanged. Use only the standard library. Run the project checks and complete verification."""
FILES = {
    "units.py": "def unit(): return 'crate'\n",
    "test_units.py": "import unittest\nfrom src.units import unit\nclass Stock(unittest.TestCase):\n def test_unit(self): self.assertEqual(unit(),'crate')\n",
}
MODES = {
    "serial": "Implement the tasks sequentially in the main project with step. Only delegate independent reviews.",
    "parallel": "Use Chimera waves and delegate each independent module to a different concurrent Engineer in its assigned worktree. Integrate their results. Implement the dependent module yourself. You may create and retire local detached worktrees.",
}


def main(archive, output, modes):
    bench.b = Path(output).resolve()
    (bench.b / "logs").mkdir(parents=True)
    with zipfile.ZipFile(archive) as source:
        source.extractall(bench.b / "new")
    intro = bench.intro
    for mode in modes or MODES:
        bench.cases[mode] = (REQUEST, FILES)
        bench.intro = MODES[mode] + " " + intro
        bench.trial(mode, "new")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
