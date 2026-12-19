"""Issue #11：历史覆盖、边界、候选价和方案回放。"""
import unittest

import numpy as np
import pandas as pd

from test_simulator import ART, cfg, dashboard, scenario
from model_io import load_model, predict
from price_support import PAIR, candidates, counts_at, support_counts
from simulator import curves, scan


class PriceSupportTest(unittest.TestCase):
    def test_bin_edges_and_threshold(self):
        df = pd.DataFrame({"Price": [10.] * 30 + [10.01] * 29 + [50.],
                           "Game_Age": [3] * 59 + [4]})
        counts = support_counts(df, 3)
        np.testing.assert_array_equal(counts_at(counts, [5, 5.01, 10, 10.01, 50]), [0, 30, 30, 29, 0])
        grid = pd.DataFrame({"typical_reviews": [4, 3, 5], "probability": [.1, .2, .3]},
                            index=[9.99, 10., 10.01])
        self.assertEqual(candidates(grid, counts), {"typical_reviews": 9.99, "probability": 10.})
        self.assertEqual(candidates(grid, support_counts(df, 4)), {})

    def test_common_and_sparse_prices(self):
        df = pd.read_csv(cfg.ROOT / cfg.CLEAN_DATA_PATH)
        counts = support_counts(df, 3)
        np.testing.assert_array_equal(counts_at(counts, [9.99, 14.99, 20, 20.01, 50]), [862, 307, 141, 25, 3])
        self.assertEqual(support_counts(df, 3, ["Genre_Action"]).loc[50.], 1)
        result, _ = scan(ART, scenario())
        options = candidates(result, counts)
        self.assertEqual(options, {"typical_reviews": 20., "probability": 20.})
        fig = curves(result, 50., options["probability"], counts)
        self.assertEqual(fig.data[0].customdata[-1], 3)
        self.assertEqual(fig.data[1].x[0], 20.)
        self.assertEqual(fig.data[2].x[0], 50.)
        self.assertTrue(any(shape.type == "rect" and shape.x0 == 45 for shape in fig.layout.shapes))

    def test_pair_replays_models_and_intervals(self):
        result, _ = scan(ART, scenario())
        for field, model in [("typical_reviews", "ols_extended"), ("probability", "logit")]:
            estimator, entry = load_model(ART, model)
            for price in PAIR + [50.]:
                point = predict(estimator, entry, scenario(Price=price)).at[0, field]
                self.assertAlmostEqual(point, result.at[price, field])
        np.testing.assert_allclose(result.loc[PAIR, ["typical_reviews_low", "typical_reviews_high",
                                                     "probability_low", "probability_high"]],
                                   [[123.050287, 142.899870, .104435, .137806],
                                    [161.648784, 192.223688, .142479, .189277]], atol=1e-6)

    def test_page_comparison_and_no_support(self):
        app = dashboard()
        self.assertTrue(any("+43.7 条" in msg.value and "+4.44 个百分点" in msg.value for msg in app.info))
        self.assertEqual(app.dataframe[0].value.iloc[1]["款数"], 862)
        app.checkbox[0].check().run()
        self.assertEqual(app.dataframe[0].value.iloc[1]["款数"], 390)
        app.multiselect[0].set_value(cfg.GENRE_COLS).run()
        self.assertFalse(app.exception or app.error)
        self.assertTrue(any("暂无推荐" in msg.value for msg in app.info))
        self.assertFalse(app.main.radio)
        self.assertFalse(any("最高" in m.value for m in app.main.markdown))
        self.assertEqual(len(app.get("plotly_chart")), 1)
