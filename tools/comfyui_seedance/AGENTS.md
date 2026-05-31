# AGENTS

## 项目定位

这是 `ComfyUI` 画布层，不是新的生成后端。

## 默认维护原则

- 继续复用 `seedance_2_0`
- 不重复实现 TOS / Ark API / 轮询 / 下载
- 优先维护本地桥接节点，而不是扩写更多 Partner Node 适配

## 当前优先级

1. 让本地 `LOCAL` 节点稳定可用
2. 让节点运行状态更清楚
3. 补本地 workflow 模板

## 当前风险点

- 用户容易误选 credits 节点
- ComfyUI 层的“结果展示”还不如网页前端直观

## 验收标准

- 不弹 credits 窗口
- 本地桥接日志有记录
- 最终视频成功落到 `outputs/seedance_downloads`
