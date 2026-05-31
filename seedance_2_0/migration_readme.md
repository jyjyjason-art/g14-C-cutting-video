# 迁移说明

## 迁移目标

把当前 `seedance_2_0` 项目迁移到另一台 Windows 机器，并保持：

- 本地网页前端可用
- TOS 上传可用
- Seedance 2.0 API 可用

## 最小迁移内容

复制整个目录：

- `C:\cutting video\seedance_2_0`

## 迁移后必须检查

1. Python 环境可用
2. `.env` 已正确配置
3. `ARK_API_KEY` 有效
4. `TOS_*` 配置有效

## 迁移后验证

```powershell
python -m py_compile seedance_console.py query_task.py wait_and_download.py
python seedance_console.py
curl http://127.0.0.1:8765/api/config
```

预期：

- `api_key_configured = true`
- `tos_configured = true`

## 迁移后第一条测试任务

优先跑一个最小首帧图生或参考视频任务，确认能真实出片。
