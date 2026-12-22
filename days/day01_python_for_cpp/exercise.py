from __future__ import annotations


def count_log_levels(lines: list[str]) -> dict[str, int]:
    """统计日志列表中 INFO / WARN / ERROR 三个级别的行数。

    提示:
    1. 初始化 counts = {"INFO": 0, "WARN": 0, "ERROR": 0}
    2. 遍历 lines，跳过空行（if not line.strip(): continue）
    3. 检查 "[INFO]" / "[WARN]" / "[ERROR]" 是否 in line 并累加
    """
    # TODO: 删除下方 NotImplementedError，实现统计逻辑
    raise NotImplementedError("请打开 exercise.py 完成今日练习")


def extract_error_messages(lines: list[str]) -> list[str]:
    """提取所有包含 '[ERROR]' 的日志行，并去除首尾空白字符。

    提示: 可以用一行列表推导式 `[line.strip() for line in lines if ...]`
    """
    # TODO: 删除下方 NotImplementedError，实现提取逻辑
    raise NotImplementedError("请打开 exercise.py 完成今日练习")
