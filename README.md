# Cutting Video

这个仓库当前有两条主线：

- 主流程：`in/*.mp4 -> ASR -> 拆段 -> 切片 -> out/<项目>/`
- 语义重组：基于 `out/<项目>/` 里的 `*_clips.json + 片段 mp4` 重新组合成成片

## 当前语义重组规则

初次重组：

- 默认总时长上限 `50s`
- 默认最少来源数由通用引擎控制，默认值 `5`
- 同一条视频内尽量避免同主题重复
- 优点片段从整个 `优点` 池中选 `2~3` 条
- 结构A：`钩子 -> 优点2~3条 -> 可选同类商品缺点 -> 可选个人感受/个人情绪 -> 督促购买/补优点 -> 可选穿搭意见`
- 结构B：`个人感受/个人情绪/钩子 -> 优点2~3条 -> 可选同类商品缺点 -> 督促购买/补优点 -> 可选穿搭意见`

二次重组：

- 同样使用 `50s`
- 必须先存在初次重组记录
- 默认读取 `重组合成/组合方案.json`
- 在保产量前提下，优先拉开与初次重组的片段组合差异

## 稳定拼接口径

为避免因为素材参数不一致造成空文件、拼接失败或“快进感”，当前通用初次重组引擎采用统一标准化拼接：

- 每个片段先统一为 `1080x1920`
- 固定 `30fps`
- 固定像素格式 `yuv420p`
- 固定音频 `AAC 48kHz 2声道`
- 对无音轨片段自动补静音
- 最终成片再按相同参数做统一输出
- 成片输出后自动做参数验收
- 如果文件为空、参数不符或音视频漂移异常，脚本会自动重跑一次成片阶段

这套口径来自已验证的问题修复经验，适用于后续同类故障。

## 关键实现

- 初次重组通用引擎：
  - [out/_generic_recombine.py](/c:/cutting%20video/out/_generic_recombine.py)
- 二次重组通用引擎：
  - [out/_generic_recombine_second_pass.py](/c:/cutting%20video/out/_generic_recombine_second_pass.py)

## 文档入口

- 规则总文档：
  - [docs/video_recombine_rules.md](/c:/cutting%20video/docs/video_recombine_rules.md)
- 故障处理 runbook：
  - [docs/video_recombine_runbook.md](/c:/cutting%20video/docs/video_recombine_runbook.md)
- Workflow：
  - [_agents/workflows/video-recombine.md](/c:/cutting%20video/_agents/workflows/video-recombine.md)
- Skill：
  - [skills/video-recombine/SKILL.md](/c:/cutting%20video/skills/video-recombine/SKILL.md)
- Agent 约定：
  - [AGENTS.md](/c:/cutting%20video/AGENTS.md)
