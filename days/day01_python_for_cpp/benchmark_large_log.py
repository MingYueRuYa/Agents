from __future__ import annotations

import argparse
import time
import tracemalloc
from collections.abc import Callable, Iterable, Iterator
from itertools import islice
from pathlib import Path
from typing import TypeVar

T = TypeVar("T")

DAY_DIR = Path(__file__).resolve().parent
DEFAULT_LARGE_LOG = DAY_DIR / "large_stress_test.log"
DEFAULT_TOTAL_LINES = 500_000
FIRST_ERROR_LINE = 15


# =====================================================================
# 严格控制单一变量：两段代码仅相差一对括号：`[...]` vs `(...)`
# =====================================================================
def eager_list_errors(lines: Iterable[str]) -> list[str]:
    """方括号 `[...]`：列表推导式（List Comprehension，及早求值 Eager，O(M) 内存容器）。"""
    return [line.strip() for line in lines if "[ERROR]" in line]


def lazy_gen_errors(lines: Iterable[str]) -> Iterator[str]:
    """圆括号 `(...)`：生成器表达式（Generator Expression，惰性求值 Lazy，O(1) 单向游标）。"""
    return (line.strip() for line in lines if "[ERROR]" in line)


class CountingFileReader:
    """包装真实磁盘文件对象 f，在不破坏流式惰性的前提下精确记录实际读取了多少行。"""

    def __init__(self, file_obj: Iterable[str]) -> None:
        self._file_obj = file_obj
        self.lines_read = 0

    def __iter__(self) -> Iterator[str]:
        for line in self._file_obj:
            self.lines_read += 1
            yield line


def ensure_large_log_file(
    log_path: Path = DEFAULT_LARGE_LOG,
    total_lines: int = DEFAULT_TOTAL_LINES,
    force_regen: bool = False,
) -> tuple[Path, int, float]:
    """在磁盘生成真实的大体量标准日志文件（默认 500,000 行，约 57.4 MB）。

    日志分布设计（每一行均为合法 StarGame 日志格式，无额外注释头，行号 1:1 精确对应）：
    - 第 1~14 行：正常启动 [INFO]（第 1 行记录 target_lines 元信息）
    - 第 15 行  ：首条致命报错 [ERROR]（测试“大海捞第一根针”的短路停机能力）
    - 第 16~N 行：每 5 行出现 1 条 [ERROR] 报错风暴 + 1 条 [WARN] + 3 条 [INFO]
                  （500,000 行中共 99,998 条 [ERROR]，测试全量扫描时的内存峰值差距）
    """
    expected_tag = f"target_lines={total_lines}\n"
    if log_path.is_file() and not force_regen:
        with log_path.open("r", encoding="utf-8", errors="replace") as f:
            first_line = f.readline()
        if first_line.endswith(expected_tag):
            size_mb = log_path.stat().st_size / (1024 * 1024)
            return log_path, total_lines, size_mb

    log_path.parent.mkdir(parents=True, exist_ok=True)
    chunk_size = 10_000
    with log_path.open("w", encoding="utf-8", newline="\n") as f:
        buf: list[str] = []
        for idx in range(1, total_lines + 1):
            sec = idx // 1000
            ms = idx % 1000
            hh = 10 + (sec // 3600) % 12
            mm = (sec // 60) % 60
            ss = sec % 60
            ts = f"2026-12-26 {hh:02d}:{mm:02d}:{ss:02d}.{ms:03d}"

            if idx == 1:
                buf.append(
                    f"[{ts}] [PID:4812] [INFO] [Main] Launcher stress benchmark starting, "
                    f"version=2.4.1, {expected_tag}"
                )
            elif idx == FIRST_ERROR_LINE:
                buf.append(
                    f"[{ts}] [PID:4812] [ERROR] [Launcher] CreateProcessW failed for "
                    f"C:\\Program Files\\StarGame\\Binaries\\Win64\\StarGameClient.exe, win32_err=5\n"
                )
            elif idx > FIRST_ERROR_LINE and idx % 5 == 0:
                buf.append(
                    f"[{ts}] [PID:4812] [ERROR] [Network] Asset chunk download aborted, "
                    f"chunk_id={idx}, retry_exhausted=true, err_code=ECONNRESET\n"
                )
            elif idx % 5 == 1:
                buf.append(
                    f"[{ts}] [PID:4812] [WARN] [Network] CDN mirror heartbeat timeout, "
                    f"seq={idx}, retrying backup node...\n"
                )
            else:
                buf.append(
                    f"[{ts}] [PID:4812] [INFO] [Render] DX11 frame tick normal, "
                    f"frame={idx}, fps=120, vram_mb=3412\n"
                )

            if len(buf) >= chunk_size:
                f.writelines(buf)
                buf.clear()
        if buf:
            f.writelines(buf)

    size_mb = log_path.stat().st_size / (1024 * 1024)
    return log_path, total_lines, size_mb


def measure_perf(fn: Callable[[], T]) -> tuple[T, float, float]:
    """同时测量函数执行的墙钟耗时（ms）与 Python 分配内存峰值（KB）。"""
    tracemalloc.start()
    t0 = time.perf_counter()
    try:
        result = fn()
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        _, peak_bytes = tracemalloc.get_traced_memory()
        return result, elapsed_ms, peak_bytes / 1024.0
    finally:
        tracemalloc.stop()


def run_large_log_benchmark(
    total_lines: int = DEFAULT_TOTAL_LINES,
    force_regen: bool = False,
    list_fn: Callable[[Iterable[str]], list[str]] = eager_list_errors,
    gen_fn: Callable[[Iterable[str]], Iterator[str]] = lazy_gen_errors,
    label: str = "严格单一变量控制（仅 `[]` vs `()` 括号不同）",
) -> None:
    t_gen0 = time.perf_counter()
    log_path, lines_count, size_mb = ensure_large_log_file(
        total_lines=total_lines, force_regen=force_regen
    )
    gen_ms = (time.perf_counter() - t_gen0) * 1000.0
    expected_errors = 1 + (lines_count - FIRST_ERROR_LINE) // 5

    print("\n" + "=" * 80)
    print("🔥 Day 01 大日志物理体感对比实验：`[...]` (List) vs `(...)` (Generator)")
    print(f"   对比模式 : {label}")
    print(f"   磁盘文件 : {log_path}")
    print(
        f"   文件规模 : {lines_count:,} 行 | {size_mb:.1f} MB "
        f"(共 {expected_errors:,} 条 [ERROR]，首条位于第 {FIRST_ERROR_LINE} 行) | 就绪耗时 {gen_ms:.0f} ms"
    )
    print("=" * 80)

    # ------------------------------------------------------------------
    # 实验 1：调用函数那 1 刻发生了什么？（立即求值 vs 零执行挂起）
    # ------------------------------------------------------------------
    with log_path.open("r", encoding="utf-8", errors="replace") as f_list:
        reader_list_init = CountingFileReader(f_list)
        built_list, ms_list_init, kb_list_init = measure_perf(
            lambda: list_fn(reader_list_init)
        )
        list_type_name = type(built_list).__name__
        list_len = len(built_list)
        del built_list

    with log_path.open("r", encoding="utf-8", errors="replace") as f_gen:
        reader_gen_init = CountingFileReader(f_gen)
        built_gen, ms_gen_init, kb_gen_init = measure_perf(
            lambda: gen_fn(reader_gen_init)
        )
        gen_type_name = type(built_gen).__name__
        gen_repr = repr(built_gen)
        del built_gen

    print("\n【实验 1】仅仅执行推导式赋值的那一行（尚未消费任何元素）：")
    print("  对比动作：res = [line.strip() ...]  vs  res = (line.strip() ...)")
    print(
        f"  - `[...]` 列表推导式 : 返回 `{list_type_name}` (已装满 {list_len:,} 条) | "
        f"读盘 {reader_list_init.lines_read:>7,} 行 | 耗时 {ms_list_init:>7.2f} ms | "
        f"峰值内存 {kb_list_init:>8.1f} KB ({kb_list_init / 1024:.2f} MB)"
    )
    print(
        f"  - `(...)` 生成器表达式: 返回 `{gen_type_name}` (一行未跑!) | "
        f"读盘 {reader_gen_init.lines_read:>7,} 行 | 耗时 {ms_gen_init:>7.3f} ms | "
        f"峰值内存 {kb_gen_init:>8.1f} KB"
    )
    print(f"    -> `(...)` 此时只是挂起的状态机对象: {gen_repr}")

    # ------------------------------------------------------------------
    # 实验 2：短路查找（找第 1 条 ERROR 立即停机，首条就在第 15 行！）
    # ------------------------------------------------------------------
    def _find_first_with_list() -> tuple[str, int]:
        with log_path.open("r", encoding="utf-8", errors="replace") as f:
            reader = CountingFileReader(f)
            first = list_fn(reader)[0]
            return first, reader.lines_read

    def _find_first_with_gen() -> tuple[str | None, int]:
        with log_path.open("r", encoding="utf-8", errors="replace") as f:
            reader = CountingFileReader(f)
            first = next(gen_fn(reader), None)
            return first, reader.lines_read

    (first_l, read_l), ms_first_l, kb_first_l = measure_perf(_find_first_with_list)
    (first_g, read_g), ms_first_g, kb_first_g = measure_perf(_find_first_with_gen)
    assert first_l == first_g

    speedup_first = ms_first_l / max(ms_first_g, 0.001)
    mem_ratio_first = kb_first_l / max(kb_first_g, 0.1)

    print(f"\n【实验 2】短路查找首条 [ERROR]（目标就在第 {FIRST_ERROR_LINE} 行，后面还有 {lines_count - FIRST_ERROR_LINE:,} 行）：")
    print("  对比动作：extract_list(f)[0]  vs  next(iter_gen(f), None)")
    print(
        f"  - `[...]` + `[0]`    : 读盘 {read_l:>7,} 行 (100.00% 全扫) | "
        f"耗时 {ms_first_l:>7.2f} ms | 峰值内存 {kb_first_l:>8.1f} KB ({kb_first_l / 1024:.2f} MB)"
    )
    print(
        f"  - `(...)` + `next()` : 读盘 {read_g:>7,} 行 (读到第 {read_g} 行即停) | "
        f"耗时 {ms_first_g:>7.3f} ms | 峰值内存 {kb_first_g:>8.1f} KB"
    )
    print(
        f"    -> 💥 量级差距：`(...)` 速度约快 {speedup_first:,.0f} 倍，"
        f"内存省 {mem_ratio_first:,.0f} 倍，少读 {read_l - read_g:,} 行磁盘数据！"
    )

    # 附加：取前 5 条给大模型做预览（[:5] vs islice(..., 5)）
    def _top5_list() -> tuple[list[str], int]:
        with log_path.open("r", encoding="utf-8", errors="replace") as f:
            reader = CountingFileReader(f)
            return list_fn(reader)[:5], reader.lines_read

    def _top5_gen() -> tuple[list[str], int]:
        with log_path.open("r", encoding="utf-8", errors="replace") as f:
            reader = CountingFileReader(f)
            return list(islice(gen_fn(reader), 5)), reader.lines_read

    (top5_l, read_top5_l), ms_top5_l, _ = measure_perf(_top5_list)
    (top5_g, read_top5_g), ms_top5_g, _ = measure_perf(_top5_gen)
    assert top5_l == top5_g
    print(
        f"    -> 同理取前 5 条报错：`[...][:5]` 读了 {read_top5_l:,} 行 ({ms_top5_l:.1f} ms)，"
        f"`islice((...), 5)` 仅读 {read_top5_g} 行 ({ms_top5_g:.3f} ms)！"
    )

    # ------------------------------------------------------------------
    # 实验 3：全量扫描（不短路！必须扫完全部 50 万行，统计所有报错总字符数）
    # ------------------------------------------------------------------
    def _full_scan_list() -> tuple[int, int]:
        with log_path.open("r", encoding="utf-8", errors="replace") as f:
            reader = CountingFileReader(f)
            errs = list_fn(reader)
            total_chars = sum(len(s) for s in errs)
            return total_chars, reader.lines_read

    def _full_scan_gen() -> tuple[int, int]:
        with log_path.open("r", encoding="utf-8", errors="replace") as f:
            reader = CountingFileReader(f)
            gen = gen_fn(reader)
            total_chars = sum(len(s) for s in gen)
            return total_chars, reader.lines_read

    (chars_l, full_read_l), ms_full_l, kb_full_l = measure_perf(_full_scan_list)
    (chars_g, full_read_g), ms_full_g, kb_full_g = measure_perf(_full_scan_gen)
    assert chars_l == chars_g

    mem_ratio_full = kb_full_l / max(kb_full_g, 0.1)

    print(f"\n【实验 3】全量流式统计（不提前退出！两边都必须读完 {lines_count:,} 行、统计全部 {expected_errors:,} 条报错总字符数）：")
    print("  破除误区：即便必须把文件从头扫到尾，`[]` 与 `()` 的内存峰值也是 O(M) vs O(1) 的天壤之别！")
    print(
        f"  - `[...]` 先全囤进内存再算 : 读盘 {full_read_l:>7,} 行 | "
        f"耗时 {ms_full_l:>7.2f} ms | 峰值内存 {kb_full_l:>8.1f} KB ({kb_full_l / 1024:.2f} MB) [O(M) 随命中数暴涨]"
    )
    print(
        f"  - `(...)` 流式即产即销回收 : 读盘 {full_read_g:>7,} 行 | "
        f"耗时 {ms_full_g:>7.2f} ms | 峰值内存 {kb_full_g:>8.1f} KB (始终恒定!) [O(1) 常数空间]"
    )
    print(
        f"    -> 💥 量级差距：同样扫完 {size_mb:.1f} MB 全文件，`(...)` 峰值内存比 `[...]` 省了约 {mem_ratio_full:,.0f} 倍！"
    )

    # ------------------------------------------------------------------
    # 实验 4：反向边界——为什么不能把所有 `[]` 都无脑换成 `()`？
    # ------------------------------------------------------------------
    print("\n【实验 4】能力边界反转——`[...]` 拥有而 `(...)` 缺失的容器能力（单向游标耗尽陷阱）：")
    with log_path.open("r", encoding="utf-8", errors="replace") as f:
        sample_lines_100 = list(islice(f, 100))
    sample_list = list_fn(sample_lines_100)
    sample_gen = gen_fn(sample_lines_100)

    try:
        len(sample_gen)  # type: ignore[arg-type]
        gen_len_msg = "支持"
    except TypeError as exc:
        gen_len_msg = f"❌ TypeError: {exc}"

    try:
        _ = sample_gen[0]  # type: ignore[index]
        gen_idx_msg = "支持"
    except TypeError as exc:
        gen_idx_msg = f"❌ TypeError: {exc}"

    list_pass1 = sum(1 for _ in sample_list)
    list_pass2 = sum(1 for _ in sample_list)
    gen_pass1 = sum(1 for _ in sample_gen)
    gen_pass2 = sum(1 for _ in sample_gen)

    print(f"  1. 求总数 `len(res)`     : `[...]` -> {len(sample_list)} 条 (O(1)) | `(...)` -> {gen_len_msg}")
    print(f"  2. 下标访问 `res[-1]`    : `[...]` -> 成功取末条   | `(...)` -> {gen_idx_msg}")
    print(
        f"  3. 连续遍历 2 次同一对象 : `[...]` -> 第 1 次 {list_pass1} 条，第 2 次 {list_pass2} 条（数据驻留容器内）\n"
        f"                             `(...)` -> 第 1 次 {gen_pass1} 条，第 2 次 {gen_pass2} 条 ⚠️（单向游标耗尽，静默变空！）"
    )

    # ------------------------------------------------------------------
    # 实验 5：性能短板反转——多次条件搜索与单元素栈帧切换开销（`()` 省内存付出的代价）
    # ------------------------------------------------------------------
    search_targets = [
        "win32_err=5",
        "chunk_id=250000",
        "chunk_id=499995",
        "ERR_NOT_EXIST_1",
        "ERR_NOT_EXIST_2",
    ]

    def _multi_search_cached_list() -> tuple[list[bool], int]:
        # `[...]` 只需 1 次读盘提取出 ERROR 子集驻留内存，后续 5 次搜索仅扫内存子集 O(K*M)
        with log_path.open("r", encoding="utf-8", errors="replace") as f:
            reader = CountingFileReader(f)
            cached_errs = list_fn(reader)
        hits = [any(kw in e for e in cached_errs) for kw in search_targets]
        return hits, reader.lines_read

    def _multi_search_rescan_gen() -> tuple[list[bool], int]:
        # `(...)` 不驻留数据：每搜 1 个关键词都必须重新打开/重扫源日志 O(K*N)
        total_read = 0
        hits: list[bool] = []
        for kw in search_targets:
            with log_path.open("r", encoding="utf-8", errors="replace") as f:
                reader = CountingFileReader(f)
                hits.append(any(kw in e for e in gen_fn(reader)))
                total_read += reader.lines_read
        return hits, total_read

    (hits_l, m_read_l), ms_multi_l, _ = measure_perf(_multi_search_cached_list)
    (hits_g, m_read_g), ms_multi_g, _ = measure_perf(_multi_search_rescan_gen)
    assert hits_l == hits_g

    print(f"\n【实验 5】性能短板反转——连续搜索 {len(search_targets)} 个不同故障关键词（`()` 为零驻留付出的重扫代价）：")
    print(
        f"  - `[...]` 物化一次 + 内存复搜 {len(search_targets)} 次 : 累计读盘 {m_read_l:>9,} 行 | 总耗时 {ms_multi_l:>7.2f} ms"
    )
    print(
        f"  - `(...)` 零驻留被迫重建重扫 {len(search_targets)} 次 : 累计读盘 {m_read_g:>9,} 行 | 总耗时 {ms_multi_g:>7.2f} ms"
    )
    print(
        f"    -> ⚠️ 代价揭晓：多轮搜索下 `(...)` 反而比 `[...]` 慢约 {ms_multi_g / max(ms_multi_l, 0.01):.1f} 倍（多读 {m_read_g - m_read_l:,} 行磁盘数据）！"
    )
    print("=" * 80)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Day 01 大日志基准对比：`[...]` 列表推导式 vs `(...)` 生成器表达式"
    )
    parser.add_argument(
        "--lines",
        type=int,
        default=DEFAULT_TOTAL_LINES,
        help=f"生成的测试日志总行数（默认 {DEFAULT_TOTAL_LINES:,} 行，可传 1000000 测试百万行）",
    )
    parser.add_argument(
        "--regen",
        action="store_true",
        help="强制重新生成磁盘日志文件",
    )
    args = parser.parse_args()
    run_large_log_benchmark(total_lines=args.lines, force_regen=args.regen)
