"""训练产物的格式与预测接口，供统一训练入口及模拟器共用。"""

import hashlib
import json
from importlib.metadata import version

import joblib
import numpy as np
import pandas as pd
import statsmodels.api as sm

from config import FEATURE_COLS_BASE, make_extended_features


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                    encoding="utf-8", newline="\n")


def csv(path, frame):
    frame.to_csv(path, index=False, lineterminator="\n", float_format="%.12g")


def design(base, columns, *, constant):
    features = make_extended_features(base) if any(c not in FEATURE_COLS_BASE for c in columns) else base
    ordered = features.loc[:, columns].astype(float)
    return sm.add_constant(ordered, has_constant="add") if constant else ordered


def load_model(folder, name):
    """读取项目生成的受信任模型，并核验它与当前模型索引匹配。"""
    index = json.loads((folder / "model_index.json").read_text(encoding="utf-8"))
    entry = index["models"][name]
    path = folder / entry["file"]
    if not path.is_file() and not entry["bundled"]:
        raise FileNotFoundError(f"候选模型尚未生成：{name}。请运行 code/02_modeling.py。")
    if hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
        raise ValueError(f"模型文件与索引不匹配：{name}")
    return joblib.load(path), entry


def predict(estimator, entry, scenarios):
    """接收一个场景字典或多行 DataFrame，返回带明确尺度的预测列。"""
    base = pd.DataFrame([scenarios]) if isinstance(scenarios, dict) else scenarios
    X = design(base, entry["columns"], constant=entry["constant"])
    if not np.isfinite(X.to_numpy()).all():
        raise ValueError("模拟器输入必须是有限数值。")
    if entry["method"] == "predict_proba":
        positive = list(estimator.classes_).index(1)
        values = estimator.predict_proba(X)[:, positive]
    else:
        values = np.asarray(estimator.predict(X))
    if entry["task"] == "regression":
        return pd.DataFrame({"log_reviews": values, "typical_reviews": np.exp(values)}, index=X.index)
    return pd.DataFrame({"probability": values, "is_hit": (values >= entry["threshold"]).astype(int)},
                        index=X.index)


def model_index(split):
    return {
        "schema_version": 1,
        "model_version": "2026.12.1",
        "split_id": split.manifest["split_id"],
        "dataset_sha256": split.manifest["dataset_sha256"],
        "dependencies": {p: version(p) for p in ("numpy", "pandas", "scipy", "statsmodels", "scikit-learn", "joblib")},
        "sample_scope": "2018–2025 年发行、价格不超过 60 美元、累计评论至少 10 条的付费独立游戏商店快照",
        "label": {"minimum_reviews": 500, "minimum_positive_ratio": 0.8},
        "input_units": {
            "Price": "USD", "Price_Sq": "USD^2", "Price_x_Multiplayer": "USD",
            "Language_Count": "count of listed languages", "Game_Age": "years from release year to 2026",
            **{name: "0/1" for name in FEATURE_COLS_BASE if name.startswith(("Has_", "Is_", "Genre_"))},
            "Cross_Platform": "0/1",
        },
        "defaults": {"regression": "ols_extended", "classification": "logit"},
        "models": {},
    }


def save_model(folder, index, name, estimator, example, *, task, columns, method="predict",
               constant=False, transform="none", threshold=None, threshold_source=None):
    primary = name == index["defaults"][task]
    relative = f"models/{name}.joblib" if primary else f"models/candidates/{name}.joblib"
    path = folder / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "file": relative,
        "bundled": primary,
        "task": task,
        "method": method,
        "columns": list(columns),
        "constant": constant,
        "transform": transform,
        "threshold": threshold,
        "threshold_source": threshold_source,
        "output_scale": "ln(Total_Reviews)" if task == "regression" else "P(Is_Hit=1 | inputs, sample scope)",
    }
    if name.endswith("_balanced"):
        entry["output_scale"] = "class-weighted score (uncalibrated)"
    reference = predict(estimator, entry, example)
    if constant:
        estimator.remove_data()
    joblib.dump(estimator, path, compress=3)
    replay = predict(joblib.load(path), entry, example)
    pd.testing.assert_frame_equal(reference, replay, atol=1e-12, rtol=1e-12)
    entry["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    entry["example"] = {"input": example, "output": replay.to_dict("records")[0]}
    index["models"][name] = entry
