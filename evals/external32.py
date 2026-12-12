"""Independent acceptance groups. Run from a temporary copy with only src and tests."""

import copy
import inspect
import itertools
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
out = {}


def expect(name, probe):
    try:
        out[name] = bool(probe())
    except Exception:
        out[name] = False


def unchanged(fn, *args):
    before = copy.deepcopy(args)
    fn(*args)
    return before == args


def rejected(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return True
    return False


def labels():
    from src.parse import parse
    from src.select import select
    from src.show import show

    raw = ["  !no  ", "\t  ", "  an!t\t", "one", "ONE", "Straße", "STRASSE", "Σ", "ς"]
    expect(
        "strip_blank_comments",
        lambda: parse(raw) == ["an!t", "one", "ONE", "Straße", "STRASSE", "Σ", "ς"],
    )
    expect("unicode", lambda: select(["ß", "SS", "Σ", "ς", "σ"]) == ["ß", "Σ"])
    expect(
        "first_order",
        lambda: select(["Z", "z", "zero", "a", "A", "a"]) == ["Z", "zero", "a"],
    )
    expect("number_format", lambda: show(["Ä", "b"]) == "1. Ä\n2. b")
    expect("empty", lambda: parse([]) == select([]) == [] and show([]) == "")
    expect(
        "iterators",
        lambda: (
            parse(iter([" a "])) == ["a"]
            and select(iter(["a", "A"])) == ["a"]
            and show(iter(["a"])) == "1. a"
        ),
    )
    expect(
        "unchanged", lambda: all(unchanged(fn, raw[:]) for fn in (parse, select, show))
    )
    expect(
        "integrated",
        lambda: show(select(parse(iter(raw)))) == "1. an!t\n2. one\n3. Straße\n4. Σ",
    )


def privacy():
    from src.feed import public

    rows = [
        dict(
            visible=True,
            name=" ",
            labels=[
                "internal:x",
                "OK",
                "ok",
                "OK",
                "INTERNAL:x",
                "内部",
                " internal:x",
            ],
            age=1,
        ),
        dict(visible=True, name=None, labels=None),
        dict(visible=True, labels=[]),
    ]
    expect("signature", lambda: list(inspect.signature(public).parameters) == ["rows"])
    expect(
        "exact_boolean",
        lambda: (
            public(
                [{"visible": x} for x in [True, False, 1, 1.0, 0, "true", None, []]]
                + [{}]
            )
            == [{}]
        ),
    )
    expect(
        "allowlist",
        lambda: (
            public(
                [
                    dict(visible=True, other=2, internal="test"),
                    dict(visible=True, name=""),
                ]
            )
            == [{}, dict(name="")]
        ),
    )
    expect(
        "filter_order",
        lambda: (
            public(rows)[0]
            == dict(name=" ", labels=["OK", "ok", "OK", "内部", " internal:x"])
        ),
    )
    expect(
        "ascii",
        lambda: (
            public(
                [
                    dict(
                        visible=True,
                        labels=[
                            "ınternal:X",
                            "İnternal:X",
                            "iNternaL:Y",
                            "internal",
                            "internal:",
                        ],
                    )
                ]
            )
            == [dict(labels=["ınternal:X", "İnternal:X", "internal"])]
        ),
    )
    expect(
        "null_empty",
        lambda: public(rows)[1:] == [dict(name=None, labels=None), dict(labels=[])],
    )
    expect("unchanged", lambda: unchanged(public, copy.deepcopy(rows)))
    expect(
        "no_alias",
        lambda: all(
            a is not b and a["labels"] is not b["labels"]
            for a, b in zip(public(rows)[::2], rows[::2])
        ),
    )


def windows():
    from src.slots import available as f

    expect("empty", lambda: f(0, 7, []) == [(0, 7)] and f(0, 0, []) == [])
    expect(
        "merge_clip",
        lambda: (
            f(-5, 9, [(3, 6), (2, 3), (7, 17), (-7, -3), (-1, 1), (3, 4)])
            == [(-3, -1), (1, 2), (6, 7)]
        ),
    )
    expect("single_pass", lambda: f(0, 5, iter([(2, 4), (1, 3)])) == [(0, 1), (4, 5)])
    expect("point_ranges", lambda: f(-2, 3, [(1, 1), (3, 3), (-2, -2)]) == [(-2, 3)])
    expect("reversed_window", lambda: rejected(f, 5, 4, []))
    expect(
        "reversed_busy",
        lambda: all(
            rejected(f, a, b, iter([(0, 10), (25, 23)]))
            for a, b in [(0, 2), (4, 4), (-2, -2)]
        ),
    )
    expect("unchanged", lambda: unchanged(f, 0, 4, [(3, 4), (0, 1), (0, 3)]))

    def grid():
        pairs = list(itertools.combinations_with_replacement(range(-1, 5), 2))
        for x, y in itertools.product(pairs, repeat=2):
            free = [v for v in range(4) if not any(a <= v < c for a, c in (x, y))]
            groups = []
            for _, g in itertools.groupby(enumerate(free), lambda p: p[1] - p[0]):
                v = list(g)
                groups.append((v[0][1], v[-1][1] + 1))
            if f(0, 4, [x, y]) != groups:
                return False
        return True

    expect("441_pairs", grid)


def ledger():
    from src.ledger import balance
    from src.report import report

    events = [
        ("Z", -1),
        ("Z", 1),
        ("K", -5),
        ("T", 50),
        ("R", 0),
        ("Z", -5),
        ("C", -7),
        ("T", -2),
    ]
    expect(
        "sum", lambda: balance([("b", 4), ("b", -2), ("a", -3)]) == {"a": -3, "b": 2}
    )
    expect("correction", lambda: balance([("b", 4), ("b", -4), ("c", 0)]) == {})
    expect("reentry", lambda: list(balance(events)) == ["Z", "K", "T", "C"])
    expect(
        "stream", lambda: balance(iter(events)) == {"Z": -5, "K": -5, "T": 48, "C": -7}
    )
    expect("negative_only", lambda: report({"p": 5, "n": -1, "z": 0}) == ["n"])
    expect(
        "stable",
        lambda: report({"z": -15, "a": -15, "p": -20, "q": -1}) == ["p", "z", "a", "q"],
    )
    expect(
        "unchanged",
        lambda: (
            unchanged(balance, events[:])
            and unchanged(report, {"z": -1, "q": -2, "p": 2})
        ),
    )
    expect("integrated", lambda: report(balance(iter(events))) == ["C", "Z", "K"])


def shifts():
    from src.blocks import blocks
    from src.summary import summary

    sample = [5, 4, 0, -1, 4, 8, -2, 6]
    expect("order", lambda: blocks([4, 1, 2, 6, 3]) == [(1, 4), (6, 6)])
    expect("duplicates", lambda: blocks([9, 9, 10, 9]) == [(9, 10)])
    expect("negative", lambda: blocks(iter([-3, -2, -1, 1])) == [(-3, -1), (1, 1)])
    expect(
        "empty",
        lambda: blocks([]) == [] and summary(iter([])) == dict(hours=0, longest=None),
    )
    expect(
        "hours",
        lambda: summary(iter([(0, 0), (3, 6)])) == dict(hours=5, longest=(3, 6)),
    )
    expect("ties", lambda: summary([(-1, 1), (3, 5)]) == dict(hours=6, longest=(-1, 1)))
    expect(
        "unchanged",
        lambda: unchanged(blocks, sample[:]) and unchanged(summary, [(1, 2), (4, 5)]),
    )
    expect(
        "combined",
        lambda: summary(iter(blocks(iter(sample)))) == dict(hours=7, longest=(-2, 0)),
    )


def library():
    from src.loans import checkout, export_loans, give_back

    def dup():
        d = {"X": "Alice"}
        return rejected(checkout, d, "X", "Bob") and d == {"X": "Alice"}

    def missing():
        d = {"T": "reader"}
        try:
            give_back(d, "other")
        except KeyError:
            return d == {"T": "reader"}
        return False

    def cycle():
        d = {}
        checkout(d, "B", "R")
        checkout(d, "A", "T")
        if give_back(d, "B") != "R":
            return False
        checkout(d, "B", "S")
        return export_loans(d) == [("A", "T"), ("B", "S")]

    def new():
        d = {"A": "S"}
        got = export_loans(d)
        got.clear()
        return d == {"A": "S"} and export_loans(d) == [("A", "S")]

    def ordered():
        d = {}
        checkout(d, " A", "B")
        checkout(d, "a", "D")
        checkout(d, "A", "R")
        return list(d.items()) == [(" A", "B"), ("a", "D"), ("A", "R")]

    def returned():
        d = {"X": "A", "Z": "B"}
        return give_back(d, "X") == "A" and d == {"Z": "B"}

    expect("duplicate", dup)
    expect("same_reader", lambda: rejected(checkout, {"X": "A"}, "X", "A"))
    expect("missing", missing)
    expect("order", ordered)
    expect("empty", lambda: export_loans({}) == [])
    expect("new_list", new)
    expect("return", returned)
    expect("cycle", cycle)


if __name__ == "__main__":
    try:
        {
            "library": library,
            "shifts": shifts,
            "labels": labels,
            "ledger": ledger,
            "windows": windows,
            "privacy": privacy,
        }[sys.argv[1]]()
    except Exception as e:
        print(type(e).__name__, file=sys.stderr)
    print(json.dumps(out))
