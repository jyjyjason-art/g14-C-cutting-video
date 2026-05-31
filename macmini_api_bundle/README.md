# 批量短视频分段流水线

一键从 `in/*.mp4` 到分段小视频，流程：抽取音频 → 豆包 ASR → DeepSeek 拆段 → ffmpeg 切片（NVENC 优先）。已提供 `run_pipeline.bat` 双击即可执行。

## 运行前准备
- 安装依赖：`pip install -r requirements.txt`（需 Python 3.10+，`ffmpeg` 在 PATH）。
- 配好密钥（可放 `.env`，会自动加载）：
  - `DOUBAO_APP_ID`
  - `DOUBAO_ACCESS_KEY`
  - `DOUBAO_RESOURCE_ID`
  - `DEEPSEEK_API_KEY`
  （豆包外部 demo 脚本里已硬编码密钥，流水线用的是内部并发客户端，读取上面环境变量。）
- 输入目录：`in/`（放 mp4），输出：`out/<视频名>/...`。

## 一键运行
- 双击 `run_pipeline.bat`，或终端执行：
  ```
  cd "C:\cutting video"
  python -m scripts.pipeline --config config.yml
  ```

## 配置要点（config.yml）
- `input_dir` / `output_dir` / `glob`: 输入输出目录与匹配模式。
- `asr_workers`: ASR 并发数（本地资源有限可设 1）。`asr_retries`: ASR 重试次数。
- `asr`: `ws_url`（默认 bigmodel_nostream），`sample_rate/channels/sample_width`，如需覆盖密钥可在此填 `app_id/access_key/resource_id`。
- `deepseek_workers`: DeepSeek 并发数（默认 8）。`deepseek_retries`: 重试次数。`model`: 默认 `deepseek-chat`，失败自动切 reasoner。
- `ffmpeg`: `prefer_nvenc`（true 启用 NVENC，失败回退 CPU）、`crf`、`preset`、`extra_args`（默认带音频重采样防漂移）。

## 流程概述
1) 抽/复用 wav：为每个 mp4 生成 `<stem>_16k_mono.wav`。
2) 豆包 ASR（并发，0.2s 分包发送）：生成 `<stem>_16k_mono_doubao.json/.srt`；失败重试，仍失败则记录并跳过该文件。
3) DeepSeek 拆段（并发）：生成 `<stem>_16k_mono_doubao_segments.json/.txt`，默认 chat，失败自动 reasoner，重试后仍失败则跳过该文件。
4) 切片（串行/小并发，NVENC 优先）：按 segments+SRT 切出片段到 `out/<视频名>/`。

## 主要脚本作用
- `scripts/pipeline.py`：总入口，调度抽音频、并发 ASR、并发 DeepSeek、切片，带重试与失败跳过。
- `scripts/asr_client.py`：豆包 ASR 客户端，0.2s 分包发送，输出 JSON/SRT。
- `scripts/deepseek_seg.py`：调用 DeepSeek 生成分段 JSON/TXT（解析 ```json 包裹，支持回退模型）。
- `scripts/cut_segments.py`：按 SRT+segments 计算时间，ffmpeg 切片（NVENC 优先，重编码防不同步）。
- `scripts/utils.py`：通用工具（日志、目录、ffmpeg 抽音频、env 加载与清理）。
- `run_pipeline.bat`：一键执行流水线。

## 常见问题
- 豆包超时：已改为 0.2s 分包 + 重试；仍失败则跳过，不阻断其他文件。
- DeepSeek 空响应：已处理 ```json 包裹，失败自动切 reasoner 并重试。
圈+文件占用：任务结束后 ffmpeg 会退出，如提示占用可稍等或关闭预览/播放器。
