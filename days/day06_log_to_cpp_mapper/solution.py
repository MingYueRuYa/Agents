from __future__ import annotations

import re

PRINTF_SPEC_RE = re.compile(
    r"%(?:%|[-+#0 ]*(?:\d+|\*)?(?:\.(?:\d+|\*))?(?:hh|h|ll|l|z)?[diuxXofFeEgGs])"
)


def printf_to_regex(fmt_template: str) -> re.Pattern[str]:
    """将 C++ LOG_xxx 格式化模板字符串编译为可匹配运行时日志消息的正则表达式。"""
    parts: list[str] = ["^"]
    last_end = 0
    for match in PRINTF_SPEC_RE.finditer(fmt_template):
        literal = fmt_template[last_end : match.start()]
        if literal:
            parts.append(re.escape(literal))
        spec = match.group(0)
        if spec == "%%":
            parts.append(re.escape("%"))
        elif spec[-1] in ("d", "i", "u", "x", "X", "o"):
            parts.append(r"[-+]?(?:0[xX])?[0-9A-Fa-f]+")
        elif spec[-1] in ("f", "F", "e", "E", "g", "G"):
            parts.append(r"[-+]?\d+(?:\.\d+)?")
        else:
            parts.append(r".*?")
        last_end = match.end()

    tail = fmt_template[last_end:]
    if tail:
        parts.append(re.escape(tail))
    parts.append("$")
    return re.compile("".join(parts))


def find_matching_macro(
    log_message: str, templates: list[tuple[str, int, str]]
) -> tuple[str, int] | None:
    """给定一组 (file, line, fmt_template)，找出匹配 log_message 的源码位置。"""
    for file_path, line_no, fmt_template in templates:
        if printf_to_regex(fmt_template).match(log_message):
            return (file_path, line_no)
    return None


if __name__ == "__main__":
    import sys
    from pathlib import Path

    project_root = Path(__file__).resolve().parent.parent.parent
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))
    from src.code_tools import CodeToolbox

    toolbox = CodeToolbox(project_root / "sample_cpp_project")
    templates = [(e.file, e.line, e.template) for e in toolbox.build_log_template_index()]

    log_file = project_root / "sample_logs" / "case4_dxgi_unsupported.log"
    with log_file.open("r", encoding="utf-8", errors="replace") as f:
        err_line = next((ln.strip() for ln in f if "[ERROR]" in ln), "")
    log_msg = err_line.split("] ", 4)[-1] if "] " in err_line else err_line
    hit = find_matching_macro(log_msg, templates)
    print(f"=== Day 06 端到端源码反查 ({log_file.name}) ===")
    print(f"  [Step 1] 从日志文件流式提取首条 ERROR 消息: {log_msg}")
    print(f"  [Step 2] 经 {len(templates)} 条 C++ 模板正则反查命中源码 -> {hit}")
