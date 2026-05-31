---
name: video-recombine
description: 语义重组技能，覆盖初次重组、二次重组、成片稳定性处理和故障排查
---

# Video Recombine Skill

## 适用场景

- 用户要求对 `out/<项目>` 执行语义重组
- 用户要求比较初次重组与二次重组的差异
- 用户要求解释当前重组规则
- 用户要求修复空文件、拼接失败、快进感或分辨率不一致问题

## 初次重组规则

- 默认 `max_duration = 50s`
- 默认 `min_sources = 5`
- 可由项目脚本覆盖 `min_sources`
- 同一条视频内尽量避免同主题重复
- 优点片段从整个优点池中选 `2~3` 条

入口：

- [out/_generic_recombine.py](/c:/cutting%20video/out/_generic_recombine.py)

## 二次重组规则

- 同样使用 `50s`
- 必须存在初次重组记录
- 默认读取 `重组合成/组合方案.json`
- 在保产量前提下拉大与上一轮的片段组合差异
- 继续启用整条视频主题去重

入口：

- [out/_generic_recombine_second_pass.py](/c:/cutting%20video/out/_generic_recombine_second_pass.py)

## 成片稳定性规则

遇到以下情况时，必须切到故障处理模式：

- 分辨率不一致
- 帧率不一致
- 有的片段无音轨
- 输出成片为 `0` 字节
- 合成后有明显“快进感”

标准处理：

1. 先检查 `组合方案.json` 是否已生成
2. 如果已生成，只修成片阶段
3. 对每个片段先标准化到：
   - `1080x1920`
   - `30fps`
   - `yuv420p`
   - `AAC 48kHz 2声道`
4. 对无音轨片段补静音
5. 最终成片固定 CFR `30fps`
6. 用 `ffprobe` 和抽样截图做验收
7. 如果验收失败，脚本内自动重跑一次成片阶段

## 执行判断

如果没有上一轮记录：

- 只能执行初次重组
- 不要伪装成二次重组

如果已有上一轮记录且用户明确要“再重组一版”：

- 优先按二次重组处理
- 并明确告诉用户当前差异化是基于初次重组记录进行的

如果方案已经生成但成片异常：

- 优先修成片阶段
- 不重做整批组合方案

## 参考文档

- [docs/video_recombine_rules.md](/c:/cutting%20video/docs/video_recombine_rules.md)
- [docs/video_recombine_runbook.md](/c:/cutting%20video/docs/video_recombine_runbook.md)
- [_agents/workflows/video-recombine.md](/c:/cutting%20video/_agents/workflows/video-recombine.md)
- [AGENTS.md](/c:/cutting%20video/AGENTS.md)
