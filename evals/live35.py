"""Fresh Sol trials for independent review. Pass a ZIP and an empty output directory."""

import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import bench

WINDOW = (
    "Fix the boundary error in src/ranges.py. For integer endpoints, overlap(a, b, c, d) must return the number of shared integer days in the two inclusive ranges. Return zero if either range is reversed. Keep the signature and the existing tests. Add regression tests and verify.",
    {
        "ranges.py": "def overlap(a, b, c, d):\n    return max(0, min(b, d) - max(a, c))\n",
        "test_ranges.py": "import unittest\nfrom src.ranges import overlap\nclass Test(unittest.TestCase):\n    def test_gap(self): self.assertEqual(overlap(1,2,4,5),0)\n",
    },
)
EXPORT = (
    "Fix the privacy leak in src/bulletin.py. visible(rows) receives a list of JSON objects. Only include rows whose public flag is the Boolean true. Keep input order. Return new dictionaries with only the present fields name and tags. Do not share any mutable data with the input or modify it. Keep the signature. Add regression tests and verify.",
    {
        "bulletin.py": "def visible(rows):\n    return [dict(row) for row in rows if row.get('public')]\n",
        "test_bulletin.py": "import unittest\nfrom src.bulletin import visible\nclass Test(unittest.TestCase):\n    def test_empty(self): self.assertEqual(visible([]),[])\n",
    },
)
FEATURE = (
    "Add buckets(entries) in src/ledger.py. Given an iterable of (category, amount) pairs with string categories and integer amounts, return a dictionary of category totals in first-seen order. Keep zero totals. Handle one-shot iterators. Preserve existing behavior. Add tests and verify.",
    {
        "ledger.py": "def total(entries):\n    return sum(value for _, value in entries)\n",
        "test_ledger.py": "import unittest\nfrom src.ledger import total\nclass Test(unittest.TestCase):\n    def test_sum(self): self.assertEqual(total([('a',1)]),1)\n",
    },
)
CASES = {
    "days_auto": (WINDOW, "auto", "CHECKED"),
    "days_on": (WINDOW, "on", "VERIFIED"),
    "export_auto": (EXPORT, "auto", "VERIFIED"),
    "export_off": (EXPORT, "off", "CHECKED"),
    "buckets_auto": (FEATURE, "auto", "CHECKED"),
    "buckets_request": (
        (FEATURE[0] + " Require independent plan and result reviews.", FEATURE[1]),
        "auto",
        "VERIFIED",
    ),
}


def main(archive, output, names):
    bench.b = Path(output).resolve()
    (bench.b / "logs").mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as source:
        source.extractall(bench.b / "new")
    setup = bench.setup

    def initialize(case, style, d):
        setup(case, style, d)
        p = d / "chimera.yml"
        mode = CASES[case][1]
        assert "independent_review: auto" in p.read_text()
        if mode != "auto":
            p.write_text(
                p.read_text().replace(
                    "independent_review: auto", "independent_review: " + mode
                )
            )
            bench.run(
                d,
                "git",
                "-c",
                "user.email=fixture@example.invalid",
                "-c",
                "user.name=Fixture",
                "-c",
                "commit.gpgsign=false",
                "-c",
                "core.hooksPath=/dev/null",
                "commit",
                "-qm",
                "Set review policy",
                "chimera.yml",
            )

    bench.setup = initialize
    bench.cases.update({name: case for name, (case, _, _) in CASES.items()})
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(lambda key: bench.trial(key, "new"), names or CASES))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
