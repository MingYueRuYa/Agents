# Day 13：AI 应用的单元测试 —— 自动化评测器（Automated Evaluation, Eval）

> **60m 节奏**：15m 原理 → 35m [exercise.py](file:///d:/Antigravity/Agent/days/day13_automated_eval/exercise.py) → 10m 验收 ｜ **阅读**：OpenAI《A Practical Guide to Building Agents》后半（人工接管、失败处理与验证闭环）

**目标**：实现 [eval/run_eval.py](file:///d:/Antigravity/Agent/eval/run_eval.py) 同款多维正交评测器——量化改 Prompt / 换模型后的真实回归率（Regression Rate），告别凭感觉调参。

---

## 一、C++ 类比与 ⚠️ 类比缺陷

| 维度 | C++ 单元测试（GoogleTest `EXPECT_EQ`） | AI 应用评测（Eval） |
| :--- | :--- | :--- |
| 被测对象 | 确定性函数（`crc32(buf) == 0x1234`） | 非确定性系统（措辞微调但结论等价） |
| 断言方式 | 精确等值断言 | **多维正交不变量（Orthogonal Invariants）断言** |

```python
matched = sum(1 for kw in expected_kws if kw.lower() in answer_lower)
keyword_recall = matched / len(expected_kws) if expected_kws else 1.0
passed = bool(hit_file and hit_category and keyword_recall == 1.0)
```

| 类比缺陷（Limitation） | 真实 Eval 行为 |
| :--- | :--- |
| 单测 100% 绿 ≈ 几乎无 Bug | 小规模黄金集（Golden Dataset）4/4 通过**不代表线上无盲区**，需持续把线上坏案例（Failure Cases）沉淀进回归集 |
| 单测跑 1 次即定论 | 真实 LLM 采样有抖动，核心指标常需跑多次看 **`pass@k` / 平均分** |

---

## 二、工程概念靶图（Concept Target Diagram）：是否为 `多维正交自动化评测（Automated Multi-Dimensional Eval） (A)`

- **上层规则**：`万物` → 脱离主观抽看，在**黄金基准集（Golden Dataset）上自动可复现运行**，并检验**核心证据锚点、分类与要素召回等正交不变量（非逐字全等）** = `A`；否则 = `非 A`。
- **下层正负例**：
  - 正例 1：自动检查 `hit_file`（引用 `src/game_launcher.cpp`）+ `hit_category` + `keyword_recall`（`WaitForSingleObject`/`INFINITE`/`AntiCheat`），汇总 `4/4 (100.0%)` → 自动可复现+不变量断言 → `A`
  - 正例 2：确定性 `hit_file` 校验 + **大模型裁判（LLM-as-a-Judge）**在 50 条回归集上对比新旧 Prompt 得分 → 可复现+语义鲁棒 → `A`
  - 反例 1：改完 Prompt 只肉眼看 1 条 `case3` 觉得“挺像对的” → 无全集、无量化 → `非 A`（Vibe Check）
  - 反例 2：照搬单测写 `assert llm_output == golden_text` → 换句同义表述即误判失败 → `非 A`（僵化字面断言）

**相似概念解释**：
- **凭感觉肉眼抽检（Vibe Check）**：手工跑一两条案例凭主观印象评估，极易“修好 Case 1、改崩 Case 3”（静默回归 Silent Regression）。
- **逐字全等断言（Exact String Match）**：要求自然语言输出一字不差，对非确定性 LLM 几乎必然失真。
- **召回率（Recall） vs 准确率/精确率（Precision）**：Eval 中 `keyword_recall` 衡量“标准答案必含的关键要素被提到了几成”；精确率则关注“模型说的内容里有多大比例是对的（没瞎编废话）”。
- **回归测试（Regression Testing）**：每次改 Prompt/工具/模型后重跑历史全部案例，确保老能力没退化。
- **大模型裁判（LLM-as-a-Judge）**：用更强模型按评分量表（Rubric）辅助评价语义连贯性/正确性，适合无法写正则的开放维度（但确定性证据锚点如 `hit_file` 仍须用硬代码校验！）。

<details><summary>自测：模型回答写得行云流水且猜对了分类（`hit_category=True`），但编造了假文件名 `src/security_guard.cpp`（`hit_file=False`），`evaluate_prediction` 判 `passed=False`。这体现了 `A` 的什么优势？</summary>

正交多维校验+一票否决（幻觉文件名直接拦截），不因文笔流畅而放行错误证据。

</details>

---

## 三、动手任务（`exercise.py`，35m）

1. `evaluate_prediction(pred, golden) -> dict`：
   - `hit_file`：`golden["expected_source_file"] in (pred.get("cited_files") or [])`
   - `hit_category`：`golden["expected_category"] == pred.get("category", "")`
   - `keyword_recall`：**大小写不敏感**子串命中比例（`expected_kws` 为空则返回 `1.0`）。
   - `passed`：`bool(hit_file and hit_category and keyword_recall == 1.0)`
2. `summarize_benchmark(case_results) -> float`：空列表返 `0.0`（防除零），否则返回 `passed` 占比。
- **边界坑**：`verify.py` 会把 `"AntiCheat"` 写成小写 `"anticheat"` 测试大小写不敏感。

---

## 四、验收与笔记（10m）

```powershell
python practice.py day13            # 验收 exercise.py
python practice.py day13 --solution # 对照参考答案
```

**3 行笔记**：① 告别 Vibe Check 和逐字断言，用黄金集+正交不变量 Eval；② 证据锚点硬校验可一票否决幻觉；③ 明天第 14 天毕业实战破案第 5 号新故障！
