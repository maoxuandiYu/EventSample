"""Plan, validate and persist a single day for both CLI and web clients."""

import sqlite3

import numpy as np

from backend.core.archive import decode, economical, plan_offers, select
from backend.core.pooling import allocate


def columns(plan):
    return [f"{i//60:02d}:{i%60:02d}" for i in range(0, 1440, plan.step)]


def plan_blocks(plan, rooms, day, backend):
    choices = [plan_offers(plan, x, backend).get("EventSample", {}) for x in rooms.values()]
    if not all(choices):
        raise ValueError("no valid candidates under this policy")
    if plan.tolerance is not None:
        result = [economical(g, plan.n, plan.tolerance) for g in choices]
        if not all(result):
            raise ValueError("RMSE limit not achieved. No record saved.")
    else:
        result = (
            allocate(choices, plan.budget)
            if plan.shared
            else [select(g, plan.budget) for g in choices]
        )
    if not result or not all(result):
        least = (sum if plan.shared else max)(min(g) for g in choices)
        raise ValueError(
            f"budget {plan.budget} B not reached. Best size found {least} B. No record saved."
        )
    total = 0
    blocks = []
    for (room, x), o in zip(rooms.items(), result):
        packet = o.dump(plan)
        v, flags = decode(plan, packet, backend)
        if not np.array_equal(flags, plan.labels(x)) or not np.array_equal(v, o.curve.z):
            raise RuntimeError("read-back verification failed")
        total += len(packet)
        blocks.append((room, day, packet))
    if total > (1 if plan.shared else len(rooms)) * plan.budget:
        raise RuntimeError("payload over budget")
    return blocks, result


def store_archive(source, blocks, dest):
    if dest.exists():
        raise FileExistsError("choose a new SQLite file")
    dest.parent.mkdir(exist_ok=True, parents=True)
    dest.touch(exist_ok=False)
    db = sqlite3.connect(dest)
    try:
        with db:
            db.execute("create table policy(source text not null)")
            db.execute("insert into policy values (?)", (source,))
            db.execute(
                "create table history(hall text,day text,packet blob not null,primary key(hall,day))"
            )
            db.executemany("insert into history values (?,?,?)", blocks)
    finally:
        db.close()
