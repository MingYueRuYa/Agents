# Day 13：AI 应用的单元测试 —— 编写自动化评测器（Eval）量化准确率

> **今日耗时预算**：60 分钟（15 分钟原理 + 35 分钟编码 + 10 分钟验收与思考）

---

## 一、 今日目标与系统位置

这是**区分“只会调 API 写玩具 Demo”与“专业 AI 应用工程师”的核心分水岭**！
在传统 C++ 开发中，改完一行核心算法你会跑一遍 GoogleTest；但在 AI 应用开发里，改了一句 System Prompt 或换了一个模型后，很多人只敢随便测 1 个例子觉得“看起来挺像对的”就上线了（俗称 Vibe Check），结果修好了 Case 1 却把 Case 3 改崩了。

今天你要写一个支持**正交多维打分与批量基准汇总结算**的自动化评测器（对应项目里的 [eval/run_eval.py](file:///d:/Antigravity/Agent/eval/run_eval.py)）。

---

## 二、 Windows C++ 开发者深度类比（含代码对照）

C++ 单元测试与 AI 应用 Eval 之间有一个本质差异：**输出不再是逐字节确定的**。

| 维度 | 传统 C++ 单元测试 (`EXPECT_EQ`) | AI 应用 Eval 评测器 |
| :--- | :--- | :--- |
| **被测对象性质** | 确定性函数（`crc32(buf) == 0x1234`） | 非确定性系统（每次措辞可能微调，但结论本质不变） |
| **错误做法** | 直接 `assert`（无法容忍同义改写） | `assert llm_text == golden_text`（换个句式就误判挂掉） |
| **正确做法** | 精确等值断言 | **多维正交不变量断言**：是否引用对的文件？分类是否一致？关键技术点是否全覆盖？ |

### C++17 vs Python 并列代码对照

```cpp
// C++ 思维：多维不变量检查代替整句字符串 == 比较
struct EvalScore {
    bool hit_file;
    bool hit_category;
    double keyword_recall;
    bool passed;
};
```

```python
# Python 写法：全量小写化匹配关键技术要素，计算召回率 + 汇总全集通过率
matched = sum(1 for kw in expected_kws if kw.lower() in answer_lower)
keyword_recall = matched / len(expected_kws) if expected_kws else 1.0
passed = bool(hit_file and hit_category and keyword_recall == 1.0)
```

---

## 三、 新概念精讲：《学习观》概念靶图

做 AI Eval 时，最容易掉进两个极端坑：要么退化成全靠感觉肉眼看的 **Vibe Check**，要么拿传统软件测试思维去写 **逐字全等字符串断言**。下面用概念靶图厘清「基于黄金基准集的多维正交 Eval」。

### 1. 上层：判别规则（共象层）

> **万物** ──【如果某套 AI 评测机制同时具备 **【脱离人工主观肉眼抽看而在黄金测试集上自动可复现运行，且通过检验核心证据锚点、归因分类与关键机制要素召回等正交不变量（而非逐字全文相等）来量化准确率】**，则归为 `多维正交自动化 Eval (A)`；如果不具备该共有属性，则归为 `非 A`】──> **是否为 多维正交自动化 Eval (A)**

### 2. 下层：正负例与具体推测（对象层）

- **正例 1**：针对 4 个标准故障 Case 构建 Golden Dataset，自动检查 `evidence_chain` 是否引用了 `src/game_launcher.cpp` (`hit_file`)、分类是否命中 `"同步阻塞或死锁"` (`hit_category`)、回答中是否包含 `"WaitForSingleObject"` / `"INFINITE"` / `"AntiCheat"` (`keyword_recall`)，并输出 `4/4 (100.0%)`
  ──【具体推测：因为完全自动化可复现，且针对非确定性自然语言分别校验了文件锚点、分类和核心技术点召回（允许模型用不同修辞表达同一根因），具备全部【共有属性】】──> **`A`**
- **正例 2**：将确定性的 `hit_file` 校验与大模型裁判（LLM-as-a-Judge）评分结合，在 50 条回归集上自动跑分输出新旧 Prompt 的对比准确率
  ──【具体推测：因为同样基于可复现数据集检验核心不变量与语义要素达成度，不要求逐字一致，具备全部【共有属性】】──> **`A`**
- **负例 1（易混淆边界 B：Vibe Check 凭感觉肉眼抽看）**：每次改完 Prompt 只手动运行 `case3_silent_hang.log` 看一眼输出“嗯，写得挺像那么回事”，既不跑另外 3 个 Case，也没有量化通过率数字
  ──【具体推测：因为全靠人工主观感觉抽查单个样本，无法量化全局回归风险也无法客观比较版本优劣，缺乏【黄金集自动可复现与量化打分】属性】──> **`非 A`（Vibe Check）**
- **负例 2（易混淆边界 C：逐字相等断言 `assert output == golden_answer`）**：照搬传统单元测试写法，要求大模型输出的完整诊断句子和参考答案一字不差
  ──【具体推测：因为大模型每次生成哪怕从“由于杀软拦截”微调为“可能被安全软件阻止”，意思完全正确也会被误判为 FAIL，完全无法用于评估非确定性 AI 系统，缺乏【对同义自然语言措辞鲁棒的不变量断言】属性】──> **`非 A`（僵化字面断言）**

```mermaid
flowchart LR
    W["万物 (各类 AI 系统效果验证方式)"] -->|"具备: 黄金集自动可复现 且 检验正交不变量(非逐字相等)"| Q["是否为 多维正交自动化 Eval (A)"]
    P1["正例1: 自动检验 hit_file + hit_category + keyword_recall 汇总通过率"] -->|"自动量化+不变量断言"| A["A: 多维正交自动化 Eval"]
    P2["正例2: 确定性证据锚点检查 + LLM裁判在50条集上跑分对比"] -->|"自动可复现+语义鲁棒"| A
    N1["负例1: 改完Prompt只肉眼跑1个案例觉得还行 (Vibe Check)"] -->|"主观抽看无量化基准"| NA["非 A: 主观抽查或僵化断言"]
    N2["负例2: 照搬单测 assert llm_output == golden_text 逐字相等"] -->|"换句式就误判失败"| NA
```

### 3. 易混淆概念边界关系总结

- **关系判定**：`多维正交自动化 Eval (A)` 与 `主观 Vibe Check (B)`、`逐字全等断言 (C)` 在工程方法论上属于**三元互斥关系**。只有 `A` 能让你像迭代 C++ 编译器或算法一样，靠着一组稳健的百分数指标迭代 Prompt、Chunk 策略和 Agent 工具。
- **判别分水岭对比表**：

| 验证方式 | 改 Prompt 后会漏测旧案例回归吗 | 允许模型用不同但等价的自然语言表达吗 | 能否输出版本对比量化分数 |
| :--- | :--- | :--- | :--- |
| **多维正交 Eval (`A`)** | ❌ 全集自动回归 | ✅ 只要核心文件与要素命中即通过 | ✅ 精准输出通过率 |
| **Vibe Check (`B`)** | ✅ 极易改好 A 改崩 B | ✅ 人工判断 | ❌ 无量化指标 |
| **逐字全等断言 (`C`)** | ❌ 自动运行 | ❌ 多一个逗号都算失败 | ⚠️ 失真（几乎全 0%） |

### 4. 未见现象验证（巩固闭环）

请先用上层判别规则判断以下 2 个新现象是否属于 `A`：
1. **新场景 1**：某模型针对 `case1` 写了一大段行云流水的“检查杀毒软件”中文建议（`hit_category=True`），但编造了一个根本不存在的证据文件 `src/security_guard.cpp`（`hit_file=False`），`evaluate_prediction` 自动判定 `passed=False` 拦下这个幻觉答案。
2. **新场景 2**：开发者只在报告输出时用肉眼大致扫了一眼“看起来挺长挺专业”，没建 Golden Dataset，直接宣布效果提升 30%。

<details>
<summary>💡 点击查看判别解析</summary>

1. **新场景 1 → `A`**：这正是“多维正交 Eval”的威力——哪怕回答行文流畅甚至大方向猜对了，只要证据链幻觉出了假文件名，`hit_file=False` 就会一票否决 `passed`，彻底杜绝带幻觉的模型上线。
2. **新场景 2 → `非 A`（Vibe Check）**：没有基准数据集也没有量化指标支撑的“感觉变好了”在工程评审和面试中都站不住脚。

</details>

---

## 四、 今日动手任务逐行拆解（`exercise.py` 实战指南）

打开 [exercise.py](file:///d:/Antigravity/Agent/days/day13_automated_eval/exercise.py)，实现两个函数：

1. **`evaluate_prediction(pred: dict, golden: dict) -> dict`**
   - `hit_file`: `golden["expected_source_file"] in (pred.get("cited_files") or [])`
   - `hit_category`: `golden["expected_category"] == pred.get("category", "")`
   - `keyword_recall`:
     - 取出 `expected_kws = [str(k) for k in (golden.get("expected_keywords") or [])]`。
     - 将预测文本转小写：`answer_lower = str(pred.get("answer_text", "")).lower()`。
     - 若 `not expected_kws`，`keyword_recall = 1.0`；否则 `matched = sum(1 for kw in expected_kws if kw.lower() in answer_lower)`，`keyword_recall = matched / len(expected_kws)`。
   - `passed`: `bool(hit_file and hit_category and keyword_recall == 1.0)`。
   - 返回字典 `{"hit_file": hit_file, "hit_category": hit_category, "keyword_recall": keyword_recall, "passed": passed}`。
2. **`summarize_benchmark(case_results: list[dict]) -> float`**
   - 空列表兜底：`if not case_results: return 0.0`（防止除零 `ZeroDivisionError`）。
   - 计算并返回 `sum(1 for item in case_results if item.get("passed")) / len(case_results)`。
- **验收边界陷阱提示**：
  - 注意关键词匹配必须大小写不敏感（`kw.lower() in answer_lower`），`verify.py` 专门把 `"AntiCheat"` 小写写成了 `"anticheat"` 来测试这一点！
  - 确保返回字典的 4 个键名拼写与类型完全一致。

---

## 五、 一键验收命令

```powershell
python practice.py day13
python practice.py day13 --solution
```
