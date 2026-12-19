# 数据与建模接口指南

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

28,400 行是按研究条件保留的完整样本，文件大小满足课程的 10 MB 上限。以这一版本作为共同输入，补充提示词中的近似行数只作为估算。

## 列的用途与来源

| 字段 | 构造及使用 |
| --- | --- |
| `AppID`, `Name`, `Release_Date` | 标识与核验信息；日期为 YYYY-MM-DD |
| `Price` | 源表 Price，美元，样本内 0 < Price ≤ 60。含抓取时折扣价 |
| `Has_Chinese`, `Language_Count` | 已列语言是否含 Chinese、去重后的语言数。前者包含简体或繁体。空列表按“未列出”编码为 0 |
| `Is_Early_Access` | 快照中的 Genres 或 Tags 含完整词条 Early Access。模拟器可用来描述拟议的发行模式，历史标志可能漏掉已退出抢先体验的游戏 |
| `Has_Multiplayer`, `Has_Controller` | Categories 含 Multi-player 或 Co-op、含 controller；忽略大小写 |
| `Has_Achievements`, `Cross_Platform` | 成就数大于 0、支持 Mac 或 Linux |
| 六个 `Genre_*` | 按清洗后 Genres 的覆盖数选题材，排除 Indie 和 Early Access；可多选，均为 0 也有效 |
| `Game_Age` | 2026 减源表发行年份，训练取值 1–8。它用自然年差近似评论累积时间，同时包含发行批次差异。模拟器把它作为情景年限控制量，同一对比保持固定 |
| `Price_Sq`, `Price_x_Multiplayer` | 价格平方、价格乘多人开关，保留各自主效应；模拟器通过同一函数即时生成 |
| `Has_Simplified_Chinese` | EDA 的“简体中文”分组专用。330 款游戏列有中文但未列简体中文 |
| `Total_Reviews`, `Positive_Ratio` | 标签审计与展示。与 `Log_Reviews`、`Is_Hit` 一起排除在所有输入矩阵之外 |

### 首发历史抽查

样本中 14,823 款在源表至少一项折扣字段中有正值。只有 2,223 款（7.83%）的 `Initial price` 可用，其中 306 款与建模用的 `Price` 不同。`Last updated` 也只有 2,223 款可读取，它描述源数据更新时间。使用这些辅助字段做快照审计，逐款首发价格还需带日期的历史记录。 [快照审计结果](code/artifacts/preprocessing_summary.json)

以 Hades（AppID 1145360）为例，Supergiant 公告记录该游戏于 2019 年 12 月 10 日在 Steam 开启抢先体验，标价 $24.99，后于 2020 年 9 月 17 日发行正式版。数据采用后一个日期，价格是 $7.49，源表列出 70% 折扣，`Is_Early_Access` 为 0。这个案例表明，快照字段无法完整回溯首发时的定价和发行状态。Steam 官方也确认玩家能添加或影响 Tags，它参与独立游戏筛选及抢先体验标记的构造。 [抢先体验公告](https://www.supergiantgames.com/blog/hades-now-available-on-steam-early-access/) · [正式发行公告](https://www.supergiantgames.com/blog/hades-now-out-of-early-access/) · [Steamworks 标签文档](https://partner.steamgames.com/doc/store/tags)

**报告、参数页与模拟器共用口径。** 这是基于 Steam 商店快照、面向累计评论至少 10 条的付费独立游戏的条件性分析。方案差异反映模型关联，因果效果和真实首发时点的预测能力需要历史特征及固定观察窗口的结果另行验证。价格、语言、成就、分类、标签和平台都采用快照取值。

## 相同样本上的双任务

模型脚本从 `modeling_data` 读取共用切分。入口按数值 AppID 排序，按 `Is_Hit` 分层，使用 `config.py` 的白名单构造特征矩阵。基础和扩展输入、两个目标均以 AppID 为索引。

```python
from modeling_data import load_modeling_split

split = load_modeling_split()
X_train, X_test = split.train.X_base, split.test.X_base
X_train_extended, X_test_extended = split.train.X_extended, split.test.X_extended
y_reg_train, y_reg_test = split.train.y_reg, split.test.y_reg
y_clf_train, y_clf_test = split.train.y_clf, split.test.y_clf
train_ids, test_ids = X_train.index, X_test.index
```

运行 `python code/modeling_data.py` 生成 `code/artifacts/modeling_split.json`。其中记录源 CSV 的 SHA-256、切分标识、各组类别计数和有序列名。切分标识是两组有序 AppID 列表的 SHA-256，可用来核对复跑是否保持同一顺序和归属。

同一组 AppID 用于两个任务及所有比较模型。固定 `RANDOM_STATE=42`、`TEST_SIZE=0.2` 得到 22,720 个训练样本和 5,680 个测试样本。标准化、中心化、重采样、正则化强度和分类阈值均在训练侧拟合或选择。保留默认标签阈值以维持跨模型可比性。全样本 EDA 适合解释样本结构，最终泛化指标由保留集给出。由于设有十条评论的纳入门槛，模型输出是对这类付费独立游戏的条件性估计。

**共线性。** 带截距的 15 项基础特征 VIF 范围 1.047–1.279。最高为 `Has_Chinese`（1.279），其次是 `Has_Controller`（1.219）与 `Language_Count`（1.219）。`Has_Chinese` 与 `Language_Count` 的 Pearson r 为 0.397，基础矩阵未出现 VIF ≥ 5 的项。扩展后 `Price` 与 `Price_Sq` 的 r 为 0.860，`Has_Multiplayer` 与价格交互项的 r 为 0.721。解释扩展 OLS 前应重算扩展矩阵 VIF。若选择中心化价格，请把训练集均值和整个变换随模型封装，使预测与训练使用相同变换。

**预测接口。** `model_index.json` 记录模型版本、依赖、文件指纹、有序列名、训练阶段拟合的变换、默认模型和分类阈值。模拟器从已发布的索引加载默认模型，传入 15 项基础字段即可。接口会按模型生成扩展特征及截距。以下代码可放在 `code/` 下回放索引自带的一条预测。

```python
from config import ARTIFACTS_DIR, ROOT
from model_io import load_model, predict

folder = ROOT / ARTIFACTS_DIR
for name in ("ols_extended", "logit"):
    estimator, entry = load_model(folder, name)
    scenario = entry["example"]["input"]
    print(predict(estimator, entry, scenario))
```

`log_reviews` 的尺度是自然对数，`typical_reviews` 是直接取指数的典型评论量。估计原尺度条件均值需要处理回变换偏差。`probability` 是在商店快照中累计评论至少 10 条的付费独立游戏的条件破圈概率。`is_hit` 按训练侧五折样本外预测选出的 Youden J 阈值产生。允许传入多行 DataFrame 来比较方案。加载 Joblib 时使用本项目发布或由本地可信代码生成的文件。

## 复用 EDA 图表

`code/app.py` 已接入五页系统，`code/preview_part1.py` 保留双 Tab 预览。下面的最小示例可直接复用。图表函数接收完整清洗表或预处理摘要，返回 `(fig, conclusion_text)`；图和结论来自同一次运算，列名及顺序取自配置。

```python
import json
import pandas as pd
import streamlit as st
import eda_module as eda
from config import ROOT, CLEAN_DATA_PATH, ARTIFACTS_DIR, FEATURE_COLS_BASE

df = pd.read_csv(ROOT / CLEAN_DATA_PATH, keep_default_na=False)
folder = ROOT / ARTIFACTS_DIR
prep = json.loads((folder / "preprocessing_summary.json").read_text(encoding="utf-8"))
tab1, tab2 = st.tabs(["数据全景与可视化探索", "数据预处理与质量校验"])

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

- `preprocessing_summary.json` 记录源文件与输出指纹、字段核验、逐步漏斗、缺失、价格分布、快照辅助字段覆盖情况、偏度及破圈阈值。
- `vif_table.csv` 每行一个基础输入，按 VIF 降序。
- `eda_summary.json` 以六个公开函数名为键。`statistics` 中保留精确统计量，`conclusion` 可作图注。p 值为科学计数字符串，避免极小概率在 JSON/JavaScript 中变成 0。简体口径在 `plot_chinese_impact.statistics`，任一中文口径在其 `any_chinese` 子项。
- `model_evaluation_index.json` 列出指标、系数、VIF、Q-Q、ROC、混淆矩阵、阈值、校准和敏感性分析入口。`classification_thresholds.csv` 每行是一个模型和阈值策略，混淆矩阵字段为 `tn`、`fp`、`fn`、`tp`。`regression_price_effects.csv` 的价格单位是美元，对数差可按 `100 × (exp(差) − 1)` 转为典型评论量百分比。
- `sensitivity_metrics.json` 同列两个样本口径的分母、基准率与保留集指标。`sensitivity_coefficients.csv`、`sensitivity_pr.csv` 和 `sensitivity_calibration.csv` 可用于报告和评估页。默认 Logit 仍使用累计评论至少 10 条的主口径。

最终报告、答辩 PPT、视频与 Canvas 提交包见 `deliverables/`；提交前用 `python -m unittest discover -s tests -v` 复跑 23 项测试。
