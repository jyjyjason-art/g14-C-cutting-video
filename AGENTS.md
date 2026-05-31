# Agents

## Video Recombine Rules

当任务涉及 `out/<项目>` 的语义重组时，统一按以下口径执行。

初次重组：

- 使用 [out/_generic_recombine.py](/c:/cutting%20video/out/_generic_recombine.py)
- 默认时长上限 `50s`
- 默认最少来源数 `5`
- 同一条视频内尽量避免同主题重复
- 优点片段从整个 `优点` 池中选 `2~3` 条，不是固定只取 `优点1/2/3`
- 结构A：`钩子 -> 优点2~3条 -> 可选同类商品缺点 -> 可选个人感受/个人情绪 -> 督促购买/补优点 -> 可选穿搭意见`
- 结构B：`个人感受/个人情绪/钩子 -> 优点2~3条 -> 可选同类商品缺点 -> 督促购买/补优点 -> 可选穿搭意见`

二次重组：

- 使用 [out/_generic_recombine_second_pass.py](/c:/cutting%20video/out/_generic_recombine_second_pass.py)
- 同样使用 `50s`
- 必须先存在初次重组记录
- 没有初次重组记录时，不允许直接执行二次重组
- 在保产量的前提下，优先与初次重组拉开片段组合差异

稳定拼接与故障处理：

- 当片段分辨率、帧率、像素格式、音频参数不一致时，禁止直接假设可以稳定拼接
- 当前标准做法是先对每个片段做统一标准化，再做最终合成
- 标准化目标：`1080x1920`、`30fps`、`yuv420p`、`AAC 48kHz 2声道`
- 对无音轨片段自动补静音，避免最终输出空文件
- 如果出现“成片 0 字节”或“明显快进感”，优先排查拼接链路，不先怀疑组合方案

文档参考：

- [README.md](/c:/cutting%20video/README.md)
- [目录解析.md](/c:/cutting%20video/目录解析.md)
- [docs/project_summary.md](/c:/cutting%20video/docs/project_summary.md)
- [docs/video_recombine_rules.md](/c:/cutting%20video/docs/video_recombine_rules.md)
- [docs/video_recombine_runbook.md](/c:/cutting%20video/docs/video_recombine_runbook.md)
- [_agents/workflows/video-recombine.md](/c:/cutting%20video/_agents/workflows/video-recombine.md)
- [skills/video-recombine/SKILL.md](/c:/cutting%20video/skills/video-recombine/SKILL.md)
