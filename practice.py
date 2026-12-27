from __future__ import annotations

import argparse
import importlib.util
import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
DAYS_ROOT = PROJECT_ROOT / "days"
DAY_DIR_RE = re.compile(r"^day(\d{2})_")


def _configure_stdio() -> None:
    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        if stream and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def discover_day_dirs() -> list[tuple[int, Path]]:
    if not DAYS_ROOT.is_dir():
        return []
    found: list[tuple[int, Path]] = []
    for entry in sorted(DAYS_ROOT.iterdir()):
        if not entry.is_dir():
            continue
        match = DAY_DIR_RE.match(entry.name)
        if match and (entry / "verify.py").is_file():
            found.append((int(match.group(1)), entry))
    found.sort(key=lambda item: item[0])
    return found


def read_day_title(day_dir: Path) -> str:
    readme = day_dir / "README.md"
    if not readme.is_file():
        return day_dir.name
    for line in readme.read_text(encoding="utf-8", errors="replace").splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            return stripped.lstrip("#").strip()
    return day_dir.name


def load_verify_module(day_dir: Path):
    verify_path = day_dir / "verify.py"
    module_name = f"daily_verify_{day_dir.name}"
    spec = importlib.util.spec_from_file_location(module_name, verify_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载验证脚本: {verify_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def run_day(day_num: int, day_dir: Path, use_solution: bool) -> tuple[str, str, str]:
    module = load_verify_module(day_dir)
    status, message = module.run_verification(use_solution=use_solution)
    preview = str(getattr(module, "LAST_PREVIEW", "") or "").strip()
    return status, message, preview


def resolve_target(target: str, days: list[tuple[int, Path]]) -> list[tuple[int, Path]]:
    normalized = target.strip().lower()
    if normalized == "all":
        return days

    num_match = re.fullmatch(r"(?:day)?0*(\d+)", normalized)
    if num_match:
        want = int(num_match.group(1))
        matched = [item for item in days if item[0] == want]
        if matched:
            return matched

    exact = [item for item in days if item[1].name.lower() == normalized]
    if exact:
        return exact

    raise ValueError(
        f"未找到匹配的练习 '{target}'。请运行 `python practice.py list` 查看所有可用关卡。"
    )


def format_status_badge(status: str) -> str:
    if status == "passed":
        return "✅ 已通关"
    if status == "todo":
        return "⏳ 待完成"
    return "❌ 未通过"


def cmd_list(days: list[tuple[int, Path]], use_solution: bool) -> int:
    if not days:
        print("当前 days/ 目录下没有练习任务。")
        return 1

    mode_note = " (参考答案校验)" if use_solution else ""
    print(f"=== 每日 1 小时 AI 大模型应用开发闯关进度{mode_note} ===\n")
    passed_count = 0

    for day_num, day_dir in days:
        status, _, _ = run_day(day_num, day_dir, use_solution=use_solution)
        if status == "passed":
            passed_count += 1
        title = read_day_title(day_dir)
        badge = format_status_badge(status)
        print(f"Day {day_num:02d} | {badge} | {day_dir.name:<30} | {title}")

    print(f"\n总进度: {passed_count}/{len(days)} 已通关")
    print("提示: 运行 `python practice.py day1` 验收第 1 天练习；加 `--solution` 可运行参考答案。")
    return 0


def cmd_check(
    targets: list[tuple[int, Path]],
    use_solution: bool,
    is_batch: bool,
    verbose: bool = False,
) -> int:
    passed_count = 0
    for day_num, day_dir in targets:
        title = read_day_title(day_dir)
        status, message, preview = run_day(day_num, day_dir, use_solution=use_solution)
        if status == "passed":
            passed_count += 1

        badge = format_status_badge(status)
        if is_batch and not verbose:
            print(f"Day {day_num:02d} | {badge} | {title} -> {message}")
        else:
            print(f"=== Day {day_num:02d}: {title} ===")
            print(f"状态: {badge}")
            print(f"说明文档: {day_dir / 'README.md'}")
            print(f"练习代码: {day_dir / 'exercise.py'}")
            if use_solution:
                print(f"参考答案: {day_dir / 'solution.py'}")
            if preview:
                print("\n--- 实际运行输出效果 ---")
                print(preview)
                print("------------------------")
            print(f"校验结果: {message}")
            if status == "todo":
                print("\n下一步: 打开上面的 README.md 和 exercise.py 完成 TODO 后再次运行本命令。")
            elif status == "failed":
                print("\n提示: 可对比 solution.py 排查边界条件，或根据报错修改 exercise.py。")
            if is_batch:
                print()

    if is_batch:
        print(f"\n汇总: {passed_count}/{len(targets)} 已通关")
    return 0 if passed_count == len(targets) else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="每日 1 小时分段闯关练习运行器 (day01 ~ day14)"
    )
    parser.add_argument(
        "target",
        nargs="?",
        default="list",
        help="要执行的目标: list (默认)、day1 / 1、all",
    )
    parser.add_argument(
        "--solution",
        action="store_true",
        help="使用 solution.py（参考答案）运行验收",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="在批量运行 (all) 时也打印每一关的实际输出效果",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    args = build_parser().parse_args(argv)
    days = discover_day_dirs()

    if args.target.strip().lower() == "list":
        return cmd_list(days, use_solution=args.solution)

    try:
        selected = resolve_target(args.target, days)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    is_batch = args.target.strip().lower() == "all" or len(selected) > 1
    return cmd_check(
        selected, use_solution=args.solution, is_batch=is_batch, verbose=args.verbose
    )


if __name__ == "__main__":
    raise SystemExit(main())
