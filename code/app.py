"""在仓库根目录执行 python -m streamlit run code/app.py。"""
import json

import pandas as pd
import plotly.express as px
import streamlit as st

import config as cfg
from eda_module import BLUE, ORANGE, TEAL
from preview_part1 import read_results, show_explore, show_quality

ART = cfg.ROOT / cfg.ARTIFACTS_DIR
PAGES = ["数据探索", "质量校验", "模型评估", "参数与定价效应", "发行模拟器"]
MODELS = {
    "ols_base": "基础 OLS", "ols_extended": "扩展 OLS",
    "ridge": "Ridge", "lasso": "Lasso", "random_forest_regressor": "随机森林",
    "logit": "Logit", "lda": "LDA", "decision_tree": "决策树",
    "random_forest_classifier": "随机森林", "decision_tree_balanced": "决策树（加权）",
    "random_forest_classifier_balanced": "随机森林（加权）",
}
STRATEGIES = {"fixed_0_5": "固定 0.5", "youden_j_oof": "训练集五折折外预测 · Youden J"}


def read_json(name):
    return json.loads((ART / name).read_text(encoding="utf8"))


def plot(fig):
    fig.update_layout(template="plotly_white", margin=dict(l=30, r=30, t=55, b=40))
    st.plotly_chart(fig, theme=None, config={"displaylogo": False})


def regression(metrics):
    st.subheader("累计评论量回归")
    table = pd.DataFrame([
        {"模型": MODELS[name], "测试 R²": m["test"]["r2"], "测试 RMSE": m["test"]["rmse"],
         "测试 MAE": m["test"]["mae"], "训练调整 R²": m.get("adjusted_r2_train"),
         "训练 CV RMSE": m.get("cv_rmse_train"), "训练 AIC": m.get("aic_train"),
         "训练 BIC": m.get("bic_train")} for name, m in metrics.items()
    ])
    st.dataframe(table, hide_index=True, width="stretch", placeholder="—")
    best = table.loc[table["测试 RMSE"].idxmin()]
    st.write(f"**{best['模型']}** 的测试 RMSE 最低（{best['测试 RMSE']:.3f}）。"
             "误差以累计评论量的自然对数计，表中「—」表示未报告该指标。")
    ols = st.selectbox("残差诊断", ["ols_extended", "ols_base"], format_func=MODELS.get)
    bp = metrics[ols]["breusch_pagan"]
    p_value = "< 0.001" if bp["lm_p"] < .001 else f"= {bp['lm_p']:.3f}"
    st.caption(f"训练集 Breusch–Pagan LM = {bp['lm']:.2f}，p {p_value}。"
               f"协方差估计为 {metrics[ols]['coefficient_covariance']}。虚线表示标准正态参考线。")
    qq = pd.read_csv(ART / f"{ols}_qq.csv")
    fig = px.scatter(qq, x="normal_quantile", y="studentized_residual", title=f"{MODELS[ols]} · 残差 Q-Q 图",
                     color_discrete_sequence=[TEAL], labels={"normal_quantile": "标准正态分位数",
                                                           "studentized_residual": "学生化残差"})
    lo, hi = qq.normal_quantile.min(), qq.normal_quantile.max()
    fig.add_shape(type="line", x0=lo, x1=hi, y0=lo, y1=hi, line_dash="dot", line_color=ORANGE)
    plot(fig)


def classification(metrics, test_n):
    st.subheader("破圈分类")
    st.dataframe(pd.DataFrame([
        {"模型": MODELS[name], "测试 ROC-AUC": m["roc_auc"], "测试 AP": m["average_precision"],
         "测试 Brier": m["brier"], "训练 AIC": m.get("aic_train"), "训练 BIC": m.get("bic_train")}
        for name, m in metrics["models"].items()
    ]), hide_index=True, width="stretch", placeholder="—")
    st.caption("ROC-AUC 和平均精确率 AP 越高越好，Brier 越低越好。加权分数未经概率校准。"
               "点击图例隐藏曲线，双击单独查看。")
    roc = pd.read_csv(ART / "classification_roc.csv")
    roc["模型"] = roc.model.map(MODELS)
    curve = px.line(roc, x="fpr", y="tpr", color="模型", hover_data=["score_threshold"],
                    labels={"fpr": "假阳性率", "tpr": "真阳性率", "score_threshold": "阈值"},
                    color_discrete_sequence=[TEAL, BLUE, ORANGE, "#8756a2", "#c44765", "#978018"],
                    title="测试集 ROC")
    curve.add_shape(type="line", x0=0, x1=1, y0=0, y1=1, line_dash="dot", line_color="#88919e")
    plot(curve)
    st.subheader("分类阈值与混淆矩阵")
    left, right = st.columns(2)
    model = left.selectbox("分类模型", list(metrics["models"]), format_func=MODELS.get)
    thresholds = pd.read_csv(ART / "classification_thresholds.csv")
    rows = thresholds[thresholds.model == model].set_index("strategy")
    strategy = right.radio("分类阈值", rows.index.tolist(), format_func=STRATEGIES.get)
    row = rows.loc[strategy]
    if row.tn + row.fp + row.fn + row.tp != test_n:
        raise ValueError("混淆矩阵合计与测试样本数不符")
    st.write(f"分数 ≥ **{row.threshold:.6f}** 判为破圈。测试集正确识别 {row.tp:,} 款破圈游戏，"
             f"漏判 {row.fn:,} 款，误报 {row.fp:,} 款。")
    for col, label, value in zip(st.columns(4), ["准确率", "精确率", "召回率", "F1"],
                                 [f"{row.accuracy:.2%}", f"{row.precision:.2%}",
                                  f"{row.recall:.2%}", f"{row.f1:.3f}"]):
        col.metric(label, value, border=True)
    fig = px.imshow([[int(row.tn), int(row.fp)], [int(row.fn), int(row.tp)]],
                    x=["预测未破圈", "预测破圈"], y=["实际未破圈", "实际破圈"],
                    text_auto=True, aspect="auto", color_continuous_scale=["#edf6f5", TEAL],
                    title=f"{MODELS[model]} · 测试集混淆矩阵（款）")
    fig.update_layout(coloraxis_showscale=False, height=340)
    plot(fig)


def evaluation():
    split = read_json("modeling_split.json")
    if read_json("model_evaluation_index.json")["split_id"] != split["split_id"]:
        raise ValueError("评估结果与数据切分版本不一致")
    parts = split["partitions"]
    reg = read_json("regression_metrics.json")
    clf = read_json("classification_metrics.json")
    n = parts["test"]["row_count"]
    left, middle, right = st.columns(3)
    left.metric("训练集", f"{parts['train']['row_count']:,} 款", border=True)
    middle.metric("保留测试集", f"{n:,} 款", border=True)
    right.metric("测试集破圈率", f"{clf['test_positive_rate']:.2%}", border=True)
    st.caption("两个任务按破圈标签分层，共用同一切分。训练侧用于拟合和选阈值，保留测试集用于最终评估。")
    regression(reg)
    st.divider()
    classification(clf, n)


def main():
    st.set_page_config(page_title="Steam 独立游戏发行研究", layout="wide")
    st.html("""<style>
        .stMainBlockContainer {padding-top: 4rem; max-width: 1260px}
        [data-testid="stMetric"] {border-top: 3px solid #08766f}
        [data-testid="stMetricValue"] {line-height: 1.4}
        [data-testid="stSidebar"] [role="radiogroup"] {gap: 1rem}
    </style>""")
    st.sidebar.subheader("Steam 独立游戏")
    page = st.sidebar.radio("发行研究", PAGES)
    st.sidebar.divider()
    st.sidebar.caption("研究范围")
    st.sidebar.markdown("2018–2025 年发行的付费独立游戏，商店快照价不超过 60 美元，累计评论至少 10 条。")
    st.sidebar.caption("破圈标准")
    st.sidebar.markdown("累计评论 ≥ 500 条，且好评率 ≥ 80%。")
    st.title(page)
    try:
        if page == PAGES[0]:
            show_explore(*read_results()[:2])
        elif page == PAGES[1]:
            show_quality(*read_results())
        elif page == PAGES[2]:
            evaluation()
        elif page == PAGES[3]:
            from effects import show_effects
            show_effects(ART)
        else:
            from simulator import show_simulator
            show_simulator(ART)
    except (OSError, ValueError, KeyError) as exc:
        script = "01_data_prep" if page in PAGES[:2] else "02_modeling"
        st.error(f"产物缺失或不匹配：{exc}。请在项目根目录运行 python code/{script}.py")


if __name__ == "__main__":
    main()
