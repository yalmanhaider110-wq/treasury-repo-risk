"""Compare portable model numbers and categorical fields against checked-in outputs."""

import csv
import json
import math
from pathlib import Path
import sys


def same(a, b, path=""):
    if isinstance(a, dict):
        assert a.keys() == b.keys(), path
        for k in a:
            same(a[k], b[k], f"{path}/{k}")
    elif isinstance(a, list):
        assert len(a) == len(b), path
        for i, (x, y) in enumerate(zip(a, b)):
            same(x, y, f"{path}/{i}")
    elif isinstance(a, (int, float)):
        assert math.isclose(a, b, rel_tol=1e-8, abs_tol=1e-8), (path, a, b)
    else:
        assert a == b, (path, a, b)


def comparable(val):
    try:
        return float(val)
    except ValueError:
        return val


if __name__ == "__main__":
    reference, rebuilt = map(Path, sys.argv[1:])
    same(
        json.loads((reference / "decision.json").read_text()),
        json.loads((rebuilt / "decision.json").read_text()),
    )
    for path in sorted(reference.glob("*.csv")):
        with path.open() as a, (rebuilt / path.name).open() as b:
            left, right = csv.reader(a), csv.reader(b)
            assert next(left) == next(right), path.name
            for i, (x, y) in enumerate(zip(left, right, strict=True)):
                same(
                    list(map(comparable, x)),
                    list(map(comparable, y)),
                    f"{path.name}/{i}",
                )
    for name in (
        "explorer.html",
        "Treasury_Repo_Credit_Memo.pdf",
        "stress-comparison.png",
        "coverage.png",
    ):
        assert (rebuilt / name).stat().st_size > 1000, name
    print("Decision, all CSV rows and report files verified.")
