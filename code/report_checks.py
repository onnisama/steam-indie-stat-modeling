"""《从“叫好”到“叫座”》补充分析。

使用项目 requirements.txt 所列环境。在项目根目录运行 python code/report_checks.py，或
python code/report_checks.py path/to/steam_indie_clean.csv 。只读取清洗表，不加载模型文件，
不覆写项目文件。除命令行给出的路径外，也可在项目根目录或本脚本相邻 data 目录中查找。
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.special import expit
from scipy.stats import norm
from sklearn.metrics import average_precision_score, r2_score, roc_auc_score
from sklearn.model_selection import train_test_split
from statsmodels.stats.proportion import proportion_confint

DIGEST = "efc45c356bfb145417da2f1f81d613b5fc0132878c413fd4ff5e253f89ef4695"
BASE = [
    "Price", "Has_Chinese", "Language_Count", "Is_Early_Access",
    "Has_Multiplayer", "Has_Controller", "Has_Achievements", "Cross_Platform",
    "Genre_Adventure", "Genre_Casual", "Genre_Action", "Genre_Simulation",
    "Genre_RPG", "Genre_Strategy", "Game_Age",
]
EXT = BASE + ["Price_Sq", "Price_x_Multiplayer"]


def load_table() -> pd.DataFrame:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, nargs="?", help="主样本清洗表")
    arg = parser.parse_args()
    if arg.csv:
        src = arg.csv
    else:
        roots = [Path.cwd(), Path(__file__).resolve().parent, Path(__file__).resolve().parent.parent]
        files = [p / "data/steam_indie_clean.csv" for p in roots]
        src = next((p for p in files if p.is_file()), files[0])
    if not src.exists():
        parser.error("找不到清洗表。请给出 steam_indie_clean.csv 的完整路径。")
    raw = src.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("清洗表与报告版本 c8e1ec7 所用数据不同，请核对版本。")
    d = pd.read_csv(src, index_col="AppID", keep_default_na=False).sort_index()
    assert len(d) == 28400 and d.index.is_unique
    np.testing.assert_array_equal(d.Is_Hit, (d.Total_Reviews >= 500) & (d.Positive_Ratio >= .8))
    np.testing.assert_allclose(np.log(d.Total_Reviews), d.Log_Reviews)
    return d


def explore(d: pd.DataFrame) -> None:
    r, q = d.Total_Reviews, d.Positive_Ratio
    print("封面及表 3", "前 1% 评论份额", r.nlargest(284).sum() / r.sum())
    print(pd.crosstab(q >= .8, r >= 500))
    print("高口碑但未达规模的游戏数", {k: int(((q >= .8) & (r < k)).sum()) for k in (300, 500, 1000)})
    print("其中只有 10 至 19 条评论", ((q >= .8) & (r < 20)).sum())
    for n in (10, 100, 500):
        print("Wilson", n, proportion_confint(4*n//5, n, method="wilson"))
    print("图 2  分母、口碑达标率、规模达标率、破圈率、规模达标后的口碑达标率")
    for listed, g in d.groupby("Has_Chinese"):
        good, large = g.Positive_Ratio >= .8, g.Total_Reviews >= 500
        print(listed, len(g), good.mean(), large.mean(), g.Is_Hit.mean(), good[large].mean())
    print("表 4")
    groups = pd.cut(d.Price, [0, 2, 5, 10, 15, 20, 30, 40, 60])
    print(d.groupby(groups, observed=True).agg(
        n=("Is_Hit", "size"), median=("Total_Reviews", "median"),
        hits=("Is_Hit", "sum"), rate=("Is_Hit", "mean")))


def matrix(d: pd.DataFrame, extended: bool) -> pd.DataFrame:
    x = d[BASE].astype(float).copy()
    if extended:
        x["Price_Sq"] = x.Price**2
        x["Price_x_Multiplayer"] = x.Price * x.Has_Multiplayer
    return sm.add_constant(x, has_constant="add")


def estimate(train: pd.DataFrame, test: pd.DataFrame, label: str):
    reg = sm.OLS(train.Log_Reviews, matrix(train, True)).fit(cov_type="HC3", use_t=True)
    logit = sm.Logit(train.Is_Hit, matrix(train, False)).fit(disp=False)
    pred = reg.predict(matrix(test, True))
    prob = logit.predict(matrix(test, False))
    y = test.Is_Hit
    print(f"图 6  {label}  训练 {len(train)}  留出 {len(test)}  正例 {y.sum()}  "
          f"实际 {y.mean():.4%}  预测 {prob.mean():.4%}  偏差 {(prob.mean()-y.mean())*100:.4f} 个百分点")
    print(f"AUC {roc_auc_score(y, prob):.6f}   AP {average_precision_score(y, prob):.6f}   "
          f"R² {r2_score(test.Log_Reviews, pred):.6f}")
    if label == "随机":
        err = test.Log_Reviews - pred
        print("图 3  按预测值四等分的残差标准差", err.groupby(pd.qcut(pred, 4), observed=True).std().tolist())
        print("倍数误差中位数", np.median(np.exp(abs(err))), "两倍内比例", (abs(err) <= np.log(2)).mean())
        print("排名前十分之一的实际破圈数", y.loc[prob.nlargest(568).index].sum())
        np.testing.assert_allclose([r2_score(test.Log_Reviews, pred), roc_auc_score(y, prob)],
                                   [.2441571828, .7683361114], atol=1e-7)
    return reg, logit


def scenarios(d: pd.DataFrame, reg, logit) -> None:
    # 依次为两个主报价、未列中文、列手柄、列多人和 20 美元方案。
    base = dict.fromkeys(BASE, 0)
    base.update(Price=9.99, Language_Count=5, Game_Age=3,
                Genre_Action=1, Has_Achievements=1, Has_Chinese=1)
    cases = pd.DataFrame([base, dict(base, Price=14.99), dict(base, Has_Chinese=0),
                          dict(base, Has_Controller=1), dict(base, Has_Multiplayer=1),
                          dict(base, Price=20.)])
    z = norm.ppf(.975)
    for extended, fit, inverse in [(True, reg, np.exp), (False, logit, expit)]:
        x = matrix(cases, extended)
        assert list(x.columns) == list(fit.params.index)
        x = x.to_numpy()
        cov = fit.cov_params().to_numpy()
        eta = x @ fit.params.to_numpy()
        mu = inverse(eta)
        width = z * np.sqrt(np.diag(x @ cov @ x.T))
        print("图 7  估计、下限、上限", "典型评论量" if extended else "破圈概率")
        print(np.c_[mu, inverse(eta-width), inverse(eta+width)])
        grad = x * (mu if extended else mu*(1-mu))[:, None]
        delta = mu[1] - mu[0]
        g = grad[1] - grad[0]
        radius = z * np.sqrt(g @ cov @ g)
        print("表 10  差值及区间", delta, delta-radius, delta+radius)
        np.testing.assert_allclose(delta, 43.6703884 if extended else .04442312, atol=1e-7)
        if extended:
            a = x[1] - x[0]
            print("典型评论量比及区间", np.exp(eta[1]-eta[0]+np.array([0, -1, 1])*z*np.sqrt(a @ cov @ a)))

    same = d[d.Game_Age == 3]
    bins = np.arange(0, 51, 5)
    print("表 11 至表 12")
    for p in (9.99, 14.99, 20.):
        at = same[same.Price == p]
        action = at[at.Genre_Action == 1]
        hi = 5 * np.ceil(p/5)
        group = same[same.Price.between(hi-5, hi, inclusive="right")]
        exact = (same[BASE] == pd.Series(dict(base, Price=p))).all(axis=1)
        print(f"{p:.2f}  同档 {len(group)}  同档动作 {group.Genre_Action.sum()}  "
              f"同价 {len(at)}  同价动作 {len(action)}  完全匹配 {exact.sum()}")
        if len(action):
            print("同价动作组中位数、破圈数与破圈率",
                  action.Total_Reviews.median(), action.Is_Hit.sum(), action.Is_Hit.mean())
    counts = pd.cut(same.Price, bins).value_counts(sort=False)
    grid = pd.DataFrame([base] * 4901)
    grid["Price"] = np.arange(100, 5001)/100
    grid["typical"] = np.exp(reg.predict(matrix(grid, True)))
    grid["prob"] = logit.predict(matrix(grid, False))
    n = counts.to_numpy()[counts.index.get_indexer(grid.Price)]
    for minimum in (20, 30, 150):
        keep = grid[n >= minimum]
        print("样本数下限、两个目标的候选价", minimum,
              keep.loc[keep.typical.idxmax(), "Price"], keep.loc[keep.prob.idxmax(), "Price"])


def main() -> None:
    d = load_table()
    explore(d)
    train, test = train_test_split(d.index, test_size=.2, random_state=42, stratify=d.Is_Hit)
    reg, logit = estimate(d.loc[train], d.loc[test], "随机")
    for year in (2024, 2025):
        earlier = d.Game_Age > 2026-year
        estimate(d[earlier], d[~earlier], f"留出 {year} 年及以后")
    scenarios(d, reg, logit)


if __name__ == "__main__":
    main()
