# 实验执行指南

## P11 从画框开始

P11 已有接触确认、原始截止图和冻结的输入信息。请先把 [examples/p11](../examples/p11/) 复制到本地工作目录。

```bash
python -c "import shutil; shutil.copytree('examples/p11', 'work/P11')"
```

1. B 在本地双击 `annotation/box_annotator.html`，加载 `P11_2664.png`，使用自己的标注代号，框出可辨候选，确认自己是否符合候选盲法条件。保存生成的 `candidates.json` 到 `work/P11/`。
2. 候选保存后，A 查看实际拿取结果并确认目标候选 ID。将下方 `REPLACE_WITH_REVIEWED_ID` 换成既有候选 ID，`A` 换成与 B 不同的代号。录像证据可用会话、时间和帧号，真实名字无需用作代号。
3. 运行评分，打开 `results/P11/predictions.csv` 与 `summary.json`。首次输出使用一个新目录。

```bash
python tools/experiment.py seal --event-dir work/P11 --target REPLACE_WITH_REVIEWED_ID --reviewer A --confirm-contact --evidence "将此处替换为实际视频证据"
python tools/experiment.py evaluate --event-dir work/P11 --out results/P11
```

候选文件的校验值与图像、框坐标、审核状态都会检查。需要合并多个事件时，重复提供 `--event-dir`。如果当前还缺候选框、目标在集合外或盲法声明不符合要求，保留相应的筛查或复核记录；评分入口会输出 `rejected.json`。若全部被排除，正确率保留为空。

## 新会话从哪里开始

下载与从原片提取需要本地 Python 包。可以先创建一个独立虚拟环境并激活，再安装。

```bash
python -m pip install -r requirements-data.txt
python tools/fetch_holoassist.py --session z139-aug-15-22-nespresso --split validation
python tools/review_clip.py --session z139-aug-15-22-nespresso --list-grabs
```

以上使用 P11 的会话演示。换新会话时填该会话和数据拆分。下载会生成会话视频、传感器表及公用索引，记录哈希。已经下载的同名合格文件会直接复用。两个已验证会话及公用表使用已记录的 SHA-256 检查；遇到源内容变更时，请按 [数据说明](data-and-citation.md) 保留你实际使用的版本。

查看候选动作的前后画面，并按需要导出相邻帧。P11 请查看原会话约 91.0–94.2 秒，判断接触时可导出以下窄窗口。原数据的动作起止仅提供定位线索，人工仍需确认实际接触。

```bash
python tools/review_clip.py --session z139-aug-15-22-nespresso --start 91.7 --end 92.15 --out work/P11_contact
```

双击生成的 `work/P11_contact/index.html`，按时间看原图，记录两帧号。准备正式发给 B 的截止图时，根据实际标注填参数。以下为 P11 已经确认的参数，使用新的输出目录重建。

```bash
python tools/prepare_event.py --session z139-aug-15-22-nespresso --event P11 --source-event 38 --lower 2673 --upper 2677 --out work/P11_reextracted
```

应得到第 2664 帧及 `snapshot.json`。A 保存快照和先前的接触证据，B 仅接收图像与画框页。然后重复「画框 → 保存 → 确认可选目标 → 评分」。

## 上传 GitHub 时包含什么

把这个目录作为仓库根目录，保留 [README](../README.md) 和当前子目录结构。Git 操作会忽略 `raw_data/`、`work/`、`results/` 与虚拟环境。通过网页手动上传时，选仓库根目录下的代码、说明、小样本、模板和许可证，保留相对路径。
