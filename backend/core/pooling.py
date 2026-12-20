"""One option per series. Optimal over the finite encoded candidate list."""

import numpy as np


def efficient(options):
    best = float("inf")
    for k, item in sorted(options.items()):
        if item.curve.se < best:
            yield k, item
            best = item.curve.se


def allocate(groups, cap):
    """Exact multiple-choice knapsack DP. Uses actual encoded lengths."""
    cost = np.full(cap + 1, np.inf)
    cost[0] = 0
    trace = []
    for options in groups:
        new = np.full_like(cost, np.inf)
        back = np.zeros(cap + 1, np.int32)
        for size, item in efficient(options):
            if size > cap:
                break
            v = cost[: cap + 1 - size] + item.curve.se
            take = v < new[size:]
            new[size:][take] = v[take]
            back[size:][take] = size
        cost = new
        trace.append(back)
    j = int(np.argmin(cost))
    if not np.isfinite(cost[j]):
        return None
    chosen = []
    for table, back in zip(reversed(groups), reversed(trace)):
        k = int(back[j])
        assert k > 0
        chosen.append(table[k])
        j -= k
    assert j == 0
    return chosen[::-1]
