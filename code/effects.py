"""基于训练参数及其协方差的点估计与逐点区间。"""
import json

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import statsmodels.api as sm
from scipy.stats import t

import ui
from config import FEATURE_COLS_EXTENDED, ROOT, CLEAN_DATA_PATH
from eda_module import LABELS, BLUE, TEAL, ORANGE
from model_io import load_model
from modeling_data import load_modeling_split


@st.cache_resource(show_spinner=False)
def training_inference(data, version, split_id, digest):
    # joblib 中的 OLS 用于点预测，HC3 需按原切分重建。
    split = load_modeling_split(data)
    if split.manifest["split_id"] != split_id or split.manifest["dataset_sha256"] != digest:
        raise ValueError("训练数据与模型索引不一致")
    x = sm.add_constant(split.train.X_extended.astype(float), has_constant="add")
    return sm.OLS(split.train.y_reg, x).fit(cov_type="HC3", use_t=True)


def robust_ols(folder):
    data = ROOT / CLEAN_DATA_PATH
    index = json.loads((folder / "model_index.json").read_text(encoding="utf8"))
    return training_inference(data, data.stat().st_mtime_ns, index["split_id"], index["dataset_sha256"])


def linear_interval(model, matrix):
    x = np.asarray(matrix, dtype=float)
    center = x @ np.asarray(model.params)
    critical = t.ppf(.975, model.df_resid) if model.use_t else 1.959964
    radius = critical * np.sqrt(np.maximum(0, ((x @ np.asarray(model.cov_params())) * x).sum(axis=1)))
    return np.column_stack([center, center - radius, center + radius])


def price_effect(model, prices, multiplayer):
    # 加价一美元时，平方项的增量为 2p+1，交互项增量为多人指示变量。
    prices = np.asarray(prices)
    contrast = pd.DataFrame(0., index=range(len(prices)), columns=["const", *FEATURE_COLS_EXTENDED])
    contrast["Price"] = 1
    contrast["Price_Sq"] = 2 * prices + 1
    contrast["Price_x_Multiplayer"] = multiplayer
    return 100 * np.expm1(linear_interval(model, contrast))


NAMES = {**LABELS, "Price": "价格 +1 美元", "Language_Count": "语言数 +1 种",
         "Game_Age": "发行年限 +1 年", "Has_Chinese": "中文支持", "Has_Multiplayer": "多人或合作"}
FOCUS = ["Has_Chinese", "Price", "Has_Multiplayer", "Is_Early_Access"]


def probability_after(p, odds_ratio):
    return p * odds_ratio / (1 - p + p * odds_ratio)


def review_effects(ols, model, price):
    simple = ols.drop(["const", "Price", "Price_Sq", "Price_x_Multiplayer", "Has_Multiplayer"])
    pct = 100 * np.expm1(simple[["estimate", "ci_low", "ci_high"]])
    contrast = pd.DataFrame(0., index=[0], columns=["const", *FEATURE_COLS_EXTENDED])
    contrast["Has_Multiplayer"] = 1
    contrast["Price_x_Multiplayer"] = price
    pct.loc["Has_Multiplayer"] = 100 * np.expm1(linear_interval(model, contrast)[0])
    return pct


def forest(values, *, odds):
    """三列依次为估计、下限和上限。灰色空心点保留包含无差异值的项。"""
    order = [key for key in FOCUS if key in values.index]
    rows = values.loc[order + [key for key in values.index if key not in order]]
    ref = 1 if odds else 0
    unit = "" if odds else "%"
    fig = go.Figure()
    for term, (mid, lo, hi) in rows.iterrows():
        label = NAMES[term]
        neutral = lo <= ref <= hi
        color = "#687789" if neutral else TEAL if mid > ref else ORANGE
        if odds:
            # 避免将接近 1 的区间端点舍入为恰好 1。
            digits = 5 if min(abs(lo-1), abs(hi-1)) < .0005 else 3
            interval = f"{mid:.3f}  [{lo:.{digits}f}, {hi:.{digits}f}]"
        else:
            interval = f"{mid:+.2f}%  [{lo:+.2f}, {hi:+.2f}]"
        fig.add_scatter(x=[mid], y=[label], mode="markers", name=label,
                        marker=dict(size=9, color=color, symbol="circle-open" if neutral else "circle"),
                        error_x=dict(type="data", array=[hi-mid], arrayminus=[mid-lo], color=color),
                        hovertemplate=f"{label} · {mid:.4f}{unit}<br>95% CI [{lo:.5f}, {hi:.5f}]{unit}<extra></extra>")
        fig.add_annotation(x=1.035, xref="paper", y=label, text=interval, showarrow=False,
                           xanchor="left", font=dict(size=12, color=color))
    fig.add_vline(x=ref, line_dash="dot", line_color="#687789")
    fig.add_annotation(x=1.035, xref="paper", y=1.035, yref="paper", xanchor="left", yanchor="bottom",
                       text="OR  [95% CI]" if odds else "变化  [95% CI，%]", showarrow=False)
    fig.update_yaxes(autorange="reversed", showgrid=False, automargin=True)
    if odds:
        fig.update_xaxes(type="log", tickvals=[.6, .8, 1, 1.5, 2, 3, 4], title="破圈优势倍数 OR（对数轴）")
    else:
        fig.update_xaxes(ticksuffix="%", title="典型累计评论量的相对变化")
    fig.update_layout(showlegend=False, height=470, margin=dict(l=10, r=245, t=35, b=50))
    return fig


def price_curve(model, selected):
    prices = np.unique(np.r_[np.arange(1, 50, .25), selected])
    fig = go.Figure()
    for flag, label, color in [(0, "无多人模式", TEAL), (1, "有多人模式", BLUE)]:
        mid, low, high = price_effect(model, prices, flag).T
        fig.add_scatter(x=np.r_[prices, prices[::-1]], y=np.r_[low, high[::-1]], fill="toself",
                        line_color=color, line_width=0, opacity=.18, hoverinfo="skip",
                        legendgroup=label, showlegend=False)
        fig.add_scatter(x=prices, y=mid, name=label, line_color=color, mode="lines",
                        legendgroup=label, customdata=np.column_stack([low, high]),
                        hovertemplate=label+" %{y:+.2f}%  [%{customdata[0]:+.2f}, %{customdata[1]:+.2f}]<extra></extra>")
    fig.add_hline(y=0, line_dash="dot")
    fig.add_vline(x=selected, line_dash="dash", line_color=ORANGE)
    fig.update_layout(hovermode="x unified", xaxis_title="起始价（美元）", yaxis_title="典型评论量变化",
                      yaxis_ticksuffix="%", legend_orientation="h", legend_y=1.15,
                      height=365, margin=dict(l=10, r=20, t=45, b=45))
    return fig


def chart(fig):
    fig.update_layout(template="plotly_white")
    st.plotly_chart(ui.style_figure(fig), theme=None, config={"displaylogo": False})


def show_effects(folder):
    odds = pd.read_csv(folder / "logit_coefficients.csv").set_index("term")
    ols = pd.read_csv(folder / "ols_extended_coefficients.csv").set_index("term")
    examples = pd.read_csv(folder / "regression_price_effects.csv")
    model = robust_ols(folder)
    if not np.allclose(ols.loc[model.params.index, "estimate"], model.params):
        raise ValueError("扩展 OLS 系数与训练切分不一致")
    logit_model, _ = load_model(folder, "logit")
    if not np.allclose(np.exp(logit_model.params.loc[odds.index]), odds.odds_ratio):
        raise ValueError("Logit 系数与模型不一致")
    st.caption("比较固定其余变量；题材与功能以「未列出」为参照。"
               "结果描述商店快照中的条件关联，不控制营销投入与制作质量。")
    logit, reviews, prices = st.tabs(["破圈优势 · Logit", "评论量变化 · OLS", "定价效应 · 每加 1 美元"])
    with logit:
        cn = odds.loc["Has_Chinese"]
        st.write(f"语言总数相同时，列有中文（简体或繁体）的游戏，破圈优势为未列中文的 **{cn.odds_ratio:.2f} 倍**"
                 f"（95% CI {cn.or_ci_low:.2f}–{cn.or_ci_high:.2f}）。")
        st.caption("OR = p / (1 − p)。虚线为 OR = 1，空心点表示 95% 区间包含 1；抢先体验的区间跨过 1。")
        chart(forest(odds.drop("const")[["odds_ratio", "or_ci_low", "or_ci_high"]], odds=True))
        p = st.slider("假设未列中文时的破圈概率（%）", 1, 99, 10) / 100
        q = probability_after(p, cn.odds_ratio)
        st.write(f"按中文支持的 OR 换算，破圈概率从 {p:.0%} 变为 **{q:.2%}**，差 {100*(q-p):+.2f} 个百分点。"
                 "起点概率可自行调整。")
    with reviews:
        pct = review_effects(ols, model, 9.99)
        st.write(f"在 **9.99 美元** 时，多人或合作游戏相对无多人模式的典型评论量变化为 "
                 f"**{pct.at['Has_Multiplayer','estimate']:+.2f}%**，已计入价格与多人模式的交互项。")
        st.caption("变化率 = exp(对数预测差) − 1。空心点表示 HC3 区间包含 0；"
                   "抢先体验与策略题材的方向不确定。")
        chart(forest(pct, odds=False))
    with prices:
        grid = sorted(examples.from_usd.unique().tolist())
        start = st.radio("选择起始价（美元），比较加价 1 美元后的典型评论量变化",
                         grid, index=grid.index(9.99), horizontal=True)
        left, right = st.columns(2)
        for flag, col, label in [(0, left, "无多人模式"), (1, right, "有多人模式")]:
            mid, lo, hi = price_effect(model, np.array([start]), flag)[0]
            col.metric(f"{label} · {start:.2f} → {start+1:.2f} 美元", f"{mid:+.2f}%", border=True)
            col.caption(f"95% 置信区间  {lo:+.2f}% 至 {hi:+.2f}%")
        chart(price_curve(model, start))
        st.caption("橙线为起始价，阴影为逐点 HC3 95% 置信区间。高价区样本稀疏，曲线过零处不等于最优定价。")
        st.write("固定多人状态，从价格 P 加价 1 美元时，价格平方项增加 2P + 1，"
                 "价格与多人交互项增加 0 或 1。两项和价格主效应共同决定变化率。")
    with st.expander("查看原始系数、显著性与价格情景"):
        for name, table in [("Logit", odds), ("扩展 OLS · HC3", ols), ("训练侧价格情景", examples)]:
            st.write(name)
            st.dataframe(table)
