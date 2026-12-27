from __future__ import annotations

import argparse
import importlib.util
import sys
import tempfile
import types
from pathlib import Path

DAY_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = DAY_DIR.parent.parent
LAST_PREVIEW = ""


def _load_module_by_path(mod_name: str, file_path: Path):
    spec = importlib.util.spec_from_file_location(mod_name, file_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载模块: {file_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = module
    spec.loader.exec_module(module)
    return module


def _load_target(use_solution: bool):
    file_path = DAY_DIR / ("solution.py" if use_solution else "exercise.py")
    mod_name = f"{DAY_DIR.name}_{'solution' if use_solution else 'exercise'}"
    return _load_module_by_path(mod_name, file_path)


def _load_benchmark():
    return _load_module_by_path(f"{DAY_DIR.name}_benchmark", DAY_DIR / "benchmark_large_log.py")


def run_verification(use_solution: bool = False) -> tuple[str, str]:
    global LAST_PREVIEW
    preview_lines: list[str] = []
    LAST_PREVIEW = ""
    try:
        target = _load_target(use_solution)
        bench = _load_benchmark()
        log_path = PROJECT_ROOT / "sample_logs" / "case1_access_denied.log"

        # 演示完整链路：从磁盘读入小样本 -> 传递给统计与列表函数做精确功能校验
        with log_path.open("r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
        preview_lines.append(
            f"[功能校验输入] '{log_path.name}' ({len(lines)} 行小样本，仅作正确性断言)"
        )

        counts = target.count_log_levels(lines)
        preview_lines.append(f"[1] count_log_levels(lines) 统计输出: {counts}")
        LAST_PREVIEW = "\n".join(preview_lines)
        assert isinstance(counts, dict), "count_log_levels 必须返回 dict"
        assert counts == {"INFO": 24, "WARN": 26, "ERROR": 2}, (
            f"期望统计结果 {{'INFO': 24, 'WARN': 26, 'ERROR': 2}}，实际得到 {counts}"
        )

        errors = target.extract_error_messages(lines)
        preview_lines.append(f"[2] extract_error_messages(lines) [List] 提取到 {len(errors)} 条:")
        for idx, err_line in enumerate(errors, 1):
            preview_lines.append(f"    {idx}. {err_line}")
        LAST_PREVIEW = "\n".join(preview_lines)
        assert len(errors) == 2, f"期望提取 2 条 ERROR，实际得到 {len(errors)} 条"
        assert "win32_err=5" in errors[0], f"第一条 ERROR 应包含 win32_err=5: {errors[0]}"
        assert "exit_code=109" in errors[1], f"第二条 ERROR 应包含 exit_code=109: {errors[1]}"

        empty_counts = target.count_log_levels(["", "   "])
        assert empty_counts == {"INFO": 0, "WARN": 0, "ERROR": 0}, "空行应被跳过"

        gen = target.iter_error_messages(lines)
        assert isinstance(gen, types.GeneratorType), (
            "iter_error_messages 必须返回生成器对象 (用圆括号 `(...)` 而非 `[...]`)"
        )
        first_pass = list(gen)
        second_pass = list(gen)
        assert first_pass == errors and second_pass == []

        # === 核心体感实验：500,000 行（~57.4 MB）真实磁盘大日志上的 `[...]` vs `(...)` 四维实测 ===
        large_log, total_lines, size_mb = bench.ensure_large_log_file()
        expected_errors = 1 + (total_lines - bench.FIRST_ERROR_LINE) // 5

        def _eager_first_and_full():
            with large_log.open("r", encoding="utf-8", errors="replace") as f:
                reader = bench.CountingFileReader(f)
                all_errs = target.extract_error_messages(reader)
                total_chars = sum(len(s) for s in all_errs)
                return all_errs[0], len(all_errs), total_chars, reader.lines_read

        def _lazy_first():
            with large_log.open("r", encoding="utf-8", errors="replace") as f:
                reader = bench.CountingFileReader(f)
                first = next(target.iter_error_messages(reader), None)
                return first, reader.lines_read

        def _lazy_full_scan():
            with large_log.open("r", encoding="utf-8", errors="replace") as f:
                reader = bench.CountingFileReader(f)
                total_chars = sum(len(s) for s in target.iter_error_messages(reader))
                return total_chars, reader.lines_read

        (eager_first, eager_cnt, eager_chars, eager_read), eager_ms, eager_kb = bench.measure_perf(
            _eager_first_and_full
        )
        (lazy_first, lazy_read), lazy_first_ms, lazy_first_kb = bench.measure_perf(_lazy_first)
        (lazy_chars, lazy_full_read), lazy_full_ms, lazy_full_kb = bench.measure_perf(
            _lazy_full_scan
        )

        assert eager_first == lazy_first and "win32_err=5" in eager_first
        assert eager_cnt == expected_errors and eager_chars == lazy_chars
        assert eager_read == total_lines and lazy_read == bench.FIRST_ERROR_LINE

        speedup = eager_ms / max(lazy_first_ms, 0.001)
        mem_ratio = eager_kb / max(lazy_full_kb, 0.1)

        preview_lines.append(
            f"[3] 真实大日志物理对比：`{large_log.name}` ({total_lines:,} 行 / {size_mb:.1f} MB，含 {expected_errors:,} 条 ERROR，首条在第 {bench.FIRST_ERROR_LINE} 行):\n"
            f"    - 场景 A（找首条 ERROR 即停）:\n"
            f"        `[...]` 列表推导式 : 读盘 {eager_read:>7,} 行 | 耗时 {eager_ms:>7.2f} ms | 峰值内存 {eager_kb:>8.1f} KB ({eager_kb / 1024:.2f} MB)\n"
            f"        `(...)` 生成器+next: 读盘 {lazy_read:>7,} 行 | 耗时 {lazy_first_ms:>7.3f} ms | 峰值内存 {lazy_first_kb:>8.1f} KB\n"
            f"        => 短路差距：`(...)` 快约 {speedup:,.0f} 倍，少读 {eager_read - lazy_read:,} 行磁盘日志！\n"
            f"    - 场景 B（全量扫完 {total_lines:,} 行，统计全部 {expected_errors:,} 条报错总字符数）:\n"
            f"        `[...]` 先囤满内存 : 读盘 {eager_read:>7,} 行 | 峰值内存 {eager_kb:>8.1f} KB ({eager_kb / 1024:.2f} MB) [O(M) 线性膨胀]\n"
            f"        `(...)` 流式即产即销: 读盘 {lazy_full_read:>7,} 行 | 峰值内存 {lazy_full_kb:>8.1f} KB (耗时 {lazy_full_ms:.1f} ms) [O(1) 常数空间]\n"
            f"        => 内存差距：同样扫完全文件，`(...)` 峰值内存省约 {mem_ratio:,.0f} 倍！\n"
            f"    - 场景 C（容器能力与二次遍历反转）:\n"
            f"        `[...]` 支持 `len()` / `[0]` 且第 2 次遍历仍有 {len(errors)} 条 | `(...)` 无 `len()`/`[0]` 且第 2 次遍历变为 {second_pass}"
        )
        LAST_PREVIEW = "\n".join(preview_lines)

        # === 真实磁盘文件流式读取 + 悬垂文件句柄陷阱演示 ===
        first_from_large_disk = target.find_first_error_in_file(large_log)
        assert first_from_large_disk == eager_first, (
            f"find_first_error_in_file 应返回大日志首条 ERROR: {eager_first}，实际得到: {first_from_large_disk}"
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            no_err_file = Path(tmpdir) / "clean.log"
            no_err_file.write_text("[INFO] all good\n[WARN] minor warn\n", encoding="utf-8")
            assert target.find_first_error_in_file(no_err_file) is None, "无 ERROR 文件应返回 None"

        dangling_err = ""
        try:
            with log_path.open("r", encoding="utf-8") as closed_f:
                dangling_gen = target.iter_error_messages(closed_f)
            next(dangling_gen)
        except ValueError as exc:
            dangling_err = f"{type(exc).__name__}: {exc}"

        preview_lines.append(
            f"[4] 真实大文件流串联 `find_first_error_in_file('{large_log.name}')`:\n"
            f"    -> 成功在 57MB 文件第 15 行短路命中: {first_from_large_disk}\n"
            f"    -> ⚠️ 悬垂句柄陷阱实测（退出 `with open` 后再 `next(gen)`）: 触发 `{dangling_err}`"
        )
        LAST_PREVIEW = "\n".join(preview_lines)

        return (
            "passed",
            f"✅ Day 01 通关！已在 {total_lines:,} 行 ({size_mb:.1f} MB) 真实磁盘大日志上验证 `[]` vs `()` 的量级差异。",
        )
    except NotImplementedError as exc:
        LAST_PREVIEW = "\n".join(preview_lines)
        return "todo", f"⏳ 尚未完成：{exc}"
    except AssertionError as exc:
        LAST_PREVIEW = "\n".join(preview_lines)
        return "failed", f"❌ 验收未通过：{exc}"
    except Exception as exc:
        LAST_PREVIEW = "\n".join(preview_lines)
        return "failed", f"❌ 运行出错 ({type(exc).__name__})：{exc}"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--solution", action="store_true")
    args = parser.parse_args()
    status, msg = run_verification(use_solution=args.solution)
    if LAST_PREVIEW:
        print("--- 实际运行输出效果 ---")
        print(LAST_PREVIEW)
        print("------------------------")
    print(msg)
    raise SystemExit(0 if status == "passed" else (2 if status == "todo" else 1))
