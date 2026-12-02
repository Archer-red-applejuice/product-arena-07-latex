# 字段字典 — latex_scan.json 各字段含义与填写要求

| 字段 | 类型 | 必填 | 含义与填写要求 |
|-|-|-|-|
| case_id | string | 是 | 从 /input/case.json 复制 |
| main_file | string | 是 | 含 `\documentclass` 的主文件路径 |
| documentclass | string | 是 | 如 article/IEEEtran/acmart，缺失→status=blocked |
| packages[] | string[] | 是 | `\usepackage{...}` 列表（含加载顺序） |
| files[] | string[] | 是 | 全部 .tex/.bib/.cls/.sty 文件 |
| labels | object | 是 | `{key: {file, line}}`，label 与行号 |
| refs[] | object[] | 是 | `{kind, name, file, line}`，kind∈ref/eqref/autoref/cref/pageref |
| cites[] | object[] | 是 | `{kind, keys[], file, line}`，单条 \cite 可多 key |
| bib_entries[] | string[] | 是 | .bib `@...{key,` 与 `\bibitem{key}` 并集 |
| environments | object | 是 | `{align: 2, table: 1}` 计数，值应为偶数 |
| reproducibility | object | 是 | tex_distro/packages/commands/rounds 五要素 |
| gaps[] | object[] | 否 | `{item, type, status, note}` |

## 状态优先级（result.json.status）

`blocked`（缺模板/类文件）> `compile_error`（编译不通过）> `source_conflict`（材料矛盾）> `insufficient_evidence`（材料缺失）> `partial` > `ok`。

## 引用闭合核验（verify 关键 FAIL 项）

- `undefined_ref`：`\ref/\eqref` 指向不存在的 `\label` → FAIL
- `undefined_cite`：`\cite` key 不在 bib_entries → FAIL
- `unbalanced_environment`：`\begin/\end` 计数为奇数 → FAIL
- `compile_error`：.log 出现 `!` 行 → FAIL（定位到 `l.<行号>`）
- `no_output`：.log 出现 "No pages of output" → FAIL
