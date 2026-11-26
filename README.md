# Human Intent Literature Review Workspace

本目录按“研究依据 → 分类过程 → 原始输入 → 主工作簿 → 分析笔记”排列。

## 当前应优先使用的文件

1. [`04_master_workbooks/human_intent_review_cleaned_68_papers_82_tasks.xlsx`](04_master_workbooks/human_intent_review_cleaned_68_papers_82_tasks.xlsx)  
   当前最完整、最适合写作和会议展示的清洗版主表。包含核心语料、机器人验证集、代表案例、排除项和分类规则。

2. [`00_project_overview/research_plan.md`](00_project_overview/research_plan.md)  
   研究问题、范围、分析单位和总体方法。

3. [`01_methodology/taxonomy_coding_protocol.md`](01_methodology/taxonomy_coding_protocol.md)  
   三类 taxonomy 的正式分类依据。

## 目录说明

### `00_project_overview`

- `research_plan.md`：项目研究计划和整体定位。

### `01_methodology`

- `search_protocol.md`：检索来源、检索式与停止规则。
- `screening_protocol.md`：纳入、排除和筛选规则。
- `taxonomy_coding_protocol.md`：分类标准与边界规则。
- `data_extraction_protocol.md`：论文信息、ground truth 和评价指标的提取规范。

### `02_classification`

- `round_1_original_taxonomy`：第一次分类结果及当时的指导文件。
- `round_2_current_taxonomy`：按照当前三层标准得到的第二次分类结果。
- `round_comparison`：两轮分类的重合论文和差异报告。

每一轮的文件均在文件名中注明轮次，避免误用。

### `03_source_workbooks`

- `original`：LYX、PYW 两位成员提供的原始阅读表格，不应直接覆盖。
- `readability_edited`：只改善排版和可读性的版本，内容来源仍是原始表格。

### `04_master_workbooks`

- `literature_master_merged_68_papers.xlsx`：合并去重后的审计底表，共 68 篇论文。
- `human_intent_review_cleaned_68_papers_82_tasks.xlsx`：按当前研究目标清洗后的写作主表，共 68 篇论文、82 个任务实例。

### `05_analysis_notes`

- `robotics_taxonomy_linkage_synthesis_legacy.md`：较早阶段的机器人—human intent 联系分析。其部分统计已被新主表取代，只作为历史分析笔记保留。

### `06_meeting_materials`

- `human_intent_review_progress_summary.docx`：适合上传到在线文档平台的项目进度说明，包含研究目标、taxonomy、清洗统计、机器人验证案例、待完成事项和会议决策问题。
- `human_intent_review_progress_summary_conversational.docx`：内容相同但表达更口语化，适合组内共享、开会前阅读和直接复制到在线协作文档。

## 使用约定

- 分类单位是 **task instance**，不是整篇论文。
- 正式写作优先引用 `04_master_workbooks` 中的清洗版主表。
- `03_source_workbooks/original` 只保存来源，不在其中直接编辑。
- 第二轮分类是当前标准；第一轮只用于方法演变和重合度比较。
- 机器人论文属于 taxonomy 验证子集，不应与核心 human-intent 语料重复计数。
