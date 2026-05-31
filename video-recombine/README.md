# video-recombine

从 `out/.agent` 抽取出来的独立小项目，用于带货视频片段重组。

## 目录
- `SKILL.md`：完整执行流程说明
- `workflows/recombine-videos.md`：任务提示词模板（执行方法）
- `scripts/recombine_template.py`：重组脚本模板（执行文件）
- `start_recombine.bat`：一键启动脚本

## 使用
1. 先编辑 `scripts/recombine_template.py` 里的 `BASE_DIR`，改成你的目标项目路径。
2. 运行：
```bat
start_recombine.bat
```
3. 或命令行运行：
```bat
python scripts\recombine_template.py 16
```

输出默认在目标项目目录下的 `重组合成/`。
