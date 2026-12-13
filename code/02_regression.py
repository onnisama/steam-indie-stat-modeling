"""回归基线、OLS 诊断、价格效应与候选模型。"""

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Lasso, Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GridSearchCV, KFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from statsmodels.stats.diagnostic import het_breuschpagan
from statsmodels.stats.outliers_influence import variance_inflation_factor

from config import FEATURE_COLS_BASE, FEATURE_COLS_EXTENDED, RANDOM_STATE
from model_io import csv, design, save_model, write_json


def metrics(target, predicted):
    return {
        "r2": float(r2_score(target, predicted)),
        "rmse": float(np.sqrt(mean_squared_error(target, predicted))),
        "mae": float(mean_absolute_error(target, predicted)),
    }


def diagnostics(name, fit, X, out):
    inference = fit.get_robustcov_results(cov_type="HC3") if name == "ols_extended" else fit
    params = pd.DataFrame({
        "term": X.columns, "estimate": inference.params, "std_error": inference.bse,
        "t": inference.tvalues, "p_value": inference.pvalues,
        "ci_low": np.asarray(inference.conf_int())[:, 0], "ci_high": np.asarray(inference.conf_int())[:, 1],
    })
    csv(out / f"{name}_coefficients.csv", params)
    lm, lm_p, f, f_p = het_breuschpagan(fit.resid, X)
    standardized = np.sort(fit.get_influence().resid_studentized_internal)
    ranks = np.unique(np.linspace(0, len(standardized) - 1, min(500, len(standardized)), dtype=int))
    csv(out / f"{name}_qq.csv", pd.DataFrame({
        "normal_quantile": stats.norm.ppf((ranks + 0.5) / len(standardized)),
        "studentized_residual": standardized[ranks],
    }))
    csv(out / f"{name}_vif.csv", pd.DataFrame({
        "feature": X.columns[1:],
        "vif": [variance_inflation_factor(X.to_numpy(), i) for i in range(1, X.shape[1])],
    }))
    return {
        "adjusted_r2_train": float(fit.rsquared_adj), "aic_train": float(fit.aic), "bic_train": float(fit.bic),
        "breusch_pagan": {"lm": float(lm), "lm_p": float(lm_p), "f": float(f), "f_p": float(f_p)},
        "coefficient_covariance": inference.cov_type,
    }


def price_effects(fit, X, out):
    robust = fit.get_robustcov_results(cov_type="HC3")
    terms = ["Price", "Price_Sq", "Price_x_Multiplayer"]
    positions = [X.columns.get_loc(term) for term in terms]
    params = robust.params[positions]
    covariance = robust.cov_params()[np.ix_(positions, positions)]
    critical = stats.t.ppf(.975, fit.df_resid)
    rng = np.random.default_rng(RANDOM_STATE)
    draws = rng.multivariate_normal(params, covariance, size=10000)
    quadratic_ci = np.asarray(robust.conf_int())[positions[1]]
    identified = bool(quadratic_ci[0] * quadratic_ci[1] > 0)
    turn_points = []
    scenarios = []
    for multiplayer in (0, 1):
        prices = X.loc[X.Has_Multiplayer.eq(multiplayer), "Price"]
        low, high = prices.min(), prices.max()
        for price in (4.99, 9.99, 19.99, 29.99):
            contrast = np.array([1, 2 * price + 1, multiplayer])
            effect = contrast @ params
            half = critical * np.sqrt(contrast @ covariance @ contrast)
            supported = low <= price and price + 1 <= high
            scenarios.append({
                "has_multiplayer": multiplayer, "from_usd": price, "to_usd": price + 1,
                "within_train_price_range": bool(supported),
                "log_difference": effect, "typical_reviews_pct": 100 * np.expm1(effect),
                "pct_ci_low": 100 * np.expm1(effect - half), "pct_ci_high": 100 * np.expm1(effect + half),
            })
        point = -(params[0] + multiplayer * params[2]) / (2 * params[1]) if params[1] else None
        interval = None
        if identified:
            roots = -(draws[:, 0] + multiplayer * draws[:, 2]) / (2 * draws[:, 1])
            interval = [float(q) for q in np.quantile(roots, [.025, .975])]
        turn_points.append({
            "has_multiplayer": multiplayer, "train_n": len(prices),
            "price_support_usd": [float(low), float(high)],
            "turning_price_usd": None if point is None else float(point),
            "turning_price_simulated_ci": interval,
            "quadratic_ci_excludes_zero": identified,
            "point_within_support": bool(point is not None and low <= point <= high),
            "interval_within_support": bool(interval is not None and low <= interval[0] <= interval[1] <= high),
        })
    csv(out / "regression_price_effects.csv", pd.DataFrame(scenarios))
    return {
        "quadratic_hc3_ci": quadratic_ci.tolist(), "turning_points": turn_points,
        "interpretation": "快照条件关联。比较同一多人状态下加价一美元，exp(对数预测差)-1 表示典型评论量的相对差异。",
    }


def run(split, out, index):
    train, test = split.train, split.test
    example = train.X_base.iloc[0].to_dict()
    results = {}
    for name, columns in (("ols_base", FEATURE_COLS_BASE), ("ols_extended", FEATURE_COLS_EXTENDED)):
        X = design(train.X_base, columns, constant=True)
        fit = sm.OLS(train.y_reg, X).fit()
        results[name] = diagnostics(name, fit, X, out)
        results[name]["test"] = metrics(test.y_reg, fit.predict(design(test.X_base, columns, constant=True)))
        if name == "ols_extended":
            results[name]["price_effects"] = price_effects(fit, X, out)
        save_model(out, index, name, fit, example, task="regression", columns=columns,
                   constant=True, transform="config.make_extended_features" if name == "ols_extended" else "none")

    candidates = {
        "ridge": (make_pipeline(StandardScaler(), Ridge()), {"ridge__alpha": [.1, 1, 10, 100]}),
        "lasso": (make_pipeline(StandardScaler(), Lasso(max_iter=5000)), {"lasso__alpha": [.0001, .001, .01, .1]}),
        "random_forest_regressor": (
            RandomForestRegressor(n_estimators=80, random_state=RANDOM_STATE, n_jobs=2),
            {"max_depth": [8, 12], "min_samples_leaf": [10, 30], "max_features": [.7]},
        ),
    }
    folds = KFold(5, shuffle=True, random_state=RANDOM_STATE)
    for name, (estimator, grid) in candidates.items():
        search = GridSearchCV(estimator, grid, scoring="neg_root_mean_squared_error", cv=folds)
        search.fit(train.X_base, train.y_reg)
        selected = search.best_estimator_
        results[name] = {
            "cv_rmse_train": float(-search.best_score_), "best_params": search.best_params_,
            "test": metrics(test.y_reg, selected.predict(test.X_base)),
        }
        save_model(out, index, name, selected, example, task="regression", columns=FEATURE_COLS_BASE,
                   transform="StandardScaler fitted inside sklearn Pipeline" if name in ("ridge", "lasso") else "none")
    write_json(out / "regression_metrics.json", results)
