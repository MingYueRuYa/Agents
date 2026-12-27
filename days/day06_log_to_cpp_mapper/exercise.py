from __future__ import annotations

import re

# 匹配常见 C printf 占位符，例如 %s, %d, %lu, %08X, %%
PRINTF_SPEC_RE = re.compile(
    r"%(?:%|[-+#0 ]*(?:\d+|\*)?(?:\.(?:\d+|\*))?(?:hh|h|ll|l|z)?[diuxXofFeEgGs])"
)


def printf_to_regex(fmt_template: str) -> re.Pattern[str]:
    """将 C++ LOG_xxx 格式化模板（Format Template）编译为结构不变量正则（Structural Template Invariant）。

    相似概念辨析：
    - vs 动态实例载荷（Dynamic Instance Payload）：运行时日志含玩家路径/错误码，不可直接搜源码。
    - vs 贪婪脆弱正则（Greedy Fragile Regex）：漏 `re.escape` 会误解括号，用贪婪 `.*` 会吞分隔符；`.*?` 为非贪婪匹配（Non-greedy Match）。
    """
    # TODO:
    # 遍历 PRINTF_SPEC_RE.finditer(fmt_template):
    # - 将两个占位符之间的普通字符用 re.escape() 转义
    # - %% -> re.escape("%")
    # - 结尾为 d/i/u/x/X/o -> r"[-+]?(?:0[xX])?[0-9A-Fa-f]+"
    # - 结尾为 s -> r".*?"
    # - 首尾加上 ^ 与 $ 并 re.compile(...)
    raise NotImplementedError("请打开 exercise.py 完成今日练习")


def find_matching_macro(
    log_message: str, templates: list[tuple[str, int, str]]
) -> tuple[str, int] | None:
    """给定一组 (file, line, fmt_template)，反查匹配 log_message 的源码位置（注意：不像 .pdb 符号表 100% 唯一，可能一对多歧义）。"""
    # TODO: 遍历 templates，调用 printf_to_regex 并匹配 log_message
    raise NotImplementedError("请打开 exercise.py 完成今日练习")


if __name__ == "__main__":
    # 端到端数据流：扫描 C++ 仓库提取 LOG 模板 + 读取磁盘报错日志 -> find_matching_macro 反查精确 .cpp 行号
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
    # 剥离前缀 "[ts] [PID] [ERROR] [Tag] " 取出纯日志消息体传给反查器
    log_msg = err_line.split("] ", 4)[-1] if "] " in err_line else err_line
    hit = find_matching_macro(log_msg, templates)
    print(f"=== Day 06 端到端源码反查 ({log_file.name}) ===")
    print(f"  [Step 1] 从日志文件流式提取首条 ERROR 消息: {log_msg}")
    print(f"  [Step 2] 经 {len(templates)} 条 C++ 模板正则反查命中源码 -> {hit}")
