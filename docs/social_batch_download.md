# 批量下载抖音/小红书并归档

入口：

- [run_social_batch_download.bat](C:\cutting video\run_social_batch_download.bat)
- [social_batch_download.py](C:\cutting video\scripts\social_batch_download.py)

支持输入：

- `txt`
- `csv`
- `json`
- `jsonl`
- 直接传单个链接

默认归档目录：

- `C:\cutting video\in\social_archive`

归档结构：

- `平台\日期\作品ID\文件`
- 运行报告在 `C:\cutting video\in\social_archive\_reports`

常用命令：

```bat
run_social_batch_download.bat links.txt --cookies-from-browser edge
```

```bat
run_social_batch_download.bat links.jsonl --cookies cookies.txt
```

```bat
python scripts\social_batch_download.py links.txt --dry-run
```

建议：

- 抖音通常需要新鲜 cookies，优先试 `--cookies-from-browser edge` 或 `--cookies-from-browser chrome`
- 小红书部分链接也可能需要 cookies
- `jsonl` 里只要某个字段里有链接，脚本就会自动提取

适合接你的现有流程：

1. 先把筛好的链接导出到一个 `txt/jsonl`
2. 跑下载脚本
3. 后续剪辑、转写、归档都从 `C:\cutting video\in\social_archive` 接
