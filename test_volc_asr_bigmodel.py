import uuid
import time
import json
import requests

# ======= 1. 在这里填你自己的配置 =======

# 从控制台复制（不要泄露给任何人）
APP_ID = "8935127378"
ACCESS_TOKEN = "MJUJW4X3u2FLZVsXoebuwj_hohLf1Pda"

# 大模型录音文件识别 2.0 的资源 ID
RESOURCE_ID = "volc.seedasr.auc"

# 你先手动上传好的 wav 文件的公网 URL
AUDIO_URL = "https://your-domain.com/path/to/test.wav"

# wav / mp3 / ogg 等，你现在就是 wav
AUDIO_FORMAT = "wav"

# 接口地址
SUBMIT_URL = "https://openspeech.bytedance.com/api/v3/auc/bigmodel/submit"
QUERY_URL = "https://openspeech.bytedance.com/api/v3/auc/bigmodel/query"

# 轮询设置
MAX_QUERY_TIMES = 30       # 最多查 30 次
QUERY_INTERVAL_SEC = 2.0   # 每次间隔 2 秒


# ======= 2. 提交任务 =======

def submit_task(audio_url: str, audio_format: str = "wav") -> str:
    """提交录音识别任务，返回 request_id（任务 ID）"""

    # 自己生成一个 UUID，当作任务 ID，用来绑定这条任务
    request_id = str(uuid.uuid4())

    headers = {
        "Content-Type": "application/json; charset=utf-8",
        "X-Api-App-Key": APP_ID,
        "X-Api-Access-Key": ACCESS_TOKEN,
        "X-Api-Resource-Id": RESOURCE_ID,
        "X-Api-Request-Id": request_id,
        "X-Api-Sequence": "-1",
    }

    body = {
        "user": {
            "uid": "jun-pregnancy-panties"
        },
        "audio": {
            "format": audio_format,
            "url": audio_url
        },
        "request": {
            "model_name": "bigmodel",
            "model_version": "400",   # 用 400 版本，效果稍好
            "enable_itn": True,       # 数字等规范化
            "enable_punc": True,      # 自动加标点
            "show_utterances": True   # 返回分句 + 时间戳
        }
    }

    resp = requests.post(SUBMIT_URL, headers=headers, data=json.dumps(body))
    status_code = resp.headers.get("X-Api-Status-Code")
    message = resp.headers.get("X-Api-Message")
    logid = resp.headers.get("X-Tt-Logid")

    print(f"[submit] http_status={resp.status_code}, api_status={status_code}, msg={message}, logid={logid}")

    if status_code != "20000000":
        raise RuntimeError(f"提交失败，X-Api-Status-Code={status_code}, message={message}")

    # 提交成功就直接用我们自己生成的 request_id
    return request_id


# ======= 3. 轮询任务结果 =======

def query_result(request_id: str):
    """根据 request_id 轮询识别结果，返回 JSON"""

    headers = {
        "Content-Type": "application/json; charset=utf-8",
        "X-Api-App-Key": APP_ID,
        "X-Api-Access-Key": ACCESS_TOKEN,
        "X-Api-Resource-Id": RESOURCE_ID,
        "X-Api-Request-Id": request_id,
        "X-Api-Sequence": "-1",
    }

    for i in range(MAX_QUERY_TIMES):
        resp = requests.post(QUERY_URL, headers=headers, data="{}")
        status_code = resp.headers.get("X-Api-Status-Code")
        message = resp.headers.get("X-Api-Message")
        logid = resp.headers.get("X-Tt-Logid")

        print(f"[query {i+1}] http_status={resp.status_code}, api_status={status_code}, msg={message}, logid={logid}")

        # 处理中的几种情况
        if status_code in ("20000001", "20000002"):
            time.sleep(QUERY_INTERVAL_SEC)
            continue

        # 静音音频，直接失败
        if status_code == "20000003":
            raise RuntimeError("音频被判断为静音，无法识别")

        # 真正成功：body 里有 result
        if status_code == "20000000":
            data = resp.json()
            return data

        # 其它错误，直接抛异常
        raise RuntimeError(f"查询失败，X-Api-Status-Code={status_code}, message={message}")

    raise TimeoutError("多次查询后仍未完成识别，可适当再加大轮询次数或间隔")


# ======= 4. 把 utterances 打印成类似 SRT 的效果 =======

def ms_to_srt_time(ms: int) -> str:
    """毫秒转成 SRT 格式时间 00:00:00,000"""
    sec, ms = divmod(ms, 1000)
    m, s = divmod(sec, 60)
    h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def print_srt_like(data: dict):
    result = data.get("result", {})
    uts = result.get("utterances", [])

    print("\n===== 识别结果（整段） =====")
    print(result.get("text", ""))

    print("\n===== 识别结果（分句 + 时间戳） =====")
    for idx, u in enumerate(uts, start=1):
        st = ms_to_srt_time(u.get("start_time", 0))
        et = ms_to_srt_time(u.get("end_time", 0))
        text = u.get("text", "")
        print(idx)
        print(f"{st} --> {et}")
        print(text)
        print()


# ======= 5. 主流程 =======

if __name__ == "__main__":
    print("开始提交任务 …")
    rid = submit_task(AUDIO_URL, AUDIO_FORMAT)
    print(f"任务已提交，request_id = {rid}")

    print("开始轮询结果 …")
    result_json = query_result(rid)

    print_srt_like(result_json)
