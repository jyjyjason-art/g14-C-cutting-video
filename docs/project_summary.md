# 项目概览

## 当前主线

1. 原始视频处理主线：`in/*.mp4 -> ASR -> 拆段 -> 切片`
2. 语义重组主线：`out/<项目>/片段 -> 初次重组 -> 二次重组`

## 语义重组口径

初次重组：

- 默认 `max_duration = 50s`
- 通用默认 `min_sources = 5`，具体项目可单独覆盖
- 启用整条视频级别主题去重
- 优点片段从整个优点池中选 `2~3` 条
- 结构A/B 已固定为“先转化收口，再可选穿搭延展”

二次重组：

- 仍然是 `50s`
- 必须存在初次重组记录
- 默认以上一轮 `[重组合成/组合方案.json](/c:/cutting%20video/out)` 作为差异化参考
- 优先拉开片段组合差异，同时尽量保住“有效源数量 = 输出条数”

## 拼接稳定性经验

已沉淀的成功经验：

- 只要素材参数不一致，就先统一标准化，再做最终拼接
- 固定输出 `1080x1920 / 30fps / yuv420p / AAC 48kHz 2声道`
- 无音轨片段补静音，避免 concat/filter_complex 产出空文件
- 最终成片再编码成固定 CFR 30fps，可显著降低“快进感”风险

已知失败情况：

- 分辨率、帧率、像素格式、音频参数不一致时直接拼接
- 片段无音轨，但拼接逻辑默认所有输入都有音轨
- 只看 ffmpeg 是否执行，不检查输出文件大小与最终流参数

## 关键脚本

- 初次重组：
  - [out/_generic_recombine.py](/c:/cutting%20video/out/_generic_recombine.py)
- 二次重组：
  - [out/_generic_recombine_second_pass.py](/c:/cutting%20video/out/_generic_recombine_second_pass.py)

## 参考文档

- [docs/video_recombine_rules.md](/c:/cutting%20video/docs/video_recombine_rules.md)
- [docs/video_recombine_runbook.md](/c:/cutting%20video/docs/video_recombine_runbook.md)
- [_agents/workflows/video-recombine.md](/c:/cutting%20video/_agents/workflows/video-recombine.md)
- [skills/video-recombine/SKILL.md](/c:/cutting%20video/skills/video-recombine/SKILL.md)
