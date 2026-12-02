# 故障排查与降级处置

| 症状 | 根因 | 处置 |
|-|-|-|
| 编译报错级联（几十条 error） | 第一条错误引发的连锁 | 只看 .log 第一条 `!` 行 + `l.<行号>`，修根因后重编译 |
| `! Undefined control sequence` | 宏包缺失/拼写错 | 补 `\usepackage` 或改写法；缺宏包记 gaps(type=material_missing) |
| `LaTeX Warning: Reference undefined` | `\ref` 指向无 `\label` | 补 `\label`；无法补记 gaps(type=author_confirm) |
| `LaTeX Warning: Citation undefined` | `\cite` key 不在 .bib | 补 .bib 条目或 `\bibitem` |
| 引用/目录需多遍编译才收敛 | 首次编译未更新 .aux | latexmk 自动多遍；手写时跑 2 遍以上 |
| `! Misplaced alignment tab character &` | 表格/align 环境未闭合或 & 在环境外 | 核对 `\begin/\end` 成对，environments 计数偶数 |
| `Overfull/Underfull \hbox` | 列宽/断行不当 | 调列宽对齐，不靠缩放掩盖；记 warning |
| 缺类文件/模板 (.cls/.sty) | 材料未给模板 | status=blocked + 原因 |
| 缺字体（xelatex） | 字体未安装 | 记录缺失字体，改用可用字体或标 blocked |
| 无法满足 output_contract | 材料不足 | result.json status=blocked + 原因，不编造 |
| `No pages of output` | 编译未产出 PDF | 视为 compile_error，查 .log |
