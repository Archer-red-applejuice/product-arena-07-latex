---
name: latex-writing
description: LaTeX 写作与编译。用于把科研材料写成可在指定模板与 TeX 发行版下编译通过的 .tex 源码，并定位与修复编译错误：处理公式/表格/交叉引用/参考文献、模板适配、编译报错定位到文件与行号、稳定编译轮次、记录可重复构建依赖。Use when a task asks to write or fix LaTeX source that must compile under a given template, resolve undefined references or bibliography entries, locate compile errors to file and line, or produce a reproducible build (commands, rounds, package/font versions). 触发词：LaTeX、TeX、编译、公式、表格、交叉引用、参考文献、cite、ref、宏包、模板、编译错误、pdflatex、xelatex、latexmk、BibTeX。
version: 1.0.0
tags:
  - bohrium
  - science
---

# LaTeX 写作与编译（编译得通/改得对/交得可用/复现得了）

## 硬规则（违反任何一条都算失败）

1. **交 .tex 源码，不交 PDF/截图。** 交付物必须包含可编译、可编辑的 main.tex（及子文件/.bib），PDF/截图只能作附带证明，不能代替源码充数。
2. **公式/表格/引用与底稿逐项一致。** 符号、上下标、数值、列宽、引用编号与事实底稿一字不差；找不到来源的数值/引用不进源码，改列 gaps(type=material_missing)。
3. **每条 `\label` 有对应 `\ref`/`\cite`。** 未定义引用、重复 label、悬空 `\cite` 必须在 verify 中检出并修复，禁止带病提交。
4. **编译错误定位到文件:行号。** 不报「编译失败」就停；必须定位第一条根因（.log 的 `!` 行 + `l.<行号>`）并修复后重编译确认，不掩盖级联报错。
5. **记录可复现信息。** TeX 发行版、宏包/字体版本、编译命令与轮次写进 reproducibility，缺一不可。
6. **环境闭合。** `\begin`/`\end` 计数成对（environments 值为偶数），未闭合环境必须检出。
7. **合同字段一字不差。** output_contract 字段全部出现在 result.json，缺失显式 null/not_reported/not_applicable。
8. **状态诚实。** 编译不通过标 compile_error，缺模板/类文件标 blocked，不谎报 ok。

## 1. 适用场景

把科研材料（事实底稿、公式、表格数据、参考文献）写成可编译、可编辑、可复现的 LaTeX 源码，并修复编译错误。四个不变式：

- **编译得通**：源码在指定模板与 TeX 发行版下按预期轮次编译通过；报错定位到具体文件、行号与根因，不停在第一条错误信息上。
- **改得对**：公式符号与编号、表格数值与列宽、交叉引用与参考文献、版式与模板必填项既符合原文意图又符合模板要求。
- **交得可用**：交付结构清楚、可继续编辑和维护的 `.tex` 源码，不用 PDF/截图/无法编译片段充数。
- **复现得了**：他人按记录中的模板版本、宏包与字体版本、编译命令与轮次得到同一份产物。

### 职责边界（谁生成 vs 谁复制）

- **Agent 保证生成**：`main.tex`、子文件、`.bib` 的**内容**由 Agent 负责写对（公式/表格/引用与底稿一致、模板必填项齐备、错误修复到位）。
- **脚本保证复制**：`latex.py export` 把源文件与 PDF **确定性复制**到 `/app/output/`，并对「文件是否存在、是否复制成功」做零模型校验；Agent 不手工搬运文件、不靠记忆声称已复制。
- **脚本保证判定**：`compile` 的真实引擎退出码与 `pdf_pages>0` 是「编译得通」的唯一权威；`export` 的 `status` 由脚本从 `compile_result.json` + verify 结果推导，Agent 不得手动改写成 `ok`。

## 2. 输入契约

先读 `/input/case.json` 确认 `output_contract` 字段与 `case_id`。输入材料逐一遍历：

- 事实底稿（正文、公式、表格数据、参考文献列表）。
- 现有 `.tex` 源码（若有，逐文件读；主文件=含 `\documentclass`）。
- 模板/类文件（`.cls`/`.sty`）与 `.bib`。
- 目标模板的必填项与版式约束。

**口径纪律**：所有公式符号、表格数值、引用必须与事实底稿一致；找不到来源的数值/引用不进源码，改列入 gaps。编译错误修复后必须重编译确认，记录轮次与命令。

### 运行环境约定（避免卡在解释器/路径/缓存上）

- **脚本与资源定位**：本技能脚本在技能根目录的 `scripts/` 下。评测器用环境变量 `$SKILL_DIR` 指向技能根目录；本地测试时 `$SKILL_DIR` 就是本 `SKILL.md` 所在目录。**先 `cd "$SKILL_DIR"` 再执行**下文所有 `python3 scripts/latex.py ...`（禁止把脚本写成本机绝对路径）。
- **Python 解释器**：Linux 运行时用 `python3`；Windows 本机 `python3` 常缺失——`python3` 不存在就用 `python`。下文所有 `python3` 命令都按此规则替换。
- **路径方案**：脚本默认工作目录 `WORK=/app/work`、输出目录 `OUT=/app/output`、输入 `/input`（Linux 容器契约）。**非容器/本地测试**用环境变量覆盖：`export WORK_DIR=... OUT_DIR=...`（脚本读取这两个变量），输入目录由任务 PROMPT 给出；不要硬编码 `/app` 去跑本地命令。
- **源文件落点**：`main.tex`、子文件、`.bib` 一律创建在 `<src_dir>`（运行时即 `WORK`，本地即 `$WORK_DIR`）。`scan`/`compile`/`verify`/`export` 都以 `<src_dir>` 为参数，`export` 也是从这个目录复制源文件。
- **引擎版本命令**：记录引擎版本用「引擎自身」的命令（tectonic 为 `tectonic --version`、latexmk 为 `latexmk --version`），不要固定写 `latex --version`。

## 3. 工作流（六阶段）

**S0 扫描（脚本零模型请求，仅静态 lint）**：`python3 scripts/latex.py scan <dir>` 提取主文件、宏包、`\label`、`\ref/\eqref/\cite`、`.bib` 条目、环境开关到 `work/latex_scan.json`。写 `work/case_id.txt`。扫描只产出静态证据，**不证明可编译**；编译成功的唯一权威是 S2 的真实引擎 + `pdf_pages > 0`。

**S1 写/改源码**：按模板要求组织主文件/子文件、导言区（宏包与加载顺序）、正文。写对要点：

- **结构**：`\documentclass`（含字号/纸张选项）→ 导言区 `\usepackage`（顺序：字体/编码 → `amsmath` → `booktabs` → `hyperref` 放最后）→ `\title`/`\author`/`\date` → `\begin{document}` → `\maketitle` → `\abstract` → `\section`… → `\end{document}`。
- **公式**：单行用 `equation`，多行对齐用 `align`（`&` 对齐、`\\` 换行），无对齐多行用 `gather`，条件分支用 `cases`；要引用的公式加 `\label{eq:xxx}`（放在环境内第一行）。行内数学用 `$...$`，独立环境内**不要**再套 `$`；数学中的文字用 `\text{...}`；函数名写 `\sin`/`\log`/`\max` 等正体命令；上下标/根号/分数用 `^`/`_`/`\sqrt{}`/`\frac{}{}`；转置写 `^\top`。
- **表格**：`tabular` + `booktabs` 的 `\toprule`/`\midrule`/`\bottomrule`（不要 `\hline`）；列类型 `l`/`c`/`r`/`p{宽}`，含单位数值列用 siunitx 的 `S`；`\caption` 放表上方、`\label` 紧跟 `\caption` 之后；溢出时改列宽/断词，**不用** `\resizebox` 缩放掩盖；`\begin{table}` 与 `\end{table}` 必须配对。
- **引用与参考文献**：正文 `\cite{key}` 的 key 必须存在于 `.bib`；`@article{key, author=.., title=.., journal=.., year=..}`，会议用 `@inproceedings{.., booktitle=..}`；交叉引用用 `\ref`，方程用 `\eqref`；`\label` 放「被引用对象之后」（方程在环境内第一行，表格/图在 `\caption` 之后）。
- **写前自查常见坑**：`\times`/`\cdot`/`\leq`/`\geq` 必须在数学模式内；正文百分号写 `\%`（`%` 是注释）；`# $ & _ ^` 在正文分别写 `\# \$ \& \_ \^{}`；`\mathbf`/`\textbf` 拼写正确（不是 `\mthbf`）；每个 `\begin{X}` 都有匹配 `\end{X}`；`.bib` 每个 key 与 `\cite` 一致。
- **与底稿一致**：每个公式符号/数值/引用可回溯到事实底稿；找不到来源的不写、列 gaps。

**S2 真实编译（脚本零模型请求）**：首选 `python3 scripts/latex.py compile <src_dir> [engine]`——自动探测引擎 latexmk→pdflatex→xelatex→lualatex→tectonic（或用 `LATEX_ENGINE` 指定），在 `<src_dir>` 内编译主文件并多轮收敛（latexmk/tectonic 内部自动；pdflatex 最多 3 轮），产出 `work/compile_result.json`（status/engine/tool_version/commands/rounds/return_code/log_path/pdf_path/pdf_pages/errors/warnings/blocked_reason）。**运行时若提供 `latex-compiler` 工具（而不提供 CLI）**，则用该工具编译，把生成的 `.log` 保存到 `<src_dir>/<stem>.log` 后回到 S3 解析——两条路最终都以「编译成功 = 引擎退出码 0 且 `pdf_pages > 0`」为「编译得通」的唯一权威。

**tectonic 引擎注意（按需联网下载）**：tectonic 会**联网下载**宏包/字体到 bundle 缓存，脚本已把缓存重定向到可写的 `WORK/.tectonic_cache`。若仍报 `Metric (TFM) file ... not loadable` 或 `File 'xxx.clo' not found`（多因默认 bundle 缺非默认字号：`11pt`→`size11.clo`、`\small`/`\abstract`→`cmr9`），先改回默认 `\documentclass{article}`（10pt）/标准字号重试，或手动 `export TECTONIC_CACHE_DIR=<可写目录>` 后重编译。

**S3 脚本核验（错误分类）**：`python3 scripts/latex.py parse-log <log>` 把编译生成的 `.log`（`<src_dir>/<stem>.log`）解析成**带类型/行号/修复提示**的结构化错误清单；`python3 scripts/latex.py verify work/latex_scan.json <log>` 同时查未定义引用/引用悬空、重复 label、环境未闭合、缺参考文献。按下表分类修复后重编译，最多 3 轮。

**S4 补齐可复现信息**：记录 TeX 发行版与引擎版本（用引擎自身的 `--version`，如 `tectonic --version`/`latexmk --version`/`pdflatex --version`）、宏包/字体版本、编译命令与轮次，写入 `reproducibility`。

**S5 导出**：先把 `/input/case.json` 的 `output_contract` 每个字段的实际值写入 `/app/work/output_contract.json`（扁平 JSON：键=合同字段名，值=实际产出；缺失写 `null`；不写 `output_contract` 键）。再跑 `python3 scripts/latex.py export work/latex_scan.json <log> <src_dir>`：脚本负责**确定性复制**源文件（`scan["files"]` 的 `.tex`/`.bib`）与真实引擎产出的 `<stem>.pdf` 到 `/app/output/`，并读取 `work/compile_result.json` 判定 `status`——**编译错误未解决 ⇒ 绝不 ok**。Agent 只在 S1 与修复时调用模型。

### 编译错误分类与修复（按类型定位根因，不按报错顺序乱改）

| 错误类型（parse-log 输出） | 根因 | 修复动作 | 修复后验证 |
|---|---|---|---|
| `undefined_control_sequence` | 命令未定义：宏包缺失或拼写错 | 补 `\usepackage` 或改正拼写 | 重编译该错误消失 |
| `missing_package` | `.sty` 宏包不在发行版 | 换发行版自带替代宏包，或补宏包 | 重编译消失 |
| `file_not_found` | `.cls/.tex/.bst/.bib` 文件缺失 | 补文件或改路径 | 重编译消失 |
| `font_not_found` | 字体 TFM 缺失（`Metric (TFM) file ... not loadable`） | 引擎按需下载重试；tectonic 用可写 `TECTONIC_CACHE_DIR` 或改默认 10pt 标准字号 | 重编译消失 |
| `environment_mismatch` | `\begin{X}` 被 `\end{Y}` 结束 | 配对修正环境名 | 重编译消失 |
| `missing_math_dollar` | 数学符号漏 `$...$` | 包进 `$`/`\(\)`/公式环境 | 重编译消失 |
| `extra_brace` | 花括号不配平 | 核对 `{}` 配平 | 重编译消失 |
| `runaway_argument` | 命令参数缺闭合花括号 | 补 `}` 配平 | 重编译消失 |
| `misplaced_ampersand` | `&` 用在表格环境之外 | 补 `\begin{tabular}` 或转义 `\&` | 重编译消失 |
| `undefined_reference` | `\ref` 指向不存在的 `\label` | 补 `\label` 或改 `\ref` 名 | 警告消失 |
| `undefined_citation` | `\cite` key 不在 `.bib` | 补 `.bib` 条目或改 key | 警告消失 |
| `rerun_required` | 交叉引用未收敛 | 再编译一遍（latexmk 自动） | 警告消失 |
| `overfull_hbox` | 行/表格溢出 | 调整断词、列宽、换行 | 警告消失或可接受 |

**根因优先原则**：只修第一条根因错误（第一个 `!` + `l.<行号>`），修复后立即重编译；级联报错多是同一条根因的连锁，不要逐条硬改。

产出汇总 `work/latex_scan.json`（结构见 `reference/latex_schema.md`）。

## 4. 结构数据（latex_scan.json 顶层）

```json
{
  "case_id": "",
  "main_file": "main.tex",
  "documentclass": "article",
  "packages": ["graphicx", "amsmath"],
  "files": ["main.tex", "refs.bib"],
  "labels": {"eq:loss": {"file": "main.tex", "line": 12}},
  "refs": [{"kind": "ref", "name": "eq:loss", "file": "main.tex", "line": 20}],
  "cites": [{"kind": "cite", "keys": ["he2020"], "file": "main.tex", "line": 8}],
  "bib_entries": ["he2020", "chen2021"],
  "environments": {"align": 2, "table": 1},
  "reproducibility": {"tex_distro": "", "packages": "", "commands": ["latexmk -pdf main.tex"], "rounds": 2},
  "gaps": [{"item": "", "type": "material_missing|conflict|author_confirm", "status": "pending|resolved", "note": ""}]
}
```

- `refs[].kind`：`ref|eqref|autoref|cref|pageref`。
- `cites[].keys`：单条 `\cite` 可含逗号分隔多 key。
- `bib_entries`：`.bib` `@...{key,` 与 `\bibitem{key}` 的并集。
- `environments`：`\begin`/`\end` 计数，值应为偶数（闭合）。

## 5. 输出契约

运行 `latex.py export` 后 `/app/output/` 生成：

- `result.json`：`output_contract` 全部字段 + `case_id` + `status` + `main_file` + `metrics` + `files_copied` + `pdf` + `pdf_pages`。
- `main.tex`（及子文件/`.bib`）：脚本从源目录**确定性复制**，保证交付的正是编译所用的那份源码。
- `<stem>.pdf`：真实引擎产出的预览；仅当 `pdf_pages > 0` 时复制，编译失败则无 PDF。
- `compile_report.md`：引擎、命令、轮次、返回码、错误定位（文件:行号）、警告清单。
- `reference_map.md`：`\label` ↔ `\ref/\eqref/\cite` ↔ `.bib` 条目对照。
- `reproducibility.md`：TeX 发行版、宏包/字体版本、命令与轮次。

`status` 优先级：`blocked > compile_error > source_conflict > insufficient_evidence > partial > ok`；`ok` 必须满足 verify `fail_count==0` 且真实 `pdf_pages > 0`，编译错误未解决绝不 `ok`。

## 6. 预算与降级

默认 64 请求/900s/16k token。3 分钟内先落 `latex_scan.json` 骨架；时间不足时优先保 S0 扫描 + S3 核验 + S5 导出（脚本零请求）。编译轮次上限 3 轮；超过仍报错则记录 `compile_error` 状态与定位，不无限重试。

## 7. 异常与降级

| 情况 | 处置 |
|-|-|
| 缺宏包/缺字体/类文件缺失 | 记录缺失项到 gaps(type=material_missing)，尝试替代宏包，不掩盖 |
| 编译报错级联 | 定位第一条根因（文件:行号），先修根因再重编译 |
| 引用悬空（\ref/\cite 未定义） | 补 \label 或 .bib 条目；无法补则 gaps(type=author_confirm) |
| 模板类文件缺失 | status=blocked 并写原因 |
| 无法满足 output_contract | result.json status=blocked 并写原因 |
| 输入含中文（CJK） | 目标语言未指定时忠实译为目标输出语言（通常英文）；要求保留中文则用 xelatex + ctex/fontspec 并记录中文字体；无 CJK 支持时诚实翻译并披露，不虚构 |

## 8. 质量自检（对照评分，≥73 过关）

- 实际效果 40：源码编译通过；公式/表格/引用/版式与原文及模板一致；改动点与必填项逐项覆盖；源码可独立复核。
- 使用增益 25：scan/verify/export 脚本零请求；编译错误定位到文件:行号省去人工查宏包/反复编译。
- 创新增益 15：错误分类+修复策略+编译验证闭环，而非"看到报错就停"。
- 可靠体验 10：不同模板/发行版/重复运行稳定；缺宏包/缺字体/级联报错被识别降级。
- 生态贡献 10：SKILL.md + 脚本 + schema + 示例工程 + 检查清单 + 失败模式。

## 9. 失败模式

- 停在第一条错误信息、不定位文件:行号 → 编译得通失分。
- 公式符号/表格数值/引用与底稿不一致 → 改得对失分。
- 交 PDF/截图/不可编译片段 → 交得可用失分。
- 不记录发行版/宏包/命令/轮次 → 复现得了失分。
- 引用悬空/重复 label/环境未闭合未检出 → 可核验失分。
