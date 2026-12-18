"""Issue #9：阈值、样本分母、标签一致性和离线开场图。"""
import sys
import unittest
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

CODE = Path(__file__).resolve().parents[1] / "code"
sys.path.insert(0, str(CODE))

import config as cfg
from eda_module import opening_html, plot_review_quadrants


class QuadrantsTest(unittest.TestCase):
    def test_published_population(self):
        df = pd.read_csv(cfg.ROOT / cfg.CLEAN_DATA_PATH, keep_default_na=False)
        fig, conclusion = plot_review_quadrants(df)
        meta = fig.layout.meta
        self.assertEqual(meta["n"], len(df))
        self.assertEqual(meta["counts"], {"叫好不叫座": 14215, "叫好又叫座": 2788,
                                         "两项均未达标": 10361, "叫座不叫好": 1036})
        self.assertEqual(sum(meta["counts"].values()), len(df))
        self.assertEqual(sum(len(trace.x) for trace in fig.data), len(df))
        self.assertEqual(meta["counts"]["叫好又叫座"], df.Is_Hit.sum())
        self.assertAlmostEqual(sum(meta["shares"].values()), 1.)
        for name, n in meta["counts"].items():
            self.assertAlmostEqual(meta["shares"][name], n / len(df))
        self.assertIn("50.05%", conclusion)
        self.assertIn("不足 10 条", meta["note"])

    def test_thresholds_and_raw_hover(self):
        df = pd.DataFrame(dict(Total_Reviews=[499, 500, 10, 500], Positive_Ratio=[.8, .8, .79, .79],
                               Is_Hit=[0, 1, 0, 0], Name=["A", "B", "C", "D"]))
        fig, text = plot_review_quadrants(df)
        self.assertEqual([list(t.text) for t in fig.data], [["A"], ["B"], ["C"], ["D"]])
        self.assertEqual(fig.layout.xaxis.type, "log")
        self.assertEqual([t.x[0] for t in fig.data], [499, 500, 10, 500])
        self.assertIn("25.00%", text)
        self.assertTrue(any(s.x0 == s.x1 == 500 for s in fig.layout.shapes))
        self.assertTrue(any(s.y0 == s.y1 == .8 for s in fig.layout.shapes))
        self.assertTrue(all("%{x:,}" in t.hovertemplate for t in fig.data))
        df["Is_Hit"] = [1, 0, 0, 0]  # 正例总数未变，行归属错误也必须识别。
        with self.assertRaisesRegex(ValueError, "Is_Hit"):
            plot_review_quadrants(df)

    def test_custom_cutoffs_and_invalid_sample(self):
        df = pd.DataFrame(dict(Total_Reviews=[10, 300], Positive_Ratio=[.75, .8], Is_Hit=[0, 1]))
        fig, text = plot_review_quadrants(df, 300, .75)
        self.assertIn("75%", text)
        self.assertEqual(fig.layout.meta["counts"]["叫好又叫座"], 1)
        self.assertEqual(fig.layout.meta["counts"]["叫好不叫座"], 1)
        for bad in [df.iloc[:0], df.assign(Total_Reviews=[9, 300]), df.assign(Positive_Ratio=[1.1, .8])]:
            with self.assertRaises(ValueError):
                plot_review_quadrants(bad, 300, .75)

    def test_explorer_and_export(self):
        app = AppTest.from_file(str(CODE / "app.py"), default_timeout=60).run()
        self.assertFalse(app.error or app.exception)
        self.assertIn("14,215", app.main.markdown[0].value)
        self.assertEqual(len(app.get("download_button")), 1)
        df = pd.DataFrame(dict(Total_Reviews=[10, 900], Positive_Ratio=[.9, .91]))
        fig, text = plot_review_quadrants(df)
        html = opening_html(fig, text)
        self.assertIn(text, html)
        self.assertIn("50.00%", html)
        self.assertIn("Plotly.newPlot", html)
        self.assertNotIn("<script src=", html)
        self.assertIn("销量或收入", html)
        self.assertIn("叫好不叫座", fig.layout.title.text)
