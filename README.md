# latex-writing

LaTeX 写作与编译 Skill：把科研材料写成可在指定模板与 TeX 发行版下编译通过的 `.tex` 源码，定位修复编译错误（到文件:行号）、闭合交叉引用与参考文献、记录可重复构建依赖。

## 目录

- `SKILL.md` — Skill 本体（硬规则 + 六阶段工作流 + schema + 降级）
- `scripts/latex.py` — scan/compile/verify/export/selftest 确定性脚本
- `scripts/package_outputs.py` — 交付打包与限额校验
- `templates/result.template.json` — result.json 结构模板
- `demo/latex_project/` — 可编译 LaTeX 工程完整案例（main.tex + refs.bib + result + compile_report）
- `examples/sample_latex.json` — 输入扫描格式示例
- `reference/` — schema / 字段字典 / 质量清单 / 故障排查
- `SELF_EVAL.md` — 提交前自评

## 快速开始

```bash
python3 scripts/latex.py scan /app/work
python3 scripts/latex.py compile /app/work
python3 scripts/latex.py verify /app/work/latex_scan.json /app/work/main.log
python3 scripts/latex.py export /app/work/latex_scan.json /app/work/main.log /app/work
```

## 核心思路

1. **编译得通**：报错定位到文件:行号，先修根因再重编译，轮次≤3。
2. **改得对**：公式符号/表格数值/引用与底稿逐项一致。
3. **交得可用**：交 .tex 源码+子文件+.bib，不用 PDF/截图充数。
4. **复现得了**：记录发行版/宏包/字体/命令/轮次。
