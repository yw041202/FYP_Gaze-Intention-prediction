# FYP · 二维接触前目标物体选择

给定第一视角画面的候选物体框，在手接触物体之前，比较**只用手掌位置**与**手掌位置加入视线**能否选对实际拿取的物体。项目使用 HoloAssist 的已有记录，第一阶段实施二维离线评测。英文题目可用 *Gaze-Assisted Pre-Contact Object Selection from Egocentric Video*。

## 目前进度

首轮在一个 GoPro 会话筛查 10 个真实事件，其中 3 个可以评分。下表为同一批事件的开发观察。

| 画面中心 | 仅手掌 | 手掌＋视线 | 手掌＋画面中心 |
|---:|---:|---:|---:|
| 0/3 | 1/3 | 2/3 | 0/3 |

P06 电池因为加入视线由错变对。P07 两种方法都对。P09 手柄两种都错。三条首轮标注由 AI 助手依据视频整理，发起同学随后整体确认，候选标注处于非盲开发条件，且包含旧教学例 P09。逐事件预测、候选分数和全部筛查记录保存在 [examples/pilot](examples/pilot/)。

第二个会话 P11 已确认 **2673–2677 帧**的视觉接触范围，使用 **2664 帧**作为预测输入，手掌和视线通过时间检查。下一步是独立画候选框并映射目标。P11 的成绩待定。

## 立即复算

在项目根目录使用 Python 3.10 或更新版本。复算使用 Python 标准库，直接读取随仓库附带的冻结输入。

```bash
python tools/experiment.py demo --out results/pilot
```

应看到 `PASS: 12 predictions match the frozen development results.`。输出包括逐条件预测、正确数、同分数、错变对与对变错次数。再次运行时请用不同的输出目录保存该轮结果。

## 下一个实验事件怎么做

1. **准备图。** 直接使用当前的 [P11 截止图](examples/p11/P11_2664.png)。用下方命令创建你们自己的工作副本。
2. **交给队友画框。** 只发截止图和 [离线画框页](annotation/box_annotator.html)。她在本地浏览器打开画框页，选图、填标注代号、画出合格候选，再导出 `candidates.json`。画框规则见[标注与评测协议](docs/protocol.md)。
3. **核实实际目标。** 框保存后，负责看后续录像的队员把实际拿起的物体对应到一个已保存的候选 ID，再运行文档里的确认命令。目标不在候选中、存在遮挡或有分歧时，在筛查台账记录原因。
4. **算分。** 确认记录保存后运行评测。同批方法共用 0.30 秒截止、候选及输入检查规则。

```bash
python -c "import shutil; shutil.copytree('examples/p11', 'work/P11')"
```

完整的确认、评分与新会话采样命令在 [实验执行指南](docs/workflow.md)。若队友已经知道某一条事件的答案，请把这一条保留作协作练习，在另一条事件上执行盲法候选标注。

## 仓库内容

| 位置 | 用途 |
|---|---|
| [docs/protocol.md](docs/protocol.md) | 任务范围、人工标注手册、0.30 秒主要比较 |
| [docs/workflow.md](docs/workflow.md) | P11 继续标注、原数据下载、新事件接触复核与评分 |
| [annotation/](annotation/) | 浏览器本地画框与导出 |
| [examples/pilot/](examples/pilot/) | 冻结输入、10 条筛查、原成绩和校验记录 |
| [examples/p11/](examples/p11/) | 人工已确认的接触边界、输入及待标注画面 |
| [tools/](tools/) | 下载、导出编号帧、提取输入、复算和评测 |
| [templates/](templates/) | 筛查及目标复核字段 |
| [docs/data-and-citation.md](docs/data-and-citation.md) | 数据来源、完整性信息、引用和数据许可 |

原视频和 Parquet 原表按需下载或放入 `raw_data/`。个人工作记录放在 `work/`，运行产物放在 `results/`。这些本地目录已设置为 Git 忽略。
