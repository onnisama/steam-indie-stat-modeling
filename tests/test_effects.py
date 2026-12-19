"""Issue #6：以已发布的训练产物和独立计算核对页面。"""
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
from streamlit.testing.v1 import AppTest

CODE = Path(__file__).resolve().parents[1] / "code"
sys.path.insert(0, str(CODE))
ART = CODE / "artifacts"

from effects import forest, price_effect, probability_after, review_effects, robust_ols
from model_io import load_model


class EffectsTest(unittest.TestCase):
    def test_logit_forest_and_probability(self):
        model, _ = load_model(ART, "logit")
        odds = pd.read_csv(ART / "logit_coefficients.csv").set_index("term").drop("const")
        values = odds[["odds_ratio", "or_ci_low", "or_ci_high"]]
        beta = model.params["Has_Chinese"]
        bounds = model.conf_int().loc["Has_Chinese"]
        np.testing.assert_allclose(values.loc["Has_Chinese"], np.exp([beta, *bounds]), rtol=1e-9)
        q = probability_after(.1, values.at["Has_Chinese", "odds_ratio"])
        self.assertAlmostEqual(np.log(q/(1-q)) - np.log(.1/.9), beta)
        fig = forest(values, odds=True)
        self.assertEqual(len(fig.data), 15)
        self.assertEqual(fig.layout.xaxis.type, "log")
        points = {trace.name: trace for trace in fig.data}
        self.assertEqual(points["抢先体验"].marker.symbol, "circle-open")
        self.assertEqual(points["中文支持"].marker.symbol, "circle")

    def test_price_contrasts_match_all_published_scenarios(self):
        model = robust_ols(ART)
        rows = pd.read_csv(ART / "regression_price_effects.csv")
        self.assertEqual(len(rows), 8)
        for row in rows.itertuples():
            result = price_effect(model, np.array([row.from_usd]), row.has_multiplayer)
            np.testing.assert_allclose(result[0], [row.typical_reviews_pct, row.pct_ci_low,
                                                    row.pct_ci_high], atol=1e-8)

    def test_ols_interaction_and_null_interval(self):
        model = robust_ols(ART)
        ols = pd.read_csv(ART / "ols_extended_coefficients.csv").set_index("term")
        pct = review_effects(ols, model, 9.99)
        expected = ols.estimate.Has_Multiplayer + 9.99 * ols.estimate.Price_x_Multiplayer
        self.assertAlmostEqual(pct.at["Has_Multiplayer", "estimate"], 100*np.expm1(expected))
        self.assertLess(pct.at["Is_Early_Access", "ci_low"], 0)
        self.assertGreater(pct.at["Is_Early_Access", "ci_high"], 0)
        self.assertNotIn("Price_Sq", pct.index)

    def test_dashboard_interactions(self):
        app = AppTest.from_file(str(CODE / "app.py"), default_timeout=60).run()
        app.sidebar.radio[0].set_value("参数与定价效应").run()
        self.assertFalse(app.exception or app.error)
        self.assertEqual(len(app.get("plotly_chart")), 3)
        self.assertEqual([m.value for m in app.metric], ["+6.23%", "+7.93%"])
        app.slider[0].set_value(20).run()
        self.assertIn("47.87%", " ".join(m.value for m in app.main.markdown))
        app.main.radio[0].set_value(29.99).run()
        self.assertEqual([m.value for m in app.metric], ["+2.57%", "+4.21%"])
        self.assertFalse(app.exception or app.error)
