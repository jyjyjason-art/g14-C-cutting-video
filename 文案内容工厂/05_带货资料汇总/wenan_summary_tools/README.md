# 05 带货资料汇总  
 
- `build_delivery_summaries.py` 扫描 `01_商品资料` 和 `04_对标文案拆解` 的商品交集，调用 Doubao 文本模型生成 `05` 汇总。 
- 默认跳过源文件未变化且已完成的商品。 
 
```bat 
run_build_delivery_summaries.bat 
```
