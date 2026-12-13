"""Small exhaustive and randomized oracles kept outside the benchmark repositories."""

import random
import sys
from pathlib import Path

from auto36_checks import invalid, labels, studio


def best(legs, stop, target, time):
    if stop == target:
        return time, ()
    candidates = []
    for trip, src, dst, depart, arrive in legs:
        if src == stop and depart >= time:
            tail = best(legs, dst, target, arrive)
            if tail is not None:
                candidates.append((tail[0], (trip, *tail[1])))
    return min(candidates, key=lambda x: (x[0], len(x[1]), x[1]), default=None)


def fleet(legs, delay):
    buses = []
    for leg in sorted(legs, key=lambda r: (r[3], r[0])):
        options = [
            (b[-1][4], i)
            for i, b in enumerate(buses)
            if b[-1][2] == leg[1] and b[-1][4] + delay <= leg[3]
        ]
        if options:
            buses[min(options)[1]].append(leg)
        else:
            buses.append([leg])
    return [[r[0] for r in b] for b in buses]


def load(rows, capacity):
    counts = [sum(n for _, a, b, n in rows if a <= t < b) for t in range(24)]
    spans, excess = [], []
    for i, n in enumerate(counts):
        if n:
            if i and counts[i - 1] == n:
                spans[-1] = (spans[-1][0], i + 1, n)
            else:
                spans.append((i, i + 1, n))
        if n > capacity:
            if i and counts[i - 1] > capacity:
                excess[-1] = (excess[-1][0], i + 1)
            else:
                excess.append((i, i + 1))
    return dict(
        peak=max(counts), passenger_minutes=sum(counts), spans=spans, excess=excess
    )


def transit():
    from src.journeys import earliest
    from src.occupancy import profile
    from src.transit import analyze
    from src.vehicles import allocate

    rng = random.Random(7401)
    for _ in range(240):
        legs, rows = [], []
        for i in range(rng.randrange(12)):
            start = rng.randrange(16)
            end = start + rng.randrange(1, 8)
            a, b = rng.sample("ABCD", 2)
            legs.append((str(i), a, b, start, end))
            rows.append((str(i), start, end, rng.randrange(1, 7)))
        origin, dest = rng.choices("ABCD", k=2)
        time, cap, delay = rng.randrange(4), rng.randrange(10), rng.randrange(4)
        snapshot = legs[:], rows[:]
        journey = best(legs, origin, dest, time)
        occupancy, vehicles = load(rows, cap), fleet(legs, delay)
        assert earliest(iter(legs), origin, dest, time) == journey
        assert profile(iter(rows), cap) == occupancy
        assert allocate(iter(legs), delay) == vehicles
        assert analyze(iter(legs), iter(rows), origin, dest, time, cap, delay) == dict(
            journey=journey, occupancy=occupancy, vehicles=vehicles
        )
        assert (legs, rows) == snapshot
    chain = [(str(i), str(i), str(i + 1), i, i + 1) for i in range(1700)]
    assert earliest(iter(chain[::-1]), "0", "1700", 0) == (
        1700,
        tuple(map(str, range(1700))),
    )
    trips = [
        ("a", "A", "B", 0, 1),
        ("b", "B", "C", 1, 2),
        ("c", "A", "C", 0, 3),
        ("z", "A", "C", 0, 3),
        ("e", "C", "D", 3, 4),
    ]
    assert earliest(trips, "A", "D", 0) == (4, ("c", "e"))
    for bad in [
        chain[:1] * 2,
        [("x", "A", "A", 0, 1)],
        [("x", "A", "B", 1, 1)],
        [("", "A", "B", 0, 1)],
        [("x", "A", "B", -1, 4)],
        [("x",)],
    ]:
        invalid(earliest, bad, "A", "A", 0)
        invalid(allocate, bad, 0)
        invalid(analyze, bad, [], "A", "B", 0, 0, 0)
    for bad in [
        [("t", 0, 1, 1)] * 2,
        [("x", 0, 1, 0)],
        [("x", 0, 0, 1)],
        [("", 0, 2, 1)],
        [("t",)],
    ]:
        invalid(profile, bad, 0)
    invalid(profile, [], -1)
    invalid(allocate, [], -1)
    invalid(earliest, [], "A", "A", 1000001)


if __name__ == "__main__":
    sys.path.insert(0, str(Path.cwd()))
    {"labels": labels, "studio": studio, "transit": transit}[sys.argv[1]]()
