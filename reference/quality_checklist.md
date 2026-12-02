# 提交前质量清单（对照四不变式 + 评分五维）

## 编译得通
- [ ] main.tex 在目标模板下编译通过（errors=0）
- [ ] compile 真实引擎退出码 0 且 pdf_pages > 0（静态扫描不算数）
- [ ] 错误定位到文件:行号并修复，先修根因再重编译
- [ ] 编译轮次 ≤3，记录轮次

## 改得对
- [ ] 公式符号/上下标与底稿一致
- [ ] 表格数值/列宽与底稿一致
- [ ] 引用与 \label/.bib 一一对应，无悬空

## 交得可用
- [ ] 交 .tex 源码 + 子文件 + .bib，不用 PDF/截图充数
- [ ] 结构清楚、可继续编辑

## 复现得了
- [ ] TeX 发行版记录（latex --version）
- [ ] 宏包/字体版本记录
- [ ] 编译命令 + 轮次记录

## 合同
- [ ] output_contract 字段名与 case.json 一字不差
- [ ] 全部字段出现在 result.json，缺失显式 null/not_reported/not_applicable
- [ ] case_id 正确、status 诚实

## 运行自检
```bash
python3 scripts/latex.py scan /app/work
python3 scripts/latex.py compile /app/work
python3 scripts/latex.py verify /app/work/latex_scan.json /app/work/main.log
python3 scripts/latex.py export /app/work/latex_scan.json /app/work/main.log /app/work
python3 scripts/latex.py selftest
```
selftest 输出 ok=true、verify 无 FAIL、export status 为 ok 才提交。
