---
description: 初次重组与二次重组 workflow，统一 50s 口径，并固化成片稳定性处理流程
---

# Video Recombine Workflow

## 初次重组

前提：

- 项目目录下有 `*_clips.json`
- 对应片段 `mp4` 存在

执行规则：

- 使用 [out/_generic_recombine.py](/c:/cutting%20video/out/_generic_recombine.py)
- 总时长固定 `<= 50s`
- 通用默认 `min_sources = 5`
- 同一条视频内尽量避免主题重复
- 优点片段从整个优点池选 `2~3` 条

输出：

- `重组合成/组合方案.json`
- `重组合成/方案明细/*.txt`
- `重组合成/重组_XX_结构A|B.mp4`

## 二次重组

前提：

- 必须先有初次重组记录：`重组合成/组合方案.json`

执行规则：

- 使用 [out/_generic_recombine_second_pass.py](/c:/cutting%20video/out/_generic_recombine_second_pass.py)
- 总时长仍是 `<= 50s`
- 优先避开上一轮同条视频里已使用片段
- 保持主题去重
- 尽量保持“有效源数量 = 输出条数”

失败条件：

- 如果不存在初次重组记录，二次重组必须直接停止

## 成片阶段 workflow

这是初次与二次重组共用的成片处理口径。

1. 先生成组合方案
2. 对每个片段做标准化
3. 标准化目标：
   - `1080x1920`
   - `30fps`
   - `yuv420p`
   - `AAC 48kHz 2声道`
4. 对无音轨片段补静音
5. 最终成片固定输出 CFR `30fps`
6. 成片后必须验证：
   - 文件非零
   - 帧率一致
   - 音频采样率一致
7. 如果验证失败，自动重跑一次成片阶段

## 故障处理 workflow

如果出现空文件、快进感、分辨率不一致或拉伸问题：

1. 先判断方案是否已生成
2. 已生成则只修成片阶段，不重做整批方案
3. 用 `ffprobe` 检查片段参数
4. 重走标准化拼接链路
5. 重新验证输出文件和抽查样本

参考：

- [docs/video_recombine_rules.md](/c:/cutting%20video/docs/video_recombine_rules.md)
- [docs/video_recombine_runbook.md](/c:/cutting%20video/docs/video_recombine_runbook.md)
