"""发行方案输入、默认模型推理与单目标价格扫描。"""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

import config as cfg
from eda_module import BLUE, LABELS, ORANGE, TEAL
from model_io import load_model, predict

# 按美分构造网格，避免累加浮点步长时遗漏端点或当前价。
PRICES = np.arange(100, 5001) / 100
GOALS = {"典型评论量最高": "typical_reviews", "破圈概率最高": "probability"}
CHINESE = {"仅简体": 1, "仅繁体": 1, "简繁都有": 2, "未列中文": 0}
FEATURES = {
    "Has_Multiplayer": "多人或合作", "Has_Controller": "手柄",
    "Is_Early_Access": "抢先体验", "Has_Achievements": "成就",
    "Cross_Platform": "Mac 或 Linux",
}
# 当前训练集去重语言数的观测上限。
MAX_LANGUAGES = 103


def inputs():
    left, right = st.columns(2)
    price = left.slider("商店价格（美元）", 1., 50., 9.99, .01, format="%.2f")
    age = right.slider(f"观察年限（{cfg.REFERENCE_YEAR} − 发行年份）",
                       cfg.REFERENCE_YEAR - cfg.RELEASE_YEARS[1],
                       cfg.REFERENCE_YEAR - cfg.RELEASE_YEARS[0], 3)
    chinese = left.selectbox("中文支持", list(CHINESE))
    count = right.number_input("商店列出的语言总数（含中文）", 0, MAX_LANGUAGES, 5)
    st.caption("简体和繁体各计一种，任一出现即记 Has_Chinese = 1。语言总数为 0 表示商店未列语言。")
    genres = st.multiselect("题材（可多选，留空表示六类均未列出）", cfg.GENRE_COLS,
                            default=["Genre_Action"], format_func=LABELS.get)
    base = dict(Price=round(price, 2), Game_Age=age, Has_Chinese=int(CHINESE[chinese] > 0),
                Language_Count=count)
    base.update({name: int(name in genres) for name in cfg.GENRE_COLS})
    for col, (key, label) in zip(st.columns(len(FEATURES)), FEATURES.items()):
        base[key] = int(col.toggle(label, value=key == "Has_Achievements"))
    if count < CHINESE[chinese]:
        st.warning(f"选择「{chinese}」时，语言总数至少为 {CHINESE[chinese]}。请调整后再查看预测。")
        st.stop()
    return {name: base[name] for name in cfg.FEATURE_COLS_BASE}


def scan(folder, base):
    scenarios = pd.DataFrame(base, index=pd.Index(PRICES, name="Price_USD"))
    scenarios["Price"] = PRICES
    ols, reg = load_model(folder, "ols_extended")
    logit, clf = load_model(folder, "logit")
    if reg["columns"] != cfg.FEATURE_COLS_EXTENDED or clf["columns"] != cfg.FEATURE_COLS_BASE:
        raise ValueError("模型特征与 config.py 的 17 项扩展、15 项基础特征不一致")
    # predict 通过 config.make_extended_features 在每个价位重算平方项和交互项。
    result = predict(ols, reg, scenarios).join(predict(logit, clf, scenarios))
    return result, clf["threshold"]


def risk(p, threshold):
    if p < threshold:
        return "高", "error"
    if p < .5:
        return "中", "warning"
    return "低", "success"


def outcomes(current, threshold):
    reviews, p = current.typical_reviews, current.probability
    left, middle, right = st.columns(3)
    left.metric("典型累计评论（条）", f"{reviews:,.1f}", border=True)
    middle.metric("破圈概率", f"{p:.2%}", border=True)
    right.metric("销量情景（份）", f"{reviews*20:,.0f} – {reviews*55:,.0f}", border=True)
    level, style = risk(p, threshold)
    getattr(st, style)(f"**未破圈风险 · {level}**　破圈概率低于 {threshold:.2%} 为高，"
                       "达到该值但低于 50% 为中，达到 50% 为低。")
    if reviews < cfg.MIN_REVIEWS:
        st.warning("典型评论量低于样本纳入门槛。模型输出未设下限，请谨慎解读该组合。")
    st.caption("扩展 OLS 的对数预测取指数得到典型评论量。Logit 按自然比例拟合，概率未做后校准。"
               "风险分档借用训练集五折折外 Youden J 阈值与 50% 分界，仅供演示。")
    st.caption("Boxleiter 销量情景按每条评论 20–55 份换算，借用 "
               "[GameDiscoverCo 的 2021 年示例](https://newsletter.gamediscover.co/p/steam-sales-estimates-why-game-popularity)。"
               "倍率随年份和热度变化，此范围并非统计置信区间。")


def curves(result, price, best):
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=.1)
    for row, (key, label, color, fmt) in enumerate([
        ("typical_reviews", "典型评论量（条）", BLUE, ",.1f"),
        ("probability", "破圈概率", TEAL, ".2%"),
    ], 1):
        fig.add_trace(go.Scatter(x=result.index, y=result[key], name=label, mode="lines",
                                 line_color=color, hovertemplate="%{x:.2f} 美元 · %{y:" + fmt + "}<extra></extra>"),
                      row=row, col=1)
        fig.update_yaxes(title=label, row=row, col=1)
        for x, symbol, marker_color, text in [(best, "diamond", TEAL, "推荐价"),
                                               (price, "circle-open", ORANGE, "当前价")]:
            fig.add_trace(go.Scatter(x=[x], y=[result.at[x, key]], mode="markers",
                                     marker=dict(size=13, symbol=symbol, color=marker_color, line_width=2),
                                     cliponaxis=False, name=text,
                                     hovertemplate=text+" %{x:.2f} 美元 · %{y:"+fmt+"}<extra></extra>"),
                          row=row, col=1)
    fig.add_vline(x=price, line_color=ORANGE, line_dash="dash", layer="below")
    fig.add_vline(x=best, line_color=TEAL, line_dash="dot", layer="below")
    fig.update_yaxes(tickformat=".1%", row=2, col=1)
    fig.update_xaxes(range=[0, 51], tickvals=[1, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50])
    fig.update_xaxes(title="商店价格（美元）", row=2, col=1)
    fig.update_layout(template="plotly_white", height=460, showlegend=False,
                      margin=dict(l=20, r=25, t=12, b=40))
    return fig


def show_simulator(folder):
    st.caption("仅适用于 2018–2025 年发行、快照价不超过 60 美元且累计评论至少 10 条的付费独立游戏。"
               "模型估计的是快照条件下的累计表现，无法推断所有新游的首发结果。")
    base = inputs()
    result, threshold = scan(folder, base)
    price = base["Price"]
    outcomes(result.loc[price], threshold)
    st.divider()
    st.subheader("价格扫描")
    goal = st.radio("推荐目标", list(GOALS), horizontal=True)
    best = result[GOALS[goal]].idxmax()
    st.write(f"当前价 **{price:.2f} 美元**（橙色圆圈）　·　按「{goal}」推荐 **{best:.2f} 美元**（绿色菱形）")
    target = result.loc[best]
    st.write(f"该价位的典型累计评论量为 **{target.typical_reviews:,.1f} 条**，破圈概率为 **{target.probability:.2%}**。")
    st.caption("固定其他输入，在 1–50 美元内每 0.01 美元计算一次，并列取低价。"
               "高价样本稀少，网格最大值仅描述模型关联，不能据此认定提价有效或利润最高。")
    if best in (PRICES[0], PRICES[-1]):
        st.info("推荐价落在扫描边界，模型未在区间内部找到更高值。")
    st.plotly_chart(curves(result, price, best), theme=None, config={"displaylogo": False})
