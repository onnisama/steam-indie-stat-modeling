# Steam 付费独立游戏的发售前定价与发行决策

《统计分析与建模（2026）》三人课程项目。面向准备上线 Steam 的付费独立游戏团队，用 28,400 款商店快照比较价格、本地化、题材、功能与累计评论热度、破圈机会之间的关系，并把模型做成可交互的五页原型系统。

![数据探索页](deliverables/screenshots/01_explore.png)

## 项目速览

| 项目 | 结果 |
| --- | --- |
| 研究样本 | 28,400 款付费独立游戏 × 25 列，零缺失，3,405,090 字节 |
| 样本口径 | 2018–2025 年发行 · 商店快照价 ≤ $60 · 累计评论 ≥ 10 条 |
| 破圈定义 | 累计评论 ≥ 500 条且好评率 ≥ 80% → 2,788 款正例（9.82%） |
| 连续目标 | `Log_Reviews = ln(Total_Reviews)`，中位数 43 条 |
| 默认回归 | 扩展 OLS，保留集 R² 0.244 / RMSE 1.481；随机森林 RMSE 1.400 最低 |
| 默认分类 | Logit，保留集 ROC-AUC 0.768 / AP 0.285 / Brier 0.080 |
| 关键解读 | 控制其他变量后，列有中文与破圈胜算 3.67 倍相关（95% CI 3.30–4.09） |
| 原型系统 | 五页 Streamlit：数据探索 · 质量校验 · 模型评估 · 参数与定价效应 · 发行模拟器 |
| 质量保证 | 23 项自动化测试；固定 AppID 切分；数据与模型指纹校验 |

## 交付物

- **项目报告**：[PDF](deliverables/report/Steam独立游戏定价与发行决策_项目报告.pdf)（17 页） · [Word](deliverables/report/Steam独立游戏定价与发行决策_项目报告.docx) · [补充分析复算脚本](code/report_checks.py)
- **答辩材料**：[答辩 PPT](deliverables/slides/Steam独立游戏定价与发行决策_答辩.pptx)（17 页，含讲稿备注） · [PPT 的 PDF 备份](deliverables/slides/Steam独立游戏定价与发行决策_答辩.pdf)
- **Video Abstract**：[视频](deliverables/video/Steam独立游戏定价与发行决策_VideoAbstract.mp4)（4 分 48 秒，1080p，中文字幕） · [SRT 字幕](deliverables/video/Steam独立游戏定价与发行决策_VideoAbstract.srt) · [旁白稿](deliverables/video/VideoAbstract_旁白稿.md)
- **系统截图**：[数据探索](deliverables/screenshots/01_explore.png) · [质量校验](deliverables/screenshots/02_quality.png) · [模型评估](deliverables/screenshots/03_evaluation.png) · [参数与定价效应](deliverables/screenshots/04_effects.png) · [发行模拟器](deliverables/screenshots/05_simulator.png)
- **材料说明**：[REPORT_NOTES.md](REPORT_NOTES.md)（数据口径、答辩流程、可能提问与提交检查清单）
- **Canvas 提交包**：在本地运行 `python tools/package_submission.py` 生成 `dist/Canvas_提交包.zip`（25.5 MB，97 个条目）；包含报告、PPT、视频、精简数据、完整源代码与运行产物，不含 `raw_data/`、`.venv/` 与 `.git/`。

## 本地运行

在项目根目录的 Windows PowerShell 中运行。Python 3.13 已验证。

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

## 数据与口径

数据来自 FronkonGames 的 Steam Games Dataset，源站以 MIT 标注。原始快照 154,221 条、526,170,188 字节，可由 [GitHub Release 附件](https://github.com/onnisama/steam-indie-stat-modeling/releases/tag/raw-data-2026-12) 下载并解压到 `raw_data/games.csv`。最终建模表为 `data/steam_indie_clean.csv`：

- 28,400 行 × 25 列，3,405,090 字节，零缺失，无重复 AppID；
- SHA-256 `efc45c356bfb145417da2f1f81d613b5fc0132878c413fd4ff5e253f89ef4695`；
- 破圈正例 2,788 款（9.82%）；评论中位数 43 条，原始偏度 44.203，对数偏度 1.334；
- 原始数据只有 2,223 款（7.83%）有 `Initial price`，快照不能完整回溯首发价格与抢先体验状态。

变量口径、快照审计与 Hades 案例见 [HANDOFF_GUIDE.md](HANDOFF_GUIDE.md#首发历史抽查)；全部结论是“商店快照中累计评论至少 10 条的付费独立游戏”的条件性分析，不是因果效应，也不是首发预测。

## 模型结果速览

回归与分类共用同一份按 `Is_Hit` 分层的 80/20 切分：训练集 22,720 款，保留集 5,680 款，随机种子 42。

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

其他关键数字：扩展 OLS 的 Breusch–Pagan LM = 1,782.0（p < .001），推断使用 HC3 标准误；价格 $9.99 → $10.99 的典型评论量变化为无多人 +6.23%（95% CI 5.71%–6.76%）、有多人 +7.93%（6.70%–9.18%）；Logit 的 Youden J 阈值 0.1004 使召回率从 3.94% 提高到 70.79%。十条评论门槛的敏感性分析把样本从 28,400 扩到 60,937、破圈率从 9.82% 降到 4.58%、ROC-AUC 从 0.768 升到 0.831、AP 从 0.285 降到 0.227。

完整结果见 [MODELING_RESULTS.md](MODELING_RESULTS.md) 与 [项目报告](deliverables/report/Steam独立游戏定价与发行决策_项目报告.pdf)。

## 复现与测试

```powershell
# 从原始快照重建数据、VIF、清洗摘要与 EDA 统计
.\.venv\Scripts\python code/01_data_prep.py

# 双任务建模；追加 --raw 可从原始快照复跑十条评论门槛的敏感性分析
.\.venv\Scripts\python code/02_modeling.py
.\.venv\Scripts\python code/02_modeling.py --raw raw_data/games.csv

# 全量测试
.\.venv\Scripts\python -m unittest discover -s tests -v

# 复算报告中的跨年检验、报价差值区间与历史样本覆盖，仅需清洗表
.\.venv\Scripts\python code/report_checks.py

# 旧版 tools/build_report.py 会覆盖同名 Word 报告，请保留当前定稿
# 生成图表、截图、幻灯片、视频与 Canvas ZIP
.\.venv\Scripts\python tools/make_figures.py
.\.venv\Scripts\python tools/capture_screenshots.py
python tools/build_slides.py
.\.venv\Scripts\python tools/build_video.py
python tools/package_submission.py
```

报告、幻灯片与视频构建脚本使用已安装 `python-docx`、`python-pptx` 和 Pillow 的 Office 环境；视频脚本还需要 ffmpeg 与 Windows 中文语音。构建工具依赖见 [requirements-build.txt](requirements-build.txt)。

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
code/eda_module.py                  EDA 图表函数
code/effects.py                     OR 森林图、OLS 效应与价格曲线
code/simulator.py                   发行模拟器与价格扫描
code/price_support.py               历史样本支持与方案对比
code/artifacts/                     模型、指标、系数、阈值与诊断产物
tests/                              23 项自动化测试
tools/                              图、报告、幻灯片、视频与打包脚本
deliverables/                       报告、PPT、视频、截图与图
REPORT_NOTES.md                     答辩流程、口径与 Q&A
HANDOFF_GUIDE.md                    数据与建模接口手册
MODELING_RESULTS.md                 建模结果与报告素材
PART1_REPORT_DRAFT.md               早期 EDA 报告素材
```

## 团队分工与过程

| 成员 | 负责内容 | 主要交付 |
| --- | --- | --- |
| 成员 1（onnisama） | 研究定义、数据清洗与 EDA、四象限、报告与最终整合 | 数据底座、EDA 图、交接文档、报告与提交包 |
| 成员 B（togetstar） | 回归/分类建模、评估、阈值与敏感性分析 | `02_modeling.py`、`02_regression.py`、`03_classification.py`、`04_sensitivity.py`、模型产物 |
| 成员 C（3984450675q-code） | 五页原型、发行模拟器、参数解读与交互 | `app.py`、`effects.py`、`simulator.py`、`price_support.py`、界面测试 |

过程证据都在 GitHub 上：

- 数据底座提交 `ce85eda`、`496ce20`；建模提交 `f24394c`；PR [#12](https://github.com/onnisama/steam-indie-stat-modeling/pull/12) 合并为 `60e1992`（关闭 #2/#3/#4/#10）。
- 五页原型与模拟器：PR [#13](https://github.com/onnisama/steam-indie-stat-modeling/pull/13) → [#14](https://github.com/onnisama/steam-indie-stat-modeling/pull/14) → [#15](https://github.com/onnisama/steam-indie-stat-modeling/pull/15) → [#16](https://github.com/onnisama/steam-indie-stat-modeling/pull/16) → [#17](https://github.com/onnisama/steam-indie-stat-modeling/pull/17)，按顺序合并至 `fa15f48`；对应 Issue #5、#6、#7、#11、#9。
- 数据与最终材料由 Issue #1 与 #8 跟踪；合并前逐 PR 复核了代码、统计口径与测试，合并后全量测试 23/23 通过。

## AI 工具使用

成员 1 使用 Codex 协助数据清洗脚本、图表、运行核验与早期文字；定稿阶段使用 DeepSeek Harness 完成 PR 复核与合并、界面文案清理与视觉重构，并生成报告、答辩幻灯片和视频脚本。所有统计数字来自仓库中的模型产物，生成过程不引入外部数据；成员 1 负责口径、测试与最终提交。

## 许可与致谢

数据来自 FronkonGames 的 Steam Games Dataset，源站以 MIT 标注；分发时保留来源署名与相应许可声明。上游数据集：<https://huggingface.co/datasets/FronkonGames/steam-games-dataset>。许可文本：<https://spdx.org/licenses/MIT.html>。项目仅用于课程学习与研究展示。
