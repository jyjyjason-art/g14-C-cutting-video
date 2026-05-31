# RUNBOOK

## 1. 日常启动

```powershell
cd C:\cutting video\seedance_2_0
python seedance_console.py
```

访问：

- `http://127.0.0.1:8765`

## 2. 基础检查

### 配置检查

确认 `.env` 存在并包含：

- `ARK_API_KEY`
- `TOS_BUCKET`
- `TOS_REGION`
- `TOS_ENDPOINT`
- `TOS_ACCESS_KEY`
- `TOS_SECRET_KEY`

### 接口检查

```powershell
curl http://127.0.0.1:8765/api/config
```

预期：

- `api_key_configured = true`
- `tos_configured = true`

## 3. 语法检查

```powershell
python -m py_compile seedance_console.py query_task.py wait_and_download.py
```

## 4. 常见故障

### 症状：前端能上传，但 Seedance 失败

优先检查：

- 是否仍在用本地 `127.0.0.1` 素材地址
- `tos_configured` 是否为 `true`
- TOS 预签名 URL 是否有效

### 症状：页面打不开

优先检查：

- `seedance_console.py` 是否在运行
- `server.err.log` 是否有异常

### 症状：本地上传无返回

优先检查：

- `/api/upload` 是否返回 `201`
- TOS AK/SK 是否有效

## 5. 日志位置

- `server.out.log`
- `server.err.log`

## 6. 结果目录

- `C:\cutting video\seedance_2_0\outputs\seedance_downloads`

## 7. 已验证任务

- `cgt-20260512125207-v8mln`
- `cgt-20260512153142-dxvgf`
- `cgt-20260512160845-7qqlh`

## 8. 回滚原则

如果 TOS 新逻辑异常：

1. 不动网页结构
2. 优先回滚后端上传函数
3. 保持任务提交主逻辑不动

## 9. 维护建议

- 定期轮换 TOS `AK/SK`
- 保留成功任务样本
- 不要删除真实成功任务的下载文件，作为回归验证样本
