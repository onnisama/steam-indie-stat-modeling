"""分类基线、训练侧阈值选择与保留集评估。"""

import numpy as np
import pandas as pd
import statsmodels.api as sm
from sklearn.calibration import calibration_curve
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score, average_precision_score, brier_score_loss, confusion_matrix,
    f1_score, precision_score, recall_score, roc_auc_score, roc_curve,
)
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.tree import DecisionTreeClassifier

from config import FEATURE_COLS_BASE, RANDOM_STATE
from model_io import csv, design, save_model, write_json


def logit(X, y):
    return sm.Logit(y, design(X, FEATURE_COLS_BASE, constant=True)).fit(disp=False)


def logit_predict(fit, X):
    return np.asarray(fit.predict(design(X, FEATURE_COLS_BASE, constant=True)))


def logit_oof(X, y, folds):
    probabilities = np.empty(len(y))
    for train, valid in folds.split(X, y):
        fit = logit(X.iloc[train], y.iloc[train])
        probabilities[valid] = logit_predict(fit, X.iloc[valid])
    return probabilities


def logit_coefficients(fit):
    interval = fit.conf_int().to_numpy()
    return pd.DataFrame({
        "term": fit.params.index, "estimate": fit.params.to_numpy(), "std_error": fit.bse.to_numpy(),
        "z": fit.tvalues.to_numpy(), "p_value": fit.pvalues.to_numpy(),
        "ci_low": interval[:, 0], "ci_high": interval[:, 1],
        "odds_ratio": np.exp(fit.params.to_numpy()),
        "or_ci_low": np.exp(interval[:, 0]), "or_ci_high": np.exp(interval[:, 1]),
    })


def validation_folds():
    return StratifiedKFold(5, shuffle=True, random_state=RANDOM_STATE)


def youden_threshold(y, probabilities):
    fpr, tpr, thresholds = roc_curve(y, probabilities)
    finite = np.isfinite(thresholds)
    # roc_curve 的阈值降序。并列最优时保留较高阈值。
    return float(thresholds[finite][np.argmax((tpr - fpr)[finite])])


def probability_metrics(y, probabilities):
    return {
        "roc_auc": float(roc_auc_score(y, probabilities)),
        "average_precision": float(average_precision_score(y, probabilities)),
        "brier": float(brier_score_loss(y, probabilities)),
    }


def calibration_points(y, probabilities):
    observed, predicted = calibration_curve(y, probabilities, n_bins=10, strategy="quantile")
    return pd.DataFrame({"mean_probability": predicted, "fraction_positive": observed})


def threshold_metrics(y, probabilities, threshold):
    predicted = probabilities >= threshold
    tn, fp, fn, tp = confusion_matrix(y, predicted, labels=[0, 1]).ravel()
    return {
        "threshold": threshold, "accuracy": float(accuracy_score(y, predicted)),
        "precision": float(precision_score(y, predicted, zero_division=0)),
        "recall": float(recall_score(y, predicted)), "f1": float(f1_score(y, predicted, zero_division=0)),
        "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
    }


def run(split, out, index):
    train, test = split.train, split.test
    example = train.X_base.iloc[0].to_dict()
    folds = validation_folds()
    fit = logit(train.X_base, train.y_clf)
    coefficients = logit_coefficients(fit)
    csv(out / "logit_coefficients.csv", coefficients)
    language = coefficients.set_index("term").loc["Has_Chinese"]
    results = {
        "test_positive_rate": float(test.y_clf.mean()),
        "test_always_negative_accuracy": float(1 - test.y_clf.mean()),
        "default": {
            "model": "logit",
            "reason": "预先指定可解释且采用自然类别比例拟合的 Logit 为模拟器主模型。保留集用于最终评估。",
            "probability": "未进行后校准的 Logit 概率。校准曲线及 Brier 分数在自然分布保留集上计算。",
        },
        "models": {"logit": {
            "aic_train": float(fit.aic), "bic_train": float(fit.bic),
            "odds_ratio_example": (
                f"其他变量固定，快照列有中文与未列中文相比，破圈胜算乘以 "
                f"{language.odds_ratio:.3f}（95% CI {language.or_ci_low:.3f}–{language.or_ci_high:.3f}）。"
                "胜算是概率除以一减概率。该关联适用于累计评论至少十条的快照样本。"
            ),
        }},
    }
    oof = logit_oof(train.X_base, train.y_clf, folds)
    forecasts = {"logit": (fit, oof, logit_predict(fit, test.X_base), "predict")}
    candidates = {"lda": LinearDiscriminantAnalysis()}
    for suffix, weights in (("", None), ("_balanced", "balanced")):
        candidates[f"decision_tree{suffix}"] = DecisionTreeClassifier(
            max_depth=6, min_samples_leaf=30, class_weight=weights, random_state=RANDOM_STATE,
        )
        candidates[f"random_forest_classifier{suffix}"] = RandomForestClassifier(
            n_estimators=80, max_depth=10, min_samples_leaf=15, class_weight=weights,
            random_state=RANDOM_STATE, n_jobs=2,
        )
    for name, estimator in candidates.items():
        oof = cross_val_predict(estimator, train.X_base, train.y_clf, cv=folds, method="predict_proba")[:, 1]
        estimator.fit(train.X_base, train.y_clf)
        forecasts[name] = (estimator, oof, estimator.predict_proba(test.X_base)[:, 1], "predict_proba")
        results["models"][name] = {"class_weight": getattr(estimator, "class_weight", None)}

    roc, curves, thresholds = [], [], []
    for name, (estimator, oof, probabilities, method) in forecasts.items():
        selected = youden_threshold(train.y_clf, oof)
        results["models"][name].update(probability_metrics(test.y_clf, probabilities))
        results["models"][name]["probability_scope"] = (
            "class-weighted score; may differ from natural-distribution probabilities"
            if name.endswith("_balanced") else "unweighted model probability"
        )
        for strategy, decision in (("fixed_0_5", .5), ("youden_j_oof", selected)):
            thresholds.append({
                "model": name, "strategy": strategy,
                "threshold_source": "fixed" if strategy == "fixed_0_5" else "5-fold out-of-fold train predictions",
                **threshold_metrics(test.y_clf, probabilities, decision),
            })
        fpr, tpr, grid = roc_curve(test.y_clf, probabilities)
        roc.append(pd.DataFrame({"model": name, "fpr": fpr, "tpr": tpr,
                                 "score_threshold": np.where(np.isfinite(grid), grid, np.nan)}))
        curves.append(calibration_points(test.y_clf, probabilities).assign(model=name))
        save_model(out, index, name, estimator, example, task="classification", columns=FEATURE_COLS_BASE,
                   method=method, constant=name == "logit", threshold=selected,
                   threshold_source="Youden J, 5-fold out-of-fold training predictions")
    csv(out / "classification_roc.csv", pd.concat(roc, ignore_index=True))
    csv(out / "classification_calibration.csv", pd.concat(curves, ignore_index=True))
    csv(out / "classification_thresholds.csv", pd.DataFrame(thresholds))
    write_json(out / "classification_metrics.json", results)
