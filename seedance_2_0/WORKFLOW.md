# WORKFLOW

## 目标

用最短路径完成 `Seedance 2.0` 本地上传、任务提交、状态跟踪和结果下载。

## 当前标准工作流

```text
本地前端选文件
-> 后端接收上传
-> 上传到 TOS
-> 生成 get_object 预签名 URL
-> 组装 Ark Seedance API 请求
-> 提交生成任务
-> 轮询任务状态
-> 下载视频到 outputs/seedance_downloads
```

## 运行入口

1. 启动服务：

```powershell
python seedance_console.py
```

2. 打开页面：

```text
http://127.0.0.1:8765
```

## 前端使用顺序

1. 选择任务模式
2. 填写提示词和参数
3. 上传图片 / 视频 / 音频
4. 点击生成
5. 查看任务列表状态
6. 成功后打开视频链接或下载

## 后端关键职责

- `save_uploaded_file(...)`：上传文件并生成 TOS URL
- `default_payload(...)`：生成 Seedance 请求体
- `submit_generation(...)`：创建任务
- `query_generation(...)`：轮询任务
- `download_result(...)`：下载结果到本地

## 成功判定

至少满足下列一项：

- 任务状态为 `succeeded`
- 返回结果中有 `video_url`
- 本地 `outputs/seedance_downloads` 出现新视频文件

## 错误判定

重点错误：

- `resource download failed`
- `InvalidParameter`
- `api_key_configured = false`
- `tos_configured = false`

## 不推荐路径

- 不再把本地 `127.0.0.1/uploads/...` 当作正式参考素材源
- 不再依赖手工复制公网素材 URL 作为主流程
