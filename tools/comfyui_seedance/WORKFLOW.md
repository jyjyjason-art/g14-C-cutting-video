# WORKFLOW

## 目标工作流

```text
ComfyUI 画布
-> LOCAL Seedance 节点
-> 本地后端
-> TOS
-> Ark Seedance API
-> 轮询任务
-> 下载视频
```

## 当前第一版只支持

- `First-Last-Frame to Video`

## 标准使用顺序

1. 启动 ComfyUI
2. 新建空白工作流
3. 添加两张图片节点
4. 添加 `LOCAL Seedance 2.0 First-Last-Frame to Video (Own API)`
5. 连线
6. 填 prompt 和参数
7. 运行

## 成功判定

至少满足一项：

- 本地节点不再弹 credits 窗口
- `local_seedance_bridge.log` 出现本次调用记录
- `outputs/seedance_downloads` 出现新视频

## 当前禁用路径

不要把 Partner Node 当成自己的 API 节点使用。
