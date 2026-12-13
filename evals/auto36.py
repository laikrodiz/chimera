"""Sol 6.2 routing trials. The request and launcher do not choose a build strategy."""

import hashlib
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import bench

CASES = {
    "series": """Add a Python time-series toolkit. All work goes into new files. Keep the existing behavior and tests. Use only the standard library. Test every public API in a separate test module, including error paths. Include one combined scenario. Accept single-use iterables without mutating caller data.
- First define the common data model in src/series.py. Provide an immutable Sample(t, value) with integer time and numeric value. Implement normalize(samples), returning a new list sorted by time. When timestamps repeat the last value in input order wins. The next three APIs must import and call this shared normalize function internally.
- src/linear.py: interpolate(samples, times) returns a list in the requested order including duplicates. Match exact timestamps directly, interpolate linearly between neighboring samples, and use None outside the known time range. Handle empty and singleton series. Use binary search per query after normalization.
- src/peaks.py: extrema(samples) returns a list of (kind, first_time, last_time, value) tuples for local peaks and valleys in time order. Treat runs of equal values as plateaus, including runs of length one. A peak is strictly above both neighbors and a valley strictly below. Use 'peak' and 'valley'. Exclude runs at either end. Make a single linear pass after normalization.
- src/rolling.py: bounds(samples, width) returns a list of (timestamp, minimum, maximum) at every normalized timestamp t across the window (t-width, t]. Width is an integer. Reject width <= 0 with ValueError even when input is empty. Handle irregular spacing, repeated values and negative times. Use monotonic queues with linear total cost after normalization.
Finish with project checks and verification.""",
    "studio": """Build a scheduling library for a studio. Keep existing files intact. Each of the following public APIs has its own module and tests. Include regression coverage for the specified edge cases. Use only Python's standard library. All intervals are half-open integer minute pairs. Do not mutate inputs. Accept one-shot iterables.
1. In src/availability.py implement free(window, busy, minimum=1). Validate all intervals (including those outside the window), rejecting reversed or empty intervals and a nonpositive minimum with ValueError. Clip unsorted busy intervals to the window, coalesce overlaps and touching intervals, and return a sorted list of maximal free pairs at least minimum long. Include leading and trailing gaps.
2. In src/rooms.py implement assign(events). Each event is a (name, start, end) tuple with a unique string name. Reject duplicate names and invalid intervals with ValueError. Return a dict from name to zero-based room number. Process earliest start first, breaking ties by original input position. Reuse the smallest available room at every start. Use a heap-based algorithm, not a scan of all rooms per event.
3. In src/dependencies.py implement batches(graph). The dictionary maps a string job ID to an iterable of prerequisite IDs. Return a list of sorted lists of jobs. Each round runs all jobs whose prerequisites finished in earlier rounds. Repeated prerequisites count once. Missing prerequisites and cycles including self edges must raise ValueError. Avoid recursion and repeated scans of the whole graph. Test a long chain.
4. In src/studio.py implement plan(window, events, graph). Materialize events only once and use the three functions above. Return a dict with keys 'free', 'rooms' and 'batches' for the corresponding results. Use all events for room allocation, even outside the window. Propagate validation errors. Add an end-to-end test. Run the project checks and complete verification.""",
    "labels": """Add two small helpers. In src/prefix.py add prefix(name) returning the text 'ID-' followed by the name unchanged. In src/suffix.py add suffix(name) returning the name followed by '-OK'. Preserve whitespace and empty strings. Test both helpers and their composition. Keep existing files intact, run checks and complete verification.""",
    "reading": """Build a three-step meter reading pipeline in src/reading.py. Keep all three public functions together in that one file. First implement parse(text) to turn comma-separated decimal integers into a list, stripping whitespace. Empty or whitespace-only text produces an empty list. An empty field or invalid number raises ValueError. Next implement changes(text) using parse to return consecutive differences, preserving negative and zero differences. Finally implement summary(text) using changes to return a dict with keys count, total and largest giving the number of differences, their sum, and the maximum difference or None if there are none. Add separate checks for each function and an end-to-end test. Keep existing files intact, run checks and complete verification.""",
    "freight": """Build four capabilities for a freight manifest tool. Implement the exact public interfaces below, each in its own module. Add executable tests for normal and invalid data per module and a combined scenario. Preserve existing files. Use the Python standard library. Handle one-shot row iterators, do not mutate inputs and preserve identifier case.
- src/manifest.py, read_rows(text): parse CSV with a header containing exactly code, zone, units in any order. Ignore blank lines. Strip surrounding whitespace from fields including header names. Support quoted commas, escaped quotes and embedded newlines. Reject duplicate or missing columns, wrong row width, blank codes or zones, repeated codes and units outside the format [1-9][0-9]* with ValueError. Return a list of (code, zone, units_as_int) tuples in input order.
- src/loads.py, pack(rows, capacity): pack (code, zone, units) triples by first fit decreasing within each zone. Use descending units with original order for ties. Never mix zones. Return a dict of zones in first appearance order mapping to lists of bins in opening order. Each bin is a list of codes in placement order. Reject nonpositive capacity, duplicate codes and nonpositive or oversized units with ValueError. Units and capacity here are integers.
- src/rates.py, charge(rows, tiers): aggregate units per zone first. Each zone maps to a list of (cumulative_limit, price_per_unit) pairs. Apply progressive bands to that zone's total. Return a dict of integer charges per zone. In each used zone require a nonempty schedule, strictly increasing positive integer limits followed by a mandatory final None limit, and nonnegative integer prices. Reject missing or malformed used schedules and nonpositive units with ValueError. Do not inspect unused schedules.
- src/dispatch.py, dispatch(text, capacity, tiers): call the three functions above, parsing once. Return {'loads': the packing result, 'charges': the pricing result}. Propagate errors. Run checks and complete verification.""",
}
BASE = {
    "legacy.py": "def version(): return 1\n",
    "test_legacy.py": "import unittest\nfrom src.legacy import version\nclass TestLegacy(unittest.TestCase):\n def test_version(self): self.assertEqual(version(),1)\n",
}


def main(archive, output, names):
    bench.b = Path(output).resolve()
    (bench.b / "logs").mkdir(parents=True)
    (bench.b / "sha256").write_text(
        hashlib.sha256(Path(archive).read_bytes()).hexdigest()
    )
    with zipfile.ZipFile(archive) as source:
        source.extractall(bench.b / "new")
    bench.cases.update({key: (request, BASE) for key, request in CASES.items()})
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda key: bench.trial(key, "new"), names or CASES))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
