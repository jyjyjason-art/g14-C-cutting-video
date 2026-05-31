# Seedance Local Manager

## 1. 项目定位

`seedance_2_0` 是一个本地控制台项目，用来管理你自己的火山 `Seedance 2.0` API 调用链路。

当前已经真实跑通的链路是：

`本地网页前端 -> 本地上传素材 -> 自动上传到 TOS -> 生成 TOS 预签名 URL -> 调用 Ark Seedance 2.0 API -> 轮询任务 -> 下载成片到本地 outputs`

这个项目不是模型本体，也不是体验中心壳子。它的职责是：

- 管理本地上传
- 管理 TOS 上传
- 组装 Seedance 请求
- 管理任务状态
- 下载生成结果

## 2. 当前已完成状态

### 已验证成功

- 本地图片 / 视频 / 音频上传
- 自动上传到火山 TOS
- 使用 TOS 预签名 URL 作为 Seedance 参考素材
- `Seedance 2.0` 真实出片
- 本地网页任务台可查看任务、刷新状态、下载成片

### 已验证成功的真实任务

- `cgt-20260512125207-v8mln`
- `cgt-20260512153142-dxvgf`
- `cgt-20260512160845-7qqlh`

## 3. 目录说明

- `seedance_console.py`：本地 HTTP 服务主入口
- `query_task.py`：单任务查询脚本
- `wait_and_download.py`：等待任务成功并下载结果
- `web/`：本地前端页面
- `data/`：任务数据、设置数据
- `uploads/`：历史本地上传回退目录
- `outputs/seedance_downloads/`：生成结果下载目录
- `server.out.log` / `server.err.log`：本地服务日志

## 4. 环境变量

根目录 `.env` 当前应至少包含：

```env
ARK_API_KEY=your_ark_api_key

TOS_BUCKET=seedance-media-jun-20260512-01
TOS_REGION=cn-beijing
TOS_ENDPOINT=https://tos-cn-beijing.volces.com
TOS_ACCESS_KEY=your_tos_access_key
TOS_SECRET_KEY=your_tos_secret_key
```

说明：

- 只配 `ARK_API_KEY`，网页仍可运行，但上传链路会退回本地回退逻辑，不适合作为正式参考素材源
- 配齐 `TOS_*` 后，上传链路会走 `TOS -> 预签名 URL -> Seedance`
- 当前项目已经按 `TOS 预签名 URL` 方案收口
- 之前暴露过一组 `AK/SK`，后续建议在火山控制台轮换

## 5. 支持的模型

- `doubao-seedance-2-0-260128`
- `doubao-seedance-1-5-pro-251215`

说明：

- 当前主验证链路是 `Seedance 2.0`
- `1.5-pro` 已接入为可选模型，但未作为当前主工作流继续扩展

## 6. 支持的输入模式

- 文生视频
- 首帧图生视频
- 首尾帧图生视频
- 多模态参考

多模态限制：

- 参考图片最多 9 张
- 参考视频最多 3 段
- 参考音频最多 3 段
- 参考音频不能单独使用

## 7. 前端当前能力

- 本地文件上传
- 自动上传到 TOS
- 自动刷新任务列表（15 秒轮询）
- 任务表列宽可拖拽
- 支持下载结果
- 支持复制提示词
- 支持上传素材移除

## 8. 当前正确链路

### 正确

`本地文件 -> TOS -> 预签名 URL -> Seedance`

### 错误

`本地文件 -> 127.0.0.1/uploads/... -> Seedance`

后者只对本机可见，Seedance 云端无法读取。

## 9. 输出目录

生成结果默认下载到：

- `C:\cutting video\seedance_2_0\outputs\seedance_downloads`

## 10. 已知注意事项

- 当前正式方案依赖 `TOS 预签名 URL`
- 预签名 URL 有时效，不是永久公开链接
- 当前适合“上传后立即提交生成”的工作流
- 真人人像素材不建议混用普通参考图链路，应按平台合规要求处理
- 历史失败任务仍会保留在任务列表中，避免误判当前链路状态

## 11. 可扩展方向

- 增加 TOS 生命周期清理策略说明
- 增加结果视频自动回存 TOS
- 增加更多 ComfyUI 本地桥接节点
- 增加首尾帧 / 参考图 / 文生模板导入
- 增加任务过滤、标签、批量归档
- 增加更细的失败原因分类

## 12. 下一步待办

- [ ] 给 `Seedance 1.5-pro` 补真实任务验证
- [ ] 给网页前端增加更明显的“自动刷新中”提示
- [ ] 给任务列表补列显示/隐藏控制
- [ ] 给 TOS 链路补 AK/SK 轮换说明
- [ ] 给 ComfyUI 增加可直接导入的本地节点工作流模板

## 13. 相关文档

- `WORKFLOW.md`
- `RUNBOOK.md`
- `SKILL.md`
- `AGENTS.md`
- `usage_guide.md`
- `api_notes.md`
- `migration_readme.md`
