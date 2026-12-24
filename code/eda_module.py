"""无文件读写、无 Streamlit 依赖。每个 plot 函数返回 Plotly Figure 与中文结论。"""
from html import escape

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from scipy import integrate, special, stats
from statsmodels.stats.proportion import proportion_confint

from config import FEATURE_COLS_BASE, GENRE_COLS, TARGET_CLF, TARGET_REG, HIT_POSITIVE_RATIO, MIN_REVIEWS

TEAL, BLUE, ORANGE = "#08766f", "#38598c", "#bc612c"
LABELS = dict(zip(GENRE_COLS, ["冒险", "休闲", "动作", "模拟", "角色扮演", "策略"]))
LABELS.update({
    "Price": "价格", "Price_Sq": "价格平方", "Price_x_Multiplayer": "价格×多人",
    "Has_Chinese": "中文", "Language_Count": "语言数", "Is_Early_Access": "抢先体验",
    "Has_Multiplayer": "多人", "Has_Controller": "控制器", "Has_Achievements": "成就",
    "Cross_Platform": "跨平台", "Game_Age": "发行年限",
    TARGET_REG: "对数评论数", TARGET_CLF: "破圈",
})


def _finish(fig, title, metrics, conclusion, height=435):
    # meta 同时供批处理导出，保证报告与图上的统计量同源。
    fig.update_layout(template="plotly_white", title=title, height=height,
                      font=dict(family="Microsoft YaHei, Noto Sans CJK SC, sans-serif"),
                      margin=dict(l=55, r=30, t=76, b=65), meta=metrics)
    fig.update_xaxes(automargin=True)
    fig.update_yaxes(automargin=True)
    return fig, conclusion


def plot_log_transform_comparison(df):
    raw, logged = df["Total_Reviews"], df[TARGET_REG]
    a, b = float(raw.skew()), float(logged.skew())
    # 原尺度最后一柱收纳长尾，所有游戏均计入。整数箱以左闭右开计数。
    step = max(1, int(np.ceil(raw.quantile(.95) / 20)))
    edges = np.arange(0, 21) * step
    counts, _ = np.histogram(raw, bins=np.append(edges, np.inf))
    labels = [f"{lo}–{hi-1}" for lo, hi in zip(edges[:-1], edges[1:])] + [f"≥{edges[-1]}"]
    fig = make_subplots(rows=1, cols=2, subplot_titles=("累计评论数（末柱合并长尾）", "自然对数"))
    fig.update_annotations(font_size=13)
    fig.add_trace(go.Bar(x=labels, y=counts, marker_color=BLUE,
                         hovertemplate="评论数 %{x}<br>游戏 %{y:,} 款<extra></extra>"), 1, 1)
    hist, bounds = np.histogram(logged, bins=32)
    fig.add_trace(go.Bar(x=(bounds[:-1] + bounds[1:]) / 2, y=hist,
                         width=np.diff(bounds) * .93, marker_color=TEAL,
                         customdata=list(zip(bounds[:-1], bounds[1:])),
                         hovertemplate="对数区间 %{customdata[0]:.2f}–%{customdata[1]:.2f}<br>游戏 %{y:,} 款<extra></extra>"), 1, 2)
    fig.update_xaxes(tickmode="array", tickvals=labels[::5], tickangle=-90,
                     ticklabelstandoff=10, row=1, col=1)
    fig.update_yaxes(title_text="游戏数（款）", row=1, col=1)
    fig.update_layout(showlegend=False)
    metrics = dict(n=len(df), raw_skew=a, log_skew=b, overflow_start=int(edges[-1]),
                   overflow_n=int(counts[-1]))
    direction = "减弱" if abs(b) < abs(a) else "未减弱"
    return _finish(fig, "评论热度的长尾与对数变换", metrics,
                   f"{len(df):,} 款游戏的样本偏度从 {a:.3f} 变为 {b:.3f}，分布的不对称程度{direction}。")


def plot_price_vs_reviews(df):
    edges = [0, 2, 5, 10, 15, 20, 30, 40, 60]
    buckets = pd.cut(df["Price"], edges)
    grouped = df.groupby(buckets, observed=True)[TARGET_REG].agg(["size", "mean"])
    bins = [dict(interval=f"({b.left}, {b.right}]", n=int(r["size"]), mean=float(r["mean"]))
            for b, r in grouped.iterrows()]
    best = max(bins, key=lambda b: b["mean"])
    trend = stats.spearmanr(df["Price"], df[TARGET_REG])
    fig = go.Figure(go.Scatter(x=[b["interval"] for b in bins], y=[b["mean"] for b in bins],
                               customdata=[b["n"] for b in bins], mode="lines+markers",
                               line=dict(color=TEAL, width=3), marker=dict(size=9),
                               hovertemplate="价格 %{x} 美元<br>平均对数评论数 %{y:.3f}<br>样本 %{customdata:,} 款<extra></extra>"))
    fig.update_xaxes(title="价格区间（美元，左开右闭）", type="category")
    fig.update_yaxes(title="平均对数评论数")
    rho = float(trend.statistic)
    dof = len(df) - 2
    score = rho * np.sqrt(dof / (1-rho**2))
    p = _probability(_student_logp(score, dof, trend.pvalue))
    metrics = dict(bins=bins, spearman_rho=rho, p=p)
    return _finish(fig, "不同价格区间的平均评论热度", metrics,
                   f"{best['interval']} 美元组均值最高，为 {best['mean']:.3f}（{best['n']:,} 款）。"
                   f"逐款价格与热度的 Spearman ρ = {rho:.3f}（双侧 p = {p}）。")


def _student_logp(t, dof, scipy_p):
    """双侧 Student t 尾概率。极小尾部先除以 t 点的密度再积分。"""
    if scipy_p > np.finfo(float).tiny:
        return np.log(scipy_p)
    t = abs(t)
    scale = dof + t*t
    def relative_density(h):
        return np.exp(-.5 * (dof + 1) * np.log1p(h * (2*t + h) / scale))
    tail, _ = integrate.quad(relative_density, 0, np.inf, epsabs=1e-14)
    return np.log(2 * tail) + stats.t.logpdf(t, dof)


def _probability(logp):
    """用十进制科学计数字符串保留超出浮点范围的 p 值。"""
    power = logp / np.log(10)
    exponent = int(np.floor(power))
    return f"{10**(power-exponent):.7f}e{exponent:+d}"


def _group_test(chinese, other):
    if min(len(chinese), len(other)) < 2:
        raise ValueError("中文支持检验需要每组至少两款游戏")
    u = stats.mannwhitneyu(chinese, other, alternative="two-sided", method="asymptotic",
                           use_continuity=True)
    t = stats.ttest_ind(chinese, other, equal_var=False)
    # 与 SciPy 渐近 U 检验一致：并列秩方差修正、双侧、0.5 连续性修正。
    n1, n0 = len(chinese), len(other)
    n = n1 + n0
    _, ties = np.unique(np.concatenate((chinese, other)), return_counts=True)
    ties = ties.astype(float)
    var_u = n1*n0/12 * (n + 1 - (ties**3 - ties).sum() / (n*(n-1)))
    z = max(0, abs(u.statistic - n1*n0/2) - .5) / np.sqrt(var_u)
    log_u = np.log(2) + special.log_ndtr(-z)
    log_t = _student_logp(t.statistic, t.df, t.pvalue)
    return dict(n_without=n0, n_with=n1, median_without=float(other.median()),
                median_with=float(chinese.median()), median_difference=float(chinese.median()-other.median()),
                u=float(u.statistic), z=float(z), mann_whitney_p=_probability(log_u),
                welch_t=float(t.statistic), welch_df=float(t.df), welch_p=_probability(log_t),
                mean_difference=float(chinese.mean()-other.mean()))


def plot_chinese_impact(df):
    groups = [df.loc[df["Has_Simplified_Chinese"].eq(i), TARGET_REG] for i in (0, 1)]
    other, chinese = groups
    metrics = _group_test(chinese, other)
    any_zh = df["Has_Chinese"].eq(1)
    metrics["any_chinese"] = _group_test(df.loc[any_zh, TARGET_REG], df.loc[~any_zh, TARGET_REG])
    fig = go.Figure()
    for vals, name, color in zip(groups, ["未列简体中文", "支持简体中文"], [BLUE, TEAL]):
        fig.add_trace(go.Box(y=vals, name=name, boxpoints=False, marker_color=color,
                             hovertemplate=name + "<br>对数评论数 %{y:.3f}<extra></extra>"))
    fig.update_yaxes(title="对数评论数")
    fig.update_layout(showlegend=False)
    return _finish(fig, "简体中文支持与评论热度", metrics,
                   f"支持组与未列组的对数评论数中位数分别为 {metrics['median_with']:.3f} 和 "
                   f"{metrics['median_without']:.3f}，差值为 {metrics['median_difference']:+.3f}。"
                   f"双侧 Mann–Whitney U 检验 p = {metrics['mann_whitney_p']}，"
                   f"Welch 均值检验 p = {metrics['welch_p']}。")


def plot_genre_landscape(df):
    rows = []
    for col in GENRE_COLS:
        games = df.loc[df[col].eq(1)]
        if games.empty:
            continue
        hits = int(games[TARGET_CLF].sum())
        lo, hi = proportion_confint(hits, len(games), method="wilson")
        rows.append(dict(genre=LABELS[col], column=col, n=len(games), hits=hits,
                         mean=float(games[TARGET_REG].mean()), rate=hits / len(games),
                         low=float(lo), high=float(hi)))
    if not rows:
        raise ValueError("当前样本未覆盖配置中的六类题材")
    rows.sort(key=lambda r: -r["n"])
    x = [r["genre"] for r in rows]
    fig = make_subplots(rows=1, cols=3, shared_yaxes=True,
                        subplot_titles=("游戏数（款）", "平均对数评论数", "破圈率及 95% 区间"))
    fig.update_annotations(font_size=13)
    for i, (key, fmt, title, color) in enumerate([
        ("n", ",d", "游戏数", BLUE), ("mean", ".3f", "平均热度", TEAL),
        ("rate", ".2%", "破圈率", ORANGE)
    ], 1):
        values = [r[key] for r in rows]
        error = None if key != "rate" else dict(type="data", symmetric=False,
                    array=[r["high"]-r["rate"] for r in rows], arrayminus=[r["rate"]-r["low"] for r in rows])
        fig.add_trace(go.Bar(x=values, y=x, orientation="h", marker_color=color, error_x=error,
                             hovertemplate="%{y}<br>"+title+" %{x:"+fmt+"}<extra></extra>"), 1, i)
    fig.update_xaxes(tickformat=".0%", row=1, col=3)
    fig.update_yaxes(autorange="reversed")
    fig.update_layout(showlegend=False)
    hot, hit = [max(rows, key=lambda r: r[k]) for k in ("mean", "rate")]
    return _finish(fig, "六类题材的规模、热度与破圈率", dict(genres=rows),
                   f"{x[0]}收录最多（{rows[0]['n']:,} 款），{hot['genre']}的平均对数评论数最高"
                   f"（{hot['mean']:.3f}），{hit['genre']}的破圈率最高（{hit['hits']:,}/{hit['n']:,}"
                   f" = {hit['rate']:.2%}）。误差线：Wilson 95% 区间；题材可重叠。")


def plot_feature_heatmap(df, cols):
    features = [c for c in dict.fromkeys(cols) if c not in (TARGET_REG, TARGET_CLF)]
    if not features:
        raise ValueError("热力图至少需要一个数值特征")
    columns = features + [TARGET_REG, TARGET_CLF]
    corr = df[columns].corr()
    if corr.isna().any().any():
        raise ValueError("相关系数未定义，请检查输入列是否恒定或缺少观测")
    labels = [LABELS.get(c, c) for c in columns]
    fig = go.Figure(go.Heatmap(z=corr.to_numpy(), x=labels, y=labels, zmin=-1, zmax=1,
                               colorscale=[[0, BLUE], [.5, "#faf9f5"], [1, "#ae4a37"]],
                               colorbar=dict(title=dict(text="Pearson r", side="right"), thickness=14),
                               hovertemplate="%{y} × %{x}<br>r = %{z:.3f}<extra></extra>"))
    fig.update_xaxes(tickangle=-90)
    fig.update_yaxes(autorange="reversed")
    strongest = {}
    for target in (TARGET_REG, TARGET_CLF):
        r = corr.loc[features, target]
        key = r.abs().idxmax()
        strongest[target] = dict(feature=key, r=float(r[key]))
    a, b = strongest[TARGET_REG], strongest[TARGET_CLF]
    return _finish(fig, "发售方案与两个结果指标的 Pearson 相关", dict(strongest=strongest, matrix=corr.to_dict()),
                   f"所选特征中，与对数评论数、破圈标签绝对相关最强的分别为{LABELS.get(a['feature'], a['feature'])}"
                   f"（r = {a['r']:.3f}）和{LABELS.get(b['feature'], b['feature'])}（r = {b['r']:.3f}）。",
                   height=620)


def plot_cleaning_funnel(summary):
    stages = summary["funnel"]
    largest = max(stages[1:], key=lambda s: s["removed"])
    fig = go.Figure(go.Bar(x=[s["remaining"] for s in stages], y=[s["stage"] for s in stages],
                           text=[f"{s['remaining']:,}" for s in stages], textposition="auto",
                           orientation="h", marker_color=TEAL, customdata=[s["removed"] for s in stages],
                           hovertemplate="%{y}<br>保留 %{x:,} 款<br>本步剔除 %{customdata:,} 款<extra></extra>"))
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(title="保留游戏数（款）")
    return _finish(fig, "从原始条目到研究样本", dict(stages=stages),
                   f"从 {stages[0]['remaining']:,} 条保留 {stages[-1]['remaining']:,} 款，"
                   f"占 {stages[-1]['remaining']/stages[0]['remaining']:.2%}。"
                   f"“{largest['stage']}”这一步剔除最多，共 {largest['removed']:,} 条。")


def plot_review_quadrants(df, review_threshold=500, ratio_threshold=HIT_POSITIVE_RATIO):
    """按累计评论规模和口碑划分全部纳入样本，阈值归入高组。"""
    n = len(df)
    if (not n or not df.Positive_Ratio.between(0, 1).all()
            or not df.Total_Reviews.ge(MIN_REVIEWS).all() or not np.isfinite(df.Total_Reviews).all()):
        raise ValueError("请使用符合纳入条件的非空样本")
    good = df.Positive_Ratio >= ratio_threshold
    popular = df.Total_Reviews >= review_threshold
    if TARGET_CLF in df and not df[TARGET_CLF].eq((good & popular).astype(int)).all():
        raise ValueError("四象限阈值与 Is_Hit 标签不一致")
    groups = [
        ("叫好不叫座", good & ~popular, ORANGE),
        ("叫好又叫座", good & popular, TEAL),
        ("两项均未达标", ~good & ~popular, "#8394aa"),
        ("叫座不叫好", ~good & popular, BLUE),
    ]
    fig = go.Figure()
    counts = {}
    for name, mask, color in groups:
        subset = df.loc[mask]
        counts[name] = len(subset)
        fig.add_trace(go.Scattergl(
            x=subset.Total_Reviews, y=subset.Positive_Ratio, mode="markers",
            marker=dict(size=5, color=color, opacity=.42),
            name=f"{name} · {len(subset):,} 款 ({len(subset)/n:.2%})",
            text=subset.get("Name"),
            hovertemplate=("%{text}<br>" if "Name" in df else "") +
                          "累计评论 %{x:,} 条<br>好评率 %{y:.2%}<extra>" + name + "</extra>"))
    # 隐藏图例组时仍保持原始坐标范围和全样本分母。
    upper = max(df.Total_Reviews.max(), review_threshold * 2)
    fig.update_xaxes(type="log", title="累计评论量（条，对数刻度）",
                     range=[np.log10(MIN_REVIEWS)-.06, np.log10(upper)+.06],
                     tickvals=[MIN_REVIEWS, 100, review_threshold, 2000, 10000, 100000, 1000000], tickformat=",")
    fig.update_yaxes(title="好评率", range=[-.02, 1.03], dtick=.2, tickformat=".0%")
    fig.add_vline(x=review_threshold, line_color="#304459", line_dash="dash")
    fig.add_hline(y=ratio_threshold, line_color="#304459", line_dash="dash")
    fig.update_layout(legend=dict(orientation="h", y=-.21, x=0, itemsizing="constant",
                                  entrywidth=.48, entrywidthmode="fraction"))
    count = counts["叫好不叫座"]
    conclusion = (f"纳入的 {n:,} 款游戏中，{count:,} 款（{count/n:.2%}）好评率达到 {ratio_threshold:.0%}，"
                  f"累计评论却不足 {review_threshold:,} 条。")
    note = (f"已剔除评论不足 {MIN_REVIEWS} 条的游戏；占比分母为全部纳入游戏。"
            "「叫座」指评论规模，不等同于销量或收入。")
    meta = dict(n=n, counts=counts, shares={k: v/n for k, v in counts.items()},
                review_threshold=review_threshold, ratio_threshold=ratio_threshold, note=note)
    return _finish(fig, f"叫好不叫座？  ·  {ratio_threshold:.0%} 好评率 × {review_threshold:,} 条评论",
                   meta, conclusion, height=485)


def opening_html(figure, conclusion):
    """内嵌 Plotly，答辩现场可离线打开。"""
    meta = figure.layout.meta
    slide = go.Figure(figure)
    slide.update_layout(title=None, margin_t=12)
    chart = slide.to_html(full_html=False, include_plotlyjs=True, config={"displaylogo": False})
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Steam 独立游戏 · 叫好不叫座？</title>
    <style>
    body{{max-width:1120px;margin:3vh auto;padding:0 4vw;color:#20364a;font:17px/1.6 "Microsoft YaHei",sans-serif}}
    header{{color:#08766f;font-weight:bold;border-top:5px solid;padding-top:14px}}
    h1{{font-size:clamp(28px,4vw,50px);line-height:1.3;margin:18px 0 8px}}
    strong{{color:#bc612c}} p{{margin:0 0 18px;font-size:20px}}
    footer{{font-size:15px;color:#526479;border-top:1px solid #cbd8dd;padding-top:12px}}
    </style></head><body>
    <header>Steam 付费独立游戏　 /　 2018–2025 年发行　 /　 快照价不超过 60 美元</header>
    <h1><strong>{meta['shares']['叫好不叫座']:.2%}</strong> 的游戏「叫好不叫座」</h1>
    <p>{escape(conclusion)}</p>{chart}<footer>{escape(meta['note'])}</footer></body></html>"""


def analysis_summary(df, prep):
    """调用公开图表入口，提取图上的精确统计量与原文结论。"""
    result = {}
    for func, args in [
        (plot_log_transform_comparison, (df,)), (plot_price_vs_reviews, (df,)),
        (plot_chinese_impact, (df,)), (plot_genre_landscape, (df,)),
        (plot_feature_heatmap, (df, FEATURE_COLS_BASE)), (plot_cleaning_funnel, (prep,)),
        (plot_review_quadrants, (df,)),
    ]:
        fig, conclusion = func(*args)
        result[func.__name__] = dict(statistics=fig.layout.meta, conclusion=conclusion)
    return result
