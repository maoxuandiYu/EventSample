"""Verify demo SQLite packets, including an independent SQL 15/60-minute oracle."""

import csv
import sqlite3
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from backend.cli import pack, replay
from backend.core.archive import decode, independent_label
from backend.core.language import compile_policy
from backend.native import AlertSafe
from backend.paths import CLASSROOM, POLICIES, ROOT
from experiments.common import load

OUTPUTS = ROOT / "examples" / "outputs"
DAY = "2024-07-11"


def check(folder):
    oracle = sqlite3.connect(":memory:")
    oracle.execute("create table obs(room text, t integer, x integer)")
    for room, d, x in load():
        if d == DAY:
            oracle.executemany(
                "insert into obs values (?,?,?)", [(room, i, int(v)) for i, v in enumerate(x)]
            )
    want = oracle.execute("""select room,t,x>1000,
      avg(x) over (partition by room order by t rows between 2 preceding and current row)>1000,
      avg(x) over (partition by room order by t rows between 11 preceding and current row)>1000
      from obs order by room,t""").fetchall()
    oracle.close()
    assert len(want) == 864
    original = np.array([r[2:] for r in want]).reshape(3, 288, 3)
    backend = AlertSafe()
    for key in ("campus", "quarter_curve", "mixed", "quality"):
        fn = folder / (key + ".sqlite")
        actual = folder / (key + ".csv")
        spec = POLICIES / (("pooled" if key == "campus" else key) + ".es")
        with redirect_stdout(StringIO()):
            pack(spec, CLASSROOM, DAY, fn)
            replay(fn, actual)
        expected = OUTPUTS / (key + ".csv")
        assert actual.read_text(encoding="utf-8-sig") == expected.read_text(
            encoding="utf-8-sig"
        ), key
        db = sqlite3.connect(fn.as_uri() + "?mode=ro", uri=True)
        p = compile_policy(db.execute("select source from policy").fetchone()[0])
        blocks = db.execute("select hall,day,packet from history order by hall").fetchall()
        db.close()
        assert [r[0] for r in blocks] == list("ABC")
        with actual.open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        assert len(rows) == 864
        for i, (room, date, packet) in enumerate(blocks):
            assert date == DAY
            curve, flags = decode(p, packet, backend)
            np.testing.assert_array_equal(original[i], flags.T)
            if key == "campus" and room == "B":
                np.testing.assert_array_equal(
                    independent_label(p, packet, "quarter"), original[i, :, 1]
                )
            for j, r in enumerate(rows[i * 288 : (i + 1) * 288]):
                assert r["hall"] == room and r["date"] == date and float(r["restored"]) == curve[j]
                assert all(
                    int(r["answer_" + rule.name]) == flags[k, j] for k, rule in enumerate(p.rules)
                )
                if key == "quarter_curve":
                    assert r["curve_quarter"] == r["answer_quarter"]


class SampleTest(unittest.TestCase):
    def test_regenerate_sqlite_and_csv(self):
        with TemporaryDirectory() as temp:
            check(Path(temp))
