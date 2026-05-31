# 预留：把转录或字幕时间轴转换为分段配置的工具。
# 可根据业务自行扩展，例如读取 SRT/JSON 并输出 segments 列表。

def srt_to_segments(path: str):
    raise NotImplementedError("请在此实现转录到 segments 的转换逻辑")
