# 数据来源与引用

**发布来源。** HoloAssist 提供第一视角视频、手部与眼动等同步记录。本项目使用 Jeffhong98 第三方压缩重打包，按原会话取得 MP4、Parquet 和会话索引。已核查的两个会话、下载路径和 SHA-256 见 [data_sources.json](../data_sources.json)。[HoloAssist 官方站](https://holoassist.github.io/) · [重打包数据卡](https://huggingface.co/datasets/jeffhong98/holoassist-compressed)

**仓库中的数据材料。** 仓库包含从数据生成的 3 个冻结评分输入、预测表以及 P11 的单张截止图和时间记录。原始大表和视频由脚本按需获取，新增采样建议在筛查台账记录会话 ID、版本和需要的排除信息。[随附的 CDLA-Permissive-2.0 许可文本](../licenses/CDLA-Permissive-2.0.txt)

**版本核对。** 下载入口指向重打包仓库的 `main`。已使用的 GoPro 和 Nespresso 会话及索引有已知 SHA-256，脚本会检查这些文件。下载其他会话时保留 `*_download.json`。如果远端文件内容与已知值不同，请先保留原有文件、核对是路径变化还是版本变化，并记录新数据的来源。

**引用建议。**

- Xin Wang et al. *HoloAssist: an Egocentric Human Interaction Dataset for Interactive AI Assistants in the Real World*. ICCV, 2023。数据与多模态基准来源。 [论文全文](https://arxiv.org/html/2309.17024)
- Maleen Jayasuriya et al. *A 3D Vector Field and Gaze Data Fusion Framework for Hand Motion Intention Prediction in Human-Robot Collaboration*. ICRA, 2024。用于对照三维运动终点和视线融合的方法设计。 [原文](https://opus.lib.uts.edu.au/handle/10453/181315)
- Anna Belardinelli et al. *Intention Estimation from Gaze and Motion Features for Human-Robot Shared-Control Object Manipulation*. IROS, 2022。用于参考目标预测的时序对照。 [论文全文](https://arxiv.org/html/2208.08688)
