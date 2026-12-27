from __future__ import annotations

from collections.abc import Iterable, Iterator
from pathlib import Path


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


def extract_error_messages(lines: Iterable[str]) -> list[str]:
    """提取所有包含 '[ERROR]' 的日志行，并去除首尾空白字符（列表推导式 List Comprehension：eager 立刻求值，O(N) 空间，可反复遍历与索引）。

    注意参数类型是 Iterable[str]：既可以传内存 list[str]，也可以直接传打开的文件对象 f！
    但因为用了 `[...]`，传入文件对象 f 时会一次性把整份文件读到底才返回 list。
    提示: 可以用一行列表推导式 `[line.strip() for line in lines if "[ERROR]" in line]`
    """
    # TODO: 删除下方 NotImplementedError，实现提取逻辑
    # raise NotImplementedError("请打开 exercise.py 完成今日练习")

    return [line.strip() for line in lines if "[error]" in line.lower()]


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


def find_first_error_in_file(log_path: Path) -> str | None:
    """【端到端串联：读文件 + 传数据 + 惰性短路】打开磁盘日志文件，流式找出第 1 条 '[ERROR]' 行并立即停止读盘。

    为什么要写这个函数？（体会 `[]` 与 `()` 的真实工程区别）：
    1. 如何读文件：`with log_path.open("r", encoding="utf-8", errors="replace") as f:`（等价 C++ RAII ifstream，退出自动关文件）。
    2. 如何传数据：打开的文件对象 `f` 本身就是按行惰性迭代器，**无需 `f.readlines()` 全读进内存**，直接把 `f` 传给 `iter_error_messages(f)`！
    3. 为什么不能传给 `extract_error_messages(f)` (`[...]`)？因为 `[...]` 会强行把 100MB 文件从头读到尾装满内存，哪怕第 15 行就是你要找的第一条报错！
    4. 生命周期红线（类似 C++ 悬垂引用）：`next(err_gen, None)` **必须在 `with` 块内部执行**！如果直接 `return iter_error_messages(f)`，退出 `with` 瞬间 `f` 已关闭，外部一遍历就会抛 `ValueError: I/O operation on closed file`。

    提示（仅需 3 行）：
        with log_path.open("r", encoding="utf-8", errors="replace") as f:
            err_gen = iter_error_messages(f)
            return next(err_gen, None)
    """
    # TODO: 按上方提示完成“打开文件 -> 传给生成器 -> 短路取首条 -> 自动关文件”
    # raise NotImplementedError("请实现 find_first_error_in_file，串联真实文件读取与生成器短路")
    with log_path.open("r", encoding="utf-8", errors="replace") as f:
        err_gen = iter_error_messages(f)
        return next(err_gen, None)

def find_all_errors_in_file(log_path: Path) ->list[str]:
    with log_path.open("r", encoding="utf-8", errors="replace") as f:
        return list(iter_error_messages(f))

if __name__ == "__main__":
    # 直接运行 `python days/day01_python_for_cpp/exercise.py` 查看完整端到端数据流！
    sample_file = Path(__file__).resolve().parent.parent.parent / "sample_logs" / "case1_access_denied.log"
    print(f"=== Day 01 端到端演示 | 读取磁盘文件: {sample_file.name} ===")

    # 1. 读取文件并传递数据给统计函数与列表提取函数
    with sample_file.open("r", encoding="utf-8", errors="replace") as f:
        raw_lines = f.readlines()  # 小文件一次性读入内存 list[str]
    print("[Step 1] 级别统计:", count_log_levels(raw_lines))
    print("[Step 2] 全部 ERROR (List):", extract_error_messages(raw_lines))

    # 2. 流式打开文件 -> 直接把文件句柄 f 传给生成器 -> 命中首条立即停机
    first_err = find_first_error_in_file(sample_file)
    print("[Step 3] 流式短路读取首条 ERROR (Generator):", first_err)

    errors = find_all_errors_in_file(sample_file);
    print("[Step 4] 流式找到所有的错误", errors)

    # 3. 500,000 行（~57 MB）真实大日志四维对比：彻底放大 `[...]` 与 `(...)` 的物理差距
    try:
        from benchmark_large_log import run_large_log_benchmark
    except ImportError:
        from days.day01_python_for_cpp.benchmark_large_log import run_large_log_benchmark

    run_large_log_benchmark(
        list_fn=extract_error_messages,
        gen_fn=iter_error_messages,
        label="调用当前 exercise.py 的 extract_error_messages ([]) vs iter_error_messages (())",
    )
