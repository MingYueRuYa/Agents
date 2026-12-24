from __future__ import annotations

from collections.abc import Iterable, Iterator


def count_log_levels(lines: list[str]) -> dict[str, int]:
    """统计日志列表中 INFO / WARN / ERROR 三个级别的行数（显式 for 循环 Explicit for Loop：原地修改外部 dict 状态）。

    相似概念辨析：
    - 显式 for 循环（Explicit for Loop）：适合原地修改外部状态、IO 或 break。
    - 列表推导式（List Comprehension）：纯过滤/映射生成新 list（eager 立刻求值）。
    - 生成器表达式（Generator Expression）：纯过滤/映射生成单向惰性迭代器（lazy 按需产出）。

    提示:
    1. 初始化 counts = {"INFO": 0, "WARN": 0, "ERROR": 0}
    2. 遍历 lines，跳过空行（if not line.strip(): continue）
    3. 检查 "[INFO]" / "[WARN]" / "[ERROR]" 是否 in line 并累加
    """
    # TODO: 删除下方 NotImplementedError，实现统计逻辑
    # raise NotImplementedError("请打开 exercise.py 完成今日练习")
    counts = {"INFO":0, "WARN":0, "ERROR":0}
    for line in lines:
        if not line.strip():
            continue
        for level in counts:
            if f"[{level}]" in line:
                counts[level] += 1
                break
    return counts


def extract_error_messages(lines: list[str]) -> list[str]:
    """提取所有包含 '[ERROR]' 的日志行，并去除首尾空白字符（列表推导式 List Comprehension：eager 立刻求值，O(N) 空间，可反复遍历与索引）。

    提示: 可以用一行列表推导式 `[line.strip() for line in lines if "[ERROR]" in line]`
    """
    # TODO: 删除下方 NotImplementedError，实现提取逻辑
    # raise NotImplementedError("请打开 exercise.py 完成今日练习")

    return [line.strip() for line in lines if "[error]" in line.tolower()]


def iter_error_messages(lines: Iterable[str]) -> Iterator[str]:
    """以惰性方式逐条产出包含 '[ERROR]' 且去除首尾空白的日志行（生成器表达式 Generator Expression：lazy 按需产出，O(1) 空间，只能遍历一次）。

    相似概念辨析：
    - vs extract_error_messages（list）：本函数必须返回生成器对象（圆括号 `(...)`），不能用方括号 `[...]` 一次性全量装入内存。
    - vs 生成器函数（Generator Function）：含 `yield` 关键字的多语句函数版生成器，适合复杂分支流式扫描。

    提示: 一行生成器表达式 `(line.strip() for line in lines if ...)`
    """
    # TODO: 删除下方 NotImplementedError，使用圆括号生成器表达式返回惰性迭代器
    # raise NotImplementedError("请实现 iter_error_messages（生成器表达式 Generator Expression）")
    return (line.strip() for line in lines if "[ERROR]" in line)
