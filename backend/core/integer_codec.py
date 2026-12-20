"""Integer measurements: put a quantization cell boundary at a declared cutoff.
The raw-value predicate is exact for that cutoff. Rolling means are checked separately.
"""

import struct

import numpy as np

HEADER = struct.Struct("<BBi")
BLOCK = 32
STEPS = tuple(range(1, 33)) + (36, 40, 48, 56, 64, 80, 96, 128, 160, 192, 224, 255)


def origin(plan, anchor, step):
    if not anchor:
        return -(step // 2)
    r = plan.rules[anchor - 1]
    return r.limit + int(r.op in (">", "<="))


def rice_codes(plan, x):
    if not np.array_equal(x, x.astype(np.int64)):
        return
    seen = set()
    cases = []
    for anchor in range(len(plan.rules) + 1):
        for step in STEPS:
            offset = origin(plan, anchor, step)
            key = (offset % step, step)
            if key in seen:
                continue
            seen.add(key)
            cases.append((anchor, step, offset))
    a = np.array(cases, dtype=np.int64)
    v = (x.astype(np.int64) - a[:, 2, None]) // a[:, 1, None]
    z = a[:, 2, None] + v * a[:, 1, None] + (a[:, 1, None] - 1) * 0.5
    delta = np.diff(v, axis=1, prepend=v[:, :1])
    symbols = (delta << 1) ^ (delta >> 63)
    padded = np.pad(symbols, [(0, 0), (0, (-plan.n) % BLOCK)])
    blocks = padded.reshape(len(a), -1, BLOCK)
    lens = np.full(blocks.shape[1], BLOCK)
    lens[-1] -= padded.shape[1] - plan.n
    # k is chosen separately in each block. Include 4 bits to signal k.
    costs = np.stack([(blocks >> k).sum(axis=2) + (k + 1) * lens + 4 for k in range(16)])
    ks = costs.argmin(axis=0)
    minimum = costs.min(axis=0).sum(axis=1)
    for i, (anchor, step, offset) in enumerate(cases):
        bits = []
        for j, scale in enumerate(ks[i]):
            k = int(scale)
            bits.append(format(k, "04b"))
            mask = (1 << k) - 1
            for value in blocks[i, j, : lens[j]].tolist():
                bits.append("0" * (value >> k) + "1")
                if k:
                    bits.append(format(value & mask, f"0{k}b"))
        binary = "".join(bits)
        assert len(binary) == minimum[i]
        binary += "0" * ((-len(binary)) % 8)
        payload = HEADER.pack(anchor, step, int(v[i, 0])) + int(binary, 2).to_bytes(
            len(binary) // 8, "big"
        )
        yield anchor, step, payload, z[i]


def restore(plan, b):
    anchor, step, base = HEADER.unpack_from(b)
    if anchor > len(plan.rules) or step == 0:
        raise ValueError("bad quantizer")
    stream = "".join(format(c, "08b") for c in b[HEADER.size :])
    p = 0
    v = np.empty(plan.n, np.int64)
    for i in range(plan.n):
        if i % BLOCK == 0:
            k = int(stream[p : p + 4], 2)
            p += 4
        end = stream.index("1", p)
        q = end - p
        p = end + 1
        low = int(stream[p : p + k], 2) if k else 0
        p += k
        code = (q << k) + low
        base += (code >> 1) ^ -(code & 1)
        v[i] = base
    if not 0 <= len(stream) - p < 8 or "1" in stream[p:]:
        raise ValueError("bad padding")
    return origin(plan, anchor, step) + v * step + (step - 1) * 0.5
