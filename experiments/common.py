"""Shared inputs and CSV output. The checked-in result snapshot stays read-only."""

import csv

import numpy as np

from backend.paths import CLASSROOM as DATA
from backend.paths import RUNS

OUT = RUNS / "results"
BUDGETS = (96, 144, 192, 240)


def load():
    with DATA.open(encoding="utf8", newline="") as f:
        rows = csv.reader(f)
        assert next(rows)[2:] == [f"{i//12:02d}:{i%12*5:02d}" for i in range(288)]
        for hall, day, *values in rows:
            yield hall, day, np.array(values, np.float64)


def write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def independent(x):
    # Direct oracle on the original readings, without the planner's sliding view.
    return np.array(
        [
            [sum(x[max(0, i - w + 1) : i + 1]) > 1000 * min(w, i + 1) for i in range(len(x))]
            for w in (1, 3, 12)
        ]
    )
