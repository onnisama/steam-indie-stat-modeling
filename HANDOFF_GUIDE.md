# 成员 B / C 交接指南

## 先确认拿到同一版数据

从项目根目录启动。`data/steam_indie_clean.csv` 是 UTF-8、逗号分隔、带表头的表，一行对应一个唯一 Steam AppID，已按数值 AppID 排序。可直接使用附带的 CSV 和 `code/artifacts/`，重建流程见 [README](README.md)。

| 核验项 | 本次交付 |
| --- | --- |
| 样本与列数 | 28,400 × 25，缺失单元格 0 |
| 文件 | 3,405,090 字节，3.405090 MB（十进制） |
| SHA-256 | `efc45c356bfb145417da2f1f81d613b5fc0132878c413fd4ff5e253f89ef4695` |
| 破圈 / 未破圈 | 2,788（9.8169%）/ 25,612（90.1831%） |
| 来源与时间 | FronkonGames 课程快照，样本发行年 2018–2025，固定基准年 2026 |
| 标签 | `Log_Reviews = ln(Total_Reviews)`；至少 500 条评论且好评率 ≥ 80% 时 `Is_Hit = 1` |

## 列的用途与来源

| 字段 | 构造及使用 |
| --- | --- |
| `AppID`, `Name`, `Release_Date` | 标识与核验信息；日期为 YYYY-MM-DD |
| `Price` | 源表 Price，美元，样本内 0 < Price ≤ 60。跨期汇总含抓取时折扣价 |
| `Has_Chinese`, `Language_Count` | 已列语言是否含 Chinese、去重后的语言数。前者包含简体或繁体。空列表按“未列出”编码为 0 |
| `Is_Early_Access` | Genres 或 Tags 含完整词条 Early Access，模拟器对应计划采用的发行模式 |
| `Has_Multiplayer`, `Has_Controller` | Categories 含 Multi-player 或 Co-op、含 controller；忽略大小写 |
| `Has_Achievements`, `Cross_Platform` | 成就数大于 0、支持 Mac 或 Linux |
| 六个 `Genre_*` | 按清洗后 Genres 的覆盖数选题材，排除 Indie 和 Early Access；可多选，均为 0 也有效 |
| `Game_Age` | 2026 减发行年份，是观察期限控制量。训练取值 1–8。模拟器输入“计划观察至发售后第几年”，同一情景固定此值 |
| `Price_Sq`, `Price_x_Multiplayer` | 价格平方、价格乘多人开关，保留各自主效应；模拟器通过同一函数即时生成 |
| `Has_Simplified_Chinese` | EDA 的“简体中文”分组专用。330 款游戏列有中文但未列简体中文 |
| `Total_Reviews`, `Positive_Ratio` | 标签审计与展示。与 `Log_Reviews`、`Is_Hit` 一起排除在所有输入矩阵之外 |

特征白名单对应开发者可提前设定的方案及观察期限。原始表记录商店快照，价格、语言、成就、抢先体验状态可在上市后变化，Tags 也可能来自社区。此版能排除结果字段直接进入模型，不能核证每款游戏首发时的历史配置。若要验证真实发售时点的预测能力，应取得首发归档及固定期限后的结果。

## 成员 B · 相同样本上做双任务

把以下示例放在 `code/` 下的脚本中，从项目根目录运行。Python 会把脚本所在目录加入导入路径。使用字符串列名列表做正向选择；整表删去一个目标后仍会留下另一个目标及其构造字段。

```python
import pandas as pd
from sklearn.model_selection import train_test_split
from config import (
    ROOT, CLEAN_DATA_PATH, ARTIFACTS_DIR, FEATURE_COLS_BASE, FEATURE_COLS_EXTENDED,
    TARGET_REG, TARGET_CLF, RANDOM_STATE, TEST_SIZE,
)

df = pd.read_csv(ROOT / CLEAN_DATA_PATH, keep_default_na=False).set_index("AppID")
train_ids, test_ids = train_test_split(
    df.index.to_numpy(), test_size=TEST_SIZE, random_state=RANDOM_STATE,
    stratify=df[TARGET_CLF],
)
X_train = df.loc[train_ids, FEATURE_COLS_BASE]
X_test = df.loc[test_ids, FEATURE_COLS_BASE]
X_train_extended = df.loc[train_ids, FEATURE_COLS_EXTENDED]
y_reg_train, y_reg_test = df.loc[train_ids, TARGET_REG], df.loc[test_ids, TARGET_REG]
y_clf_train, y_clf_test = df.loc[train_ids, TARGET_CLF], df.loc[test_ids, TARGET_CLF]
output_dir = ROOT / ARTIFACTS_DIR
```

同一组 AppID 用于两个任务及所有比较模型。固定 `RANDOM_STATE=42`、`TEST_SIZE=0.2` 得到 22,720 个训练样本和 5,680 个测试样本。标准化、中心化、重采样、正则化强度和分类阈值均在训练侧拟合或选择。保留默认标签阈值以维持跨模型可比性。全样本 EDA 适合解释样本结构，最终泛化指标由保留集给出。由于设有十条评论的纳入门槛，模型输出是对这类付费独立游戏的条件性估计。

**共线性。** 带截距的 15 项基础特征 VIF 范围 1.047–1.279。最高为 `Has_Chinese`（1.279），其次是 `Has_Controller`（1.219）与 `Language_Count`（1.219）。`Has_Chinese` 与 `Language_Count` 的 Pearson r 为 0.397，基础矩阵未出现 VIF ≥ 5 的项。扩展后 `Price` 与 `Price_Sq` 的 r 为 0.860，`Has_Multiplayer` 与价格交互项的 r 为 0.721。解释扩展 OLS 前应重算扩展矩阵 VIF。若选择中心化价格，请把训练集均值和整个变换随模型封装，使预测与训练使用相同变换。

**预测接口。** B 在保存模型时一并保存有序列名、是否包含截距及已拟合的变换。statsmodels 公式接口、手工添加常数的设计矩阵和 sklearn Pipeline 的输入方式不同，C 应使用对应接口。回归预测是自然对数尺度，直接取指数描述典型评论量；估计原尺度条件均值需要处理回变换偏差。

## 成员 C · 复用两页图表

在 `code/app.py` 中可以直接复制下段。六个函数接收完整清洗表或预处理摘要，返回 `(fig, conclusion_text)`。图和结论来自同一次运算，列名及顺序取自配置。`preview_part1.py` 中还包含原始前五行、价格清洗摘要与 VIF 表的渲染示例。

```python
import json
import pandas as pd
import streamlit as st
import eda_module as eda
from config import ROOT, CLEAN_DATA_PATH, ARTIFACTS_DIR, FEATURE_COLS_BASE

df = pd.read_csv(ROOT / CLEAN_DATA_PATH, keep_default_na=False)
folder = ROOT / ARTIFACTS_DIR
prep = json.loads((folder / "preprocessing_summary.json").read_text(encoding="utf-8"))
tab1, tab2 = st.tabs(["📊 数据全景与可视化探索", "🧹 数据预处理与质量校验"])

def draw(pair):
    fig, conclusion = pair
    st.plotly_chart(fig, width="stretch", theme=None)
    st.write(conclusion)

with tab1:
    draw(eda.plot_price_vs_reviews(df))
    draw(eda.plot_chinese_impact(df))
    draw(eda.plot_genre_landscape(df))
    draw(eda.plot_feature_heatmap(df, FEATURE_COLS_BASE))
with tab2:
    draw(eda.plot_cleaning_funnel(prep))
    draw(eda.plot_log_transform_comparison(df))
    st.dataframe(pd.DataFrame(prep["header"]["preview"]), hide_index=True)
    st.dataframe(pd.read_csv(folder / "vif_table.csv"), hide_index=True)
```

**模拟器输入。** 收集与基础列表同名的 15 项值，开关为 0/1，语言数填非负整数。选了中文时语言数至少为 1，多人关掉时交互项自动为 0。将输入价与观察年限限制在训练支持范围，并向使用者显示“累计评论至少十条”的条件。

```python
from config import FEATURE_COLS_BASE, make_extended_features

# plan 是包含 15 项基础字段的字典。model_columns 由 B 随具体模型保存。
base = pd.DataFrame([plan], columns=FEATURE_COLS_BASE)
matrix = make_extended_features(base).loc[:, model_columns]
```

## 统计产物

- `preprocessing_summary.json` 记录源文件与输出指纹、字段核验、逐步漏斗、缺失、价格分布、偏度及破圈阈值。
- `vif_table.csv` 每行一个基础输入，按 VIF 降序。
- `eda_summary.json` 以六个公开函数名为键。`statistics` 中保留精确统计量，`conclusion` 可作图注。p 值为科学计数字符串，避免极小概率在 JSON/JavaScript 中变成 0。简体口径在 `plot_chinese_impact.statistics`，任一中文口径在其 `any_chinese` 子项。

团队正式提交后，由成员 1 汇总真实提交记录与协作截图。当前本地交付的核验依据是数据指纹、脚本及统计产物。
