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
