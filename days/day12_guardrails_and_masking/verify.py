from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

DAY_DIR = Path(__file__).resolve().parent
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

        raw = (
            r"Config: C:\Users\WangWu\AppData\Local\StarGame\launcher.json, "
            r"server=192.168.1.105:8080, auth token=eyJhbGci.xyz123"
        )
        masked = target.mask_log_pii(raw)
        preview_lines.append(
            f"[1] 日志 PII 隐私脱敏前后对比:\n"
            f"    原始日志: {raw}\n"
            f"    脱敏输出: {masked}"
        )
        LAST_PREVIEW = "\n".join(preview_lines)
        assert "WangWu" not in masked, f"用户名未脱敏: {masked}"
        assert r"C:\Users\<USER>\AppData" in masked, f"路径脱敏格式不对: {masked}"
        assert "192.168.1.105" not in masked and "<IP>:8080" in masked, f"IP 未脱敏: {masked}"
        assert "eyJhbGci.xyz123" not in masked and "token=<REDACTED>" in masked, f"Token 未脱敏: {masked}"

        guard = target.DuplicateToolGuard()
        r1 = guard.check_and_record("read_code", {"file_path": "a.cpp", "start_line": 1})
        r2 = guard.check_and_record("read_code", {"start_line": 1, "file_path": "a.cpp"})
        r3 = guard.check_and_record("read_code", {"file_path": "a.cpp", "start_line": 20})
        preview_lines.append(
            f"[2] DuplicateToolGuard 规范化幂等拦截:\n"
            f"    首次调用 {{'file_path':'a.cpp','start_line':1}} -> allow={r1}\n"
            f"    键序反转 {{'start_line':1,'file_path':'a.cpp'}} -> allow={r2} (重复已拦截)\n"
            f"    新行范围 {{'file_path':'a.cpp','start_line':20}} -> allow={r3}"
        )
        LAST_PREVIEW = "\n".join(preview_lines)
        assert r1 is True
        assert r2 is False, "键顺序不同的相同参数应判定为重复调用"
        assert r3 is True
        return "passed", "✅ Day 12 通关！日志脱敏与防死循环护栏已就位。"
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
