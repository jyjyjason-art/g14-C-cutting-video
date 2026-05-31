# 项目概要

## 最终目标
- 一键化批量处理 `in/*.mp4`：抽音频 → 豆包 ASR → DeepSeek 拆段 → ffmpeg 切片（NVENC 优先），输出分段短视频到 `out/<视频名>/`。

## 关键脚本与文件
- `run_pipeline.bat`: 一键执行流水线。
- `scripts/pipeline.py`: 总调度（抽 wav、并发 ASR、并发 DeepSeek、切片）。
- `scripts/asr_client.py`: 豆包 ASR 客户端（0.2s 分包发送，输出 JSON/SRT，带重试）。
- `scripts/deepseek_seg.py`: 调用 DeepSeek 生成分段 JSON/TXT（处理 ```json 包裹，支持模型回退）。
- `scripts/cut_segments.py`: 依据 SRT+segments 计算时间，ffmpeg 切片（NVENC 优先、重编码防不同步）。
- `scripts/utils.py`: 日志、目录、env 加载、ffmpeg 抽音频等通用工具。
- `config.yml`: 全局参数（并发/重试、密钥覆盖、ffmpeg、DeepSeek/ASR 设置）。
- `in/`: 输入 mp4、生成的 wav/SRT/segments。
- `out/`: 分段视频输出（子目录按原视频名）。

## 设计约定
- 输入：`in/*.mp4`；输出：`out/<原视频名>/XX_标签.mp4`。
- 中间文件：`in/<stem>_16k_mono.wav`，`in/<stem>_16k_mono_doubao.{json,srt}`，`in/<stem>_16k_mono_doubao_segments.{json,txt}`。
- 命名：分段输出按序号+label（DeepSeek 输出的 label 字段）。
- ASR：0.2s 分包，bigmodel_nostream，重试 N 次（config 可调）；并发默认 1。
- DeepSeek：默认 `deepseek-chat`，失败回退 reasoner，重试 M 次（config 可调）；并发默认 8。
- 切片：NVENC 优先，失败回退 libx264，重编码防不同步；音频 aac 192k；`crf/preset` 可在 config 调整。
- 密钥：读取 `.env` 或环境变量；如需覆盖可在 config.yml 的 asr.* 填写。

## 已知问题 & TODO
- 日志在 GBK 控制台可能乱码（功能不受影响）。
- ffmpeg/Explorer 可能短时占用文件，需稍等或关闭预览。
- DeepSeek/ASR 网络异常仍可能失败：已加重试+跳过，后续可增加失败汇总报告。
- 目前切片串行（保守），如需提速可评估小并发但注意 GPU/IO 抢占。
- 历史错误记录（已修复）：  
  - 豆包 ASR：曾整段发送导致超时；分包代码缩进错误导致语法异常；中间包带 seq 引发 autoAssignedSequence mismatch。  
  - DeepSeek：返回被 ```json 包裹未解析导致“空响应”；with_suffix 保存路径错误；模型默认 reasoner 空响应，已改 chat 主/ reasoner 备。
