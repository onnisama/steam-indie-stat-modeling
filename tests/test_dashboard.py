"""Issue #5 的页面、产物和阈值切换验收。"""
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from streamlit.testing.v1 import AppTest

CODE = Path(__file__).resolve().parents[1] / "code"
sys.path.insert(0, str(CODE))
ART = CODE / "artifacts"


def read_json(name):
    return json.loads((ART / name).read_text(encoding="utf8"))


class DashboardTest(unittest.TestCase):
    def setUp(self):
        self.app = AppTest.from_file(str(CODE / "app.py"), default_timeout=60).run()
        self.assertFalse(self.app.exception or self.app.error)

    def navigate(self, name):
        self.app.sidebar.radio[0].set_value(name).run()
        self.assertFalse(self.app.exception)
        self.assertTrue(any(f"<h1>{name}</h1>" in item.value for item in self.app.html))

    def test_eda_and_quality(self):
        self.assertEqual(len(self.app.sidebar.radio[0].options), 5)
        df = pd.read_csv(CODE.parent / "data/steam_indie_clean.csv")
        self.assertEqual([m.value for m in self.app.metric],
                         [f"{len(df):,} 款", f"{df.Total_Reviews.median():,.0f} 条", f"{df.Is_Hit.mean():.2%}"])
        summary = read_json("eda_summary.json")
        for page, charts, published in [("数据探索", 5, 5), ("质量校验", 2, 2)]:
            self.navigate(page)
            self.assertEqual(len(self.app.get("plotly_chart")), charts)
            conclusions = [m.value for m in self.app.main.markdown]
            self.assertEqual(sum(item["conclusion"] in conclusions for item in summary.values()), published)
        prep = read_json("preprocessing_summary.json")
        self.assertEqual(self.app.dataframe[0].value.to_dict("records"), prep["header"]["preview"])
        pd.testing.assert_frame_equal(self.app.dataframe[1].value, pd.read_csv(ART / "vif_table.csv"))

    def test_evaluation(self):
        self.navigate("模型评估")
        reg, clf = [table.value.set_index("模型") for table in self.app.dataframe]
        self.assertAlmostEqual(reg.loc["扩展 OLS", "测试 RMSE"], 1.48093474667)
        self.assertAlmostEqual(clf.loc["Logit", "测试 ROC-AUC"], .768336111426)
        self.app.selectbox[0].set_value("ols_base").run()
        self.assertIn("1775.37", " ".join(c.value for c in self.app.caption))
        self.assertEqual(self.app.metric[-2].value, "3.94%")
        self.app.main.radio[0].set_value("youden_j_oof").run()
        self.assertEqual(self.app.metric[-2].value, "70.79%")
        self.assertIn("0.100422", self.app.main.markdown[-1].value)
        self.assertIn("395 款", self.app.main.markdown[-1].value)
        self.app.selectbox[1].set_value("random_forest_classifier_balanced").run()
        self.assertIn("0.485427", self.app.main.markdown[-1].value)
        self.assertEqual(len(self.app.get("plotly_chart")), 3)
        self.assertFalse(self.app.error or self.app.exception)

    def test_missing_files(self):
        with patch("pandas.read_csv", side_effect=FileNotFoundError("ols_extended_qq.csv")):
            self.navigate("模型评估")
            self.assertIn("python code/02_modeling.py", self.app.error[0].value)
        with patch("preview_part1.cfg.CLEAN_DATA_PATH", "missing.csv"):
            self.navigate("质量校验")
            self.assertIn("python code/01_data_prep.py", self.app.error[0].value)

    def test_preview_page(self):
        app = AppTest.from_file(str(CODE / "preview_part1.py"), default_timeout=90).run()
        self.assertFalse(app.exception or app.error)
        self.assertEqual(len(app.tabs), 2)
        self.assertEqual(len(app.get("plotly_chart")), 7)
        self.assertEqual(len(app.get("download_button")), 1)
