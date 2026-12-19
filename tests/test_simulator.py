"""Issue #7 独立验收：模型回放、场景约束和价格目标。"""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from streamlit.testing.v1 import AppTest

CODE = Path(__file__).resolve().parents[1] / "code"
sys.path.insert(0, str(CODE))
ART = CODE / "artifacts"

import config as cfg
from model_io import load_model, predict
from simulator import curves, risk, scan


def scenario(**changes):
    values = dict.fromkeys(cfg.FEATURE_COLS_BASE, 0)
    values.update(Price=9.99, Game_Age=3, Has_Chinese=1, Language_Count=5,
                  Has_Achievements=1, Genre_Action=1)
    values.update(changes)
    return values


def dashboard():
    app = AppTest.from_file(str(CODE / "app.py"), default_timeout=60).run()
    return app.sidebar.radio[0].set_value("发行模拟器").run()


class SimulatorTest(unittest.TestCase):
    def test_grid_and_replay(self):
        ols = load_model(ART, "ols_extended")
        logit = load_model(ART, "logit")
        for multiplayer in [0, 1]:
            base = scenario(Has_Multiplayer=multiplayer)
            result, threshold = scan(ART, base)
            np.testing.assert_array_equal(result.index, np.arange(100, 5001)/100)
            self.assertEqual(threshold, logit[1]["threshold"])
            for price in [1., 9.99, 14.99, 21.37, 50.]:
                base["Price"] = price
                self.assertAlmostEqual(result.at[price, "typical_reviews"],
                                       predict(*ols, base).typical_reviews.iloc[0])
                self.assertAlmostEqual(result.at[price, "probability"],
                                       predict(*logit, base).probability.iloc[0])
            best = result.typical_reviews.idxmax()
            self.assertEqual(best, 50. if multiplayer else 44.95)
            figure = curves(result, 21.37, best)
            for i, field in [(0, "typical_reviews"), (3, "probability")]:
                np.testing.assert_allclose(figure.data[i].y, result[field])
                self.assertEqual(figure.data[i+1].x[0], best)
                self.assertEqual(figure.data[i+2].x[0], 21.37)

    def test_target_and_risk(self):
        app = dashboard()
        self.assertEqual([m.value for m in app.metric], ["132.6", "12.01%", "2,652 – 7,293"])
        self.assertIn("未破圈风险 · 中", app.warning[0].value)
        # #11 起，页面只标记有历史样本支持的最大值。原始网格极值由上方回放测试核验。
        self.assertIn("典型评论量最高　**20.00 美元**", [m.value for m in app.main.markdown])
        app.main.radio[0].set_value("破圈概率最高").run()
        self.assertIn("破圈概率最高　**20.00 美元**", [m.value for m in app.main.markdown])
        app.slider[0].set_value(1.).run()
        self.assertIn("未破圈风险 · 高", app.error[0].value)
        app.slider[0].set_value(50.).run()
        self.assertIn("未破圈风险 · 低", app.success[0].value)
        self.assertIn("该档已排除", app.warning[0].value)
        self.assertEqual(risk(.1, .1)[0], "中")
        self.assertEqual(risk(.5, .1)[0], "低")
        self.assertFalse(app.exception)

    def test_language_and_feature_mapping(self):
        app = dashboard()
        app.selectbox[0].set_value("仅繁体").run()
        self.assertEqual(app.metric[1].value, "12.01%")
        app.number_input[0].set_value(1).run()
        app.selectbox[0].set_value("简繁都有").run()
        self.assertFalse(app.metric)
        self.assertIn("至少为 2", app.warning[0].value)
        app.selectbox[0].set_value("未列中文")
        app.number_input[0].set_value(0)
        app.slider[1].set_value(8)
        app.multiselect[0].set_value(["Genre_RPG", "Genre_Strategy"])
        for toggle in app.toggle:
            toggle.set_value(True)
        app.run()
        base = scenario(Game_Age=8, Has_Chinese=0, Language_Count=0, Genre_Action=0,
                        Genre_RPG=1, Genre_Strategy=1, Has_Multiplayer=1, Has_Controller=1,
                        Is_Early_Access=1, Cross_Platform=1)
        expected = predict(*load_model(ART, "ols_extended"), base).typical_reviews.iloc[0]
        self.assertEqual(app.metric[0].value, f"{expected:,.1f}")
        self.assertFalse(app.exception)

    def test_missing_model(self):
        with patch("simulator.load_model", side_effect=FileNotFoundError("logit.joblib")):
            app = dashboard()
            self.assertFalse(app.metric)
            self.assertIn("logit.joblib", app.error[0].value)
            self.assertIn("python code/02_modeling.py", app.error[0].value)
