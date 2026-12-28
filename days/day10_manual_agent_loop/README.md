# Day 10：函数调用（Function Calling）（下）—— 手写 30 行 Agent Loop

> **60m 节奏**：15m 原理 → 35m [exercise.py](file:///d:/Antigravity/Agent/days/day10_manual_agent_loop/exercise.py) → 10m 验收 ｜ **阅读**：Anthropic《Building Effective Agents》后半 ＋《图解大模型》第 7 章（工具与 Agent）👉 [渐构精读](file:///d:/Antigravity/Agent/days/day10_manual_agent_loop/day10_图解大模型_渐构精读.md)

**目标**：撕开重型编排框架的神秘面纱——用 30 行原生循环写出 [src/agent.py](file:///d:/Antigravity/Agent/src/agent.py) 核心的**有界智能体循环（Bounded Agentic Loop）**。
- **承接第 1 周 → 项目拼装位置**：**第 1 周所有零件今天正式联动运转！** 输入 **Day 04 捕获的 `case3` 静默卡死日志锚点** → 循环第 1 步模型自动调 **Day 06 `match_log_to_source`** 查出 `game_launcher.cpp:12` → 第 2 步自动调 **Day 05 `read_code`** 读出第 12~32 行看见 `WaitForSingleObject(..., INFINITE)` → 第 3 步输出根因！
- **今日原理 ↔ 代码绑定**：深刻体会 **“Workflow 包裹局部 Agent”**——**Day 01~04 日志清洗是固定步骤，用 0-Token Python Workflow 锁死；只有查未知 C++ 跨文件调用链才进今天这个 `max_steps=5` 的有界 Agent Loop**！

---

## 一、大模型核心原理：工作流（Workflows）vs 自主智能体（Autonomous Agents）

- **第一性原理（First Principles）**：
  - Anthropic 将大模型系统划为两类：**工作流（Workflow）**是由**确定性代码**预定义分支与调用顺序；**智能体（Agent）**是由**大模型自己**根据每步环境反馈（Observation）动态决定下一步调什么工具、走几步、何时停。
  - **错误复利定律（Compounding Error）**：若单步工具决策成功率为 `90%`，连续自主走 10 步全对的概率只剩 `0.9^10 ≈ 35%`，且每步都要重传全量累积历史 Token → **固定流程能解决的问题坚决用 Workflow，只有路径事先未知（如跨多文件源码追凶）才在局部启用有界 Agent Loop！**
- **C++ 类比**：Workflow ≈ **编译期排好顺序的函数流水线 `Parse() -> Route() -> Render()`**；Agent Loop ≈ **Win32 事件驱动消息泵（Message Loop）+ 看门狗定时器（Watchdog `max_steps`）**。

| 类比缺陷（Limitation） | 真实 Agent Loop 行为 |
| :--- | :--- |
| Win32 消息处理完即 `GetMessage` 弹出释放 | LLM 无状态，每轮须把**此前所有 `assistant(tool_calls)` + `tool(content)` 全部留着重发**，输入成本随步数呈三角形累加（`O(S^2)`） |
| `WM_QUIT` 由确定性系统事件发出 | 何时停止调工具全凭模型概率判断：可能证据不足就瞎猜收手，也可能陷入死胡同反复刷同一工具（必配 `max_steps` + Day 12 防重护栏） |

**概念靶图（Concept Target Diagram）：是否为 `自主智能体系统 Autonomous Agent (A)`**
- **上层规则**：`万物` → **执行步数、工具选择与终止时机由模型在运行期根据实时环境/工具反馈动态自主决定** = `A`；控制流由宿主代码预设固定 = `非 A（Workflow）`。
- **下层正负例**：
  - 正例 1：诊断引擎先据日志调 `match_log_to_source`，发现报错位于辅助宏内，自主决定追加调用 `grep_code` 查调用方，再读 `config_manager.cpp` 后收敛输出报告 → 工具轨迹与步数由观测动态驱动 → `A`
  - 正例 2：Coding Agent 修改 C++ 代码后跑编译工具，看到编译器报缺头文件错误，自主决定打开对应 `.h` 补齐引用再重跑编译通过 → 环境反馈驱动多轮闭环 → `A`
  - 反例 1：**提示词链（Prompt Chaining）**——代码写死第 1 步调 LLM 提取关键词，第 2 步查库，第 3 步调 LLM 写总结 → 步数与顺序由代码固定 → `非 A（Workflow）`
  - 反例 2：**路由工作流（Routing Workflow）**——先调一次小模型把工单分成“退款/技术故障”两类，再进对应固定处理函数 → 仅做单次分类分发，无多步观测循环 → `非 A（Workflow）`

**相似概念解释（Anthropic 5 大工作流模式 vs ReAct Agent）**：
- **五大确定性工作流（Workflows）**：① **提示词链（Prompt Chaining）**串行拆步；② **路由（Routing）**分类走不同专职分支；③ **并行化（Parallelization）**多路同时跑或投票；④ **编排者-工作者（Orchestrator-Workers）**主模型拆子任务派发；⑤ **评估-优化循环（Evaluator-Optimizer）**一个生成、一个按固定标准打回重写。
- **推理-行动循环（ReAct: Reason + Act）**：Agent 最经典范式——`思考下一步查什么 -> 发 tool_calls -> 读宿主返回的 tool 结果 -> 再思考` 直至得出终答。

<details><summary>自测：本项目的完整生产架构“① 确定性 Python `log_parser.py` 降噪（固定代码）→ ② 3~5 步 `run_agent_loop` 动态翻 C++ 源码取证 → ③ 确定性 `report_schema.py` 校验渲染”，属于纯 Agent 还是混合架构？</summary>

**Workflow 包裹局部有界 Agent 的混合架构（工业界黄金范式）**：首尾确定性工序用 0 Token 代码锁死，只在中间“未知源码取证”环节给模型最多 5~6 步的受控自由度。

</details>

---

## 二、C++ → Python 类比与缺陷

```cpp
for (int step = 1; step <= max_steps; ++step) {
    Message reply = llm(msgs);
    if (reply.tool_calls.empty()) return {reply.content, step};
    msgs.push_back(reply);
    for (const auto& tc : reply.tool_calls)
        msgs.push_back(Message::ToolResult(tc.id, DispatchTool(tc.name, tc.arguments)));
}
return {"MAX_STEPS_REACHED", max_steps};
```

```python
messages = list(initial_messages)  # 浅拷贝新列表，严禁原地污染调用方传入的 initial_messages！
for step in range(1, max_steps + 1):
    assistant_msg = llm_fn(messages)
    tool_calls = assistant_msg.get("tool_calls") or []
    if not tool_calls:
        return str(assistant_msg.get("content", "")), step
    messages.append(assistant_msg)  # 协议铁律：每条 role="tool" 前必紧邻对应的 assistant tool_calls！
    # 逐条执行并 append({"role": "tool", "tool_call_id": ..., "content": result_str})
```

| C++ 类比 | ⚠️ 类比缺陷 | 踩坑点 |
| :--- | :--- | :--- |
| `std::vector<Message> msgs` 按值传参自动拷贝 | Python `list` 传参是**共享对象引用**！若直接 `initial_messages.append(...)` 会把调用方的原列表改脏 | 第一行必写 `messages = list(initial_messages)` |
| 单次请求只调 1 个回调 | 模型一轮可能**并行返回多个 `tool_calls`**（如同时读两个 `.cpp`），必须全部执行并逐一按各自的 `tool_call_id` 回填，漏回填任意一个下轮 API 直接报 `400 Bad Request` | 用 `for tc in tool_calls:` 逐个回填 `tool_call_id` |

---

## 三、工程概念靶图：是否为 `有界智能体动态闭环（Bounded Agentic Loop） (A)`

- **上层规则**：`万物` → 同时具备 **【实时工具观测动态驱动下一步决策 + 协议级完整回填 `assistant/tool` 消息链 + `max_steps` 硬熔断保护】** = `A`；缺一 = `非 A`。
- **下层正负例**：
  - 正例 1：`case3` 先调 `match_log_to_source` 得 `game_launcher.cpp:12`，再据结果调 `read_code(12, 32)` 见 `INFINITE`，第 3 步收尾（`<= max_steps=5`） → 三项俱全 → `A`
  - 正例 2：遇抽风模型连续请求工具，跑满 `max_steps=2` 立即熔断返回 `("MAX_STEPS_REACHED", 2)` → 看门狗生效 → `A`
  - 反例 1：代码写死 `read_code("main.cpp") -> ask_llm()` → 非动态闭环 → `非 A`
  - 反例 2：用 `while True:` 不设 `max_steps`，或漏 `append(assistant_msg)` 直接塞 `role="tool"` 导致协议 400 崩溃 → 无界或协议残缺 → `非 A`

**相似概念解释与收益-短处权衡（Trade-offs）**：
- **步数熔断（Step Circuit Breaker `max_steps`） vs 预算熔断（Token/Cost Budget）**：生产环境通常双管齐下——既限最大轮数（如 6 步），又限单次诊断总 Token 上限。

| 架构选型 | 核心好处（收益 Pros） | 固有短处与连带代价（短板 Cons） |
| :--- | :--- | :--- |
| **前端确定性 Workflow**<br>（如 Day 01~04 固定日志清洗） | 0 Token、毫秒级延迟、行为 100% 可预测且零错误复利。 | **刚性漏检不可逆**：一旦异构故障超出预设规则（如首条 `ERROR` 只是无害噪音、真凶藏在第 3 条或跨子进程日志里），前端固定裁剪直接把真凶丢弃，后续 Agent 再聪明也无力回天。 |
| **局部有界 Agent Loop（`max_steps=5`）**<br>（动态翻阅未知 C++ 调用链） | 能根据上一步工具返回动态追查跨文件源码调用链，同时靠 `max_steps` 锁死最坏账单上限。 | 1. **`O(S^2)` 历史重传税**：无状态协议迫使每走一步都把此前全部 `assistant/tool` 消息重发一遍，端到端延迟与输入 Token 呈三角形累加。<br>2. **硬熔断悬崖效应（Cliff Edge）**：深层跨模块故障走到第 5 步刚摸到线索就直接返回 `"MAX_STEPS_REACHED"`，前 5 步已付出的延迟与 Token 瞬间作废（生产级宜在第 `max_steps` 步卸载 `tools` 强制模型基于已获半程证据输出阶段性降级报告）。 |

<details><summary>自测：模型一轮同时返回了 `call_1` 和 `call_2` 两个工具调用，代码只执行并回填了 `call_1` 就直接进下一轮调大模型 API，会发生什么？</summary>

OpenAI 兼容接口会直接报错 `400: An assistant message with 'tool_calls' must be followed by tool messages responding to each 'tool_call_id'`。

</details>

---

## 四、动手任务（`exercise.py`，35m —— 含端到端串联）

实现 `run_agent_loop(llm_fn, initial_messages, tool_registry, max_steps=5)`：
1. `messages = list(initial_messages)` 防御性复制。
2. `for step in range(1, max_steps + 1):` 调 `llm_fn(messages)`；无 `tool_calls` 则返回 `(str(assistant_msg.get("content", "")), step)`。
3. **协议顺序**：**先** `messages.append(assistant_msg)`，再遍历 `tool_calls` 安全执行工具（未知工具或异常均转 `{"error": ...}` JSON 字符串），按 `{"role": "tool", "tool_call_id": str(tc.get("id", "")), "content": result_str}` 追加。
4. 超出循环返回 `("MAX_STEPS_REACHED", max_steps)`。
- 完成后可运行 `python days/day10_manual_agent_loop/exercise.py` 观看“读取真实 `case3_silent_hang.log` → 挂载真实 `CodeToolbox` → 3 步自主追查出 C++ `INFINITE` 死锁行”的完整闭环！

---

## 五、验收与笔记（10m）

```powershell
python practice.py day10            # 验收并打印 3 步真实工具调用轨迹
python practice.py day10 --solution # 对照参考答案
```

**3 行笔记**：① 固定流程用 Workflow，未知探查才用局部有界 Agent Loop；② 必先 `append(assistant_msg)` 再逐个回填 `tool_call_id`；③ 明天做 Day 11 轻量知识库 RAG。
