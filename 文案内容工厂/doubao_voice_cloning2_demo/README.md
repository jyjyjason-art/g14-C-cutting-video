# 豆包声音复刻模型 2.0 Demo

这个目录提供一个最小可运行版本：输入文本，调用豆包声音复刻模型 2.0，输出本地 `wav` 文件。

当前默认走官方 HTTP Chunked/SSE 单向流式 V3 接口。
最新默认配置已切到“声音复刻大模型”这条链路，适合直接调用你训练成功的复刻音色。

- 请求地址：`https://openspeech.bytedance.com/api/v3/tts/unidirectional`
- 输出格式：`wav`
- 默认资源与音色从本目录 `.env` 读取

## 建议目录结构

当前目录已整理为：

- `in/`：批量输入目录
- `out/`：正式输出目录
- `scripts/`：核心脚本目录
- `web/`：本地网页界面资源
- `docs/`：说明文档目录
- `archive/`：历史调试与归档目录

目录说明见：

- [`docs/目录结构说明.md`](./docs/目录结构说明.md)
- [`docs/文字与标点控制TTS节奏实战规则表.md`](./docs/文字与标点控制TTS节奏实战规则表.md)
- [`docs/网页工作台使用说明.md`](./docs/网页工作台使用说明.md)

## 文件说明

- `run_tts.py`：命令行入口
- `run_batch_tts.py`：批量入口，扫描 `in/` 下的文案文件并输出到 `out/`
- `tts_client.py`：TTS 客户端实现
- `.env`：当前本地配置
- `.env.example`：配置模板
- `in/`：批量输入目录
- `out/`：输出音频目录
- `scripts/`：脚本目录
- `docs/`：说明文档目录
- `archive/out_probe/`：早期调试输出归档，可忽略
- `web/`：网页界面静态资源

## 运行方式

在当前目录执行：

```bash
python3 scripts/run_tts.py --text "你好，欢迎试听豆包声音复刻模型 2.0"
```

指定输出文件：

```bash
python3 scripts/run_tts.py --text "你好，欢迎试听豆包声音复刻模型 2.0" --out "./out/test.wav"
```

临时覆盖鉴权或资源参数：

```bash
python3 scripts/run_tts.py \
  --text "这是一段测试语音" \
  --access-key "你的新 key" \
  --resource-id "你的资源 ID" \
  --voice "你的音色 ID"
```

从文本文件读取：

```bash
python3 scripts/run_tts.py --text-file "./sample.txt"
```

批量读取 `in/` 目录：

```bash
python3 scripts/run_batch_tts.py
```

如果要覆盖同名输出：

```bash
python3 scripts/run_batch_tts.py --overwrite
```

启动本地网页界面：

```bash
python3 scripts/web_app.py
```

默认打开：

```text
http://127.0.0.1:8787
```

详细说明见：

- [`docs/网页工作台使用说明.md`](./docs/网页工作台使用说明.md)

## 双击启动

如果你不想记命令，项目根目录已经准备好了双击启动文件：

- macOS：`启动网页工作台.command`
- Windows：`启动网页工作台.bat`

作用：

- 自动启动本地网页服务
- 自动打开浏览器
- 默认地址为 `http://127.0.0.1:8787`

如果默认端口被占用：

- macOS 可以在终端执行：`./启动网页工作台.command 8790`
- Windows 可以在命令行执行：`启动网页工作台.bat 8790`

覆盖默认音色：

```bash
python3 scripts/run_tts.py --text "这是一段测试语音" --voice "S_UAqI1kzI1"
```

探测音色字段写法：

```bash
python3 scripts/run_tts.py --text "这是一段测试语音" --probe-voice-modes --out "./out"
```

## 配置项

`.env` 中支持：

- `DOUBAO_TTS_APP_ID`
- `DOUBAO_TTS_ACCESS_KEY`
- `DOUBAO_TTS_RESOURCE_ID`：声音复刻官方资源 ID，当前可用值为 `seed-icl-2.0`
- `DOUBAO_TTS_VOICE_ID`
- `DOUBAO_TTS_URL`：可选，默认官方单向流式 V3 地址

命令行也支持临时覆盖：

- `--app-id`
- `--access-key`
- `--resource-id`
- `--voice`
- `--url`
- `--voice-mode`
- `--probe-voice-modes`

## 批量输入格式

如果你想批量准备文案转音频，推荐直接放到：

- `in/*.txt`

也支持：

- `in/*.md`

最推荐的方式是：

- 一个文件对应一条音频
- 文件名就是输出音频名
- 文件内容就是要合成的完整文案

例如：

- `in/01_开场文案.txt`
- `in/02_安全裤卖点.txt`
- `in/03_催单文案.txt`

对应会生成：

- `out/01_开场文案.wav`
- `out/02_安全裤卖点.wav`
- `out/03_催单文案.wav`

### 推荐文件格式

推荐：

- UTF-8 编码的 `.txt`

原因：

- 最稳定
- 不容易混入 Markdown 符号
- 最适合直接做口播文案

### 文件内容怎么写

最简单的写法就是纯文本，直接把整段文案放进去。

示例：

```text
马上要去做四维了，你看我这个大肚子哈，不给你们测安全裤啊，真的是浪费了。
千万不要去买这种带有一个调节绳的，调紧了勒肚子，旁边这个扣子还老硌腰了。
也不要穿这种没有底裆的，里面穿个内裤，外面套个安全裤，里三层外三层，卡裆夹屁股就算了，还特别闷热。
```

### 写内容时的建议

- 直接写完整文案，不要加标题行
- 不要写“文案一”“备注”“音色”等管理信息到正文里
- 想让 TTS 停顿更自然，就直接在正文里用逗号句号控制节奏
- 一条文件里只放一段最终要播的文案
- 一个 `.txt` 文件默认只对应一条音频

### 生成命名方式

批量模式下，输出文件直接继承输入文件名，只把扩展名改成 `.wav`。

例如：

- `in/01_四维产检文案.txt`
- `out/01_四维产检文案.wav`

### 不推荐的格式

不推荐把一个文件写成这种管理清单：

```text
标题：四维产检安全裤
用途：口播
备注：节奏慢一点
正文：马上要去做四维了……
```

因为这些管理字段也会被一起读出来。

如果你需要管理信息，建议放在文件名里，而不是正文里。

## 返回与错误

成功时会打印：

- 输出文件路径
- 服务端 `log_id`
- 如接口返回了 `usage`，会一并打印
- 如请求字幕时间戳，会打印字幕事件数量

常见失败原因：

- `.env` 缺少必要字段
- `Access Key` 无效
- `Resource ID` 不匹配当前模型
- 音色未授权或音色 ID 错误
- 接口返回了非 200 状态或错误码

本次实际联调里出现过几类很有参考价值的错误：

- `requested resource not granted`
  说明当前 `Access Key + Resource ID` 组合没有拿到该资源授权。
- `resource ID is mismatched with speaker related resource`
  说明当前音色和 `Resource ID` 不是同一条授权链路，常见于用了通用资源 ID，但音色属于某个单独实例。
- `requested grant not found in SaaS storage`
  常见于把错误产品线的 key 或实例 ID 混到当前调用里。

这次实测已确认：

- `VoiceCloning...` 这类控制台实例 ID 不能直接作为接口 `resource_id`
- 声音复刻链路应使用 `seed-icl-2.0`

## 备注

- 当前实现优先保证“能生成本地 wav 文件”。
- 如果后续需要切换到 WebSocket 单向流式，可以在保留命令行入口的情况下替换 `tts_client.py` 内部传输层。
- 如果后续要做多条文案写在一个文件里自动拆分，建议再单独扩展输入协议，不建议直接混在当前纯文本模式里。
