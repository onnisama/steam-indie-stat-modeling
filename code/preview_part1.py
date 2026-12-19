"""数据探索、质量校验及独立预览入口。"""
import json

import pandas as pd
import streamlit as st

import config as cfg
import eda_module as eda
import ui


@st.cache_data(show_spinner=False)
def load_results(_paths, versions):
    # versions 含四个文件的修改时间与大小，原地重跑清洗后刷新缓存。
    data, prep, vif, metrics = _paths
    return (pd.read_csv(data, keep_default_na=False), json.loads(prep.read_text(encoding="utf-8")),
            pd.read_csv(vif), json.loads(metrics.read_text(encoding="utf-8")))


def chart(result):
    figure, conclusion = result
    st.plotly_chart(ui.style_figure(figure), width="stretch", theme=None,
                    config={"displaylogo": False})
    st.markdown(conclusion)


def main():
    st.set_page_config(page_title="Steam 独立游戏发行研究", page_icon="◈", layout="wide")
    ui.inject_theme()
    st.title("Steam 独立游戏发行研究")
    st.caption("2018–2025 年发售 · 付费独立游戏 · 累计评论至少 10 条")
    explore, quality = st.tabs(["数据全景与可视化探索", "数据预处理与质量校验"])
    results = read_results()
    with explore:
        show_explore(*results[:2])
    with quality:
        show_quality(*results)
    ui.footer()


def read_results():
    artifacts = cfg.ROOT / cfg.ARTIFACTS_DIR
    paths = [cfg.ROOT / cfg.CLEAN_DATA_PATH, artifacts / "preprocessing_summary.json",
             artifacts / "vif_table.csv", artifacts / "eda_summary.json"]
    missing = [p.name for p in paths if not p.is_file()]
    if missing:
        st.error(f"缺少 {', '.join(missing)}。请将原始快照放在 raw_data/games.csv，"
                 "在项目根目录运行 python code/01_data_prep.py。")
        st.stop()
    return load_results(paths, [(p.stat().st_mtime_ns, p.stat().st_size) for p in paths])


def show_explore(df, prep):
    left, middle, right = st.columns(3)
    left.metric("纳入游戏", f"{len(df):,} 款", border=True)
    middle.metric("评论数中位数", f"{df['Total_Reviews'].median():,.0f} 条", border=True)
    right.metric("破圈率", f"{df[cfg.TARGET_CLF].mean():.2%}", border=True)
    label = prep["label"]
    ui.section("01 · 开场 / 好评 × 评论")
    fig, conclusion = eda.plot_review_quadrants(
        df, label["review_threshold"], label["positive_ratio_threshold"])
    chart((fig, conclusion))
    st.caption(fig.layout.meta["note"])
    st.download_button("下载开场图 · 离线 HTML", lambda: eda.opening_html(fig, conclusion),
                       file_name="steam-quadrants.html", mime="text/html", on_click="ignore")
    st.divider()
    st.caption(f"破圈：累计评论 ≥ {label['review_threshold']} 条且好评率 ≥ "
               f"{label['positive_ratio_threshold']:.0%}。价格、语言、功能与标签取自商店快照；"
               f"发行年限 = {prep['reference_year']} − 发行年份。")
    ui.section("02 · 价格与热度")
    chart(eda.plot_price_vs_reviews(df))
    ui.section("03 · 中文支持")
    chart(eda.plot_chinese_impact(df))
    ui.section("04 · 题材版图")
    chart(eda.plot_genre_landscape(df))
    ui.section("05 · 相关结构")
    chart(eda.plot_feature_heatmap(df, cfg.FEATURE_COLS_BASE))


def show_quality(df, prep, vif, metrics):
    price = prep["price"]
    left, middle, right = st.columns(3)
    left.metric("核验字段", f"{prep['header']['checked_columns']} 列", border=True)
    middle.metric("超出价格上限", f"{price['removed']:,} 款", border=True)
    right.metric("建模表缺失单元格", f"{sum(prep['output']['missing'].values())} 个", border=True)
    ui.section("01 · 清洗漏斗")
    chart(eda.plot_cleaning_funnel(prep))
    h = prep["header"]
    status = "已修复 DiscountDLC count" if h["header_repaired"] else "原始表头已对齐"
    ui.section("02 · 表头与价格核验")
    st.subheader("原始字段核验")
    st.write(f"{status}。逐条检查 {h['checked_columns']} 列，以下为原文件前五条记录。")
    st.dataframe(pd.DataFrame(h["preview"]), hide_index=True)
    st.write(f"价格上限筛去 {price['removed']:,} 款，最高价由 "
             f"{price['before']['maximum']:,.2f} 降至 {price['after']['maximum']:,.2f} 美元。"
             f"建模表缺失单元格共 {sum(prep['output']['missing'].values())} 个。")
    ui.section("03 · 对数变换")
    chart(eda.plot_log_transform_comparison(df))
    ui.section("04 · 共线性")
    st.subheader("基础特征共线性")
    top = vif.loc[vif.VIF.idxmax()]
    st.write(f"最高 VIF 为 {top['VIF']:.3f}（{top['feature']}）。此表只覆盖基础设计矩阵。")
    st.dataframe(vif, hide_index=True)
    with st.expander("复核统计结果"):
        st.json(metrics, expanded=False)


if __name__ == "__main__":
    main()
