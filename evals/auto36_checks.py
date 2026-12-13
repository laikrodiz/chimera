"""External behavioral checks. The benchmark projects do not contain this file."""

import itertools
import random
import sys
from pathlib import Path


def invalid(function, *args):
    try:
        function(*args)
    except ValueError:
        return
    raise AssertionError(f"expected ValueError from {function.__name__}")


def labels():
    from src.prefix import prefix
    from src.suffix import suffix

    for s in ["", " ", "xx", " \t! ", "ID-a-OK", "a\nb", "ë"]:
        assert prefix(s) == "ID-" + s
        assert suffix(s) == s + "-OK"
        assert suffix(prefix(s)) == "ID-" + s + "-OK"


def reading():
    from src.reading import changes, parse, summary

    for n in range(5):
        for seq in itertools.product([-4, -1, 0, 2, 7], repeat=n):
            text = "  " + ", ".join(map(str, seq)) + " "
            diff = [y - x for x, y in zip(seq, seq[1:])]
            assert parse(text) == list(seq)
            assert changes(text) == diff
            assert summary(text) == dict(
                count=len(diff), total=sum(diff), largest=max(diff, default=None)
            )
    for bad in ["2,,3", "1,", "x", "2.1", ",1", "2, ,4"]:
        for fn in (parse, changes, summary):
            invalid(fn, bad)


def studio():
    from src.availability import free
    from src.dependencies import batches
    from src.rooms import assign
    from src.studio import plan

    rng = random.Random(8263)
    for _ in range(100):
        busy = [
            (s, s + rng.randint(1, 6))
            for s in (rng.randint(-5, 12) for _ in range(rng.randint(0, 12)))
        ]
        expected = []
        for t in range(10):
            if any(a <= t < b for a, b in busy):
                continue
            if expected and expected[-1][1] == t:
                expected[-1] = (expected[-1][0], t + 1)
            else:
                expected.append((t, t + 1))
        for low in [1, 2, 5]:
            assert free((0, 10), iter(busy), low) == [
                (a, b) for a, b in expected if b - a >= low
            ]
        events = [(str(i), a, b) for i, (a, b) in enumerate(busy)]
        rooms = []
        oracle = {}
        for k, a, b in sorted(events, key=lambda e: e[1]):
            r = next((i for i, end in enumerate(rooms) if end <= a), len(rooms))
            oracle[k] = r
            if r == len(rooms):
                rooms.append(b)
            else:
                rooms[r] = b
        assert assign(iter(events)) == oracle
        graph = {"a": ["b", "c", "b"], "b": [], "c": [], "d": ["a"]}
        assert plan(
            (0, 10), iter(events), {k: iter(v) for k, v in graph.items()}
        ) == dict(free=expected, rooms=oracle, batches=[["b", "c"], ["a"], ["d"]])
    for bounds in [(2, 2), (5, 1)]:
        invalid(free, bounds, [])
        invalid(free, (9, 10), [bounds])
        invalid(assign, [("x", *bounds)])
    invalid(free, (0, 9), [], 0)
    invalid(assign, [("a", 0, 2), ("a", 4, 5)])
    for graph in [{"x": ["z"]}, {"x": ["x"]}, {"a": ["b"], "b": ["a"]}]:
        invalid(batches, graph)
        invalid(plan, (0, 3), [], graph)
    chain = {str(i): [str(i - 1)] if i else [] for i in range(3000)}
    assert batches(chain) == [[str(i)] for i in range(len(chain))]


def freight():
    from src.dispatch import dispatch
    from src.loads import pack
    from src.manifest import read_rows
    from src.rates import charge

    header = "code,zone,units\n"
    assert read_rows(
        ' units, code ,zone\r\n\r\n 2 ,"a,b","x""y"\n3,"one\ntwo", z '
    ) == [("a,b", 'x"y', 2), ("one\ntwo", "z", 3)]
    for bad in [
        "code,code,units\n1,z,2",
        "code,zone\n1,z",
        header + "a,b",
        header + "a,b,2,3",
        header + " ,b,2",
        header + "a, ,2",
        header + "x,a,2\nx,b,3",
    ] + [header + "x,y," + s for s in ["0", "-1", "1.2", "03", "٣", ""]]:
        invalid(read_rows, bad)
    rng = random.Random(303)
    for _ in range(100):
        rows = [
            (str(i), rng.choice(["n", "e", "s"]), rng.randint(1, 10))
            for i in range(rng.randint(0, 24))
        ]
        tiers = {z: [(3, 5), (11, 2), (None, 1)] for z in ("n", "e", "s")}
        tiers["unused"] = []
        bins = {}
        prices = {}
        for zone in dict.fromkeys(row[1] for row in rows):
            items = [(c, n) for c, z, n in rows if z == zone]
            total = sum(n for c, n in items)
            prices[zone] = sum(5 if i < 3 else 2 if i < 11 else 1 for i in range(total))
            groups = []
            for item in sorted(items, key=lambda pair: -pair[1]):
                for group in groups:
                    if sum(n for c, n in group) + item[1] <= 10:
                        group.append(item)
                        break
                else:
                    groups.append([item])
            bins[zone] = [[c for c, n in group] for group in groups]
        got = pack(iter(rows), 10)
        assert got == bins and list(got) == list(bins)
        assert charge(iter(rows), tiers) == prices
        body = header + "".join(f"{c},{z},{n}\n" for c, z, n in rows)
        assert dispatch(body, 10, tiers) == dict(loads=bins, charges=prices)
    for table in [
        [],
        [(0, 1), (None, 3)],
        [(3, 1), (3, 2), (None, 1)],
        [(3, 2)],
        [(None, 1), (4, 2)],
        [(None, -1)],
    ]:
        invalid(charge, [("a", "z", 1)], {"z": table})
    invalid(charge, [("a", "z", 1)], {})
    invalid(charge, [("a", "z", 0)], {"z": [(None, 1)]})
    for rows, cap in [
        ([], 0),
        ([("a", "b", 11)], 10),
        ([("a", "b", 0)], 4),
        ([("a", "b", 1), ("a", "c", 1)], 2),
    ]:
        invalid(pack, rows, cap)


def series():
    from src.linear import interpolate
    from src.peaks import extrema
    from src.rolling import bounds
    from src.series import Sample, normalize

    rng = random.Random(822)
    for _ in range(120):
        raw = [
            Sample(rng.randint(-6, 6), rng.randint(-2, 3))
            for _ in range(rng.randint(0, 20))
        ]
        before = list(raw)
        value = {s.t: s.value for s in raw}
        times = sorted(value)
        assert normalize(iter(raw)) == [Sample(t, value[t]) for t in times]
        queries = [6, 0, -8, 2, 2, 5, -4, 9]
        predicted = []
        for t in queries:
            if t in value:
                predicted.append(value[t])
            elif not times or t < times[0] or t > times[-1]:
                predicted.append(None)
            else:
                lo = max(i for i in times if i < t)
                hi = min(i for i in times if i > t)
                predicted.append(
                    ((hi - t) * value[lo] + (t - lo) * value[hi]) / (hi - lo)
                )
        got = interpolate(iter(raw), iter(queries))
        assert len(got) == len(queries)
        for x, y in zip(got, predicted):
            assert x is None if y is None else abs(x - y) < 1e-8
        runs = [(v, list(seq)) for v, seq in itertools.groupby(times, key=value.get)]
        want = []
        for (prev, _), (v, span), (nxt, _) in zip(runs, runs[1:], runs[2:]):
            if v > max(prev, nxt) or v < min(prev, nxt):
                want.append(("peak" if v > prev else "valley", span[0], span[-1], v))
        assert extrema(iter(raw)) == want
        for width in [1, 3, 7, 24]:
            windows = [[value[k] for k in times if t - width < k <= t] for t in times]
            assert bounds(iter(raw), width) == [
                (t, min(g), max(g)) for t, g in zip(times, windows)
            ]
        assert raw == before
    invalid(bounds, [], 0)
    invalid(bounds, [], -1)


if __name__ == "__main__":
    sys.path.insert(0, str(Path.cwd()))
    {
        "series": series,
        "studio": studio,
        "labels": labels,
        "reading": reading,
        "freight": freight,
    }[sys.argv[1]]()
