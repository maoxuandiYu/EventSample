"""Paired, per-day codec comparisons. Use python -m experiments.classroom."""

from dataclasses import replace
from multiprocessing import Pool
from time import perf_counter

import numpy as np

from backend.core.archive import decode, economical, plan_offers, select
from backend.core.language import compile_policy
from backend.native import AlertSafe
from backend.paths import POLICIES
from experiments.common import BUDGETS, OUT, independent, load, write

PLAN = compile_policy((POLICIES / "classroom.es").read_text(encoding="utf8"))
BACKEND = None


def run_case(row):
    global BACKEND
    if BACKEND is None:
        BACKEND = AlertSafe()
    hall, day, x = row
    original = independent(x)
    assert np.array_equal(original, PLAN.labels(x))
    t = perf_counter()
    methods = plan_offers(PLAN, x, BACKEND)
    ms = round((perf_counter() - t) * 1000, 2)
    rows = []
    for budget in BUDGETS:
        spec = replace(PLAN, budget=budget)
        for key, group in methods.items():
            offer = select(group, budget)
            item = dict(
                hall=hall,
                day=day,
                active=int(original.any()),
                budget=budget,
                method=key,
                min_found=min(group),
                feasible=int(offer is not None),
                used="",
                curve_bytes="",
                tag_bytes="",
                curve_errors="",
                replay_errors="",
                se="",
                rmse="",
                peak="",
                quarter="",
                hourly="",
                encoder="",
                search_ms=ms,
            )
            if offer is not None:
                raw = offer.dump(spec)
                v, flags = decode(spec, raw, BACKEND)
                assert np.array_equal(offer.curve.z, v) and len(raw) <= budget
                bad = int((flags != original).sum())
                assert bad == 0
                a, b, c = offer.route()
                item.update(
                    used=len(raw),
                    curve_bytes=len(offer.curve.blob),
                    tag_bytes=sum(len(b) for m, b in offer.fields),
                    curve_errors=offer.curve.before,
                    replay_errors=bad,
                    se=offer.curve.se,
                    rmse=(offer.curve.se / len(v)) ** 0.5,
                    peak=a,
                    quarter=b,
                    hourly=c,
                    encoder=offer.curve.desc,
                )
            rows.append(item)
    quality = []
    for tolerance in (1, 2, 5, 10):
        for method, group in methods.items():
            o = economical(group, len(x), tolerance)
            entry = dict(
                hall=hall,
                day=day,
                method=method,
                tolerance=tolerance,
                feasible=int(bool(o)),
                bytes="",
                se="",
                bad="",
                encoder="",
            )
            if o:
                v, tags = decode(PLAN, o.dump(PLAN), BACKEND)
                assert np.array_equal(original, tags) and np.array_equal(v, o.curve.z)
                assert ((x - v) ** 2).sum() <= len(v) * tolerance**2
                entry.update(
                    bytes=o.size,
                    se=o.curve.se,
                    bad=int((tags != original).sum()),
                    encoder=o.curve.desc,
                )
            quality.append(entry)
    return rows, quality


def summarize(rows):
    out = []
    for budget in BUDGETS:
        sub = [r for r in rows if r["budget"] == budget]
        targets = {
            (r["hall"], r["day"]): r for r in sub if r["method"] == "EventSample" and r["feasible"]
        }
        for method in sorted(set(r["method"] for r in sub)):
            every = [r for r in sub if r["method"] == method]
            good = [r for r in every if r["feasible"] and (r["hall"], r["day"]) in targets]
            ours = [targets[(r["hall"], r["day"])] for r in good]
            s = sum(r["se"] for r in good)
            o = sum(r["se"] for r in ours)
            wins = sum(r["se"] > v["se"] + 1e-10 for r, v in zip(good, ours))
            losses = sum(r["se"] < v["se"] - 1e-10 for r, v in zip(good, ours))
            res = dict(
                budget=budget,
                method=method,
                days=len(every),
                feasible=sum(r["feasible"] for r in every),
                matched=len(good),
                base_rmse=round((s / (len(good) * 288)) ** 0.5, 5) if good else "",
                ours_rmse=round((o / (len(good) * 288)) ** 0.5, 5) if good else "",
                reduction_pct=round(100 * (1 - (o / s) ** 0.5), 3) if s else "",
                better_days=wins,
                ties=len(good) - wins - losses,
                worse_days=losses,
                error_flags=sum(r["replay_errors"] for r in good),
                patch_days=sum("patch" in (r["peak"], r["quarter"], r["hourly"]) for r in good),
                standalone_days=sum("tag" in (r["peak"], r["quarter"], r["hourly"]) for r in good),
            )
            out.append(res)
            print(*res.values())
    write(OUT / "summary" / "paired.csv", out)


def main():
    if not __debug__:
        raise RuntimeError("Verification requires Python without -O")
    cases = list(load())
    assert len(cases) == 622
    t = perf_counter()
    with Pool(4) as pool:
        runs = list(pool.imap(run_case, cases, chunksize=4))
    rows = [r for part, q in runs for r in part]
    write(OUT / "details" / "all.csv", rows)
    summarize(rows)
    quality = [r for part, q in runs for r in q]
    write(OUT / "details" / "quality.csv", quality)
    stats = []
    for j in (1, 2, 5, 10):
        qs = [r for r in quality if r["tolerance"] == j]
        ours = {
            (r["hall"], r["day"]): r["bytes"]
            for r in qs
            if r["method"] == "EventSample" and r["feasible"]
        }
        for name in sorted(set(r["method"] for r in qs)):
            sub = [
                r
                for r in qs
                if r["method"] == name and r["feasible"] and (r["hall"], r["day"]) in ours
            ]
            b = sum(r["bytes"] for r in sub)
            a = sum(ours[r["hall"], r["day"]] for r in sub)
            stats.append(
                dict(
                    tolerance=j,
                    method=name,
                    days=len(qs) // len(set(r["method"] for r in qs)),
                    paired=len(sub),
                    base_bytes=b,
                    our_bytes=a,
                    lower_pct=round(100 * (1 - a / b), 3) if b else "",
                    better=sum(r["bytes"] > ours[r["hall"], r["day"]] for r in sub),
                    errors=sum(r["bad"] for r in sub),
                )
            )
    write(OUT / "summary" / "quality_summary.csv", stats)
    print("elapsed seconds", perf_counter() - t)


if __name__ == "__main__":
    main()
