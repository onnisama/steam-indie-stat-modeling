"""Export report / slide figures from the published artifacts."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

ROOT = Path(__file__).resolve().parents[1]
CODE = ROOT / "code"
ART = CODE / "artifacts"
OUT = ROOT / "deliverables" / "figures"
sys.path.insert(0, str(CODE))

import config as cfg  # noqa: E402
import eda_module as eda  # noqa: E402
import effects  # noqa: E402
from price_support import MIN_SUPPORT, support_counts  # noqa: E402

FONT = '"Noto Sans SC", "Microsoft YaHei", sans-serif'
TITLE_FONT = '"Noto Serif SC", "STSong", serif'
COLORS = ["#0B6A5E", "#3E5C78", "#C25A2E", "#C2A24A", "#6E8E7E", "#8C5A6E"]
MODEL_LABELS = {
    "logit": "Logit", "lda": "LDA", "decision_tree": "决策树",
    "random_forest_classifier": "随机森林", "decision_tree_balanced": "决策树（加权）",
    "random_forest_classifier_balanced": "随机森林（加权）",
}
REG_LABELS = {
    "ols_base": "基础 OLS", "ols_extended": "扩展 OLS", "ridge": "Ridge",
    "lasso": "Lasso", "random_forest_regressor": "随机森林",
}


def polish(fig, title=None, height=None, width=None):
    fig.update_layout(
        template="plotly_white",
        paper_bgcolor="#FCF9F1",
        plot_bgcolor="#FCF9F1",
        font=dict(family=FONT, size=14, color="#24352D"),
        title_font=dict(family=TITLE_FONT, size=22, color="#17251F"),
        colorway=COLORS,
        hoverlabel=dict(bgcolor="#FCF9F1", bordercolor="#D6CBB7", font=dict(color="#17251F")),
        legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(size=12)),
    )
    fig.update_xaxes(gridcolor="rgba(23,37,31,.08)", linecolor="rgba(23,37,31,.25)")
    fig.update_yaxes(gridcolor="rgba(23,37,31,.08)", linecolor="rgba(23,37,31,.25)")
    if title:
        fig.update_layout(title=title)
    if height:
        fig.update_layout(height=height)
    if width:
        fig.update_layout(width=width)
    return fig


def save(fig, name, width=1100, height=600):
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / name
    fig.write_image(path, width=width, height=height, scale=2)
    print(path.name, path.stat().st_size)


def main():
    df = pd.read_csv(ROOT / cfg.CLEAN_DATA_PATH, keep_default_na=False)
    prep = json.loads((ART / "preprocessing_summary.json").read_text(encoding="utf-8"))
    for fn, args, name, size in [
        (eda.plot_cleaning_funnel, (prep,), "funnel.png", (1100, 520)),
        (eda.plot_log_transform_comparison, (df,), "distribution.png", (1100, 500)),
        (eda.plot_review_quadrants, (df,), "quadrants.png", (1100, 560)),
        (eda.plot_price_vs_reviews, (df,), "price_heat.png", (1100, 540)),
        (eda.plot_chinese_impact, (df,), "chinese.png", (1100, 540)),
        (eda.plot_genre_landscape, (df,), "genre.png", (1100, 540)),
        (eda.plot_feature_heatmap, (df, cfg.FEATURE_COLS_BASE), "heatmap.png", (1100, 640)),
    ]:
        fig, _ = fn(*args)
        polish(fig)
        save(fig, name, *size)

    roc = pd.read_csv(ART / "classification_roc.csv")
    roc["模型"] = roc.model.map(MODEL_LABELS)
    fig = px.line(roc, x="fpr", y="tpr", color="模型", hover_data=["score_threshold"],
                  labels={"fpr": "假阳性率", "tpr": "真阳性率"}, color_discrete_sequence=COLORS,
                  title="测试集 ROC 曲线")
    fig.add_shape(type="line", x0=0, x1=1, y0=0, y1=1, line_dash="dot", line_color="#88919e")
    polish(fig, height=540)
    save(fig, "roc.png", 1100, 540)

    cal = pd.read_csv(ART / "classification_calibration.csv")
    cal = cal[cal.model.isin(["logit", "lda", "random_forest_classifier",
                              "random_forest_classifier_balanced"])].copy()
    cal["模型"] = cal.model.map(MODEL_LABELS)
    fig = px.line(cal, x="mean_probability", y="fraction_positive", color="模型",
                  labels={"mean_probability": "平均预测概率", "fraction_positive": "实际破圈率"},
                  color_discrete_sequence=COLORS, title="校准曲线（保留集等频分箱）")
    fig.add_shape(type="line", x0=0, x1=1, y0=0, y1=1, line_dash="dot", line_color="#88919e")
    polish(fig, height=540)
    save(fig, "calibration.png", 1100, 540)

    reg = json.loads((ART / "regression_metrics.json").read_text(encoding="utf-8"))
    rows = [{"模型": REG_LABELS[k], "测试 R²": v["test"]["r2"], "测试 RMSE": v["test"]["rmse"]}
            for k, v in reg.items()]
    reg_df = pd.DataFrame(rows).sort_values("测试 R²", ascending=True)
    fig = make_subplots(rows=1, cols=2, subplot_titles=("测试 R²", "测试 RMSE"))
    fig.add_trace(go.Bar(y=reg_df["模型"], x=reg_df["测试 R²"], orientation="h",
                         text=[f"{x:.3f}" for x in reg_df["测试 R²"]], textposition="outside",
                         marker_color="#0B6A5E", name="测试 R²"), row=1, col=1)
    fig.add_trace(go.Bar(y=reg_df["模型"], x=reg_df["测试 RMSE"], orientation="h",
                         text=[f"{x:.3f}" for x in reg_df["测试 RMSE"]], textposition="outside",
                         marker_color="#C25A2E", name="测试 RMSE"), row=1, col=2)
    fig.update_xaxes(range=[0, 0.4], row=1, col=1)
    fig.update_xaxes(range=[0, 1.65], row=1, col=2)
    fig.update_yaxes(showticklabels=False, row=1, col=2)
    fig.update_layout(title="回归模型保留集表现", showlegend=False)
    polish(fig, height=480)
    save(fig, "regression_models.png", 1100, 480)

    curve = effects.price_curve(effects.robust_ols(ART), 9.99)
    curve.update_layout(title="固定其他输入，起始价每加 $1 的典型评论量变化")
    polish(curve, height=470)
    save(curve, "price_curve.png", 1100, 470)

    odds = pd.read_csv(ART / "logit_coefficients.csv").set_index("term").drop("const")
    fig = effects.forest(odds[["odds_ratio", "or_ci_low", "or_ci_high"]], odds=True)
    fig.update_layout(title="Logit 破圈优势比与 95% 置信区间")
    polish(fig, height=520)
    save(fig, "odds_forest.png", 1100, 520)

    ols = pd.read_csv(ART / "ols_extended_coefficients.csv").set_index("term")
    pct = effects.review_effects(ols, effects.robust_ols(ART), 9.99)
    fig = effects.forest(pct, odds=False)
    fig.update_layout(title="扩展 OLS 典型评论量百分比效应（95% CI）")
    polish(fig, height=520)
    save(fig, "ols_forest.png", 1100, 520)

    sens = json.loads((ART / "sensitivity_metrics.json").read_text(encoding="utf-8"))["scopes"]
    scopes = list(sens)
    names = ["累计评论 ≥ 10 条", "含 0–9 条评论"]
    fig = make_subplots(rows=1, cols=3, subplot_titles=("ROC-AUC", "平均精确率 AP", "Brier"))
    for col, field in enumerate(["roc_auc", "average_precision", "brier"], 1):
        vals = [sens[s][field] for s in scopes]
        fig.add_trace(go.Bar(x=names, y=vals, text=[f"{v:.3f}" for v in vals],
                             textposition="outside", marker_color=["#0B6A5E", "#C2A24A"],
                             showlegend=False), row=1, col=col)
    fig.update_layout(title="十条评论门槛敏感性：两种样本口径的保留集指标")
    polish(fig, height=450)
    save(fig, "sensitivity.png", 1100, 450)

    counts = support_counts(df, 3)
    labels = [f"{int(i.left)}–{int(i.right)}" for i in counts.index]
    colors = ["#C25A2E" if n < MIN_SUPPORT else "#0B6A5E" for n in counts.values]
    fig = go.Figure(go.Bar(
        x=labels, y=counts.values,
        text=[f"{n:,}" for n in counts.values], textposition="outside",
        marker_color=colors,
        hovertemplate="$%{x} 档 · %{y:,} 款<extra></extra>",
    ))
    fig.add_hline(y=MIN_SUPPORT, line_dash="dot", line_color="#C2A24A",
                  annotation_text="最低支持 30 款", annotation_position="top left")
    fig.update_layout(title="观察年限 3 年：每 $5 价格档的同类样本量",
                      xaxis_title="价格区间（美元，左开右闭）", yaxis_title="款数")
    polish(fig, height=470)
    save(fig, "support_bins.png", 1100, 470)


if __name__ == "__main__":
    main()
