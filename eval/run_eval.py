from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.agent import DiagnosisAgent  # noqa: E402


def _configure_stdio() -> None:
    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        if stream and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def evaluate_case(agent: DiagnosisAgent, case: dict, mock: bool) -> dict:
    log_path = PROJECT_ROOT / case["log_path"]
    source_root = PROJECT_ROOT / "sample_cpp_project"
    kb_path = PROJECT_ROOT / "knowledge_base" / "known_issues.json"

    report, trace = agent.run(
        symptom=case["symptom"],
        log_path=log_path,
        source_root=source_root,
        kb_path=kb_path,
        mock=mock,
        verbose=False,
    )

    cited_files = [ev.source_file for ev in report.evidence_chain]
    hit_source = case["expected_source_file"] in cited_files

    combined_text = "\n".join(
        [
            report.summary,
            report.root_cause,
            report.category,
            *[ev.log_excerpt for ev in report.evidence_chain],
            *[ev.analysis for ev in report.evidence_chain],
            *report.suggested_fixes,
        ]
    ).lower()

    matched_kw = [
        kw for kw in case["expected_keywords"] if kw.lower() in combined_text
    ]
    hit_keywords = len(matched_kw) == len(case["expected_keywords"])
    hit_category = case["expected_category"] in report.category
    hit_kb = case["expected_kb_id"] in report.matched_kb_ids

    passed = hit_source and hit_keywords and hit_category and hit_kb
    return {
        "id": case["id"],
        "passed": passed,
        "hit_source": hit_source,
        "hit_keywords": f"{len(matched_kw)}/{len(case['expected_keywords'])}",
        "hit_category": hit_category,
        "hit_kb": hit_kb,
        "steps": len(trace),
        "cited_files": cited_files,
    }


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = argparse.ArgumentParser(description="诊断 Agent 自动化评测脚本 (Eval)")
    parser.add_argument("--mock", action="store_true", help="使用离线确定性模式评测")
    parser.add_argument(
        "--cases",
        default=str(PROJECT_ROOT / "eval" / "cases.json"),
        help="评测集 JSON 路径",
    )
    args = parser.parse_args(argv)

    cases = json.loads(Path(args.cases).read_text(encoding="utf-8"))
    agent = DiagnosisAgent()

    results = [evaluate_case(agent, case, mock=args.mock) for case in cases]
    passed_count = sum(1 for r in results if r["passed"])
    total = len(results)

    print(f"=== 诊断 Agent Eval 结果 ({'MOCK' if args.mock else 'LIVE'}) ===")
    print(f"{'ID':<10} {'PASS':<6} {'SRC':<5} {'KW':<6} {'CAT':<5} {'KB':<5} {'STEPS':<5} CITED_FILES")
    print("-" * 78)
    for r in results:
        print(
            f"{r['id']:<10} "
            f"{'PASS' if r['passed'] else 'FAIL':<6} "
            f"{'Y' if r['hit_source'] else 'N':<5} "
            f"{r['hit_keywords']:<6} "
            f"{'Y' if r['hit_category'] else 'N':<5} "
            f"{'Y' if r['hit_kb'] else 'N':<5} "
            f"{r['steps']:<5} "
            f"{', '.join(r['cited_files'])}"
        )

    rate = (passed_count / total * 100.0) if total else 0.0
    print("-" * 78)
    print(f"总计通过: {passed_count}/{total} ({rate:.1f}%)")
    return 0 if passed_count == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
