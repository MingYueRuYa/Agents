from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

DAY_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = DAY_DIR.parent.parent
LAST_PREVIEW = ""


def _load_target(use_solution: bool):
    file_path = DAY_DIR / ("solution.py" if use_solution else "exercise.py")
    mod_name = f"{DAY_DIR.name}_{'solution' if use_solution else 'exercise'}"
    spec = importlib.util.spec_from_file_location(mod_name, file_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载模块: {file_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = module
    spec.loader.exec_module(module)
    return module


def run_verification(use_solution: bool = False) -> tuple[str, str]:
    global LAST_PREVIEW
    preview_lines: list[str] = []
    LAST_PREVIEW = ""
    try:
        target = _load_target(use_solution)
        log_path = PROJECT_ROOT / "sample_logs" / "case1_access_denied.log"
        lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()

        # 1. 标准场景：剥离旧正常会话 PID:3102，锁定故障会话 PID:4812
        latest = target.slice_latest_launch(lines)
        preview_lines.append(
            f"[1] case1 状态机会话切分: 原始 {len(lines)} 行 -> 目标会话 {len(latest)} 行\n"
            f"    首行: {latest[0] if latest else '(空)'}\n"
            f"    末行: {latest[-1] if latest else '(空)'}"
        )
        LAST_PREVIEW = "\n".join(preview_lines)
        assert not any("PID:3102" in line for line in latest), "旧会话 PID:3102 应被切掉"
        assert latest and "PID:4812" in latest[0], "目标会话第一行应属于 PID:4812"

        # 2. 边界 1：故障后玩家重开 PID:5100 并正常完结 (CLOSED_CLEAN)，必须回溯保留异常会话 PID:4812
        restart_logs = lines + [
            "[2026-12-12 14:25:00.001] [PID:5100] [INFO] [Main] Launcher starting, version=2.4.1",
            "[2026-12-12 14:25:00.300] [PID:5100] [INFO] [Main] Launcher handoff finished cleanly",
        ]
        picked_after_restart = target.slice_latest_launch(restart_logs)
        preview_lines.append(
            f"[2] 故障后健康重开回溯测试 (追加 PID:5100 正常完结): "
            f"选中会话首行 -> {picked_after_restart[0] if picked_after_restart else '(空)'}"
        )
        LAST_PREVIEW = "\n".join(preview_lines)
        assert picked_after_restart and "PID:4812" in picked_after_restart[0], (
            "崩溃后即使有新会话正常完结 (handoff finished cleanly)，也应回溯选中异常会话 PID:4812"
        )
        assert not any("PID:5100" in line for line in picked_after_restart), (
            "已正常完结的后续重开会话 PID:5100 不应覆盖之前的故障会话"
        )

        # 3. 边界 2 & 3：并发多 PID 交错 + 正常结束标志后的退出期脏尾巴封口
        interleaved_logs = [
            "[16:00:01] [PID:3102] [INFO] [Main] Launcher starting, version=2.4.1",
            "[16:00:02] [PID:3102] [INFO] [Launcher] Waiting for AntiCheat IPC...",
            "[16:00:05] [PID:5100] [INFO] [Main] Launcher starting, version=2.4.1",
            "[16:00:06] [PID:3102] [WARN] [Launcher] IPC still waiting...",
            "[16:00:07] [PID:5100] [INFO] [Main] Launcher handoff finished cleanly",
            "[16:00:08] [PID:5100] [INFO] [Telemetry] Background flush thread exiting",
        ]
        hung_session = target.slice_latest_launch(interleaved_logs)
        preview_lines.append(f"[3] 多 PID 并发交错隔离结果 ({len(hung_session)} 行):")
        for ln in hung_session:
            preview_lines.append(f"    {ln}")
        LAST_PREVIEW = "\n".join(preview_lines)
        assert len(hung_session) == 3 and all("PID:3102" in ln for ln in hung_session), (
            f"并发交错时应按 PID 隔离并锁定未完结的卡死会话 PID:3102（共 3 行），实际: {hung_session}"
        )

        clean_with_tail = [
            "[15:00:01] [PID:6600] [INFO] [Main] Launcher starting, version=2.4.1",
            "[15:00:02] [PID:6600] [INFO] [Main] Launcher handoff finished cleanly",
            "[15:00:03] [PID:6600] [INFO] [Telemetry] Background flush thread exiting",
        ]
        sealed_clean = target.slice_latest_launch(clean_with_tail)
        preview_lines.append(
            f"[4] 结束标志封口测试 (剔除退出期 Telemetry 尾噪音): 保留 {len(sealed_clean)} 行, "
            f"末行 -> {sealed_clean[-1] if sealed_clean else '(空)'}"
        )
        LAST_PREVIEW = "\n".join(preview_lines)
        assert len(sealed_clean) == 2 and "handoff finished cleanly" in sealed_clean[-1], (
            f"正常结束标志后的非错误退出尾日志应被封口剔除，防止下游误判静默卡死，实际: {sealed_clean}"
        )

        # 4. 刷屏去重与无标记兜底
        collapsed = target.collapse_repeats(latest)
        preview_lines.append(f"[5] collapse_repeats 降噪后完整日志 ({len(latest)} 行 -> {len(collapsed)} 行):")
        for idx, ln in enumerate(collapsed, 1):
            preview_lines.append(f"    {idx:02d} | {ln}")
        LAST_PREVIEW = "\n".join(preview_lines)
        cdn_lines = [line for line in collapsed if "CDN mirror heartbeat timeout" in line]
        assert len(cdn_lines) == 1, f"25 行刷屏应折叠成 1 行，实际得到 {len(cdn_lines)} 行"
        assert "(x25)" in cdn_lines[0], f"折叠行应包含 (x25)，实际: {cdn_lines[0]}"

        fallback = target.slice_latest_launch(["no marker line"], marker="NOT_FOUND")
        assert fallback == ["no marker line"], "未找到启动标记时应保留原列表作为隐式 OPEN 会话"

        return "passed", "✅ Day 03 通关！状态机会话切分（含重开回溯/PID 隔离/结束封口）与刷屏折叠全部通过。"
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
