# Compile Report — latex-demo-001

- Command: `latexmk -pdf -interaction=nonstopmode main.tex`
- Rounds: 2
- Result: OK (no errors)
- Errors: 0
- Warnings: 0
- TeX distribution: TeX Live 2024
- Packages: amsmath, booktabs

## How errors are located

On a failing build, the `.log` contains lines like:

```
! Undefined control sequence.
l.24 F_1 = \frac{2PR}{P+R}
```

The skill reads the first `!` line (root cause) and the `l.<line>` marker (file:line), fixes that first, then recompiles. It never stops at the first error message without locating it.
