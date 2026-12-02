# LaTeX 写作与编译 — 四不变式、结构与核验口径

## 数据流

```
.tex/.bib 源码 + 模板 + 事实底稿
   │ S0 scripts/latex.py scan → work/latex_scan.json（仅静态 lint，不证明可编译）
   │ S1 写/改源码
   │ S2 scripts/latex.py compile → work/compile_result.json + <stem>.log + <stem>.pdf（真实引擎）
   │ S3 verify  S5 export（脚本复制源文件 + PDF）
   ▼
/app/output/{result.json, main.tex(+子文件/.bib), <stem>.pdf, compile_report.md, reference_map.md, reproducibility.md}
```

## 结构数据（latex_scan.json）

| 字段 | 说明 |
|-|-|
| main_file | 含 `\documentclass` 的主文件 |
| documentclass | article/report/IEEEtran 等 |
| packages | `\usepackage` 宏包列表 |
| labels | `\label{name}` → {file, line} |
| refs | `\ref/\eqref/\autoref/\cref/\pageref{name}` |
| cites | `\cite{key1,key2}`（多 key） |
| bib_entries | `.bib` @type{key, 与 `\bibitem{key}` |
| environments | `\begin`/`\end` 计数（=0 闭合） |
| reproducibility | tex_distro/packages/commands/rounds |
| gaps | material_missing/conflict/author_confirm |

## 核验检查项（latex.py verify）

| 检查 | 级别 | 说明 |
|-|-|-|
| main_documentclass_missing | FAIL | 无含 \documentclass 的主文件 |
| undefined_ref | FAIL | \ref/\eqref 指向不存在的 \label |
| undefined_cite | FAIL | \cite 指向不存在 .bib 条目/\bibitem |
| missing_bibliography | WARN | 有 \cite 无 .bib 条目 |
| unbalanced_environment | FAIL | \begin/\end 未闭合 |
| compile_error（日志 `!` 行 + input line） | FAIL | 定位到文件:行号 |
| log_undefined_reference/citation | FAIL | 日志中的未定义引用/引用 |
| overfull/underfull_hbox | WARN | 溢出/欠满 |

FAIL 必须修复并重编译；WARN 尽量修复。

## 编译报错定位（编译得通）

日志中的 `! <错误信息>` 与 `l.<行号>` 共同定位根因；多遍编译（latexmk/pdftex 轮次）至引用收敛。

## 四不变式 ↔ 机制对照

| 不变式 | 机制 |
|-|-|
| 编译得通 | scripts/latex.py compile 真实引擎（退出码 0 且 pdf_pages>0）+ 日志解析 + compile_error 定位文件:行号 |
| 改得对 | 公式/表格/引用与底稿一致 + undefined_ref/cite 检查 |
| 交得可用 | 交付 main.tex 源码 + 脚本确定性复制源文件与 <stem>.pdf 预览 + reference_map.md |
| 复现得了 | reproducibility.md（发行版/宏包/字体/命令/轮次） |

## 评分对照（100 + GitHub 5）

实际效果40 / 使用增益25 / 创新增益15 / 可靠体验10 / 生态贡献10 / GitHub5。

## 失败模式

- 停在第一条错误、不定位文件:行号 → 编译得通失分。
- 公式符号/表格数值/引用与底稿不一致 → 改得对失分。
- 交 PDF/截图/不可编译片段 → 交得可用失分。
- 不记录发行版/宏包/命令/轮次 → 复现得了失分。
- 引用悬空/重复 label/环境未闭合未检出 → 可核验失分。
