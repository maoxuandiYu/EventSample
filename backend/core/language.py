"""Parse a retention policy and compile its rolling comparisons into predicates."""

import operator
import re
from dataclasses import dataclass

import numpy as np

OPS = {">": operator.gt, ">=": operator.ge, "<": operator.lt, "<=": operator.le}
NAME = r"[a-zA-Z_]\w*"


@dataclass(frozen=True)
class Rule:
    name: str
    width: int
    op: str
    limit: int
    via: str


@dataclass(frozen=True)
class Plan:
    name: str
    step: int
    budget: int
    rules: tuple[Rule, ...]
    shared: bool = False
    tolerance: float | None = None

    @property
    def n(self):
        return 1440 // self.step

    def labels(self, values):
        x = np.asarray(values, np.float64)
        if x.shape[-1] != self.n or not np.isfinite(x).all():
            raise ValueError("one complete day of finite readings required")
        result = []
        for r in self.rules:
            a = x
            if r.width > 1:
                # Sum each trailing window directly. Never span two archive days.
                pad = [(0, 0)] * (x.ndim - 1) + [(r.width - 1, 0)]
                a = np.lib.stride_tricks.sliding_window_view(np.pad(x, pad), r.width, axis=-1)
                a = a.sum(axis=-1) / np.minimum(np.arange(1, self.n + 1), r.width)
            result.append(OPS[r.op](a, r.limit))
        return np.stack(result, axis=-2)


def compile_policy(source):
    lines = [(i, s.partition("#")[0].strip()) for i, s in enumerate(source.splitlines(), 1)]
    lines = [(i, s) for i, s in lines if s]

    def take(pattern, expected):
        if not lines:
            raise ValueError(f"missing {expected}")
        i, line = lines.pop(0)
        m = re.fullmatch(pattern, line)
        if not m:
            raise ValueError(f"line {i}: expected {expected}, got {line!r}")
        return m

    name = take(rf"archive\s+({NAME})", "archive NAME")[1]
    step = int(take(r"grid\s+([0-9]+)m", "grid Nm")[1])
    if step not in (5, 10, 15, 30, 60):
        raise ValueError("grid must be 5, 10, 15, 30 or 60 minutes")
    take(r"scope\s+day\s+partial", "scope day partial")
    shared = False
    tolerance = None
    if lines and lines[0][1].startswith("quality"):
        target = take(r"quality\s+rmse\s+<=\s+(\d+(?:\.\d+)?)", "quality rmse <= NUMBER")
        tolerance = float(target[1])
        if not np.isfinite(tolerance):
            raise ValueError("finite tolerance required")
        budget = 65535
    else:
        target = take(r"budget\s+(\d+)\s+bytes(\s+shared)?", "budget N bytes [shared]")
        budget = int(target[1])
        shared = bool(target[2])
    if not (1 <= budget <= 65535):
        raise ValueError("budget outside 1 to 65535 bytes")
    rules = []
    while lines and lines[0][1].startswith("keep"):
        idx = lines[0][0]
        r = take(
            rf"keep\s+({NAME})\s+when\s+(value|mean\((\d+)m\))\s+(>=|<=|>|<)\s+(-?\d+)\s+via\s+(curve|tag|auto|both)",
            "keep NAME when value/mean(Nm) OP INTEGER via curve/tag/auto/both",
        )
        duration = int(r[3]) if r[3] else step
        if not (step <= duration <= 1440) or duration % step:
            raise ValueError(
                f"line {idx}: window must be a positive multiple of the grid within a day"
            )
        if r[1] in {v.name for v in rules} or not -1000000 <= int(r[5]) <= 1000000:
            raise ValueError(f"line {idx}: duplicate rule or limit outside ±1000000")
        rules.append(Rule(r[1], duration // step, r[4], int(r[5]), r[6]))
    if not 1 <= len(rules) <= 4:
        raise ValueError("this planner supports 1 to 4 rules")
    goal = "rmse" if tolerance is None else "bytes"
    take(r"minimize\s+" + goal, "minimize " + goal)
    take("end", "end")
    if lines:
        raise ValueError(f"unexpected line {lines[0][0]}")
    return Plan(name, step, budget, tuple(rules), shared, tolerance)
