"""Real coded packets. A block belongs to one entity-day and one DSL policy."""

from dataclasses import dataclass

import numpy as np
import zfpy

from backend.core.integer_codec import restore, rice_codes

LIMITS = (
    0.0,
    0.125,
    0.25,
    0.5,
    0.75,
    1.0,
    1.5,
    2.0,
    2.5,
    3.0,
    3.5,
    4.0,
    5.0,
    6.0,
    7.0,
    8.0,
    10.0,
    12.0,
    14.0,
    16.0,
    24.0,
    32.0,
    48.0,
    64.0,
    96.0,
    128.0,
    192.0,
    256.0,
    512.0,
    float("inf"),
)
SLACKS = (1.0, 2.0, 4.0, 8.0)
BUCKETS = ("curve", "tag", "patch")


def packed(flags):
    """Cheapest of constants, packed bits, delta runs and sparse true or false positions."""
    n = len(flags)
    if not flags.any():
        return 1, b""
    if flags.all():
        return 2, b""
    best = (3, np.packbits(flags, bitorder="little").tobytes())

    def add(k, ix):
        nonlocal best
        if len(ix) >= len(best[1]):
            return
        ds = np.diff(ix, prepend=0)
        if np.max(ds, initial=0) < 255:
            b = ds.astype(np.uint8).tobytes()
        else:
            b = bytes(j for v in ds for j in ([255, v - 255] if v >= 255 else [v]))
        if len(b) < len(best[1]):
            best = k, b

    add(4 + int(flags[0]), 1 + np.flatnonzero(flags[1:] != flags[:-1]))
    count = int(flags.sum())
    if min(count, n - count) < len(best[1]):
        add(6, np.flatnonzero(flags)) if count <= n // 2 else add(7, np.flatnonzero(~flags))
    return best


def unpacked(mode, b, n):
    if mode in (1, 2):
        return np.full(n, mode == 2, bool)
    if mode == 3:
        return np.unpackbits(np.frombuffer(b, np.uint8), bitorder="little")[:n].astype(bool)
    if mode not in (4, 5, 6, 7):
        raise ValueError("unknown bitmap mode")
    it = iter(b)
    idx = np.cumsum([255 + next(it) if v == 255 else v for v in it], dtype=int)
    x = np.full(n, mode in (5, 7), bool)
    if mode in (4, 5):
        for j in idx:
            x[j:] ^= True
    else:
        x[idx] ^= True
    return x


@dataclass
class Candidate:
    codec: int
    desc: str
    blob: bytes
    z: np.ndarray
    mask: int
    se: float = 0.0
    before: int = 0


def candidates(plan, x, backend):
    """Every comparison sees the same candidate bank. Masks select native constraints."""
    for mask in range(1 << len(plan.rules)):
        protect = [r for i, r in enumerate(plan.rules) if mask >> i & 1]
        for slack in SLACKS if mask else (1.0,):
            seen = set()
            for cap in LIMITS:
                data, z = backend.encode(x, plan.step, protect, cap, slack)
                if data in seen:
                    continue
                seen.add(data)
                yield Candidate(0, f"AlertSafe/{mask}/{cap:g}/{slack:g}", data, z, mask)
    # ZFP: test both fixed rates and fixed absolute tolerances. Count its complete streams.
    for mode, values in (("rate", np.arange(3, 12.25, 0.25)), ("tolerance", LIMITS[:-1])):
        for v in values:
            for fmt in (np.float32, np.float64):
                stream = zfpy.compress_numpy(x.astype(fmt), **{mode: float(v)})
                z = zfpy.decompress_numpy(stream).astype(np.float64)
                yield Candidate(1, f"ZFP/{mode}/{v:g}/{fmt.__name__}", stream, z, -1)
    for anchor, step, data, z in rice_codes(plan, x):
        yield Candidate(2, f"Rice/anchor{anchor}/step{step}", data, z, -3 if anchor else -2)


@dataclass
class Offer:
    curve: Candidate
    fields: tuple
    size: int

    def route(self):
        return tuple(BUCKETS[0 if not m else 2 if m > 8 else 1] for m, b in self.fields)

    def dump(self, plan):
        # The policy and series/day key live in the database, outside each payload.
        # Gauge streams of the pinned codec start with 00 or 80 for this grid.
        if self.curve.codec == 0 and self.curve.blob[0] not in (0, 128):
            raise ValueError("unexpected AlertSafe gauge prefix")
        mask = sum((1 << i) for i, (m, b) in enumerate(self.fields) if m)
        head = bytearray()
        if mask or self.curve.codec:
            head.append(0x40 | (self.curve.codec << 4) | mask)
            for m, b in self.fields:
                if not m:
                    continue
                head.append((m << 4) | min(len(b), 15))
                if len(b) >= 15:
                    head.append(len(b))
                head.extend(b)
        result = bytes(head) + self.curve.blob
        assert len(result) == self.size
        return result


def split_record(plan, data):
    """The label prefix is readable without invoking a numeric decoder."""
    if not data:
        raise ValueError("empty stream")
    pos = 0
    codec = mask = 0
    if data[0] not in (0, 128):
        if not 64 <= data[0] <= 111:
            raise ValueError("invalid stream prefix")
        mask = data[0] & 15
        codec = (data[0] >> 4) - 4
        if mask >> len(plan.rules):
            raise ValueError("unknown tag")
        pos = 1
    side = {}
    for i in range(len(plan.rules)):
        if not mask >> i & 1:
            continue
        mode, k = data[pos] >> 4, data[pos] & 15
        pos += 1
        if k == 15:
            k = data[pos]
            pos += 1
        side[i] = (mode, unpacked(mode & 7, data[pos : pos + k], plan.n))
        pos += k
    curve = data[pos:]
    if not curve:
        raise ValueError("missing curve")
    return codec, curve, side


def independent_label(plan, data, name):
    i = next((i for i, r in enumerate(plan.rules) if r.name == name), None)
    if i is None:
        raise KeyError(name)
    _, _, side = split_record(plan, data)
    if i not in side or side[i][0] > 8:
        raise ValueError("this rule needs the curve to reconstruct its decisions")
    return side[i][1]


def decode(plan, data, backend):
    """Use only encoded bytes and the shared policy. Accept trusted, locally built records."""
    codec, curve, side = split_record(plan, data)
    if codec == 0:
        v = backend.decode(curve, plan.n)
    elif codec == 1:
        v = zfpy.decompress_numpy(curve)
    else:
        v = restore(plan, curve)
    flags = plan.labels(v)
    for i, (mode, row) in side.items():
        if mode > 8:
            flags[i] ^= row
        else:
            flags[i] = row
    return v, flags


def plan_offers(plan, x, backend):
    """Return best offers per strategy and size, before applying any byte ceiling."""
    x = np.array(x, np.float64)
    if x.shape != (plan.n,) or not np.isfinite(x).all() or abs(x).max() > 1000000:
        raise ValueError("expected complete bounded day")
    truth = plan.labels(x)
    direct = tuple(packed(f) for f in truth)
    full = (1 << len(plan.rules)) - 1
    bank = list(candidates(plan, x, backend))
    values = np.stack([c.z for c in bank])
    errors = plan.labels(values) != truth
    counts = errors.sum(axis=2)
    losses = ((values - x) ** 2).sum(axis=1)
    methods = {}
    cache = {}
    zero = (0, b"")

    def put(name, c, fields):
        extra = sum(1 + len(b) + int(len(b) >= 15) for m, b in fields if m)
        size = len(c.blob) + extra + int(c.codec != 0 or extra != 0)
        d = methods.setdefault(name, {})
        if size not in d or c.se < d[size].curve.se:
            d[size] = Offer(c, tuple(fields), size)

    for c, err, number, se in zip(bank, errors, counts, losses):
        c.se = float(se)
        c.before = int(number.sum())
        if c.mask == full and not c.before:
            put("AlertSafe", c, [zero] * len(direct))
        if c.mask == -1:
            put("ZFP_tags", c, direct)
        if c.mask == 0:
            put("AlertSafe_free_tags", c, direct)
        if c.mask == -2:
            put("uniform_Rice_tags", c, direct)
        if not c.before:
            put("best_curve", c, [zero] * len(direct))
        put("best_tags", c, direct)
        simple, smart = [], []
        for r, d, bad, diff in zip(plan.rules, direct, number, err):
            if r.via in ("curve", "both") and bad:
                break
            if r.via in ("tag", "both"):
                simple.append(d)
                smart.append(d)
            elif not bad:
                simple.append(zero)
                smart.append(zero)
            else:
                simple.append(d)
                if len(d[1]) <= 1:
                    smart.append(d)
                else:
                    token = diff.tobytes()
                    if token not in cache:
                        cache[token] = packed(diff)
                    kind, b = cache[token]
                    smart.append((kind + 8, b) if len(b) < len(d[1]) else d)
        else:
            put("no_patch", c, simple)
            if c.mask != -3:
                put("no_alignment", c, smart)
            if c.codec != 2:
                put("no_Rice", c, smart)
            put("EventSample", c, smart)
    return methods


def select(offers, budget):
    return min(
        (item for size, item in offers.items() if size <= budget),
        key=lambda o: (o.curve.se, o.size),
        default=None,
    )


def economical(offers, n, tolerance):
    return min(
        (o for o in offers.values() if o.curve.se <= n * tolerance * tolerance),
        key=lambda o: (o.size, o.curve.se),
        default=None,
    )
