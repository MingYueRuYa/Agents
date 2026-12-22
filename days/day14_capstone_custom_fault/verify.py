from __future__ import annotations

import argparse
import importlib.util
import sys
import tempfile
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
        log_content = target.build_missing_dll_log()
        assert "vcruntime140.dll" in log_content and "err_code=3001" in log_content

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_log = Path(tmpdir) / "case5_missing_dll.log"
            report = target.diagnose_custom_log(log_content, tmp_log)

        cited_files = [ev.source_file for ev in report.evidence_chain]
        assert "src/patch_verifier.cpp" in cited_files, (
            f"Agent 应自动定位到 src/patch_verifier.cpp，实际定位: {cited_files}"
        )
        assert "KB-005" in report.matched_kb_ids, (
            f"应命中 KB-005 (VC++ 运行库缺失)，实际命中: {report.matched_kb_ids}"
        )
        return "passed", "✅ Day 14 毕业通关！DiagnosisAgent 无需改源码即成功破案第 5 号新故障！"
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
