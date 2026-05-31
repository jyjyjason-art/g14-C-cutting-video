# API 与用法说明

## API 信息来源

当前 `文案内容工厂` 用到的 API 信息主要来自：

- `依赖文件归档/macmini_api_bundle/doubao_asr_stream_demo.py`
- `依赖文件归档/macmini_api_bundle/asr_client.py`
- `依赖文件归档/macmini_api_bundle/config.yml`
- `依赖文件归档/macmini_api_bundle/MAC_MINI_USAGE.md`

## 当前涉及到的关键信息

### 豆包 ASR

常见字段：

- `DOUBAO_APP_ID`
- `DOUBAO_ACCESS_KEY`
- `DOUBAO_RESOURCE_ID`
- `DOUBAO_WS_URL`

说明：

- 当前这套链路是用豆包流式 ASR 做转录
- 本地现成可运行的信息已经包含在复制过来的 `doubao_asr_stream_demo.py` 中
- 若迁移到其他电脑，优先检查这些字段是否还能用

### 文案拆解模型

常见字段：

- `ARK_API_KEY`
- `DEEPSEEK_BASE_URL`

说明：

- `deepseek_seg.py` 虽然名字叫 `deepseek`，但当前实际配置更偏向火山方舟/豆包兼容调用
- 具体模型配置看 `config.yml`

## 当前推荐用法

### 1. 下载阶段

推荐入口：

- `依赖文件归档/douyin-downloader/run_audio_only.sh`

用途：

- 批量处理抖音链接
- 当前流程里用于快速拿到音频结果

注意：

- 这个下载器默认的 `music.mp3` 不是视频人声音轨
- 如果要做口播转录，仍然建议保留 `mp4` 再提音轨

### 2. 转录阶段

推荐入口：

- `依赖文件归档/macmini_api_bundle/asr_client.py`

用途：

- 更适合长音频或分块上传识别

兼容要求：

- 先把音频整理为 `wav / PCM / 16k / 单声道`

### 3. 拆解阶段

推荐入口：

- `依赖文件归档/macmini_api_bundle/deepseek_seg.py`

固定标签：

- `钩子`
- `优点1`
- `优点2`
- `个人情绪`
- `同类商品缺点1`
- `同类商品缺点2`
- `同类商品缺点3`
- `同类商品缺点4`
- `优点3`
- `优点4`
- `优点5`
- `优点6`
- `穿搭意见`
- `个人感受`
- `督促购买`

## 迁移建议

1. 先复制 `00_说明与技能`
2. 再复制原始项目 `douyin-downloader` 和 `macmini_api_bundle`
3. 如只想备份关键脚本，`依赖文件归档` 已经提供了一套精简副本
4. 迁移后优先检查 API 字段、Cookie 和 Python 环境是否仍然可用

## 重要提醒

- 复制过来的脚本里可能包含本地路径或现有 API 字段
- 换电脑后不要直接假设这些值仍然有效
- 真正执行前先跑环境检查脚本，再做一次最小化测试
