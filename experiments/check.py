"""Check every regenerated CSV against the published results, except search time."""

import csv
from itertools import zip_longest
from pathlib import Path

from backend.paths import ROOT, RUNS

SNAPSHOT = ROOT / "results"
GENERATED = RUNS / "results"
FILES = (
    "summary/paired.csv",
    "summary/quality_summary.csv",
    "summary/shared_summary.csv",
    "summary/gd_summary.csv",
    "details/all.csv",
    "details/quality.csv",
    "details/shared.csv",
    "details/gd_days.csv",
)


def compare(reference: Path, output: Path) -> int:
    """Compare the actual fields, including row order and headers, on all platforms."""
    with (
        reference.open(encoding="utf-8-sig", newline="") as a,
        output.open(encoding="utf-8-sig", newline="") as b,
    ):
        expected, actual = csv.DictReader(a), csv.DictReader(b)
        if not expected.fieldnames or expected.fieldnames != actual.fieldnames:
            raise ValueError(f"{output.name}: different column headers")
        count = 0
        for count, (left, right) in enumerate(zip_longest(expected, actual), 1):
            if left is None or right is None:
                raise ValueError(f"{output.name}: different row counts at record {count}")
            if reference.name == "all.csv":
                left.pop("search_ms")
                right.pop("search_ms")
            if left != right:
                fields = [
                    name for name in set(left) | set(right) if left.get(name) != right.get(name)
                ]
                raise ValueError(f"{output.name}: record {count} differs in {fields}")
        if count == 0:
            raise ValueError(f"{output.name}: empty results")
        return count


def main():
    for name in FILES:
        try:
            count = compare(SNAPSHOT / name, GENERATED / name)
        except (ValueError, OSError) as exc:
            raise SystemExit(f"{exc}\nSee experiments/README.md for reproduction steps.") from exc
        print(f"OK  {name:<30} {count:>6} records")
    print("All 8 CSV files match. Only search_ms is excluded.")


if __name__ == "__main__":
    main()
