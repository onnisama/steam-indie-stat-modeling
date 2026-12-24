"""Five-page visual system: paper-and-ink editorial theme for the Steam study."""
from html import escape

import plotly.graph_objects as go
import streamlit as st

PAGE_META = {
    "数据探索": {
        "index": "01",
        "kicker": "01 / 05 · EXPLORE",
        "lede": "28,400 款 Steam 付费独立游戏：价格、语言、题材与热度。",
    },
    "质量校验": {
        "index": "02",
        "kicker": "02 / 05 · AUDIT",
        "lede": "从 154,221 条原始记录到 28,400 款建模样本。",
    },
    "模型评估": {
        "index": "03",
        "kicker": "03 / 05 · EVALUATE",
        "lede": "同一份 80/20 切分上的回归与分类评估。",
    },
    "参数与定价效应": {
        "index": "04",
        "kicker": "04 / 05 · EFFECTS",
        "lede": "Logit 优势比、OLS 评论量效应与价格边际变化。",
    },
    "发行模拟器": {
        "index": "05",
        "kicker": "05 / 05 · SIMULATE",
        "lede": "输入发行方案，查看评论量、破圈概率与销量情景。",
    },
}

_THEME = r"""
<style>
:root {
  --sg-paper: #F3EDDF;
  --sg-paper-bright: #FCF9F1;
  --sg-paper-deep: #E7DFCC;
  --sg-ink: #17251F;
  --sg-ink-soft: #42544A;
  --sg-muted: #6B766E;
  --sg-line: #D6CBB7;
  --sg-line-strong: #B7A98D;
  --sg-teal: #0B6A5E;
  --sg-teal-deep: #0A3B32;
  --sg-teal-wash: #DCEAE3;
  --sg-copper: #C25A2E;
  --sg-gold: #C2A24A;
  --sg-serif: "Noto Serif SC", "Source Han Serif SC", "STSong", "SimSun", serif;
  --sg-sans: "Noto Sans SC", "Microsoft YaHei", "PingFang SC", sans-serif;
  --sg-mono: "Bahnschrift", "Cascadia Mono", "Consolas", monospace;
}
.stApp {
  background-color: var(--sg-paper) !important;
  background-image:
    radial-gradient(1100px 500px at 88% -8%, rgba(194,162,74,.16), transparent 62%),
    linear-gradient(90deg, rgba(23,37,31,.028) 1px, transparent 1px),
    linear-gradient(rgba(23,37,31,.022) 1px, transparent 1px);
  background-size: auto, 48px 48px, 48px 48px;
  color: var(--sg-ink);
}
[data-testid="stAppViewContainer"] { background: transparent; }
[data-testid="stHeader"] { background: transparent; }
[data-testid="stMainBlockContainer"] {
  container-type: inline-size;
  max-width: 1200px;
  padding: 2.1rem 2.7rem 4rem;
}
[data-testid="stSidebar"] {
  background:
    radial-gradient(120% 80% at 0% 0%, rgba(194,162,74,.19) 0, transparent 45%),
    linear-gradient(170deg, #143D35 0%, #0A2520 100%);
  border-right: 1px solid rgba(255,255,255,.08);
}
[data-testid="stSidebar"] [data-testid="stSidebarContent"] { background: transparent; }
[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] { padding-top: .5rem; }
[data-testid="stSidebar"] p { color: #F4EDDD; }
[data-testid="stSidebar"] button span { color: #F4EDDD !important; }
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] { display: none; }

.sb-brand { display:flex; gap:.85rem; align-items:flex-start; padding: 1.15rem 0 1.35rem; border-bottom: 1px solid rgba(255,255,255,.14); }
.sb-mark { width: 2.7rem; height: 2.7rem; flex:0 0 auto; border:1px solid rgba(194,162,74,.65); border-radius:50%; display:grid; place-items:center; color: var(--sg-gold); }
.sb-kicker { font-family: var(--sg-mono); font-size:.58rem; letter-spacing:.18em; color: rgba(244,237,221,.55); }
.sb-title { font-family: var(--sg-serif); font-size:1.1rem; line-height:1.5; color:#F6F0E2; margin-top:.22rem; }
.sb-nav-label { font-family: var(--sg-mono); font-size:.6rem; letter-spacing:.18em; color:rgba(244,237,221,.45); margin:1.15rem 0 .35rem; }
.sb-stats { margin-top:1.5rem; padding:1rem 1rem .9rem; border:1px solid rgba(255,255,255,.13); border-radius:4px 20px 4px 4px; background:rgba(255,255,255,.035); }
.sb-stats .label { font-family:var(--sg-mono); font-size:.56rem; letter-spacing:.17em; color:rgba(244,237,221,.5); }
.sb-stats .big { font-family:var(--sg-serif); font-size:2.05rem; line-height:1.2; color:#F6F0E2; margin:.18rem 0 .15rem; }
.sb-stats .big span { font-family:var(--sg-sans); font-size:.8rem; color:rgba(244,237,221,.65); }
.sb-stats .small { font-size:.74rem; line-height:1.7; color:rgba(244,237,221,.7); }
.sb-stats .small b { color:#E7CE8B; font-weight:600; }
.sb-stats hr { border:0; border-top:1px solid rgba(255,255,255,.12); margin:.65rem 0; }
.sb-foot { margin-top:.8rem; font-family:var(--sg-mono); font-size:.56rem; letter-spacing:.08em; color:rgba(244,237,221,.4); }

[data-testid="stSidebar"] [data-testid="stRadioGroup"] { gap:.3rem; counter-reset: nav; }
[data-testid="stSidebar"] [data-testid="stRadioOption"] {
  display:flex; align-items:center; border:1px solid transparent; border-radius:10px;
  padding:.62rem .7rem; transition:background .18s ease, border-color .18s ease;
  cursor:pointer; counter-increment: nav;
}
[data-testid="stSidebar"] [data-testid="stRadioOption"]:hover { background:rgba(255,255,255,.06); }
[data-testid="stSidebar"] [data-testid="stRadioOption"][data-selected="true"] {
  background:linear-gradient(90deg, rgba(194,162,74,.20), rgba(255,255,255,.05));
  border-color:rgba(194,162,74,.45); box-shadow:inset 3px 0 0 var(--sg-gold);
}
[data-testid="stSidebar"] [data-testid="stRadioOption"] > div { width:100%; }
[data-testid="stSidebar"] [data-testid="stRadioOption"] > div > div:first-child { display:none; }
[data-testid="stSidebar"] [data-testid="stRadioOption"] [data-testid="stMarkdownContainer"] p {
  font-family:var(--sg-serif); font-size:1.03rem; font-weight:500; letter-spacing:.01em;
  line-height:1.5; color:#F4EDDD;
}
[data-testid="stSidebar"] [data-testid="stRadioOption"] [data-testid="stMarkdownContainer"] p::before {
  content:counter(nav, decimal-leading-zero); font-family:var(--sg-mono); font-size:.64rem;
  letter-spacing:.08em; color:var(--sg-gold); margin-right:.55rem; vertical-align:.12em;
}

.hero { position:relative; isolation:isolate; padding:1.45rem 0 1.9rem; margin-bottom:1.35rem; border-bottom:1px solid var(--sg-line-strong); }
.hero::after { content:""; position:absolute; left:0; bottom:-1px; width:5.2rem; height:3px; background:var(--sg-copper); }
.hero-index { position:absolute; right:0; top:-1.5rem; z-index:-1; font-family:Georgia, "Times New Roman", serif; font-size:clamp(6.5rem, 14vw, 11.5rem); line-height:.9; color:rgba(11,106,94,.085); font-weight:700; letter-spacing:-.06em; }
.hero-kicker { display:flex; align-items:center; gap:.65rem; font-family:var(--sg-mono); font-size:.72rem; letter-spacing:.16em; text-transform:uppercase; color:var(--sg-copper); }
.hero-kicker::before { content:""; width:1.7rem; height:1px; background:var(--sg-copper); }
.hero h1 { font-family:var(--sg-serif); font-size:clamp(2.65rem, 5vw, 4.6rem); font-weight:600; line-height:1.08; letter-spacing:-.02em; color:var(--sg-ink); margin:.42rem 0 .55rem; }
.hero-lede { max-width:47rem; font-family:var(--sg-sans); font-size:1.02rem; line-height:1.8; color:var(--sg-ink-soft); margin:0; }

.section-rule { display:flex; align-items:center; gap:.8rem; margin:2.3rem 0 .35rem; }
.section-rule span { font-family:var(--sg-mono); font-size:.7rem; letter-spacing:.16em; text-transform:uppercase; color:var(--sg-teal); white-space:nowrap; }
.section-rule::after { content:""; flex:1; height:1px; background:var(--sg-line); }

.stApp h1, .stApp h2, .stApp h3, .stApp h4 { font-family:var(--sg-serif); color:var(--sg-ink); letter-spacing:-.01em; }
.stApp h2 { font-size:1.8rem; font-weight:600; }
.stApp h3 { font-size:1.42rem; font-weight:600; }
.stMarkdown, .stMarkdown p, .stMarkdown li, .stMarkdown td, .stMarkdown th { font-family:var(--sg-sans); }
.stMarkdown p { line-height:1.78; }

[data-testid="stCaptionContainer"] p { color:var(--sg-muted); font-size:.83rem; line-height:1.65; }

[data-testid="stMetric"] {
  background:linear-gradient(180deg, rgba(252,249,241,.96), rgba(248,243,233,.88));
  border:1px solid var(--sg-line); border-radius:4px 18px 4px 4px;
  padding:1rem 1.15rem 1.05rem; box-shadow:0 18px 30px -28px rgba(23,37,31,.45);
}
[data-testid="stMetricLabel"] p { font-family:var(--sg-mono); font-size:.68rem; letter-spacing:.12em; color:var(--sg-teal); }
[data-testid="stMetricValue"] { font-family:var(--sg-serif); font-weight:600; color:var(--sg-ink); }
[data-testid="stMetricValue"] p { font-size:clamp(1.25rem, 3cqi, 2.35rem); line-height:1.3; font-variant-numeric:tabular-nums; }
[data-testid="stMetric"] [data-testid="stMarkdownContainer"],
[data-testid="stMetric"] p { white-space:normal; overflow-wrap:anywhere; }
@container (max-width: 810px) {
  [data-testid="stMetric"] { padding:.8rem; }
  [data-testid="stHorizontalBlock"]:has([data-testid="stPlotlyChart"]) > [data-testid="stColumn"] {
    flex:1 1 100%;
  }
  [data-testid="stColumn"]:has([data-testid="stMetric"]) { min-width:min(100%, 145px); }
  [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"]:nth-child(4) [data-testid="stMetric"])
    > [data-testid="stColumn"] { flex:1 1 calc(50% - 1rem); }
  [data-testid="stColumn"]:has([role="switch"]) { min-width:min(100%, 125px); }
}

/* 小窗口仅在图内滚动，保留多子图、图例及置信区间列的阅读宽度。 */
[data-testid="stElementContainer"]:has(> [data-testid="stFullScreenFrame"] [data-testid="stPlotlyChart"]) {
  overflow-x:auto;
}
[data-testid="stFullScreenFrame"]:has([data-testid="stPlotlyChart"]) {
  min-width: 540px;
}
[data-testid="stPlotlyChart"] {
  background:rgba(252,249,241,.55); border:1px solid var(--sg-line);
  border-radius:4px 20px 4px 4px; padding:.4rem .35rem 0;
  box-shadow:0 22px 36px -34px rgba(23,37,31,.5);
}

[data-testid="stTabs"] [role="tablist"] { gap:.2rem; border-bottom:1px solid var(--sg-line); background:transparent; }
[data-testid="stTab"] { font-family:var(--sg-serif); font-size:1rem; color:var(--sg-muted); background:transparent; border-radius:7px 7px 0 0; padding:.7rem 1rem; cursor:pointer; transition:background .18s ease, color .18s ease; }
[data-testid="stTab"] p { font-family:var(--sg-serif) !important; font-size:1rem; margin:0; }
[data-testid="stTab"]:hover { color:var(--sg-ink); background:rgba(11,106,94,.055); }
[data-testid="stTab"][aria-selected="true"] { color:var(--sg-ink) !important; background:linear-gradient(180deg, rgba(11,106,94,.065), transparent) !important; }
[data-testid="stTab"] .react-aria-SelectionIndicator { background-color:var(--sg-copper) !important; height:2px !important; }
[data-testid="stTabPanel"] { padding-top:1.05rem; }

[data-testid="stExpander"] { border:1px solid var(--sg-line); border-radius:14px; background:rgba(252,249,241,.55); }
[data-testid="stExpander"] summary { font-family:var(--sg-mono); font-size:.78rem; letter-spacing:.03em; }
[data-testid="stDataFrame"] { border:1px solid var(--sg-line); border-radius:12px; overflow:hidden; }
[data-testid="stDownloadButton"] button, .stDownloadButton button {
  background:var(--sg-teal); color:#fff; border:0; border-radius:999px;
  padding:.55rem 1.2rem; font-family:var(--sg-mono); font-size:.74rem; letter-spacing:.04em;
  box-shadow:0 14px 22px -18px rgba(11,106,94,.8);
}
[data-testid="stDownloadButton"] button:hover, .stDownloadButton button:hover { background:var(--sg-teal-deep); color:#fff; transform:translateY(-1px); }
[data-testid="stAlert"] { border-radius:12px; border:1px solid var(--sg-line); }
[data-testid="stWidgetLabel"] p { font-family:var(--sg-mono); font-size:.7rem; letter-spacing:.05em; color:var(--sg-ink-soft); }

.site-footer { margin-top:3.4rem; padding-top:1rem; border-top:1px solid var(--sg-line); display:flex; flex-wrap:wrap; gap:.45rem 1.5rem; justify-content:space-between; font-family:var(--sg-mono); font-size:.6rem; letter-spacing:.1em; color:var(--sg-muted); text-transform:uppercase; }

@keyframes sg-rise { from { opacity:0; transform:translateY(8px); } to { opacity:1; transform:none; } }
.hero { animation:sg-rise .45s ease-out both; }
.hero-index { animation:sg-rise .7s .05s ease-out both; }

@media (max-width: 900px) {
  [data-testid="stMainBlockContainer"] { padding:1.2rem 1.1rem 3rem; }
  .hero h1 { font-size:2.6rem; }
  .hero-index { display:none; }
}
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation:none !important; transition:none !important; }
}
</style>
"""

_PLOT_TEMPLATE = go.layout.Template(
    layout=go.Layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family='"Noto Sans SC", "Microsoft YaHei", sans-serif', color="#24352D", size=13),
        title=dict(font=dict(family='"Noto Serif SC", "STSong", serif', size=20, color="#17251F")),
        colorway=["#0B6A5E", "#3E5C78", "#C25A2E", "#C2A24A", "#6E8E7E", "#8C5A6E"],
        xaxis=dict(gridcolor="rgba(23,37,31,.08)", linecolor="rgba(23,37,31,.25)",
                   zerolinecolor="rgba(23,37,31,.12)", tickfont=dict(size=11),
                   title=dict(font=dict(size=12))),
        yaxis=dict(gridcolor="rgba(23,37,31,.08)", linecolor="rgba(23,37,31,.25)",
                   zerolinecolor="rgba(23,37,31,.12)", tickfont=dict(size=11),
                   title=dict(font=dict(size=12))),
        legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(size=12)),
        hoverlabel=dict(bgcolor="#FCF9F1", bordercolor="#D6CBB7", font=dict(color="#17251F")),
    )
)


def inject_theme():
    st.html(_THEME)


def hero(page):
    meta = PAGE_META[page]
    st.html(
        '<header class="hero">'
        f'<div class="hero-index" aria-hidden="true">{meta["index"]}</div>'
        f'<div class="hero-kicker">{escape(meta["kicker"])}</div>'
        f'<h1>{escape(page)}</h1>'
        f'<p class="hero-lede">{escape(meta["lede"])}</p>'
        '</header>'
    )


def section(text):
    st.html(f'<div class="section-rule"><span>{escape(text)}</span></div>')


def footer():
    st.html(
        '<footer class="site-footer">'
        '<span>Steam 独立游戏 · 定价与发行研究</span>'
        '<span>统计分析与建模 · 2026</span>'
        '<span>数据：FronkonGames Steam Games Dataset</span>'
        '</footer>'
    )


def sidebar_brand():
    st.sidebar.html(
        '<div class="sb-brand">'
        '<div class="sb-mark" aria-hidden="true">'
        '<svg viewBox="0 0 40 40" width="30" height="30" role="img" aria-label="项目标记">'
        '<circle cx="20" cy="20" r="18" fill="none" stroke="currentColor" stroke-width="1.1"/>'
        '<path d="M10 26 L17 18 L22 22 L30 12" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>'
        '<circle cx="30" cy="12" r="2.3" fill="currentColor"/>'
        '</svg></div>'
        '<div><div class="sb-kicker">FIELD NOTES · 2026</div>'
        '<div class="sb-title">Steam 独立游戏<br>定价与发行研究</div></div>'
        '</div>'
        '<div class="sb-nav-label">目录 / CONTENTS</div>'
    )


def sidebar_stats():
    st.sidebar.html(
        '<div class="sb-stats">'
        '<div class="label">RESEARCH SAMPLE</div>'
        '<div class="big">28,400 <span>款</span></div>'
        '<div class="small">2018–2025 年发行 · 快照价 ≤ $60 · 累计评论 ≥ 10</div>'
        '<hr>'
        '<div class="small"><b>9.82%</b> 破圈率 · <b>2,788</b> 个正例</div>'
        '</div>'
        '<div class="sb-foot">数据快照 2026 · FronkonGames</div>'
    )


def style_figure(fig):
    fig.update_layout(template=_PLOT_TEMPLATE)
    # 让 Plotly 根据实际刻度宽度为轴标题留出空间，覆盖共享轴和子图。
    fig.update_xaxes(automargin=True, title_standoff=14)
    fig.update_yaxes(automargin=True, title_standoff=16)
    return fig
