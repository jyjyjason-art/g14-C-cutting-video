# ComfyUI + Seedance 迁移说明

## 1. 包内内容

这个迁移包默认包含：

- `seedance_2_0`
- `tools\comfyui_seedance`
- 本说明文件

为了降低体积并减少跨电脑环境不兼容问题，这个迁移包默认不包含可直接复用的 `venv`。

这个包的目标是把当前这套：

- 本地 `Seedance API` 后端
- 本地 `ComfyUI`
- `LOCAL Seedance 2.0 ... (Own API)` 节点

一起迁移到另一台 Windows 电脑。

## 2. 推荐目标目录

最稳的迁移方式是：

- 在新电脑创建 `C:\cutting video`

然后把压缩包解压后，保持目录结构不变。

推荐保持最终路径为：

- `C:\cutting video\seedance_2_0`
- `C:\cutting video\tools\comfyui_seedance`

原因：

- 当前项目里有多处硬编码路径直接写的是 `C:\cutting video`
- 如果你改成别的盘符或目录，需要额外改代码和启动脚本

## 3. 新电脑需要具备

- Windows
- Python 3.10 可用
- 网络可访问 Ark / TOS
- 如果要跑 ComfyUI，本机需要具备对应显卡环境

## 4. 解压后优先检查

先检查这些文件是否还在：

- `seedance_2_0\.env`
- `seedance_2_0\启动Seedance控制台.bat`
- `tools\comfyui_seedance\start_comfyui_seedance.bat`

再检查 `.env` 里的配置是否有效：

- `ARK_API_KEY`
- `TOS_BUCKET`
- `TOS_REGION`
- `TOS_ENDPOINT`
- `TOS_ACCESS_KEY`
- `TOS_SECRET_KEY`

## 5. 先验证 Seedance 后端

打开 PowerShell：

```powershell
cd "C:\cutting video\seedance_2_0"
python -m py_compile seedance_console.py query_task.py wait_and_download.py
python seedance_console.py
```

再开另一个 PowerShell：

```powershell
curl http://127.0.0.1:8765/api/config
```

预期：

- `api_key_configured = true`
- `tos_configured = true`

## 6. 再验证 ComfyUI

打开 PowerShell：

```powershell
cd "C:\cutting video\tools\comfyui_seedance"
.\start_comfyui_seedance.bat
```

打开浏览器访问：

- `http://127.0.0.1:8188`

再检查本地节点是否加载：

```powershell
curl http://127.0.0.1:8188/object_info/LocalSeedanceFirstLastFrameToVideo
curl http://127.0.0.1:8188/object_info/LocalSeedanceReferenceVideoToVideo
```

## 7. 迁移后第一条回归测试

优先跑一条最小真实任务，不要先做复杂 workflow。

建议顺序：

1. 本地 `Text-to-Video`
2. 本地 `First-Frame-to-Video`
3. 本地 `Reference-to-Video`

重点确认：

- 不弹 credits
- 节点能正常提交任务
- 最终视频成功落到结果目录

## 8. 结果目录

默认结果目录：

- `C:\cutting video\seedance_2_0\outputs\seedance_downloads`

## 9. 如果 ComfyUI 能开但节点不对

先做这几个动作：

1. `Ctrl + F5` 强刷页面
2. 删除旧节点实例
3. 从左侧重新拖新的 `LOCAL Seedance` 节点
4. 必要时重启 ComfyUI

## 10. 关于 venv

本包默认不包含 `tools\comfyui_seedance\venv`。

原因是跨电脑时，旧 `venv` 很容易因为这些情况失效：

- Python 安装路径变化
- 显卡 / CUDA 环境变化
- 某些二进制依赖不兼容

如果启动异常，最稳的处理方式是：

1. 保留代码目录
2. 在 `tools\comfyui_seedance` 下重新创建 `venv`
3. 重新安装依赖

## 11. 当前已知未完全收口项

当前这套本地节点已经能用，但以下能力还没完整接入：

- `asset_x`
- `auto_downscale`

这些不影响当前主链路迁移。
