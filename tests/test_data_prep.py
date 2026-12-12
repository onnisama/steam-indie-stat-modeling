"""清洗入口的 CSV 表头回归验证。"""
import csv
import importlib.util
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

CODE_DIR = Path(__file__).resolve().parents[1] / "code"
sys.path.insert(0, str(CODE_DIR))
spec = importlib.util.spec_from_file_location("data_prep", CODE_DIR / "01_data_prep.py")
data_prep = importlib.util.module_from_spec(spec)
spec.loader.exec_module(data_prep)


class SourceHeaderTest(unittest.TestCase):
    def test_glued_header_preserves_alignment(self):
        header = ["AppID", "Name", "Release date", "Price", "Discount", "DLC count",
                  "Supported languages", "Genres", "Tags", "Categories", "Achievements",
                  "Mac", "Linux", "Positive", "Negative", "Initial price", "Last updated"]
        row = ["17", "冒险, 游戏", "Aug 11, 2020", "8.24", "67", "3",
               "['English']", "Action,Indie", "Early Access", "Multi-player", "7",
               "False", "True", "296", "5", "24.99", "2026-12-06T10:29:00Z"]
        glued = header[:4] + ["DiscountDLC count"] + header[6:]
        parsed = []
        with TemporaryDirectory() as folder:
            for columns, repaired in ((header, False), (glued, True)):
                with self.subTest(repaired=repaired):
                    path = Path(folder) / "games.csv"
                    with path.open("w", encoding="utf-8", newline="") as stream:
                        csv.writer(stream).writerows([columns, row])
                    table, audit = data_prep.read_source(path)
                    self.assertEqual(audit["header_repaired"], repaired)
                    self.assertEqual(audit["glued_header_detected"], repaired)
                    self.assertEqual(audit["checked_columns"], len(header))
                    self.assertEqual(audit["preview"], [{
                        "Name": "冒险, 游戏", "Release date": "Aug 11, 2020",
                        "Price": "8.24", "Positive": "296", "Negative": "5",
                    }])
                    self.assertEqual(table.at[0, "Discount"], "67")
                    self.assertEqual(table.at[0, "Initial price"], "24.99")
                    self.assertEqual(table.at[0, "Last updated"], "2026-12-06T10:29:00Z")
                    parsed.append(table)
        pd.testing.assert_frame_equal(*parsed)
