from __future__ import annotations


def evaluate_prediction(pred: dict, golden: dict) -> dict:
    """评测单条诊断预测结果，返回 hit_file, hit_category, keyword_recall, passed。"""
    hit_file = golden["expected_source_file"] in (pred.get("cited_files") or [])
    hit_category = golden["expected_category"] == pred.get("category", "")

    expected_kws = [str(k) for k in (golden.get("expected_keywords") or [])]
    answer_lower = str(pred.get("answer_text", "")).lower()
    if not expected_kws:
        keyword_recall = 1.0
    else:
        matched = sum(1 for kw in expected_kws if kw.lower() in answer_lower)
        keyword_recall = matched / len(expected_kws)

    passed = bool(hit_file and hit_category and keyword_recall == 1.0)
    return {
        "hit_file": hit_file,
        "hit_category": hit_category,
        "keyword_recall": keyword_recall,
        "passed": passed,
    }


def summarize_benchmark(case_results: list[dict]) -> float:
    """计算全部评测用例的通过率 (0.0 ~ 1.0)。"""
    if not case_results:
        return 0.0
    passed_count = sum(1 for item in case_results if item.get("passed"))
    return passed_count / len(case_results)


if __name__ == "__main__":
    import json
    import sys
    from pathlib import Path

    project_root = Path(__file__).resolve().parent.parent.parent
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))
    from src.agent import DiagnosisAgent

    cases_file = project_root / "eval" / "cases.json"
    with cases_file.open("r", encoding="utf-8") as f:
        golden_cases = json.load(f)

    agent = DiagnosisAgent()
    results: list[dict] = []
    print(f"=== Day 13 端到端基准评测 (加载 {cases_file.name}, 共 {len(golden_cases)} 条用例) ===")
    for case in golden_cases:
        report, _ = agent.run(
            symptom=case["symptom"],
            log_path=project_root / case["log_path"],
            source_root=project_root / "sample_cpp_project",
            kb_path=project_root / "knowledge_base" / "known_issues.json",
            mock=True,
            verbose=False,
        )
        pred = {
            "cited_files": [ev.source_file for ev in report.evidence_chain],
            "category": report.category,
            "answer_text": f"{report.root_cause}\n" + "\n".join(ev.analysis for ev in report.evidence_chain),
        }
        score = evaluate_prediction(pred, case)
        results.append(score)
        print(f"  {case['id']} ({case['log_path']}) -> {score}")

    print(f"  汇总通过率: {summarize_benchmark(results):.1%}")
