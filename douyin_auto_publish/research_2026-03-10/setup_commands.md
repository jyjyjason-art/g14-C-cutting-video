# 参考命令

## 本地骨架项目

目录：

- `/Users/liumeili/Desktop/automatic tool/douyin_auto_publish`

## 建议安装步骤

```bash
cd "/Users/liumeili/Desktop/automatic tool/douyin_auto_publish"
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m playwright install chromium
```

## 运行方式

```bash
cd "/Users/liumeili/Desktop/automatic tool/douyin_auto_publish"
source .venv/bin/activate
python run_publish.py --task tasks/example_task.json
```

或直接运行：

```bash
"/Users/liumeili/Desktop/automatic tool/douyin_auto_publish/run.command"
```

## 任务文件示例字段

```json
{
  "video_path": "videos/demo.mp4",
  "video_description": "这是一条测试视频文案，可替换成正式发布内容。",
  "product_link": "https://haohuo.jinritemai.com/views/product/item2?id=1234567890",
  "product_description": "同款商品已挂车，点击下方链接即可查看。",
  "publish_time": "2026-03-11 18:30",
  "dry_run": true
}
```

## 目前已知限制

- 需要人工首次登录抖音创作者后台
- 需要本地安装浏览器自动化依赖
- 页面选择器还需要真实页面联调
- 挂车部分目前只是自动化骨架，未确认完全可用
