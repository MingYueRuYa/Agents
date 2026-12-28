# Day 13：AI 应用的单元测试 —— 自动化评测器（Automated Evaluation, Eval）

> **60m 节奏**：15m 原理 → 35m [exercise.py](file:///d:/Antigravity/Agent/days/day13_automated_eval/exercise.py) → 10m 验收 ｜ **阅读**：OpenAI《A Practical Guide to Building Agents》后半（验证闭环、轨迹评测与失败降级）👉 [渐构精读](file:///d:/Antigravity/Agent/days/day13_automated_eval/day13_图解大模型_渐构精读.md)

**目标**：掌握区分“API 调包侠”与“资深 AI 工程师”的分水岭——编写 [eval/run_eval.py](file:///d:/Antigravity/Agent/eval/run_eval.py) 同款多维正交评测器，建立**评估驱动开发（Evaluation-Driven Development, EDD）**闭环。
- **承接第 1 周 → 项目拼装位置**：把 `sample_logs/case1~4.log` 全部跑过一遍 **Day 01~12 拼出来的完整日志诊断管线**，再自动读取 **Day 08 结构化报告**里的 `cited_files` 和 `category`，硬核检验它到底有没有找对 `src/game_launcher.cpp` / `render_init.cpp` 等真实 C++ 故障文件！
- **今日原理 ↔ 代码绑定**：以后你改任何一天的日志折叠规则（Day 03）、源码限幅（Day 05）或诊断 Prompt（Day 07），只需跑一遍今天的 Eval 就能用百分数看清有没有把旧故障案例改崩。

---

## 一、大模型核心原理：评估驱动开发（EDD）与端到端 vs 轨迹评测（Trajectory Eval）

- **第一性原理（First Principles）**：
  - Prompt、模型版本、Chunk 大小或工具描述每改一处，都会在概率分布上引发全局连锁反应（修好 Case 1 往往悄悄改崩 Case 3，即**静默回归 Silent Regression**）→ **没有可自动重跑的量化基准集（Benchmark），一切优化都是在黑暗里盲调**。
  - Agent 比单轮问答多了一层中间动作链：因此除了测**端到端最终结果（End-to-End Outcome Eval）**，还必须测**中间工具轨迹（Trajectory / Step Eval）**——防止模型“没看源码瞎蒙猜对分类”或“绕了 9 步废话才查到本该 2 步命中的文件”。
- **C++ 类比**：End-to-End Eval ≈ **集成回归测试套件（CI Integration Test Suite）**；Trajectory Eval ≈ **调用栈断言（Mock `EXPECT_CALL`）+ 性能剖析器（Profiler 查步数与耗时）**。

| 类比缺陷（Limitation） | 真实 AI Eval 工程准则 |
| :--- | :--- |
| C++ 测试非绿即红（100% 确定性通过） | AI 系统是统计指标（如准确率从 `78% -> 92%`）；高随机配置下单个困难样本常需测多次看 **`pass@k` 或多次一致率（`pass^k`）** |
| 离线 20 条单测全绿即可高枕无忧 | 静态小黄金集易被开发者“针对性过拟合 Prompt”；线上必须持续收集真实失败 Trace 回流扩充评测集（**数据飞轮 Data Flywheel**） |
| 以为所有评测都得花钱请 GPT-4 当裁判 | **确定性硬指标永远优先于 LLM 裁判**！文件名是否引对、JSON 是否合法、耗时/步数是否超标，用几行 Python 代码 0 成本 100% 精确判死 |

**概念靶图（Concept Target Diagram）：是否为 `智能体全链路有效评测 Comprehensive Agent Eval (A)`**
- **上层规则**：`万物` → **在代表真实故障分布的基准集上自动化运行，同时量化“最终归因正确性（Outcome）”与“证据/工具路径合理性（Evidence & Trajectory）”** = `A`；否则 = `非 A`。
- **下层正负例**：
  - 正例 1：[eval/run_eval.py](file:///d:/Antigravity/Agent/eval/run_eval.py) 自动跑通 `EVAL-001~004`，同时断言 `hit_file`（真读到了正确 `.cpp`）、`hit_kb`（查到了对应 `KB`）、`hit_category`、`keyword_recall` 并记录消耗 `steps` → 结果与取证轨迹双验证 → `A`
  - 正例 2：升级混合 RAG 时，固定同一模型在 30 条真实故障集上对比“纯向量 vs BM25+向量”的 Top-3 召回率与端到端通过率差值 → 控制变量量化回归 → `A`
  - 反例 1：模型没调 `read_code`，仅凭常识蒙对了“可能是权限不足”，某评测脚本只看文本里有没有“权限”二字就判 PASS → 漏检证据链与工具轨迹，放行瞎猜幻觉 → `非 A（仅表层文本匹配）`
  - 反例 2：每次改完 System Prompt 手工跑 1 条日志肉眼扫两眼觉得“语气挺专业”就直接合并上线 → 主观抽检无回归保护 → `非 A（Vibe Check）`

**相似概念解释**：
- **端到端评测（End-to-End Eval） vs 组件级评测（Component-level Eval）**：前者测整套 Agent 最终报告对不对；后者单独测某一个零件（例如单独测 `retrieve_kb` 的检索召回率 `Recall@K`，或单独测 `log_parser` 的会话切分准确率），方便快速定位瓶颈在哪一层。
- **代码断言（Heuristic / Code Grading） vs 大模型裁判（LLM-as-a-Judge）**：凡有客观锚点（文件名、错误码、枚举分类、JSON 结构）一律用代码断言；仅在评估“修复建议通顺度、是否答非所问”等软语义时辅以低温度 LLM-as-a-Judge。

<details><summary>自测：你的 Agent 在线上总准确率只有 60%，你是该先去改 System Prompt，还是先拆开看“组件级 Eval”（日志切对没 → 模板反查中没 → KB 召回对没 → 总结写对没）？</summary>

先看**组件级/分步轨迹 Eval**！如果是第 1 步日志切分或第 2 步 KB 检索就漏了，改十天 System Prompt 也是白费力气。

</details>

---

## 二、C++ → Python 类比与缺陷

| 维度 | C++ 单测（`EXPECT_EQ(actual, expected)`） | AI 应用正交不变量 Eval |
| :--- | :--- | :--- |
| 断言粒度 | 逐字节相等 | 证据文件命中 ∧ 分类一致 ∧ 核心机制关键词全召回 |

```python
matched = sum(1 for kw in expected_kws if kw.lower() in answer_lower)
keyword_recall = matched / len(expected_kws) if expected_kws else 1.0
passed = bool(hit_file and hit_category and keyword_recall == 1.0)
```

| C++ 类比 | ⚠️ 类比缺陷 | 踩坑点 |
| :--- | :--- | :--- |
| 整数除法 `matched / total` 在 C++ 得 `0` | Python 3 中 `/` 永远返回 `float`（如 `2 / 3 == 0.6666...`），而 `//` 才是整除；浮点数断言比较需防精度误差（如 `abs(a - b) < 1e-6`） | 空列表分母 `len == 0` 时必先判空防 `ZeroDivisionError` |

---

## 三、工程概念靶图：是否为 `多维正交自动化评测（Automated Multi-Dimensional Eval） (A)`

- **上层规则**：`万物` → 脱离人工抽看，在**黄金基准集（Golden Dataset）上自动可复现运行**，检验**证据锚点、分类与核心要素召回等正交不变量（非逐字全等）** = `A`；否则 = `非 A`。
- **下层正负例**：
  - 正例 1：自动校验 `hit_file` ∧ `hit_category` ∧ `keyword_recall == 1.0`，任一核心维度缺失（如编造假文件名）即一票否决 `passed=False`，汇总输出百分比 → 正交不变量硬校验 → `A`
  - 正例 2：对大小写差异（`"AntiCheat"` vs `"anticheat"`）与不同中文句式鲁棒放行，但漏掉 `"INFINITE"` 关键机制词时精确扣减 `keyword_recall` 为 `0.67` → 语义鲁棒且敏感度高 → `A`
  - 反例 1：凭感觉手工抽看 1~2 条输出（Vibe Check） → 无全集回归 → `非 A`
  - 反例 2：写 `assert pred_text == golden_text` 逐字全等比较 → 换个标点或同义词就全挂 → `非 A`

**相似概念解释与收益-短处权衡（Trade-offs）**：
- **召回率（Recall） vs 精确率（Precision）**：`keyword_recall` 测“标准答案要求的 3 个核心技术词你覆盖了几个”；Precision 测“你引用的 5 个文件里有几个是真的相关文件（没乱引无辜文件凑数）”。

| 本节评测策略 | 核心好处（收益 Pros） | 固有短处与连带代价（短板 Cons） |
| :--- | :--- | :--- |
| **确定性代码硬断言**<br>（`hit_file ∧ hit_category ∧ keyword_recall == 1.0`，vs LLM-as-a-Judge） | 0 Token 成本、毫秒级跑完全集、100% 确定可复现，不受裁判模型自身幻觉或评分波动影响。 | 1. **同义表述假阴性（误杀正确回答）**：模型准确写出“无限期阻塞等待反作弊信号”却未拼出英文原词 `"INFINITE"`，或把 `"杀软"` 写成 `"安全防护软件"`，会被 `keyword_recall == 1.0` 一票否决判 `FAIL`。<br>2. **否定极性盲区与刷分假阳性（误放错误回答）**：子串 `in` 不识别否定语义（写“**排除了** `CreateProcessW` 与 **杀软** 的可能”照样拿满分），且不限制 `cited_files` 长度时全塞入所有 `.cpp` 即可骗过 `hit_file`。<br>3. **静态小基准过拟合（古德哈特定律）**：长期只盯固定几条 Case 调 Prompt 易导致指标全绿但线上新分布泛化退化。 |

<details><summary>自测：某阴险模型为了刷高 `hit_file` 通过率，每次都把仓库里全部 10 个 `.cpp` 文件名一股脑全塞进 `cited_files` 列表！当前只查 `expected in cited_files` 会被骗过吗？怎么防？</summary>

会被骗过（只测了 Recall 没测 Precision）！防法：同时限制 `len(cited_files) <= 3` 或计算引用精确率（Precision）/ F1 分数惩罚乱引凑数。

</details>

---

## 四、动手任务（`exercise.py`，35m —— 含端到端串联）

1. `evaluate_prediction(pred, golden) -> dict`：计算 `hit_file`（`expected_source_file in cited_files`）、`hit_category`、`keyword_recall`（全转 `.lower()` 大小写不敏感匹配，`expected_kws` 为空时计 `1.0`）、`passed`（三者同时达标）。
2. `summarize_benchmark(case_results) -> float`：空列表返回 `0.0`，否则返回 `passed` 为真的比例。
- 完成后可运行 `python days/day13_automated_eval/exercise.py`：直接读取磁盘真实的 [eval/cases.json](file:///d:/Antigravity/Agent/eval/cases.json)，驱动 `DiagnosisAgent` 跑完 4 份真实故障日志并输出评测成绩单！

---

## 五、验收与笔记（10m）

```powershell
python practice.py day13            # 验收并查看 3 类样本打分与汇总通过率
python practice.py day13 --solution # 对照参考答案
```

**3 行笔记**：① 确定性代码硬断言优先于 LLM 裁判，且既测结果又测工具轨迹；② 注意防“全量乱引凑召回”的刷分漏洞（Recall vs Precision）；③ 明天 Day 14 毕业实战——零改引擎代码破案第 5 号新故障！
