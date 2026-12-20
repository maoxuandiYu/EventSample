"""Equal and pooled budget controls for all dates with complete readings in A, B and C."""

from collections import defaultdict
from dataclasses import replace
from multiprocessing import Pool
from time import perf_counter

import numpy as np

from backend.core.archive import decode, plan_offers, select
from backend.core.language import compile_policy
from backend.core.pooling import allocate
from backend.native import AlertSafe
from backend.paths import POLICIES
from experiments.common import BUDGETS, OUT, independent, load, write

POLICY = compile_policy((POLICIES / "pooled.es").read_text(encoding="utf8"))


def grouped():
    days = defaultdict(dict)
    for room, date, x in load():
        days[date][room] = x
    return {d: r for d, r in sorted(days.items()) if sorted(r) == list("ABC")}


def compare(inputs):
    d, rooms = inputs
    backend = AlertSafe()
    series = [rooms[k] for k in "ABC"]
    original = [independent(x) for x in series]
    banks = [plan_offers(POLICY, x, backend) for x in series]
    cases = []
    for k in BUDGETS:
        for method in banks[0]:
            choices = [m[method] for m in banks]
            for shared in (False, True):
                plan = replace(POLICY, budget=3 * k if shared else k, shared=shared)
                result = allocate(choices, 3 * k) if shared else [select(tb, k) for tb in choices]
                ok = bool(result and all(result))
                record = dict(
                    day=d,
                    total_cap=3 * k,
                    method=method,
                    shared=int(shared),
                    valid=int(ok),
                    used="",
                    A="",
                    B="",
                    C="",
                    se="",
                    rmse="",
                    bad="",
                    corrected="",
                    tag_count="",
                    patch_count="",
                )
                if ok:
                    err = 0
                    corrected = 0
                    sizes = []
                    route = []
                    for truth, o in zip(original, result):
                        z, flags = decode(plan, o.dump(plan), backend)
                        assert np.array_equal(o.curve.z, z)
                        err += int((truth != flags).sum())
                        corrected += int((truth != plan.labels(z)).sum())
                        sizes.append(o.size)
                        route.extend(o.route())
                    assert err == 0 and sum(sizes) <= 3 * k and (shared or max(sizes) <= k)
                    se = sum(o.curve.se for o in result)
                    record.update(
                        used=sum(sizes),
                        A=sizes[0],
                        B=sizes[1],
                        C=sizes[2],
                        se=se,
                        rmse=(se / 864) ** 0.5,
                        bad=err,
                        corrected=corrected,
                        tag_count=route.count("tag"),
                        patch_count=route.count("patch"),
                    )
                cases.append(record)
    return cases


def summary(data):
    rows = []
    for k in BUDGETS:
        scoped = [r for r in data if r["total_cap"] == k * 3]
        ours = {
            r["day"]: r
            for r in scoped
            if r["method"] == "EventSample" and r["shared"] and r["valid"]
        }
        for method, shared in sorted({(r["method"], r["shared"]) for r in scoped}):
            sample = [r for r in scoped if r["method"] == method and r["shared"] == shared]
            keep = [r for r in sample if r["valid"] and r["day"] in ours]
            xs = [ours[r["day"]] for r in keep]
            loss = sum(r["se"] for r in keep)
            other = sum(r["se"] for r in xs)
            wins = sum(a["se"] > b["se"] + 1e-8 for a, b in zip(keep, xs))
            losses = sum(a["se"] < b["se"] - 1e-8 for a, b in zip(keep, xs))
            row = dict(
                budget=k * 3,
                method=method,
                shared=shared,
                days=len(sample),
                matched=len(keep),
                baseline_rmse=round((loss / (864 * len(keep))) ** 0.5, 5) if keep else "",
                ours_rmse=round((other / (864 * len(keep))) ** 0.5, 5) if keep else "",
                reduction_pct=round((1 - (other / loss) ** 0.5) * 100, 3) if loss else "",
                better=wins,
                tied=len(keep) - wins - losses,
                worse=losses,
                errors=sum(r["bad"] for r in keep),
                curve_errors=sum(r["corrected"] for r in keep),
                tags=sum(r["tag_count"] for r in keep),
                patches=sum(r["patch_count"] for r in keep),
            )
            rows.append(row)
            if k == 144:
                print(*row.values())
    write(OUT / "summary" / "shared_summary.csv", rows)


def main():
    if not __debug__:
        raise RuntimeError("Verification requires Python without -O")
    g = grouped()
    assert len(g) == 75
    t = perf_counter()
    with Pool(4) as pool:
        data = [r for part in pool.imap(compare, g.items()) for r in part]
    write(OUT / "details" / "shared.csv", data)
    summary(data)
    print("elapsed seconds", perf_counter() - t)


if __name__ == "__main__":
    main()
