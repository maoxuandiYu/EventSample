"""Extract only CO2 values from the three published lecture hall files."""

import csv
import hashlib
import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from backend.paths import RUNS

OUT = RUNS / "data" / "classroom"


def prepare(folder):
    OUT.mkdir(parents=True, exist_ok=True)
    meta = json.loads((folder / "18385830.json").read_text(encoding="utf8"))
    used = []
    report = []
    for hall in "ABC":
        path = folder / f"Lecture Hall {hall}_raw_data.csv"
        check = next(f["checksum"] for f in meta["files"] if f["key"] == path.name)
        assert "md5:" + hashlib.md5(path.read_bytes()).hexdigest() == check
        days = defaultdict(lambda: [[] for _ in range(288)])
        bad = 0
        total = 0
        with path.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f, delimiter=";"):
                if not row["CO2 ppm"].strip():
                    continue
                total += 1
                dt = datetime.fromisoformat(row["recorded"].strip())
                if dt.strftime("%Y-%m-%d") in ("2023-10-29", "2024-03-31"):
                    bad += 1
                    continue
                v = float(row["CO2 ppm"])
                assert v == int(v)
                days[dt.date().isoformat()][dt.hour * 12 + dt.minute // 5].append(int(v))
        n = 0
        for day, bins in sorted(days.items()):
            if any(len(b) != 1 for b in bins):
                continue
            n += 1
            used.append((hall, day, *[v[0] for v in bins]))
        report.append(
            dict(hall=hall, md5=check, raw_observations=total, days_used=n, dst_rows_omitted=bad)
        )
        print(report[-1])
    with (OUT / "rooms.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["hall", "date"] + [f"{i//12:02}:{i%12*5:02}" for i in range(288)])
        w.writerows(used)
    (OUT / "audit.json").write_text(json.dumps(report, indent=2), encoding="utf8")


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
