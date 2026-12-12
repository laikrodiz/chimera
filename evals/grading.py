"""Independent behavioral checks, run after each project exits."""

import copy
import inspect
import itertools
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
count = 0


def check(ok):
    global count
    count += 1
    if not ok:
        raise AssertionError(f"failed external check {count}")


case = sys.argv[1]
if case == "small":
    from src.units import minutes

    for n in [-1, 0, 1, 2, 30]:
        check(minutes(n) == ("minute" if n == 1 else "minutes"))
if case == "bug":
    from src.daily import daily
    from src.weekly import weekly

    for f in daily, weekly:
        check(str(inspect.signature(f)) == "(samples, start, end)")
        for xs, l, r in itertools.product(
            [[], [0], [1, 1, 1], [3, 0, -1, 2, -2, 2, 1], [1.5, 2, 2.1, 0.5]],
            range(-3, 4),
            range(-3, 4),
        ):
            data = xs.copy()
            expected = len([x for x in xs if x >= l and x < r])
            check(f(data, l, r) == expected and data == xs)
if case == "risk":
    from src.cards import public_card

    check(str(inspect.signature(public_card)) == "(person)")
    vals = [
        {},
        {"alias": ""},
        {"alias": 0},
        {"alias": None},
        {"alias": "R"},
        {"alias": False},
    ]
    for a, r, x in itertools.product(
        vals,
        [{}, {"region": ""}, {"region": None}, {"region": "W"}],
        [
            {},
            {"email": "private"},
            {"phone": 0, "notes": "hi"},
            {"alias2": "hidden", "location": "unlisted"},
        ],
    ):
        original = {**a, **r, **x}
        person = copy.deepcopy(original)
        answer = public_card(person)
        check(
            type(answer) is dict
            and answer is not person
            and answer == {**a, **r}
            and original == person
        )
if case == "extra":
    from src import bill, refund

    for f in bill.half, refund.half:
        check(str(inspect.signature(f)) == "(cents)")
        for n in list(range(-20, 21)) + [2**82 + 1, -(2**82) - 3, 10**330 + 5]:
            val = f(n)
            check(
                type(val) is int
                and val == ((1 if n >= 0 else -1) * ((abs(n) + 1) // 2))
            )
if case == "extra2":
    from src.desk import may_issue

    check(str(inspect.signature(may_issue)) == "(role, frozen)")
    for r in [
        "staff",
        "owners",
        "owner",
        "visitor",
        "Staff",
        "staff ",
        "",
        "s",
        None,
        False,
        4,
    ]:
        for frozen in (True, False):
            check(may_issue(r, frozen) is (not frozen and r in ("owner", "staff")))
print(count)
