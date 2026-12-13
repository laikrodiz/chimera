"""Matched Sol trials. Run modes in separate processes to isolate bench globals."""

import hashlib
import sys
import zipfile
from pathlib import Path

import bench
from auto36 import BASE, CASES

REQUESTS = {
    "labels": CASES["labels"],
    "studio": CASES["studio"],
    "transit": """Build a Python transit planning library. Preserve existing files. Use the standard library only. Implement each of the four capabilities in its own module and a corresponding test file. Include positive, negative, boundary and tie cases and a distinct combined scenario. Accept single-use iterables of rows. Never mutate the caller's data. Stop and trip names are nonempty strings. All times, passenger counts and capacities are integers in [0, 1000000]. Raise ValueError on malformed rows or invalid values. The rules below define the interfaces. Run project checks and complete verification.
1. In src/journeys.py implement earliest(legs, origin, destination, start). Each leg is (trip, source, target, depart, arrive). Require unique trip IDs, different source and target, and depart < arrive. Transfers at equal times are allowed. Use any sequence of connecting legs starting at origin at or after start. Return (arrival_time, tuple_of_trip_ids) for the earliest arrival. For equal arrivals prefer fewer legs, then lexicographically smallest tuple of trip IDs. A later arrival at a transfer stop may yield fewer legs overall. Return None if unreachable and (start, ()) if origin equals destination. Validate all legs even for trivial or unreachable trips. Accept unsorted input. Use a polynomial time algorithm without enumerating paths. Include a chain longer than 1500 stops.
2. In src/occupancy.py implement profile(bookings, capacity). Each row is (booking_id, begin, end, passengers). Require a unique nonempty string ID, begin < end and positive passengers. Intervals are half-open. Return a dict with keys peak (highest simultaneous count or 0), passenger_minutes (total), spans (sorted maximal nonzero constant-load intervals as (begin,end,load)), and excess (sorted maximal continuous intervals strictly over capacity as (begin,end), even if the load changes). Touching intervals of equal load must coalesce. Use a sweep over event times with O(n log n) time, never expand minutes. Support unsorted input and zero capacity.
3. In src/vehicles.py implement allocate(runs, turnaround). Rows are (trip, source, target, depart, arrive), with the same validation rules as legs. Each vehicle may start anywhere. A run can follow another on the same vehicle only when the stops match and arrival + turnaround <= departure. Return a list of lists of trip IDs covering every run once with the fewest vehicles. In increasing (depart,trip) order assign the eligible vehicle with the earliest last arrival, breaking ties by lowest vehicle index. If none is eligible, append a vehicle. Use per-stop priority queues and O(n log n) total time. Handle empty input and unsorted runs.
4. In src/transit.py implement analyze(legs, bookings, origin, destination, start, capacity, turnaround). Materialize the legs once. Call each of the three APIs above and return a dictionary with keys journey, occupancy and vehicles for their respective results. Propagate errors. Include an end-to-end example using one-shot inputs.""",
}


def main(archive, output, mode, cases):
    assert mode in {"on", "off", "auto", "default"}
    assert cases and set(cases) <= REQUESTS.keys()
    bench.b = Path(output).resolve() / mode
    (bench.b / "logs").mkdir(parents=True)
    (bench.b / "sha256").write_text(
        hashlib.sha256(Path(archive).read_bytes()).hexdigest()
    )
    with zipfile.ZipFile(archive) as source:
        source.extractall(bench.b / "new")
    for case in cases:
        bench.cases[case] = REQUESTS[case], BASE
        bench.trial(
            case, "new", parallelism=None if mode == "default" else mode, timeout=900
        )


if __name__ == "__main__":
    main(*sys.argv[1:4], sys.argv[4:])
