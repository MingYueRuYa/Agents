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
