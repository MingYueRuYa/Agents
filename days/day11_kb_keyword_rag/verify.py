from __future__ import annotations

import argparse
import importlib.util
import json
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
    preview_lines: list[str] = ["[1] 历史故障知识库 (known_issues.json) 检索实测:"]
    LAST_PREVIEW = ""
    try:
        target = _load_target(use_solution)
        kb_path = PROJECT_ROOT / "knowledge_base" / "known_issues.json"
        entries = json.loads(kb_path.read_text(encoding="utf-8"))

        checks = [
            ("CreateProcessW win32_err=5", "KB-001"),
            ("D3D11CreateDevice 0x887A0004", "KB-004"),
            ("AntiCheat WaitForSingleObject INFINITE", "KB-003"),
        ]
        for query, expected_id in checks:
            hits = target.retrieve_kb(query, entries, top_k=2)
            hit_desc = [f"{h.get('id')}: {h.get('title')}" for h in hits]
            preview_lines.append(f"    查询 {query!r} -> Top 命中: {hit_desc}")
            LAST_PREVIEW = "\n".join(preview_lines)
            assert hits, f"查询 '{query}' 不应返回空"
            assert hits[0]["id"] == expected_id, (
                f"查询 '{query}' 期望第一命中 {expected_id}，实际得到 {hits[0]['id']}"
            )

        empty_hits = target.retrieve_kb("xyz_unrelated_query_999", entries)
        preview_lines.append(f"[2] 无关查询零分过滤测试: 'xyz_unrelated_query_999' -> {empty_hits}")
        LAST_PREVIEW = "\n".join(preview_lines)
        assert empty_hits == []
        return "passed", "✅ Day 11 通关！知识库检索引擎已能精准召回关联故障经验。"
    except NotImplementedError as exc:
        LAST_PREVIEW = ""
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
