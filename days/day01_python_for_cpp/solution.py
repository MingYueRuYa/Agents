from __future__ import annotations

from collections.abc import Iterable, Iterator
from pathlib import Path


def count_log_levels(lines: Iterable[str]) -> dict[str, int]:
    """统计日志序列中 INFO / WARN / ERROR 三个级别的行数（Explicit for Loop）。"""
    counts = {"INFO": 0, "WARN": 0, "ERROR": 0}
    for line in lines:
        if not line.strip():
            continue
        for level in counts:
            if f"[{level}]" in line:
                counts[level] += 1
                break
    return counts


def extract_error_messages(lines: Iterable[str]) -> list[str]:
    """提取所有包含 '[ERROR]' 的日志行并去空白（List Comprehension，eager 立刻求值，可反复遍历）。"""
    return [line.strip() for line in lines if "[ERROR]" in line]


def iter_error_messages(lines: Iterable[str]) -> Iterator[str]:
    """惰性产出包含 '[ERROR]' 且去空白的日志行（Generator Expression，lazy 按需产出，仅可遍历一次）。"""
    return (line.strip() for line in lines if "[ERROR]" in line)


def find_first_error_in_file(log_path: Path) -> str | None:
    """流式打开磁盘文件 -> 传句柄给生成器 -> 读到第 1 条 '[ERROR]' 立刻短路停止读盘并自动关文件。"""
    with log_path.open("r", encoding="utf-8", errors="replace") as f:
        err_gen = iter_error_messages(f)
        return next(err_gen, None)


if __name__ == "__main__":
    sample_file = Path(__file__).resolve().parent.parent.parent / "sample_logs" / "case1_access_denied.log"
    print(f"=== Day 01 端到端参考运行 | 读取文件: {sample_file.name} ===")
    with sample_file.open("r", encoding="utf-8", errors="replace") as f:
        raw_lines = f.readlines()
    print("[Step 1] 级别统计:", count_log_levels(raw_lines))
    print("[Step 2] 全部 ERROR (List):", extract_error_messages(raw_lines))
    print("[Step 3] 流式短路首条 ERROR (Generator):", find_first_error_in_file(sample_file))

    try:
        from benchmark_large_log import run_large_log_benchmark
    except ImportError:
        from days.day01_python_for_cpp.benchmark_large_log import run_large_log_benchmark

    run_large_log_benchmark(
        list_fn=extract_error_messages,
        gen_fn=iter_error_messages,
        label="调用 solution.py 的 extract_error_messages ([]) vs iter_error_messages (())",
    )
