#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""LaTeX 写作与编译 Skill 的确定性辅助脚本。

子命令：
  scan <dir>                 扫描 .tex/.bib，提取主文件/宏包/label/ref/cite/bib 条目/环境 -> work/latex_scan.json
  compile <src_dir> [engine] 真实调用 TeX 引擎编译主文件（多轮收敛） -> work/compile_result.json
  verify <scan> <log>        校验源码与编译日志 -> 打印 JSON 报告
  parse-log <log>            解析编译日志 -> 打印结构化错误/警告
  export <scan> <log> [src_dir]  渲染 output 产物（复制源文件 + PDF，判定真实状态）
  selftest                   内置自测

脚本段零模型请求，不消耗 Agent 的请求预算。
"""
import json
import re
import sys
import os
import io
import shutil
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.environ.get("WORK_DIR", "/app/work")
OUT = os.environ.get("OUT_DIR", "/app/output")

DOCCLASS_RE = re.compile(r"\\documentclass(?:\[[^\]]*\])?\{([^}]+)\}")
USEPKG_RE = re.compile(r"\\usepackage(?:\[[^\]]*\])?\{([^}]+)\}")
LABEL_RE = re.compile(r"\\label\{([^}]+)\}")
REF_RE = re.compile(r"\\(ref|eqref|autoref|cref|Cref|pageref)\{([^}]+)\}")
CITE_RE = re.compile(r"\\(?:cite|citet|citep|Cite|parencite|textcite)(?:\[[^\]]*\])?(?:\[[^\]]*\])?\{([^}]+)\}")
BIBLIO_RE = re.compile(r"\\bibliography\{([^}]+)\}")
BIBITEM_RE = re.compile(r"\\bibitem(?:\[[^\]]*\])?\{([^}]+)\}")
PRINTBIB_RE = re.compile(r"\\printbibliography")
BEGIN_RE = re.compile(r"\\begin\{([^}]+)\}")
END_RE = re.compile(r"\\end\{([^}]+)\}")
BIBENTRY_RE = re.compile(r"@[A-Za-z]+\{([^,\s]+)")
INPUT_RE = re.compile(r"\\(?:input|include)\{([^}]+)\}")


def _read_text(path):
    for enc in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
        try:
            with io.open(path, "r", encoding=enc) as f:
                return f.read()
        except (UnicodeDecodeError, ValueError):
            continue
    with io.open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def _write_json(path, obj):
    with io.open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(obj, ensure_ascii=False, indent=2))


def _write_text(path, text):
    with io.open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def _read_json(path, default=None):
    if not os.path.exists(path):
        return default
    try:
        with io.open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, ValueError, UnicodeDecodeError):
        return default


# ---------- scan ----------

def _scan(dirpath):
    doc = {"case_id": "", "main_file": "", "documentclass": "", "packages": [],
           "files": [], "labels": {}, "refs": [], "cites": [],
           "bib_entries": [], "environments": {}, "input_files": [],
           "bibliographies": [], "reproducibility": {}, "gaps": []}
    if not os.path.isdir(dirpath):
        return doc
    tex_files = []
    bib_files = []
    for root, dirs, files in os.walk(dirpath):
        # 跳过隐藏目录（.git/.tectonic_cache 等）与缓存目录，避免把 TeX 发行版
        # bundle 里的连字/语言 .tex 文件误当成项目源文件（盲审发现的卡点）。
        dirs[:] = [d for d in dirs if not d.startswith(".") and d != "__pycache__"]
        for fn in sorted(files):
            p = os.path.join(root, fn)
            rel = os.path.relpath(p, dirpath).replace("\\", "/")
            low = fn.lower()
            if low.endswith(".tex"):
                tex_files.append((rel, p))
                doc["files"].append(rel)
            elif low.endswith(".bib"):
                bib_files.append((rel, p))
                doc["files"].append(rel)

    for rel, p in tex_files:
        text = _read_text(p)
        if DOCCLASS_RE.search(text):
            if not doc["main_file"]:
                doc["main_file"] = rel
                m = DOCCLASS_RE.search(text)
                doc["documentclass"] = m.group(1)
        for m in USEPKG_RE.finditer(text):
            for pkg in m.group(1).split(","):
                pkg = pkg.strip()
                if pkg and pkg not in doc["packages"]:
                    doc["packages"].append(pkg)
        for i, line in enumerate(text.splitlines(), 1):
            for m in LABEL_RE.finditer(line):
                name = m.group(1)
                if name not in doc["labels"]:
                    doc["labels"][name] = {"file": rel, "line": i}
            for m in REF_RE.finditer(line):
                doc["refs"].append({"kind": m.group(1), "name": m.group(2), "file": rel, "line": i})
            for m in CITE_RE.finditer(line):
                keys = [k.strip() for k in m.group(1).split(",") if k.strip()]
                doc["cites"].append({"kind": "cite", "keys": keys, "file": rel, "line": i})
            for m in INPUT_RE.finditer(line):
                doc["input_files"].append(m.group(1))
        # environments balance
        begins = BEGIN_RE.findall(text)
        ends = END_RE.findall(text)
        allenv = set(begins) | set(ends)
        for e in allenv:
            doc["environments"][e] = doc["environments"].get(e, 0) + begins.count(e) - ends.count(e)
        for m in BIBITEM_RE.finditer(text):
            if m.group(1) not in doc["bib_entries"]:
                doc["bib_entries"].append(m.group(1))
        for m in BIBLIO_RE.finditer(text):
            for bib in m.group(1).split(","):
                bib = bib.strip()
                if bib and bib not in doc["bibliographies"]:
                    doc["bibliographies"].append(bib)

    for rel, p in bib_files:
        text = _read_text(p)
        for m in BIBENTRY_RE.finditer(text):
            if m.group(1) not in doc["bib_entries"]:
                doc["bib_entries"].append(m.group(1))
    return doc


# ---------- build log parser ----------

# 按优先级排列：具体错误在前，兜底在后。每条规则 = (正则, 类型, 提示)
_LOG_ERROR_PATTERNS = [
    (re.compile(r"! Undefined control sequence\."), "undefined_control_sequence",
     "命令未定义：多为宏包缺失或命令拼写错误，补 \\usepackage 或改正拼写"),
    (re.compile(r"! LaTeX Error: File [`']([^'`]+\.sty)['`] not found\."), "missing_package",
     "宏包缺失：\\usepackage 该宏包，或改用发行版自带的替代宏包"),
    (re.compile(r"! LaTeX Error: File [`']([^'`]+\.(?:cls|clo|tex|bst|bib|bbl))['`] not found\."), "file_not_found",
     "文件缺失：补全该文件或改路径/文件名；.clo 为字号选项文件，可改回默认 10pt 规避"),
    (re.compile(r"! LaTeX Error: \\begin\{([^}]+)\} on input line \d+ ended by \\end\{([^}]+)\}\."), "environment_mismatch",
     "环境不匹配：\\begin 与 \\end 的环境名不一致，配对修正"),
    (re.compile(r"! LaTeX Error: Can be used only in preamble\."), "preamble_only",
     "该命令只能出现在导言区（preamble），移到 \\begin{document} 之前"),
    (re.compile(r"! LaTeX Error: Command (\\[A-Za-z]+) already defined\."), "command_redefined",
     "命令重复定义：删除重复的 \\newcommand/\\def 或加 \\renewcommand"),
    (re.compile(r"! Missing [\\$] inserted\."), "missing_math_dollar",
     "数学模式缺失：该符号需包在 $...$ 或 \\(...\\) 或公式环境内"),
    (re.compile(r"! Extra \}, or forgotten [\\$]\."), "extra_brace",
     "花括号不匹配：多了一个 } 或漏了 $，核对该行括号配平"),
    (re.compile(r"! Extra \}, or forgotten \\endgroup\."), "extra_brace",
     "分组不匹配：多出的 } 或漏 \\endgroup"),
    (re.compile(r"! Paragraph ended before ([^ ]+) was complete\."), "paragraph_in_arg",
     "参数含空行：命令参数内不能有空行/\\par，删除或合并"),
    (re.compile(r"! Misplaced alignment tab character &"), "misplaced_ampersand",
     "& 错位：表格对齐符 & 用在了表格环境之外，检查是否缺 \\begin{tabular}"),
    (re.compile(r"Runaway argument\?"), "runaway_argument",
     "参数失控：某命令缺闭合花括号（{}），核对括号配平"),
    (re.compile(r"! Emergency stop\."), "emergency_stop",
     "紧急停止：修复其上第一条根因错误后重编译"),
    (re.compile(r"! Fatal error occurred"), "fatal",
     "致命错误：修复其上第一条根因错误后重编译"),
    (re.compile(r"! Double superscript"), "double_superscript",
     "双重上标：同一变量写了两个 ^，检查是否需 {} 包裹"),
    (re.compile(r"! Double subscript"), "double_subscript",
     "双重下标：同一变量写了两个 _，检查是否需 {} 包裹"),
    (re.compile(r"! Font [^\n]*not loadable"), "font_not_found",
     "字体 TFM 缺失/不可加载：引擎按需下载重试；tectonic 用可写 TECTONIC_CACHE_DIR 或改默认 10pt 标准字号"),
    (re.compile(r"! ([^!\n]+)\."), "latex_error",
     "LaTeX 错误：见消息定位并修复根因"),
]

_LOG_WARN_PATTERNS = [
    (re.compile(r"LaTeX Warning: Reference [`']([^'`]+)['`] .*?undefined"), "undefined_reference",
     "未定义引用：\\label 缺失或 \\ref/\\eqref 名称不一致，核对后重编译"),
    (re.compile(r"LaTeX Warning: Citation [`']([^'`]+)['`] .*?undefined"), "undefined_citation",
     "未定义文献引用：该 key 不在 .bib，补全 .bib 条目或改 \\cite key"),
    (re.compile(r"There were undefined references\."), "undefined_references_summary",
     "存在未定义交叉引用，见上方具体条目并修复"),
    (re.compile(r"There were undefined citations\."), "undefined_citations_summary",
     "存在未定义文献引用，见上方具体条目并修复"),
    (re.compile(r"Label\(s\) may have changed\. Rerun"), "rerun_required",
     "交叉引用未收敛：需再次编译（latexmk 自动，或再跑一遍 pdflatex）"),
    (re.compile(r"Overfull \\hbox"), "overfull_hbox",
     "行溢出：调整换行/断词，或表格列宽"),
    (re.compile(r"Underfull \\hbox"), "underfull_hbox",
     "行过疏：通常可忽略，或调整间距"),
    (re.compile(r"Overfull \\vbox"), "overfull_vbox",
     "页溢出：调整浮动体或页面内容"),
    (re.compile(r"Font shape `[^']+' .*? undefined"), "undefined_font",
     "字体缺失：该字号/字重无对应字体，换字体或改字号"),
]


def _parse_log(log_text):
    """把 build.log 解析成带类型/行号/提示的结构化错误与警告。"""
    errors = []
    warnings = []
    if not log_text:
        return {"errors": errors, "warnings": warnings, "error_count": 0, "warn_count": 0}
    lines = log_text.splitlines()
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        if line.startswith("!"):
            msg = line[1:].strip()
            loc = None
            # 收集后续 l.N 行作为定位
            j = i + 1
            while j < n and not lines[j].startswith("!") and j - i <= 12:
                m = re.search(r"^l\.(\d+)", lines[j])
                if m:
                    loc = int(m.group(1))
                    break
                j += 1
            kind, hint = "latex_error", "见消息定位并修复"
            for pat, k, h in _LOG_ERROR_PATTERNS:
                if pat.search(line):  # 用完整行（含 ! 前缀）匹配
                    kind, hint = k, h
                    break
            errors.append({"type": kind, "line": loc, "message": msg, "hint": hint, "severity": "error"})
            i = j + 1 if loc is not None else i + 1
            continue
        for pat, k, h in _LOG_WARN_PATTERNS:
            if pat.search(line):
                warnings.append({"type": k, "line": None, "message": line.strip(), "hint": h, "severity": "warning"})
                break
        i += 1
    if not errors and "No pages of output" in log_text:
        errors.append({"type": "no_output", "line": None,
                       "message": "No pages of output", "hint": "未产出页面：修复其上第一条根因错误", "severity": "error"})
    # 兜底：有 log 但无任何错误且无 \end{document} 产出标记时不算成功，交由 verify 判断
    return {"errors": errors, "warnings": warnings,
            "error_count": len(errors), "warn_count": len(warnings)}


# ---------- verify ----------

def _verify(scan, log_text=""):
    failures = []
    warnings = []
    if not isinstance(scan, dict):
        return {"fail_count": 1, "warn_count": 0, "failures": ["scan 不是对象"], "warnings": []}

    if not scan.get("main_file"):
        failures.append("main_documentclass_missing: 未找到含 \\documentclass 的主文件")
    if not scan.get("documentclass"):
        warnings.append("documentclass_empty")

    # duplicate label
    # (labels dict already dedups by key; duplicates would require multi-file same label — detect via refs not needed)
    seen_label_names = set(scan.get("labels", {}).keys())

    # undefined refs
    for r in scan.get("refs", []):
        if r.get("name") not in seen_label_names:
            failures.append("undefined_ref: \\%s{%s} at %s:%s" % (
                r.get("kind"), r.get("name"), r.get("file"), r.get("line")))

    # undefined cites
    bib = set(scan.get("bib_entries", []))
    for c in scan.get("cites", []):
        for key in c.get("keys", []):
            if key not in bib:
                failures.append("undefined_cite: %s at %s:%s" % (key, c.get("file"), c.get("line")))
    if scan.get("cites") and not bib:
        warnings.append("missing_bibliography: 有 \\cite 但无 .bib 条目或 \\bibliography")

    # unbalanced environments
    for env, bal in scan.get("environments", {}).items():
        if bal != 0:
            failures.append("unbalanced_environment: %s balance=%d" % (env, bal))

    # equation/align without label
    for env in ("equation", "align", "align*", "table", "figure"):
        if scan.get("environments", {}).get(env, 0) > 0:
            pass  # informational only

    # build log checks（结构化分类）
    if log_text:
        parsed = _parse_log(log_text)
        for e in parsed["errors"]:
            loc = (" at line %s" % e["line"]) if e.get("line") else ""
            failures.append("compile_%s%s: %s" % (e["type"], loc, e["message"]))
        for w in parsed["warnings"]:
            warnings.append("%s: %s" % (w["type"], w["message"]))

    return {"fail_count": len(failures), "warn_count": len(warnings),
            "failures": failures, "warnings": warnings,
            "log_errors": [{"type": e["type"], "line": e.get("line"), "hint": e["hint"]} for e in _parse_log(log_text)["errors"]] if log_text else []}


# ---------- export ----------

def _copy_file(src, dst):
    try:
        if os.path.isfile(src):
            d = os.path.dirname(dst)
            if d:
                os.makedirs(d, exist_ok=True)
            with io.open(src, "rb") as f_in, io.open(dst, "wb") as f_out:
                f_out.write(f_in.read())
            return True
    except Exception:
        pass
    return False


def _export(scan, log_text="", src_dir=None):
    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(OUT, exist_ok=True)
    v = _verify(scan, log_text)
    case_id = scan.get("case_id", "")
    if not case_id:
        _cid = os.path.join(WORK, "case_id.txt")
        if os.path.exists(_cid):
            case_id = _read_text(_cid).strip()
    main_file = scan.get("main_file", "")

    # 1) 源文件复制：脚本负责确定性复制（零模型请求）；Agent 只保证生成/修改 .tex/.bib
    copied = []
    if src_dir and os.path.isdir(src_dir):
        for rel in scan.get("files", []):
            rel_norm = rel.replace("/", os.sep)
            if _copy_file(os.path.join(src_dir, rel_norm), os.path.join(OUT, rel_norm)):
                copied.append(rel)

    # 2) 读取真实编译结果（compile 子命令产物），作为编译状态权威依据
    compile_result = _read_json(os.path.join(WORK, "compile_result.json"), None)
    if not isinstance(compile_result, dict):
        compile_result = None
    cr_status = compile_result.get("status") if compile_result else None
    pdf_pages = int(compile_result.get("pdf_pages", 0) or 0) if compile_result else 0

    # 3) 复制 PDF 预览（真实引擎产物）
    pdf_rel = ""
    if compile_result and compile_result.get("pdf_path") and os.path.isfile(compile_result["pdf_path"]):
        pdf_rel = os.path.basename(compile_result["pdf_path"])
        if not _copy_file(compile_result["pdf_path"], os.path.join(OUT, pdf_rel)):
            pdf_rel = ""

    # compile_report.md
    cr = ["# 编译报告", "", "主文件：`%s`" % main_file, "文档类：%s" % scan.get("documentclass", "")]
    cr.append("宏包：%s" % ", ".join(scan.get("packages", [])))
    if compile_result:
        cr.append("")
        cr.append("## 真实编译")
        cr.append("- 引擎：%s %s" % (compile_result.get("engine", ""), compile_result.get("tool_version", "")))
        cr.append("- 状态：%s" % compile_result.get("status", ""))
        cr.append("- 轮次：%s" % compile_result.get("rounds", ""))
        cr.append("- 返回码：%s" % compile_result.get("return_code", ""))
        cr.append("- PDF 页数：%s" % compile_result.get("pdf_pages", ""))
        for c in compile_result.get("commands", []):
            cr.append("- 命令：`%s`" % c)
    repro = scan.get("reproducibility", {})
    if repro:
        cr.append("")
        cr.append("## 可复现信息")
        cr.append("- TeX 发行版：%s" % repro.get("tex_distro", ""))
        cr.append("- 宏包/字体：%s" % repro.get("packages", ""))
        cr.append("- 编译轮次：%s" % repro.get("rounds", ""))
        for c in repro.get("commands", []):
            cr.append("- 命令：`%s`" % c)
    cr.append("")
    cr.append("## 错误（fail=%d）" % v["fail_count"])
    for f in v["failures"]:
        cr.append("- %s" % f)
    if v.get("log_errors"):
        cr.append("")
        cr.append("## 错误分类与修复建议")
        for e in v["log_errors"]:
            loc = (" 行 %s" % e.get("line")) if e.get("line") else ""
            cr.append("- `%s`%s → %s" % (e["type"], loc, e["hint"]))
    cr.append("")
    cr.append("## 警告（warn=%d）" % v["warn_count"])
    for w in v["warnings"]:
        cr.append("- %s" % w)
    _write_text(os.path.join(OUT, "compile_report.md"), "\n".join(cr))

    # reference_map.md
    rm = ["# 交叉引用与参考文献对照", ""]
    rm.append("## \\label")
    for name, loc in scan.get("labels", {}).items():
        rm.append("- `%s` → %s:%s" % (name, loc.get("file"), loc.get("line")))
    rm.append("")
    rm.append("## \\ref/\\eqref")
    for r in scan.get("refs", []):
        rm.append("- `\\%s{%s}` → %s:%s" % (r.get("kind"), r.get("name"), r.get("file"), r.get("line")))
    rm.append("")
    rm.append("## \\cite")
    for c in scan.get("cites", []):
        rm.append("- `%s` → %s:%s" % (",".join(c.get("keys", [])), c.get("file"), c.get("line")))
    rm.append("")
    rm.append("## .bib 条目 / \\bibitem")
    for b in scan.get("bib_entries", []):
        rm.append("- `%s`" % b)
    _write_text(os.path.join(OUT, "reference_map.md"), "\n".join(rm))

    # reproducibility.md
    rp = ["# 可复现信息", ""]
    for k, label in (("tex_distro", "TeX 发行版"), ("packages", "宏包/字体版本"),
                     ("rounds", "编译轮次"), ("commands", "编译命令")):
        val = repro.get(k, "")
        if isinstance(val, list):
            val = "\n".join("- `%s`" % x for x in val)
        rp.append("- %s：%s" % (label, val))
    rp.append("")
    rp.append("## 缺口与人工确认项")
    for g in scan.get("gaps", []):
        rp.append("- [%s] %s（状态 %s）：%s" % (g.get("type", ""), g.get("item", ""), g.get("status", ""), g.get("note", "")))
    _write_text(os.path.join(OUT, "reproducibility.md"), "\n".join(rp))

    # status：编译错误未解决 ⇒ 绝不 ok
    status = "ok"
    if cr_status == "blocked":
        status = "blocked"
    elif cr_status == "compile_error" or any(f.startswith("compile_") for f in v["failures"]):
        status = "compile_error"
    elif any(g.get("type") == "conflict" for g in scan.get("gaps", [])):
        status = "source_conflict"
    elif not main_file:
        status = "insufficient_evidence"
    elif v["fail_count"] > 0:
        status = "partial"
    elif not pdf_pages:
        status = "partial"

    result = {"case_id": case_id, "status": status, "main_file": main_file,
              "documentclass": scan.get("documentclass", ""),
              "gaps": scan.get("gaps", []),
              "files_copied": copied, "pdf": pdf_rel, "pdf_pages": pdf_pages,
              "compile": compile_result,
              "metrics": {"fail_count": v["fail_count"], "warn_count": v["warn_count"],
                          "labels": len(scan.get("labels", {})), "refs": len(scan.get("refs", [])),
                          "cites": len(scan.get("cites", [])), "bib_entries": len(scan.get("bib_entries", []))}}
    # output_contract fields (flat JSON, written by Agent to /app/work/output_contract.json)
    oc = _read_json(os.path.join(WORK, "output_contract.json"), {})
    oc.pop("output_contract", None)
    for k, val in oc.items():
        if k not in result:
            result[k] = val
    result["contract_check"] = {"total": len(oc), "covered": sum(1 for k in oc if k in result)}
    _write_json(os.path.join(OUT, "result.json"), result)

    return {"status": status, "fail_count": v["fail_count"],
            "warn_count": v["warn_count"], "labels": len(scan.get("labels", {})),
            "refs": len(scan.get("refs", [])), "cites": len(scan.get("cites", [])),
            "bib_entries": len(scan.get("bib_entries", [])),
            "files_copied": copied, "pdf": pdf_rel, "pdf_pages": pdf_pages}


# ---------- compile ----------

_ENGINE_ORDER = ["latexmk", "pdflatex", "xelatex", "lualatex", "tectonic"]

_RERUN_MARKERS = [
    "Rerun to get cross-references right",
    "Label(s) may have changed",
    "Rerun LaTeX",
    "Rerun to get citations",
]


_PAGES_LOG_RE = re.compile(r"Output written on[^\n]*?\((\d+)\s+pages?")


def _count_pages_from_log(log_text):
    if not log_text:
        return None
    m = _PAGES_LOG_RE.search(log_text)
    if m:
        return int(m.group(1))
    if "No pages of output" in log_text:
        return 0
    return None


def _count_pdf_pages(pdf_path):
    if not os.path.exists(pdf_path):
        return 0
    try:
        with io.open(pdf_path, "rb") as f:
            data = f.read()
        return len(re.findall(rb"/Type\s*/Page(?![s])", data))
    except Exception:
        return 0


def _find_log(src_dir, main_file):
    stem = os.path.splitext(os.path.basename(main_file))[0]
    for cand in (os.path.join(src_dir, stem + ".log"), os.path.join(src_dir, "build.log")):
        if os.path.exists(cand):
            return cand
    return None


def _find_pdf(src_dir, main_file):
    stem = os.path.splitext(os.path.basename(main_file))[0]
    p = os.path.join(src_dir, stem + ".pdf")
    return p if os.path.exists(p) else None


def _resolve_engine(engine):
    if engine:
        return engine if (os.path.isfile(engine) or shutil.which(engine)) else None
    env_engine = os.environ.get("LATEX_ENGINE", "")
    if env_engine:
        return env_engine if (os.path.isfile(env_engine) or shutil.which(env_engine)) else None
    for e in _ENGINE_ORDER:
        if shutil.which(e):
            return e
    return None


def _engine_tool_version(engine):
    try:
        proc = subprocess.run([engine, "--version"], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=60)
        first = (proc.stdout or proc.stderr or "").strip().splitlines()
        return first[0].strip() if first else ""
    except Exception:
        return ""


def _blocked_result(reason="", engine=None):
    return {"status": "blocked", "engine": engine, "tool_version": "",
            "commands": [], "rounds": 0, "return_code": None,
            "log_path": "", "pdf_path": "", "pdf_pages": 0,
            "errors": [], "warnings": [], "blocked_reason": reason}


def _compile(src_dir, engine=None):
    """真正调用 TeX 引擎编译主文件，多轮收敛。编译成功 = 引擎退出码 0 且产出 pdf_pages>0。"""
    src_dir = os.path.abspath(src_dir)
    os.makedirs(WORK, exist_ok=True)
    if not os.path.isdir(src_dir):
        result = _blocked_result("no_source_dir", engine)
        _write_json(os.path.join(WORK, "compile_result.json"), result)
        return result

    scan = _scan(src_dir)
    main_file = scan.get("main_file", "")
    if not main_file:
        result = _blocked_result("no_main_file", engine)
        _write_json(os.path.join(WORK, "compile_result.json"), result)
        return result

    resolved = _resolve_engine(engine)
    if not resolved:
        result = _blocked_result("no_tex_engine", engine)
        _write_json(os.path.join(WORK, "compile_result.json"), result)
        return result

    result = _blocked_result("", resolved)
    result["tool_version"] = _engine_tool_version(resolved)

    # 注：从 src_dir 运行，\input/\bibliography 相对路径按 cwd 解析（扁平项目即可）。
    if resolved == "latexmk":
        cmd = [resolved, "-pdf", "-interaction=nonstopmode", "-halt-on-error",
               "-file-line-error", main_file]
        max_rounds = 1  # latexmk 内部自动多轮
    elif os.path.basename(resolved).lower().startswith("tectonic"):
        cmd = [resolved, "--keep-logs", "-o", src_dir, main_file]
        max_rounds = 1  # tectonic 内部自动多轮
    else:
        cmd = [resolved, "-interaction=nonstopmode", "-halt-on-error",
               "-file-line-error", main_file]
        max_rounds = 3

    run_env = None
    if os.path.basename(resolved).lower().startswith("tectonic"):
        # tectonic 会按需联网下载宏包/字体；默认 bundle 缓存可能不完整或对子进程只读，
        # 导致「Metric (TFM) file not found」「File 'xxx.clo' not found」等缓存写失败。
        # 重定向到工作区内的可写缓存目录，保证冷缓存编译也能成功（零模型请求）。
        run_env = dict(os.environ)
        run_env.setdefault("TECTONIC_CACHE_DIR", os.path.join(WORK, ".tectonic_cache"))

    rounds = 0
    return_code = None
    last_log = ""
    log_path = None
    while rounds < max_rounds:
        rounds += 1
        result["commands"].append(" ".join(cmd))
        try:
            proc = subprocess.run(cmd, cwd=src_dir, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=600,
                                  env=run_env)
        except FileNotFoundError:
            result = _blocked_result("no_tex_engine", resolved)
            _write_json(os.path.join(WORK, "compile_result.json"), result)
            return result
        except Exception as exc:
            result["status"] = "compile_error"
            result["rounds"] = rounds
            result["return_code"] = -1
            result["errors"] = [{"type": "compile_crash", "line": None,
                                 "message": str(exc), "hint": "", "severity": "error"}]
            _write_json(os.path.join(WORK, "compile_result.json"), result)
            return result
        return_code = proc.returncode
        log_path = _find_log(src_dir, main_file)
        last_log = _read_text(log_path) if log_path else ((proc.stdout or "") + (proc.stderr or ""))
        if os.path.basename(resolved).lower().startswith("tectonic") or resolved == "latexmk":
            break
        if any(m in last_log for m in _RERUN_MARKERS):
            continue
        break

    result["rounds"] = rounds
    result["return_code"] = return_code
    if log_path:
        result["log_path"] = log_path
    parsed = _parse_log(last_log)
    result["errors"] = parsed["errors"]
    result["warnings"] = parsed["warnings"]
    pdf_path = _find_pdf(src_dir, main_file)
    if pdf_path:
        result["pdf_path"] = pdf_path
        pages = _count_pages_from_log(last_log)
        result["pdf_pages"] = pages if pages is not None else _count_pdf_pages(pdf_path)

    if return_code != 0:
        result["status"] = "compile_error"
    elif result["pdf_pages"] > 0:
        result["status"] = "ok"
    else:
        result["status"] = "compile_error"
        if not result["errors"]:
            result["errors"].append({"type": "no_output", "line": None,
                                     "message": "No PDF produced",
                                     "hint": "补 \\end{document} 或修复根因后重编译",
                                     "severity": "error"})

    _write_json(os.path.join(WORK, "compile_result.json"), result)
    return result


# ---------- selftest ----------

_GOOD_TEX = r"""\documentclass{article}
\usepackage{amsmath,booktabs,graphicx}
\title{Good}
\author{A}
\begin{document}
\section{Intro}
We propose a method~\cite{he2020}. The loss is
\begin{equation}
  \mathcal{L} = \frac{1}{N}\sum_i \ell_i \label{eq:loss}
\end{equation}
and we use \eqref{eq:loss}.
\bibliographystyle{plain}
\bibliography{refs}
\end{document}
"""
_GOOD_BIB = "@article{he2020,\n author={He, K},\n title={Deep Residual Learning},\n year={2016}\n}\n"

_BAD_TEX = r"""\documentclass{article}
\begin{document}
We cite \cite{nonexistent} and refer to \ref{eq:missing}.
\begin{align}
  a = b
\end{align}
\end{document}
"""

_BAD_LOG = r"""This is pdfTeX, Version 3.14159265-2.6-1.40.21 (TeX Live 2020)
LaTeX2e <2020-02-02> patch level 5
(/usr/share/texlive/texmf-dist/tex/latex/base/article.cls
Document Class: article 2020/04/10 v1.4m Standard LaTeX document class
)
! Undefined control sequence.
l.12 We use \mthbf
              {x} for the feature vector.
! LaTeX Error: File `tikz.sty' not found.
l.5 \usepackage
              {tikz}
! Missing $ inserted.
l.20 The tensor has shape 3 \times 3 \times 256.
LaTeX Warning: Reference `eq:loss' on page 1 undefined on input line 15.
LaTeX Warning: Citation `he2020' on page 1 undefined on input line 8.
LaTeX Warning: There were undefined references.
LaTeX Warning: There were undefined citations.
LaTeX Warning: Label(s) may have changed. Rerun to get cross-references right.
Overfull \hbox (15.3pt too wide) in paragraph at lines 18--20
[1] (./main.aux)
No pages of output.
Transcript written on main.log.
"""


def _selftest():
    import tempfile
    global WORK, OUT
    tmp = tempfile.mkdtemp(prefix="latex_selftest_")
    saved_work, saved_out = WORK, OUT
    WORK = os.path.join(tmp, "work")
    OUT = os.path.join(tmp, "out")
    os.makedirs(WORK, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    try:
        good_dir = os.path.join(tmp, "good")
        os.makedirs(good_dir)
        with io.open(os.path.join(good_dir, "main.tex"), "w", encoding="utf-8") as f:
            f.write(_GOOD_TEX)
        with io.open(os.path.join(good_dir, "refs.bib"), "w", encoding="utf-8") as f:
            f.write(_GOOD_BIB)
        gscan = _scan(good_dir)
        gv = _verify(gscan, "")

        bad_dir = os.path.join(tmp, "bad")
        os.makedirs(bad_dir)
        with io.open(os.path.join(bad_dir, "main.tex"), "w", encoding="utf-8") as f:
            f.write(_BAD_TEX)
        bscan = _scan(bad_dir)
        bv = _verify(bscan, "")

        # log parser test: 分类并给出提示
        lparsed = _parse_log(_BAD_LOG)
        log_types = [e["type"] for e in lparsed["errors"]]
        log_ok = ("undefined_control_sequence" in log_types and "missing_package" in log_types
                  and "missing_math_dollar" in log_types)
        all_hints = all(e.get("hint") for e in lparsed["errors"])

        # 状态判定：编译错误 ⇒ compile_error（绝不 ok）
        scan_cerr = dict(gscan)
        scan_cerr["case_id"] = "case-cerr"
        r_cerr = _export(scan_cerr, _BAD_LOG, good_dir)
        cerr_ok = (r_cerr["status"] == "compile_error")

        # 状态判定：源文件复制（紧跟 cerr 导出，尚未被后续导出清空）
        copy_ok = (os.path.exists(os.path.join(OUT, "main.tex"))
                   and os.path.exists(os.path.join(OUT, "refs.bib")))

        # 状态判定：无主文件 ⇒ insufficient_evidence
        r_nocase = _export({"files": [], "main_file": "", "case_id": ""}, "", good_dir)
        nocase_ok = (r_nocase["status"] == "insufficient_evidence")

        # 状态判定：真实编译 ok（pdf_pages>0 且 fail_count==0）⇒ ok
        _write_json(os.path.join(WORK, "compile_result.json"),
                    {"status": "ok", "engine": "pdflatex", "tool_version": "pdfTeX",
                     "commands": ["pdflatex main.tex"], "rounds": 2, "return_code": 0,
                     "log_path": "", "pdf_path": "", "pdf_pages": 3,
                     "errors": [], "warnings": []})
        scan_ok = dict(gscan)
        scan_ok["case_id"] = "case-ok"
        r_ok = _export(scan_ok, "", good_dir)
        ok_status_ok = (r_ok["status"] == "ok")

        # 状态判定：编译 blocked ⇒ blocked
        _write_json(os.path.join(WORK, "compile_result.json"),
                    {"status": "blocked", "engine": None, "tool_version": "",
                     "commands": [], "rounds": 0, "return_code": None,
                     "log_path": "", "pdf_path": "", "pdf_pages": 0,
                     "errors": [], "warnings": [], "blocked_reason": "no_tex_engine"})
        r_blocked = _export(dict(scan_ok), "", good_dir)
        blocked_ok = (r_blocked["status"] == "blocked")

        ok = (gv["fail_count"] == 0) and (bv["fail_count"] >= 2) and log_ok and all_hints \
            and cerr_ok and nocase_ok and copy_ok and ok_status_ok and blocked_ok
        print(json.dumps({"good": gv, "bad": bv, "log": {"errors": log_types, "error_count": lparsed["error_count"]},
                          "status_checks": {"compile_error": cerr_ok, "insufficient_evidence": nocase_ok,
                                            "copy": copy_ok, "ok": ok_status_ok, "blocked": blocked_ok},
                          "ok": ok}, ensure_ascii=False))
        return 0 if ok else 1
    finally:
        WORK, OUT = saved_work, saved_out
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv):
    if not argv or argv[0] == "selftest":
        return _selftest()
    cmd = argv[0]
    if cmd == "scan":
        dirpath = argv[1] if len(argv) > 1 else "."
        doc = _scan(dirpath)
        os.makedirs(WORK, exist_ok=True)
        _write_json(os.path.join(WORK, "latex_scan.json"), doc)
        print(json.dumps({"ok": True, "files": len(doc["files"]), "main_file": doc["main_file"],
                          "packages": len(doc["packages"]), "labels": len(doc["labels"]),
                          "refs": len(doc["refs"]), "cites": len(doc["cites"]),
                          "bib_entries": len(doc["bib_entries"])}, ensure_ascii=False))
        return 0
    if cmd == "compile":
        src_dir = argv[1] if len(argv) > 1 else "."
        engine = argv[2] if len(argv) > 2 else None
        r = _compile(src_dir, engine)
        print(json.dumps(r, ensure_ascii=False))
        return 0 if r["status"] == "ok" else (2 if r["status"] == "blocked" else 1)
    if cmd == "verify":
        scan_path = argv[1] if len(argv) > 1 else os.path.join(WORK, "latex_scan.json")
        log_path = argv[2] if len(argv) > 2 else ""
        scan = _read_json(scan_path, {})
        log_text = _read_text(log_path) if log_path and os.path.exists(log_path) else ""
        r = _verify(scan, log_text)
        print(json.dumps(r, ensure_ascii=False))
        return 0 if r["fail_count"] == 0 else 1
    if cmd == "parse-log":
        log_path = argv[1] if len(argv) > 1 else ""
        log_text = _read_text(log_path) if log_path and os.path.exists(log_path) else ""
        r = _parse_log(log_text)
        print(json.dumps(r, ensure_ascii=False))
        return 0 if r["error_count"] == 0 else 1
    if cmd == "export":
        scan_path = argv[1] if len(argv) > 1 else os.path.join(WORK, "latex_scan.json")
        log_path = argv[2] if len(argv) > 2 else ""
        src_dir = argv[3] if len(argv) > 3 else None
        scan = _read_json(scan_path, {})
        log_text = _read_text(log_path) if log_path and os.path.exists(log_path) else ""
        r = _export(scan, log_text, src_dir)
        print(json.dumps(r, ensure_ascii=False))
        return 0 if r.get("status") == "ok" else 1
    print("unknown subcommand: %s" % cmd, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
