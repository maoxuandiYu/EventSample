"""Pack one day of local sensor data, then independently replay from SQLite."""

import argparse
import csv
import sqlite3
from datetime import date
from pathlib import Path

import numpy as np

from backend.core.archive import decode
from backend.core.language import compile_policy
from backend.core.storage import columns, plan_blocks, store_archive
from backend.native import AlertSafe


def read_day(plan, path, day):
    rooms = {}
    date.fromisoformat(day)
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = csv.reader(f)
        if next(rows, None) != ["hall", "date", *columns(plan)]:
            raise ValueError("expected hall,date, then one column per grid cell from 00:00")
        for row in rows:
            if len(row) < 2 or row[1] != day:
                continue
            room, _, *values = row
            if not room or room in rooms or len(values) != plan.n:
                raise ValueError(f"empty or duplicate name / incomplete data at {room!r}")
            x = np.array(values, np.float64)
            if (
                not np.isfinite(x).all()
                or (abs(x) > 1000000).any()
                or not np.equal(x, np.rint(x)).all()
            ):
                raise ValueError(f"{room}: expected complete integer readings within ±1000000")
            rooms[room] = x
    if not rooms:
        raise ValueError("no matching day")
    return dict(sorted(rooms.items()))


def pack(spec, path, day, dest):
    source = spec.read_text(encoding="utf-8-sig")
    plan = compile_policy(source)
    backend = AlertSafe()
    rooms = read_day(plan, path, day)
    blocks, offers = plan_blocks(plan, rooms, day, backend)
    for (room, _, packet), o in zip(blocks, offers):
        trace = dict(zip((r.name for r in plan.rules), o.route()))
        print(
            room,
            len(packet),
            "bytes",
            o.curve.desc,
            trace,
            "RMSE",
            round((o.curve.se / plan.n) ** 0.5, 3),
        )
    store_archive(source, blocks, dest)
    print(
        "Verified payload",
        sum(len(b) for _, _, b in blocks),
        "bytes, SQLite file",
        dest.stat().st_size,
        "bytes",
    )


def replay(dbfile, out):
    if not dbfile.is_file():
        raise FileNotFoundError(dbfile)
    con = sqlite3.connect(dbfile.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        plan = compile_policy(con.execute("select source from policy").fetchone()[0])
        entries = con.execute("select hall,day,packet from history order by day,hall").fetchall()
    finally:
        con.close()
    rows = []
    backend = AlertSafe()
    for name, day, packet in entries:
        v, decisions = decode(plan, packet, backend)
        raw_curve = plan.labels(v)
        for i, t in enumerate(columns(plan)):
            rows.append(
                [
                    name,
                    day,
                    t,
                    float(v[i]),
                    *decisions[:, i].astype(int),
                    *raw_curve[:, i].astype(int),
                ]
            )
    with out.open("x", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "hall",
                "date",
                "time",
                "restored",
                *["answer_" + r.name for r in plan.rules],
                *["curve_" + r.name for r in plan.rules],
            ]
        )
        w.writerows(rows)
    print(len(rows), "replayed observations", out)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="op", required=True)
    p = sub.add_parser("pack")
    for arg in ["spec", "input", "day", "output"]:
        p.add_argument(arg, type=str if arg == "day" else Path)
    r = sub.add_parser("replay")
    r.add_argument("database", type=Path)
    r.add_argument("output", type=Path)
    ns = ap.parse_args()
    try:
        if ns.op == "pack":
            pack(ns.spec, ns.input, ns.day, ns.output)
        else:
            replay(ns.database, ns.output)
    except (OSError, ValueError, sqlite3.Error) as exc:
        ap.error(str(exc))


if __name__ == "__main__":
    main()
