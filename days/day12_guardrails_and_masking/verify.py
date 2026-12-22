from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

DAY_DIR = Path(__file__).resolve().parent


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
    try:
        target = _load_target(use_solution)

        raw = (
            r"Config: C:\Users\WangWu\AppData\Local\StarGame\launcher.json, "
            r"server=192.168.1.105:8080, auth token=eyJhbGci.xyz123"
        )
        masked = target.mask_log_pii(raw)
        assert "WangWu" not in masked, f"用户名未脱敏: {masked}"
        assert r"C:\Users\<USER>\AppData" in masked, f"路径脱敏格式不对: {masked}"
        assert "192.168.1.105" not in masked and "<IP>:8080" in masked, f"IP 未脱敏: {masked}"
        assert "eyJhbGci.xyz123" not in masked and "token=<REDACTED>" in masked, f"Token 未脱敏: {masked}"

        guard = target.DuplicateToolGuard()
        assert guard.check_and_record("read_code", {"file_path": "a.cpp", "start_line": 1}) is True
        assert guard.check_and_record("read_code", {"start_line": 1, "file_path": "a.cpp"}) is False, (
            "键顺序不同的相同参数应判定为重复调用"
        )
        assert guard.check_and_record("read_code", {"file_path": "a.cpp", "start_line": 20}) is True
        return "passed", "✅ Day 12 通关！日志脱敏与防死循环护栏已就位。"
    except NotImplementedError as exc:
        return "todo", f"⏳ 尚未完成：{exc}"
    except AssertionError as exc:
        return "failed", f"❌ 验收未通过：{exc}"
    except Exception as exc:
        return "failed", f"❌ 运行出错 ({type(exc).__name__})：{exc}"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--solution", action="store_true")
    args = parser.parse_args()
    status, msg = run_verification(use_solution=args.solution)
    print(msg)
    raise SystemExit(0 if status == "passed" else (2 if status == "todo" else 1))
