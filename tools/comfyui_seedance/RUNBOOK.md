# RUNBOOK

## 启动

双击：

- `C:\cutting video\tools\comfyui_seedance\start_comfyui_seedance.bat`

访问：

- `http://127.0.0.1:8188`

## 关键检查

### 1. ComfyUI 是否在线

```powershell
curl http://127.0.0.1:8188/prompt
```

### 2. 本地节点是否加载

```powershell
curl http://127.0.0.1:8188/object_info/LocalSeedanceFirstLastFrameToVideo
```

预期：

- 返回 `200`
- 返回里有本地节点信息

### 3. 运行日志

看：

- `C:\cutting video\tools\comfyui_seedance\local_seedance_bridge.log`
- `C:\cutting video\tools\comfyui_seedance\comfyui.err.log`

## 常见故障

### 弹 credits 窗口

原因：

- 用错了 Partner Node

处理：

- 换成 `LOCAL Seedance 2.0 First-Last-Frame to Video (Own API)`

### 节点搜不到

处理：

- `Ctrl + F5` 强刷
- 新建空白 workflow
- 再搜 `LOCAL Seedance`

### 节点运行但没结果

先看：

- `local_seedance_bridge.log`
- `seedance_2_0\outputs\seedance_downloads`

## 回滚原则

如果 ComfyUI 这层不稳定，不动 `seedance_2_0` 主后端，直接回退到网页前端继续使用。
