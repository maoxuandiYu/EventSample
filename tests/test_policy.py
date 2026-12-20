import itertools
import unittest

import numpy as np

from backend.core.archive import (
    Candidate,
    Offer,
    decode,
    economical,
    independent_label,
    packed,
    plan_offers,
    select,
    unpacked,
)
from backend.core.integer_codec import restore, rice_codes
from backend.core.language import compile_policy
from backend.core.pooling import allocate
from backend.native import AlertSafe
from backend.paths import POLICIES

SOURCE = (POLICIES / "classroom.es").read_text(encoding="utf8")


class PolicyTests(unittest.TestCase):
    def test_syntax(self):
        for invalid in ("mean(13m)", "median(15m)", "mean(0m)"):
            with self.assertRaises(ValueError):
                compile_policy(SOURCE.replace("mean(15m)", invalid))
        for invalid in (
            SOURCE.replace("quarter", "peak"),
            SOURCE.replace("via auto", "via unknown"),
            SOURCE.replace("144", "0"),
            SOURCE + " trailing",
            SOURCE[:-4],
        ):
            with self.assertRaises(ValueError):
                compile_policy(invalid)

    def test_truth(self):
        p = compile_policy(SOURCE)
        x = np.full(288, 1000)
        x[:4] = [1000, 1001, 999, 1002]
        self.assertEqual(p.labels(x)[1, :4].tolist(), [False, True, False, True])
        self.assertFalse(p.labels(x)[0, 0])
        self.assertTrue(compile_policy(SOURCE.replace(" > ", " >= ")).labels(x)[0, 0])

    def test_tags(self):
        rng = np.random.default_rng(41)
        for n in (24, 96, 288):
            for prob in (0, 0.005, 0.1, 0.5, 0.95, 1):
                for _ in range(30):
                    a = rng.random(n) < prob
                    m, b = packed(a)
                    np.testing.assert_array_equal(unpacked(m, b, n), a)
            a = np.zeros(n, bool)
            a[-1] = True
            np.testing.assert_array_equal(unpacked(*packed(a), n), a)

    def test_round_trip(self):
        p = compile_policy(SOURCE)
        a = AlertSafe()
        x = np.round(1000 + 44 * np.sin(np.arange(288) / 8))
        methods = plan_offers(p, x, a)
        for m, offers in methods.items():
            for o in offers.values():
                data = o.dump(p)
                y, labels = decode(p, data, a)
                np.testing.assert_array_equal(labels, p.labels(x))
                np.testing.assert_array_equal(y, o.curve.z)
        self.assertIsNone(select(methods["EventSample"], 1))

    def test_independent_and_curve(self):
        a = AlertSafe()
        p = compile_policy(SOURCE.replace("via auto", "via both"))
        x = np.arange(288) + 897
        o = select(plan_offers(p, x, a)["EventSample"], 4000)
        self.assertEqual(o.route(), ("tag",) * 3)
        self.assertEqual(o.curve.before, 0)
        np.testing.assert_array_equal(independent_label(p, o.dump(p), "quarter"), p.labels(x)[1])
        y, flags = decode(p, o.dump(p), a)
        np.testing.assert_array_equal(flags, p.labels(x))

    def test_pooling(self):
        rng = np.random.default_rng(19)
        for count in range(1, 5):
            groups = [
                {
                    b: Offer(Candidate(0, "", b"", None, 0, float(rng.integers(100))), (), b)
                    for b in (2, 4, 7, 8, 10)
                }
                for i in range(count)
            ]
            for cap in range(3, 31):
                brute = min(
                    (
                        sum(o.curve.se for o in choice)
                        for choice in itertools.product(*[g.values() for g in groups])
                        if sum(o.size for o in choice) <= cap
                    ),
                    default=None,
                )
                result = allocate(groups, cap)
                self.assertEqual(brute, None if result is None else sum(o.curve.se for o in result))

    def test_cutoff_and_integer_round_trip(self):
        for op in ("<", ">", ">=", "<="):
            p = compile_policy(SOURCE.replace(" > ", f" {op} "))
            x = np.tile([999, 1000, 1001, 1002, 1200, -200], 48)
            count = 0
            for anchor, k, payload, y in rice_codes(p, x):
                np.testing.assert_array_equal(y, restore(p, payload))
                if anchor:
                    np.testing.assert_array_equal(p.labels(x)[0], p.labels(y)[0])
                    count += 1
            self.assertGreater(count, 0)

    def test_economical(self):
        src = SOURCE.replace("budget 144 bytes", "quality rmse <= 2").replace(
            "minimize rmse", "minimize bytes"
        )
        p = compile_policy(src)
        self.assertEqual(p.tolerance, 2)
        x = np.arange(288, dtype=float) + 720
        bank = plan_offers(p, x, AlertSafe())["EventSample"]
        o = economical(bank, p.n, p.tolerance)
        self.assertEqual(o.size, min(k for k, v in bank.items() if v.curve.se <= 288 * 4))
        with self.assertRaises(ValueError):
            compile_policy(src.replace("minimize bytes", "minimize rmse"))


if __name__ == "__main__":
    unittest.main()
