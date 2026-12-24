# Day 10：函数调用（Function Calling）（下）—— 手写 30 行 Agent Loop

> **60m 节奏**：15m 原理 → 35m [exercise.py](file:///d:/Antigravity/Agent/days/day10_manual_agent_loop/exercise.py) → 10m 验收 ｜ **阅读**：Anthropic《Building Effective Agents》后半 ＋ 速览《图解大模型》第 7 章（工具与 Agent）

**目标**：撕开重型编排框架的神秘面纱——用原生 `for/while` 写出 [src/agent.py](file:///d:/Antigravity/Agent/src/agent.py) 核心的多步**智能体循环（Agentic Loop）**。

---

## 一、C++ 类比与 ⚠️ 类比缺陷

类比为 **Win32 消息泵（Message Loop）+ 看门狗（Watchdog `max_steps`）**：每轮发 `messages` → 有 `tool_calls` 就执行并把结果按 `role="tool"` 追加回历史继续转；无 `tool_calls` 即相当于收到 `WM_QUIT` 退出；超步数触发熔断返回 `"MAX_STEPS_REACHED"`。

```python
messages = list(initial_messages)  # 防御性复制，不污染调用方列表
for step in range(1, max_steps + 1):
    assistant_msg = llm_fn(messages)
    tool_calls = assistant_msg.get("tool_calls") or []
    if not tool_calls:
        return str(assistant_msg.get("content", "")), step
    messages.append(assistant_msg)  # OpenAI 协议硬要求：先 append assistant tool_calls
    # 再逐个执行并 append({"role": "tool", "tool_call_id": ..., "content": ...})
```

| 类比缺陷（Limitation） | 真实 Agent Loop 行为 |
| :--- | :--- |
| Win32 消息队列消耗后即弹出丢弃 | LLM 无状态，每轮须把**全部历史（含所有工具返回值）**重传给模型，Token 成本随轮次累积增长 |
| `WM_QUIT` 由确定性系统事件发出 | 是否收手由模型概率决定，可能提前乱猜收尾，也可能无限调工具烧光额度（必加 `max_steps` + Day 12 防重） |

---

## 二、工程概念靶图（Concept Target Diagram）：是否为 `有界智能体动态闭环（Bounded Agentic Loop） (A)`

- **上层规则**：`万物` → **模型根据每步工具返回的实时观测（Observation）动态决定下一步调哪工具或收手，且受 `max_steps` 硬熔断（Circuit Breaker）保护** = `A`；否则 = `非 A`。
- **下层正负例**：
  - 正例 1：`case3` 先调 `match_log_to_source` 得 `game_launcher.cpp:12`，再据结果调 `read_code(..., 12, 32)` 见 `INFINITE`，第 3 步自主收尾（`<= max_steps=5`） → 观测驱动+有上限 → `A`
  - 正例 2：`grep_code` 线索不足后临时改调 `list_source_files()`，第 4 步收敛退出 → 动态调整路径+有限步 → `A`
  - 反例 1：代码写死 `read_code("main.cpp") -> search_kb() -> ask_llm()` → 观测不改变路径 → `非 A`（固定工作流）
  - 反例 2：用 `while True:` 不设 `max_steps` → 抽风模型可无限循环烧钱 → `非 A`（失控无界循环）

**相似概念解释**：
- **固定线性工作流（Fixed Pipeline / Deterministic Workflow）**：步骤与顺序由代码写死，便宜、稳定、可预测；能用流水线搞定的任务（翻译/摘要）**不要**硬上 Agent。
- **推理-行动循环（ReAct Loop: Reason + Act）**：Agent Loop 的常见表达模式（思考 → 调工具 → 读观测 → 再思考 → 终答）。
- **无界死循环（Unbounded Loop）**：缺少 `max_steps`/Token 预算/超时看门狗的循环，禁止上线生产环境。

<details><summary>自测：脚本固定执行 Step 1 `git diff` → Step 2 发 LLM 打分评语（无工具挂载），属 `A` 吗？</summary>

`非 A`（固定工作流 Pipeline）。虽实用稳定，但模型没有根据中间结果动态决策工具分支的闭环。

</details>

---

## 三、动手任务（`exercise.py`，35m）

实现 `run_agent_loop(initial_messages, llm_fn, tool_registry, max_steps=5)`：
1. 防御性复制：`messages = list(initial_messages)`。
2. `for step in range(1, max_steps + 1):` 调 `llm_fn(messages)`；无 `tool_calls` 直接 `return str(assistant_msg.get("content", "")), step`。
3. **协议顺序红线**：**先** `messages.append(assistant_msg)`，再逐条执行 `tool_calls`（出错转 `{"error": ...}`）并 `append({"role": "tool", "tool_call_id": ..., "content": result_str})`。
4. 走完循环未退出则返回 `("MAX_STEPS_REACHED", max_steps)`。

---

## 四、验收与笔记（10m）

```powershell
python practice.py day10            # 验收 exercise.py
python practice.py day10 --solution # 对照参考答案
```

**3 行笔记**：① 固定流程用 Pipeline，未知探查用有界 Agent Loop；② 必先 `append(assistant_msg)` 再回填 `role="tool"`；③ 明天做 Day 11 轻量知识库 RAG。
