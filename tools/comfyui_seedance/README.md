# ComfyUI + Local Seedance Bridge

## 1. 项目定位

这个目录不是新的 Seedance 后端。

它的定位是：

- 本地运行 `ComfyUI`
- 作为画布式前端
- 通过本地自定义节点调用已经跑通的 `seedance_2_0` 后端能力

整体链路：

`ComfyUI -> 本地节点 -> seedance_2_0 后端 -> TOS -> Ark Seedance 2.0 API`

## 2. 当前目标

当前本地节点已收口到 `Local / Seedance` 分类：

- `LOCAL Seedance 2.0 Text-to-Video (Own API)`
- `LOCAL Seedance 2.0 First-Frame-to-Video (Own API)`
- `LOCAL Seedance 2.0 First-Last-Frame to Video (Own API)`
- `LOCAL Seedance 2.0 Reference-to-Video (Own API)`

目标是：

- 复用本地后端
- 调用你自己的 Seedance API
- 不走 ComfyUI Partner credits

## 3. 当前已完成状态

- `ComfyUI` 已本地部署
- 本地地址：`http://127.0.0.1:8188`
- 自定义桥接节点代码已落地
- 本地节点已被 `ComfyUI` 识别

## 4. 当前正确节点

正确节点：

- `Local -> Seedance -> LOCAL Seedance 2.0 Text-to-Video (Own API)`
- `Local -> Seedance -> LOCAL Seedance 2.0 First-Frame-to-Video (Own API)`
- `Local -> Seedance -> LOCAL Seedance 2.0 First-Last-Frame to Video (Own API)`
- `Local -> Seedance -> LOCAL Seedance 2.0 Reference-to-Video (Own API)`

不要用：

- `ByteDance Seedance 2.0 First-Last-Frame to Video`
- `ByteDance Seedance 2.0 Reference to Video`

这些是 Partner Nodes，会走 credits 计费。

## 5. 当前已知问题

- 如果误用了 Partner Node，会弹 credits / `Payment Required`
- 这不是你自己的 API 出错，而是节点用错了

## 6. 目录说明

- `ComfyUI/`：ComfyUI 主程序
- `venv/`：Python 虚拟环境
- `workflows/`：本地 workflow
- `local_seedance_bridge.log`：本地桥接节点日志
- `comfyui.out.log` / `comfyui.err.log`：ComfyUI 启动日志
- `start_comfyui_seedance.bat`：启动脚本

## 7. 当前桥接方式

当前桥接节点不是重写一套新调用，而是复用现有项目：

- `C:\cutting video\seedance_2_0\seedance_console.py`

好处：

- 不重复维护两套 Seedance 调用逻辑
- TOS / API / 下载链路只维护一套
- 回滚成本低

## 8. 如何使用

### 多模态参考生视频

1. 打开 `ComfyUI`
2. 新建空白画布
3. 放一个 `LOCAL Seedance 2.0 Reference-to-Video (Own API)`
4. 按需接入：
5. `image_1 ~ image_9`
6. `video_1 ~ video_3`
7. `audio_1 ~ audio_3`
8. 填 `prompt` 和参数
9. 运行

### 首尾帧生视频

1. 放两个 `加载图像`
2. 放一个 `LOCAL Seedance 2.0 First-Last-Frame to Video (Own API)`
3. 接到 `first_frame` / `last_frame`
4. 填参数
5. 运行

## 9. 结果目录

生成结果仍然下载到：

- `C:\cutting video\seedance_2_0\outputs\seedance_downloads`

## 10. 已知验证

本地节点可查：

- `/object_info/LocalSeedanceTextToVideo`
- `/object_info/LocalSeedanceFirstFrameToVideo`
- `/object_info/LocalSeedanceFirstLastFrameToVideo`
- `/object_info/LocalSeedanceReferenceVideoToVideo`

这些节点都应位于：

- `category = Local/Seedance`

## 11. 当前缺口

- `asset_x` 还没有接入本地后端链路
- `auto_downscale` 还没有接入本地后端链路
- 更完整的 ComfyUI workflow 模板
- 更直观的运行状态显示
- 统一 ComfyUI 与网页前端的结果索引

## 12. 当前待办

- [x] 用本地 `LOCAL` 节点做一次真实成功出片验证
- [ ] 补 `LOCAL` 节点可直接导入的 workflow JSON
- [ ] 补 `LOCAL` 节点更直观的状态显示
- [ ] 统一 ComfyUI 输出和网页前端输出的结果索引
