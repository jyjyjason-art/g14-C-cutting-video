# 08_钩子与督促下单话术库 README

## 作用

这个目录用于沉淀从 out 抽取出来的两类高复用文本素材：钩子和督促下单。
这里只保留文本整理结果，不处理视频本体。

## 目录结构

- `01_钩子/`：按商品汇总 md 和 Excel 表格
- `02_督促下单/`：按商品汇总 md 和 Excel 表格
- `汇总索引.json`：机器可读的主索引，后续重建优先用它

## 数据来源和规则

- 默认数据源是 `C:\cutting video\out` 下的 `_clips.json`
- 只提取 `label = 钩子` 和 `label = 督促购买`
- `督促下单` 在这个库里统一对应 `督促购买`
- 默认保留重复条目，不自动去重

## 当前输出文件

- `01_钩子/按商品汇总.md`
- `01_钩子/钩子.xlsx.csv`
- `02_督促下单/按商品汇总.md`
- `02_督促下单/督促下单.xlsx.csv`

## 使用建议

- 要看内容，先看 `按商品汇总.md`
- 要筛选和排序，先用 `*.xlsx.csv` 用 Excel 打开
- 要重建结构或做去重，先基于 `汇总索引.json`

## 相关脚本

- `tools/extract_hook_cta_library.js`：首次抽取和建库
- `tools/rebuild_hook_cta_single.js`：重建按商品汇总 md
- `tools/export_hook_cta_csv.js`：导出 Excel 可打开的 csv