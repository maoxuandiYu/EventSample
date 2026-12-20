"""Out-of-domain check on hourly Guangdong spot market spreads in 2026."""

import csv
import hashlib
from collections import defaultdict
from dataclasses import replace
from decimal import Decimal

import numpy as np

from backend.core.archive import decode, plan_offers, select
from backend.core.language import compile_policy
from backend.native import AlertSafe
from backend.paths import GUANGDONG, POLICIES
from experiments.common import OUT, write


def main():
    if not __debug__:
        raise RuntimeError("Verification requires Python without -O")
    path = GUANGDONG
    assert (
        hashlib.sha256(path.read_bytes()).hexdigest()
        == "15fbb1ba024b046cc0318bcdb53a83c55f2c14c6edae4d9726045799e9487ae1"
    )
    cases = defaultdict(list)
    with path.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            k = r["date"]
            if not "2026-01-01" <= k < "2026-05-01":
                continue
            assert r["hour_hhmm"] == f"{len(cases[k]):02d}:00"
            v = (Decimal(r["real_time_price"]) - Decimal(r["day_ahead_price"])) * 100
            assert int(v) == v
            cases[k].append(int(v))
    assert len(cases) == 120 and all(len(v) == 24 for v in cases.values())
    spec = compile_policy((POLICIES / "guangdong.es").read_text(encoding="utf8"))
    backend = AlertSafe()
    records = []
    for day, x in cases.items():
        flags = np.array(
            [[v < 0 for v in x], [sum(x[max(0, i - 3) : i + 1]) < 0 for i in range(24)]]
        )
        assert np.array_equal(flags, spec.labels(x))
        groups = plan_offers(spec, x, backend)
        for k in (36, 48, 60):
            p = replace(spec, budget=k)
            for method, choices in groups.items():
                o = select(choices, k)
                row = dict(
                    day=day,
                    budget=k,
                    method=method,
                    ok=int(bool(o)),
                    bytes="",
                    se="",
                    bad="",
                    encoder="",
                )
                if o:
                    data = o.dump(p)
                    v, t = decode(p, data, backend)
                    assert np.array_equal(t, flags) and np.array_equal(v, o.curve.z)
                    row.update(
                        bytes=len(data),
                        se=o.curve.se / 10000,
                        bad=int((t != flags).sum()),
                        encoder=o.curve.desc,
                    )
                records.append(row)
    write(OUT / "details" / "gd_days.csv", records)
    summary = []
    for k in (36, 48, 60):
        sub = [r for r in records if r["budget"] == k and r["ok"]]
        ours = {r["day"]: r["se"] for r in sub if r["method"] == "EventSample"}
        for name in sorted(groups):
            cases = [r for r in sub if r["method"] == name and r["day"] in ours]
            n = len(cases)
            s = sum(r["se"] for r in cases)
            q = sum(ours[r["day"]] for r in cases)
            row = dict(
                budget=k,
                method=name,
                days=120,
                ours_valid=len(ours),
                paired=n,
                base_rmse=round((s / n / 24) ** 0.5, 4) if n else "",
                ours_rmse=round((q / n / 24) ** 0.5, 4) if n else "",
                lower_pct=round(100 * (1 - (q / s) ** 0.5), 3) if s else "",
                better=sum(r["se"] > ours[r["day"]] + 1e-8 for r in cases),
                errors=sum(r["bad"] for r in cases),
            )
            summary.append(row)
            if k == 48:
                print(*row.values())
    write(OUT / "summary" / "gd_summary.csv", summary)


if __name__ == "__main__":
    main()
