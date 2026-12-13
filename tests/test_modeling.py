"""核对共享切分和仓库附带的默认模型回放。"""

import json
import sys
import unittest
from pathlib import Path

import numpy as np

CODE_DIR = Path(__file__).resolve().parents[1] / "code"
sys.path.insert(0, str(CODE_DIR))
from config import FEATURE_COLS_BASE, FEATURE_COLS_EXTENDED
from model_io import load_model, predict
from modeling_data import load_modeling_split


class ModelingContractTest(unittest.TestCase):
    def test_shared_split_matches_published_manifest(self):
        folder = CODE_DIR / "artifacts"
        published = json.loads((folder / "modeling_split.json").read_text(encoding="utf-8"))
        split = load_modeling_split()
        self.assertEqual(split.manifest, published)
        self.assertEqual(len(split.train.X_base), 22720)
        self.assertEqual(len(split.test.X_base), 5680)
        self.assertFalse(len(split.train.X_base.index.intersection(split.test.X_base.index)))
        for part in (split.train, split.test):
            self.assertEqual(list(part.X_base), FEATURE_COLS_BASE)
            self.assertEqual(list(part.X_extended), FEATURE_COLS_EXTENDED)
            self.assertTrue(part.X_base.index.equals(part.y_reg.index))
            self.assertTrue(part.X_base.index.equals(part.y_clf.index))

    def test_bundled_models_replay_published_examples(self):
        folder = CODE_DIR / "artifacts"
        for name in ("ols_extended", "logit"):
            with self.subTest(name=name):
                estimator, entry = load_model(folder, name)
                example = entry["example"]
                actual = predict(estimator, entry, example["input"]).to_dict("records")[0]
                self.assertEqual(actual.keys(), example["output"].keys())
                for field in actual:
                    np.testing.assert_allclose(actual[field], example["output"][field], rtol=1e-12, atol=1e-12)
