from __future__ import annotations


def evaluate_prediction(pred: dict, golden: dict) -> dict:
    """评测单条诊断预测结果，返回 hit_file, hit_category, keyword_recall, passed。"""
    # TODO:
    # 1. 判断 expected_source_file 是否在 pred.get("cited_files", [])
    # 2. 判断 expected_category 是否等于 pred.get("category", "")
    # 3. 统计 expected_keywords 在 pred.get("answer_text", "").lower() 中的召回比例
    # 4. passed = hit_file and hit_category and keyword_recall == 1.0
    raise NotImplementedError("请打开 exercise.py 完成今日练习")


def summarize_benchmark(case_results: list[dict]) -> float:
    """计算全部评测用例的通过率 (0.0 ~ 1.0)。"""
    # TODO: 空列表返回 0.0，否则返回 passed 为 True 的占比
    raise NotImplementedError("请打开 exercise.py 完成今日练习")
