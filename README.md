# Steam 付费独立游戏的发售前定价与发行决策

《统计分析与建模（2026）》三人课程项目。面向准备上线 Steam 的开发团队，比较定价、本地化、题材及功能组合与累计评论热度、破圈机会之间的关系。成员 1 已交付可复现的数据处理流程、两页交互预览和后续模型的输入接口。

## 本地运行

以下命令在项目根目录的 Windows PowerShell 中运行。已在 Python 3.13.11 上验证。项目已附清洗结果，使用预览页可以直接跳过重建数据步骤。

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m streamlit run code/preview_part1.py
```

重建时下载[原始数据快照](https://github.com/onnisama/steam-indie-stat-modeling/releases/download/raw-data-2026-12/steam-raw-data.zip)，解压到项目根目录，确认文件位于 `raw_data/games.csv`。运行以下命令生成建模表、VIF、清洗摘要及六项图表统计。

```powershell
.\.venv\Scripts\python code/01_data_prep.py
```

终端会打印每步剔除量和剩余量。表头回归测试可独立运行，无需下载原始数据。

```powershell
.\.venv\Scripts\python -m unittest discover -s tests -v
```

### 建模与复跑

仓库附默认扩展 OLS、Logit 和评估产物。统一入口使用定版精简 CSV 复跑两项任务；追加 `--raw` 可从同一份原始快照复跑低评论量敏感性分析。

```powershell
.\.venv\Scripts\python code/02_modeling.py
.\.venv\Scripts\python code/02_modeling.py --raw raw_data/games.csv
```

`--output` 可指定其他产物目录，例如 `--output .venv/check-artifacts`。候选模型在本地生成至 `models/candidates/`。字段、尺度和调用示例见 [交接指南](HANDOFF_GUIDE.md)，报告可引用 [建模结果](MODELING_RESULTS.md)。

## 数据与目录

数据来自 FronkonGames 的 Steam Games Dataset。源站以 MIT 标注该数据集，分发时保留来源署名与相应许可声明。GitHub Release 附件内附来源说明，原始文件的 SHA-256 和大小见[预处理摘要](code/artifacts/preprocessing_summary.json)。Canvas 打包时将完整的精简 CSV 放入 `data/`，`raw_data/` 和原始数据 Release 附件留作复现用途。 [上游数据集](https://huggingface.co/datasets/FronkonGames/steam-games-dataset) · [MIT 许可文本](https://spdx.org/licenses/MIT.html)

```text
raw_data/games.csv                   原始快照，从 GitHub Release 解压获取
data/steam_indie_clean.csv           28,400 行 × 25 列，3.405090 MB
code/config.py                       路径、目标、切分参数、特征及扩展公式
code/01_data_prep.py                 全量清洗与诊断入口
code/02_modeling.py                  双任务训练与产物校验入口
code/02_regression.py                OLS 及回归基线
code/03_classification.py            Logit 及分类基线
code/04_sensitivity.py               十条评论门槛敏感性分析
code/eda_module.py                   六个独立 Plotly 函数
code/preview_part1.py                双 Tab 预览入口
code/artifacts/preprocessing_summary.json
code/artifacts/vif_table.csv
code/artifacts/eda_summary.json
HANDOFF_GUIDE.md                     队友 B/C 的接口手册
PART1_REPORT_DRAFT.md                报告段落、图注和答辩素材
requirements.txt                     本次实测的直接依赖版本
tests/test_data_prep.py              表头粘连回归测试
```

## 团队分工

| 成员 | 负责内容 | 交付入口与状态 |
| --- | --- | --- |
| 成员 1 | 研究定义、数据与可视化、清洗诊断 | 双 Tab 预览、精简 CSV、统计产物和交接文档已在本地运行 |
| 成员 B | 课程回归与分类基准、优化、评估、参数解读 | `02_modeling.py`、模型产物与 [建模结果](MODELING_RESULTS.md) |
| 成员 C | 五页原型、发行模拟器、视频与项目打包 | 后续提交 `app.py`、系统截图和最终材料 |

**协作入口**　建模与整合从[交接指南](HANDOFF_GUIDE.md)开始。报告作者可直接取用[前期报告素材](PART1_REPORT_DRAFT.md)。

## 后续展示

- 参数页与原型可通过交接指南读取模型、评估数据和曲线。
- 最终系统截图、演示视频由成员 C 在系统整合后补入。
- 三人贡献记录与协作截图在团队实际提交后补入。
