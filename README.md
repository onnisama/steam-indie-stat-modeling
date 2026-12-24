# Steam 独立游戏定价与发行决策研究

**从「叫好」到「叫座」** · 《统计分析与建模（2026）》三人课程项目

![评论集中度](deliverables/report/latex/figures/review-concentration.png)

面向准备上线 Steam 的付费独立游戏团队。基于 2018–2025 年发售的 28,400 款游戏商店快照，比较价格、本地化、题材、功能与累计评论规模、破圈概率之间的关系，并把模型做成可交互的五页 Streamlit 原型。

## 项目速览

| 项目 | 结果 |
| --- | --- |
| 研究样本 | 28,400 款付费独立游戏 × 25 列，零缺失，3,405,090 字节 |
| 样本口径 | 2018–2025 年发行 · 商店快照价 ≤ $60 · 累计评论 ≥ 10 条 |
| 评论集中度 | 评论量最高的 1%（284 款）占全部评论的 65.6% |
| 破圈定义 | 累计评论 ≥ 500 条且好评率 ≥ 80% → 2,788 款（占全样本 9.82%） |
| 高口碑与破圈 | 17,003 款达到 80% 好评率，其中 2,788 款（16.40%）跨过 500 条评论 |
| 默认回归 | 扩展 OLS，保留集 R² 0.244 / RMSE 1.481；随机森林 RMSE 1.400 最低 |
| 默认分类 | Logit，保留集 ROC-AUC 0.768 / AP 0.285 / Brier 0.080 |
| 语言支持 | 列有中文与未列中文：高口碑比例仅差 0.55 个百分点，达到 500 条评论的比例差 17.44 个百分点；Logit 中文胜算比 3.67（95% CI 3.30–4.09） |
| 报价案例 | 9.99 → 14.99 美元：破圈概率 12.01% → 16.45%，差 +4.44 个百分点（95% CI 3.64–5.24） |
| 原型系统 | 五页 Streamlit：数据探索 · 质量校验 · 模型评估 · 参数与定价效应 · 发行模拟器 |
| 质量保证 | 23 项自动化测试；固定 AppID 切分；数据与模型指纹校验 |

## 本地运行

在项目根目录的 Windows PowerShell 中运行。

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m streamlit run code/app.py
```

打开五页系统后，侧栏依次是：数据探索 → 质量校验 → 模型评估 → 参数与定价效应 → 发行模拟器。旧的双 Tab 预览入口仍保留：

```powershell
.\.venv\Scripts\python -m streamlit run code/preview_part1.py
```

## 五个页面

| 页面 | 内容 | 数据来源 |
| --- | --- | --- |
| 01 数据探索 | 四象限开场图、价格/中文/题材/相关热力图，可下载离线 HTML | `eda_module.py` 与 `eda_summary.json` |
| 02 质量校验 | 清洗漏斗、原始表头核验、价格上限、对数变换偏度、VIF | `preprocessing_summary.json`、`vif_table.csv` |
| 03 模型评估 | 回归/分类对比表、Q-Q、ROC、阈值混淆矩阵、校准 | 模型指标与保留集产物 |
| 04 参数与定价效应 | Logit OR 森林图、OLS 百分比效应、加价 $1 的边际曲线 | 模型参数、HC3 协方差 |
| 05 发行模拟器 | 15 项输入、评论量/破圈概率/销量情景、价格扫描、样本支持约束 | 扩展 OLS、Logit 与历史样本 |

## 数据

数据来自 FronkonGames 的 Steam Games Dataset，源站以 MIT 标注。原始快照 154,221 条、526,170,188 字节，可由 [GitHub Release 附件](https://github.com/onnisama/steam-indie-stat-modeling/releases/tag/raw-data-2026-12) 下载并解压到 `raw_data/games.csv`。最终建模表为 [data/steam_indie_clean.csv](data/steam_indie_clean.csv)。

## 模型结果速览

回归与分类共用同一份按 `Is_Hit` 分层的 80/20 切分：训练集 22,720 款，保留集 5,680 款（558 个正例），随机种子 42。

| 回归模型 | 测试 R² | 测试 RMSE | 测试 MAE |
| --- | ---: | ---: | ---: |
| 基础 OLS | 0.241 | 1.484 | 1.143 |
| 扩展 OLS | 0.244 | 1.481 | 1.141 |
| Ridge | 0.241 | 1.484 | 1.143 |
| Lasso | 0.241 | 1.484 | 1.143 |
| 随机森林 | 0.324 | 1.400 | 1.068 |

| 分类模型 | 测试 ROC-AUC | 测试 AP | 测试 Brier |
| --- | ---: | ---: | ---: |
| Logit | 0.768 | 0.285 | 0.080 |
| LDA | 0.772 | 0.271 | 0.081 |
| 决策树 | 0.767 | 0.256 | 0.081 |
| 随机森林 | 0.798 | 0.305 | 0.078 |
| 决策树（加权） | 0.761 | 0.246 | 0.190 |
| 随机森林（加权） | 0.799 | 0.310 | 0.168 |

其他关键结果：

- 扩展 OLS 的 Breusch–Pagan LM = 1,782.0（p < .001），推断使用 HC3 标准误；
- 价格 $9.99 → $10.99 的典型评论量变化：无多人 +6.23%（95% CI 5.71%–6.76%）、有多人 +7.93%（6.70%–9.18%）；
- 9.99 → 14.99 美元的破圈概率差 +4.44 个百分点（95% CI 3.64–5.24），典型评论量比为 1.329（95% CI 1.296–1.364）；
- Logit 的 Youden J 阈值 0.1004 使召回率从 3.94% 提高到 70.79%，精确率从 57.89% 降到 20.59%；
- 十条评论门槛的敏感性分析把样本从 28,400 扩到 60,937、破圈率从 9.82% 降到 4.58%、ROC-AUC 从 0.768 升到 0.831、AP 从 0.285 降到 0.227，中文胜算比从 3.673 变为 5.148。

完整结果与补充分析见 [项目报告 PDF](deliverables/报告.pdf)。

## 目录

```text
data/steam_indie_clean.csv          定版精简数据（28,400 × 25）
code/app.py                         五页 Streamlit 主入口
code/ui.py                          主题、版式与图表样式
code/preview_part1.py               旧的双 Tab 预览入口
code/01_data_prep.py                数据清洗、VIF、EDA 统计
code/02_modeling.py                 双任务统一训练入口
code/02_regression.py               回归基线与 HC3 诊断
code/03_classification.py           分类基线、阈值与评估
code/04_sensitivity.py              评论门槛敏感性分析
code/report_checks.py               报告补充分析复算
code/eda_module.py                  EDA 图表函数
code/effects.py                     OR 森林图、OLS 效应与价格曲线
code/simulator.py                   发行模拟器与价格扫描
code/price_support.py               历史样本支持与方案对比
code/artifacts/                     模型、指标、系数、阈值与诊断产物
deliverables/report/                报告 PDF / Word 与 LaTeX 源
deliverables/答辩.pptx              答辩演示文稿
tests/                              23 项自动化测试
tools/                              旧版自动生成脚本（历史保留）
```

## 团队分工与过程

| 成员 | 负责内容 |
| --- | --- |
| 唐书杰（onnisama） | 研究问题与数据口径、清洗与探索分析、界面整合及答辩材料 |
| 贾一帆（togetstar） | 回归/分类建模、阈值选择、评论门槛敏感性分析与界面修正 |
| 赵泓宾（3984450675q-code） | 五页原型、参数解读、发行模拟器、样本支持、四象限与本研究报告 |

## AI 工具使用

项目使用 Codex 辅助编写清洗程序、绘制图表、开发交互页面和编写测试。整合阶段使用 DeepSeek Harness 辅助审查合并请求、整理界面及答辩材料。团队按功能逐项验收应用，并通过版本记录保存变更过程。报告撰写过程中，Codex 参与研究结构设计、文献查找、正文起草、统计复算、补充检验、绘图与排版以及 $\LaTeX$ 格式排版。
