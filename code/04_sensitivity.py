"""评估十条评论门槛对 Logit、基准率和概率校准的影响。"""

import hashlib
import json
from importlib import import_module

import pandas as pd
from sklearn.metrics import precision_recall_curve, roc_curve
from sklearn.model_selection import train_test_split

import config as cfg
from model_io import csv, write_json

prep = import_module("01_data_prep")
classification = import_module("03_classification")


def expanded_sample(split, source):
    manifest = json.loads((cfg.ROOT / cfg.ARTIFACTS_DIR / "preprocessing_summary.json").read_text(encoding="utf-8"))
    source_digest = prep.digest(source)
    if source_digest != manifest["source_sha256"]:
        raise ValueError("原始 CSV SHA-256 与定版预处理记录不一致。")
    raw, _ = prep.read_source(source)
    audit = {}
    filtered = prep.filter_sample(raw, audit, min_reviews=0)
    features, _ = prep.build_features(filtered, audit, verify_top_genres=False)
    features.index = pd.Index(pd.to_numeric(filtered["AppID"]), name="AppID")
    if not features.index.is_unique:
        raise ValueError("扩展样本 AppID 重复。")
    shared = filtered["Total_Reviews"].ge(cfg.MIN_REVIEWS)
    shared_ids = features.index[shared.to_numpy()]
    main_X = pd.concat([split.train.X_base, split.test.X_base]).sort_index()
    pd.testing.assert_frame_equal(main_X, features.loc[shared_ids].sort_index(), check_exact=False,
                                  rtol=1e-12, atol=1e-12, check_dtype=False)
    label = manifest["label"]
    if (label["review_threshold"], label["positive_ratio_threshold"]) != (500, .80):
        raise ValueError("定版标签与敏感性分析的固定 500/80% 定义不一致。")
    # 用正评数与比例乘总评论数比较。低评论量样本未达到总量门槛。
    enough = filtered["Total_Reviews"].ge(500)
    positive_ids = features.index[
        (enough & filtered["Positive"].ge(.80 * filtered["Total_Reviews"])).to_numpy()
    ]
    target = pd.Series(features.index.isin(positive_ids).astype(int), index=features.index, name=cfg.TARGET_CLF)
    pd.testing.assert_series_equal(
        pd.concat([split.train.y_clf, split.test.y_clf]).sort_index(), target.loc[main_X.index], check_dtype=False,
    )

    low_ids = features.index[~shared.to_numpy()].sort_values()
    low_train, low_test = train_test_split(low_ids, test_size=cfg.TEST_SIZE, random_state=cfg.RANDOM_STATE)
    train_ids = split.train.X_base.index.append(low_train)
    test_ids = split.test.X_base.index.append(low_test)
    if not train_ids.append(test_ids).is_unique or len(train_ids) + len(test_ids) != len(features):
        raise ValueError("敏感性分析的训练集和保留集重叠或未覆盖全部样本。")
    membership = json.dumps({"train": train_ids.tolist(), "test": test_ids.tolist()}, separators=(",", ":"))
    return (
        (features.loc[train_ids], target.loc[train_ids], features.loc[test_ids], target.loc[test_ids]),
        {"source_sha256": source_digest, "added_rows": len(low_ids),
         "zero_review_rows": int(filtered["Total_Reviews"].eq(0).sum()),
         "split_id": hashlib.sha256(membership.encode("utf-8")).hexdigest(),
         "shared_split_id": split.manifest["split_id"],
         "shared_train_rows": len(split.train.X_base),
         "shared_test_rows": len(split.test.X_base)},
    )


def run(split, out, source):
    expanded, audit = expanded_sample(split, source)
    scopes = {
        "at_least_10_reviews": (split.train.X_base, split.train.y_clf, split.test.X_base, split.test.y_clf),
        "includes_0_to_9_reviews": expanded,
    }
    results = {
        "audit": audit,
        "label": {"minimum_reviews": 500, "minimum_positive_ratio": .8},
        "comparison": "两版使用同一特征和 Logit。共有样本沿用主切分；新增样本单独按 80/20 切分。各指标以各自自然分布保留集为分母。",
        "scopes": {},
    }
    coefficients, pr, roc, calibration = [], [], [], []
    for name, (X_train, y_train, X_test, y_test) in scopes.items():
        fit = classification.logit(X_train, y_train)
        probabilities = classification.logit_predict(fit, X_test)
        oof = classification.logit_oof(X_train, y_train, classification.validation_folds())
        threshold = classification.youden_threshold(y_train, oof)
        results["scopes"][name] = {
            "n": len(y_train) + len(y_test), "positives": int(y_train.sum() + y_test.sum()),
            "positive_rate": float((y_train.sum() + y_test.sum()) / (len(y_train) + len(y_test))),
            "train_n": len(y_train), "test_n": len(y_test), "test_positives": int(y_test.sum()),
            "test_positive_rate": float(y_test.mean()),
            "probabilities": "未校准 Logit 在该口径自然分布保留集上的概率",
            **classification.probability_metrics(y_test, probabilities),
            "youden_j_oof": classification.threshold_metrics(y_test, probabilities, threshold),
        }
        coefficients.append(classification.logit_coefficients(fit).assign(scope=name))
        precision, recall, _ = precision_recall_curve(y_test, probabilities)
        pr.append(pd.DataFrame({"scope": name, "recall": recall, "precision": precision}))
        fpr, tpr, _ = roc_curve(y_test, probabilities)
        roc.append(pd.DataFrame({"scope": name, "fpr": fpr, "tpr": tpr}))
        calibration.append(classification.calibration_points(y_test, probabilities).assign(scope=name))
    for suffix, frames in (("coefficients", coefficients), ("pr", pr), ("roc", roc), ("calibration", calibration)):
        csv(out / f"sensitivity_{suffix}.csv", pd.concat(frames, ignore_index=True))
    write_json(out / "sensitivity_metrics.json", results)
