# Demo — LaTeX 编译-修复闭环完整案例

演示「编译得通/改得对/交得可用/复现得了」的完整闭环：

- 主文件 + .bib 分离，公式加 `\label`、交叉引用 `\eqref`、引用 `\cite`
- 表格用 booktabs，列宽对齐
- 用 `parse-log` 把编译日志解析成**带类型/行号/修复提示**的错误清单，逐条分类修复
- 编译报告定位错误到文件:行号

## 编译-修复闭环演示

| 文件 | 作用 |
|---|---|
| `broken_main.tex` | 有 3 个错误的初始源码（缺 tikz 宏包 / `\mthbf` 未定义 / `3 \times 3` 漏数学模式） |
| `build_broken.log` | 其编译日志，`parse-log` 可分类出 `missing_package` + `undefined_control_sequence` + `missing_math_dollar` |
| `main.tex` | 修复后的最终源码（去掉 tikz、`\mthbf`→`\mathbf`、数值进 `$...$`） |
| `build_fixed.log` | 修复后干净、收敛的编译日志（输出 main.pdf） |
| `refs.bib` | 参考文献 |
| `result.json` | 输出（含 verification_counts + contract_check） |
| `compile_report.md` | 编译报告（错误分类与修复建议） |

修复动作对应：`missing_package`→改用发行版自带宏包（移除 tikz）；`undefined_control_sequence`→改 `\mathbf`；`missing_math_dollar`→数值包进 `$...$`。每条修复后立即重编译确认，最终 `build_fixed.log` 无错误、引用收敛。

> 本案例为合成示例，展示结构与口径，不代表真实论文。
