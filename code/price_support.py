"""同类历史样本、候选价筛选和固定发行方案的统计区间。"""
import numpy as np
import pandas as pd
from scipy.special import expit
import streamlit as st

import config as cfg
from effects import linear_interval, robust_ols
from model_io import design

MIN_SUPPORT = 30
BINS = pd.IntervalIndex.from_breaks(range(0, 51, 5), closed="right")
PAIR = [9.99, 14.99]


@st.cache_data(show_spinner=False)
def history(path, version):
    return pd.read_csv(path, usecols=["Price", "Game_Age", *cfg.GENRE_COLS])


def support_counts(df, age, genres=()):
    mask = df.Game_Age.eq(age)
    if genres:
        mask &= df[list(genres)].eq(1).all(axis=1)
    return pd.cut(df.loc[mask, "Price"], bins=BINS).value_counts(sort=False)


def counts_at(counts, prices):
    positions = counts.index.get_indexer(prices)
    if (positions < 0).any():
        raise ValueError("价格超出历史分箱范围")
    return counts.to_numpy()[positions]


def candidates(result, counts):
    supported = result.loc[counts_at(counts, result.index) >= MIN_SUPPORT]
    if supported.empty:
        return {}
    return {field: supported[field].idxmax() for field in ("typical_reviews", "probability")}


def add_intervals(result, scenarios, folder, logit, reg, clf):
    """仅为对比方案计算逐点区间，点估计沿用模拟器同一批推理。"""
    for field, model, entry, transform in [
        ("typical_reviews", robust_ols(folder), reg, np.exp),
        ("probability", logit, clf, expit),
    ]:
        matrix = design(scenarios.loc[PAIR], entry["columns"], constant=entry["constant"])
        values = transform(linear_interval(model, matrix))
        if not np.allclose(values[:, 0], result.loc[PAIR, field], rtol=1e-8, atol=1e-10):
            raise ValueError("区间估计与模拟器预测不一致")
        result.loc[PAIR, [field + "_low", field + "_high"]] = values[:, 1:]


def show_comparison(result, counts):
    st.caption("保持题材、语言、功能及观察年限不变，仅调整价格。两组预测均来自上方曲线。")
    pair = result.loc[PAIR]
    for col, (price, row) in zip(st.columns(2), pair.iterrows()):
        with col.container(border=True):
            st.markdown(f"**{price:.2f} 美元**　·　同档 {counts.loc[price]:,} 款")
            st.write(f"典型评论量　**{row.typical_reviews:,.1f} 条**")
            st.caption(f"95% CI　{row.typical_reviews_low:,.1f} 至 {row.typical_reviews_high:,.1f} 条")
            st.write(f"破圈概率　**{row.probability:.2%}**")
            st.caption(f"95% CI　{row.probability_low:.2%} 至 {row.probability_high:.2%}")
            if counts.loc[price] < MIN_SUPPORT:
                st.warning("样本稀疏，仅作展示。")
    delta = pair.iloc[1] - pair.iloc[0]
    st.info(f"14.99 相对 9.99 美元　·　典型评论量 **{delta.typical_reviews:+,.1f} 条**　·　"
            f"破圈概率 **{100 * delta.probability:+.2f} 个百分点**")
    st.caption("逐点 95% CI：扩展 OLS 用 HC3 协方差，Logit 用参数协方差；区间不构成两方案差值区间。"
               "快照价格关联不是提价因果效应。")
