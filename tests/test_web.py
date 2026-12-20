import base64
import csv
import unittest
from io import BytesIO

from openpyxl import load_workbook

from backend import service as s
from backend.paths import POLICIES


class WebTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sample = s.import_data("rooms.csv", s.SAMPLE.read_bytes())
        cls.day = "2024-07-11"
        cls.rooms = cls.sample["data"][cls.day]
        cls.policy = (POLICIES / "pooled.es").read_text(encoding="utf8")

    def test_rows(self):
        self.assertEqual(self.sample["step"], 5)
        self.assertEqual(sum(map(len, self.sample["data"].values())), 622)
        book = s.import_data("test.xlsx", s.template())
        self.assertEqual(book["data"][self.day], self.rooms)
        with self.assertRaises(ValueError):
            s.import_data("bad.csv", b"hall,date,time,value\nA,2025-01-01,00:00,12\n")
        missing = ["hall,date,time,value", "A,2026-01-01,00:00,13", "A,2026-01-01,00:00,16"]
        with self.assertRaisesRegex(ValueError, "重复"):
            s.import_data("invalid.csv", "\n".join(missing).encode())
        text = "测点,日期,时间,数值\n" + "\n".join(
            f"甲,2026-01-03,{h:02}:00,{h}" for h in range(24)
        )
        self.assertEqual(s.import_data("test.csv", text.encode("gb18030"))["step"], 60)

    def test_interface(self):
        result = s.run_job(dict(day=self.day, source=self.policy, rooms=self.rooms))
        self.assertEqual([o["bytes"] for o in result["stats"]], [147, 150, 133])
        b = result["stats"][1]
        self.assertEqual([b[k][1][134] for k in ("truth", "curve", "answer")], [1, 0, 1])
        self.assertEqual(base64.b64decode(result["sqlite"])[:16], b"SQLite format 3\x00")
        csvrows = list(
            csv.DictReader(base64.b64decode(result["csv"]).decode("utf-8-sig").splitlines())
        )
        self.assertEqual(len(csvrows), 864)
        self.assertEqual(csvrows[288 + 134]["answer_quarter"], "1")
        book = load_workbook(BytesIO(base64.b64decode(result["xlsx"])), read_only=True)
        self.assertEqual(book.active.max_row, 865)
        book.close()

    def test_reject(self):
        with self.assertRaisesRegex(ValueError, "预算过低"):
            s.run_job(
                dict(
                    day=self.day,
                    source=self.policy.replace("432 bytes", "2 bytes"),
                    rooms={"A": self.rooms["A"]},
                )
            )
        with self.assertRaisesRegex(ValueError, "整数倍"):
            s.parse_spec(self.policy.replace("15m", "13m"))


if __name__ == "__main__":
    unittest.main()
