# API Notes

## 当前使用的正式 API

### 创建任务

```text
POST https://ark.cn-beijing.volces.com/api/v3/contents/generations/tasks
```

### 查询任务

```text
GET https://ark.cn-beijing.volces.com/api/v3/contents/generations/tasks/{task_id}
```

## 鉴权

- `Authorization: Bearer <ARK_API_KEY>`

## 当前请求体核心字段

- `model`
- `content`
- `resolution`
- `ratio`
- `duration`
- `generate_audio`
- `watermark`

## 当前 content 常见类型

- `text`
- `image_url`
- `video_url`
- `audio_url`

## 当前 role 常见值

- `first_frame`
- `last_frame`
- `reference_image`
- `reference_video`
- `reference_audio`

## 当前项目的正式素材策略

### 正式方案

- 上传到 TOS
- 生成预签名 URL
- 把 URL 填进 `image_url` / `video_url` / `audio_url`

### 非正式 / 已弃用

- `127.0.0.1/uploads/...`

## 默认参数建议

- `resolution = 480p`
- `duration = 4`
- `generate_audio = false`
- `watermark = false`

## 当前成功事实

该 API 链路已被真实任务验证可用，不是仅靠文档推断。
