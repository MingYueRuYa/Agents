# Day 10：Function Calling（下）—— 手写 30 行 while 循环跑通多步 Agent

> **今日耗时预算**：60 分钟（15 分钟原理 + 35 分钟编码 + 10 分钟验收与思考）

---

## 一、 今日目标与系统位置

前面很多初学者一上来就装 LangChain / LangGraph，结果框架一报错连调用栈都看不懂。今天你要彻底撕开所有“AI 智能体框架”的神秘面纱——你会发现，驱动现代 Agent 自主看日志、查索引、翻源码、下结论的核心心脏，其实就是一段**不到 30 行的原生 `while / for` 状态循环**！

这段循环就是整套诊断引擎（[src/agent.py](file:///d:/Antigravity/Agent/src/agent.py)）的灵魂骨架。

---

## 二、 Windows C++ 开发者深度类比（含代码对照）

做过 Windows 桌面端开发的同学，对 **Win32 消息泵（Message Loop）+ 看门狗定时器（Watchdog）** 一定极其熟悉：

- **固定脚本** ≈ 顺序执行 `Step1(); Step2(); Step3();`，中间不能根据情况跳转。
- **`run_agent_loop`** ≈ **事件驱动消息泵**：
  1. 向大模型发送当前上下文 `messages`（相当于投递状态快照）；
  2. 若模型返回 `tool_calls`，**说明它需要继续取证**：我们把模型指令塞入历史队列，本地调工具拿到结果，按 `role="tool"` 塞回队列，继续下一轮循环；
  3. 若模型没有返回 `tool_calls`，**说明证据已收集充分**，直接吐出 `content` 退出循环（相当于收到 `WM_QUIT`）；
  4. **步数看门狗（`max_steps`）**：如果连跑 5 轮模型还在不停翻代码不肯收手，强制触发熔断返回 `"MAX_STEPS_REACHED"`，防止死循环烧光钱包。

### C++17 vs Python 并列代码对照

```cpp
// C++ 心智模型：状态机消息泵 + max_steps 看门狗熔断
std::pair<std::string, int> RunAgentLoop(LlmFn llm, std::vector<Message> msgs, int max_steps) {
    for (int step = 1; step <= max_steps; ++step) {
        Message reply = llm(msgs);
        if (reply.tool_calls.empty()) {
            return {reply.content, step};  // 证据足够，跳出循环
        }
        msgs.push_back(reply);
        for (const auto& tc : reply.tool_calls) {
            std::string res = DispatchTool(tc.name, tc.arguments);
            msgs.push_back(Message::ToolResult(tc.id, res));
        }
    }
    return {"MAX_STEPS_REACHED", max_steps};  // 熔断兜底
}
```

```python
# Python 写法：协议字段完全透明，注意复制 initial_messages 避免污染外部入参
messages = list(initial_messages)
for step in range(1, max_steps + 1):
    assistant_msg = llm_fn(messages)
    tool_calls = assistant_msg.get("tool_calls") or []
    if not tool_calls:
        return str(assistant_msg.get("content", "")), step
    messages.append(assistant_msg)
    # 逐个执行 tool_calls 并 append({"role": "tool", "tool_call_id": ..., "content": ...})
```

---

## 三、 新概念精讲：《学习观》概念靶图

今天最容易在架构选型中混淆的概念是：**“写死步骤的工作流（Fixed Pipeline）”** 与 **“真正的智能体循环（Agentic Loop）”**，以及 **“无熔断失控循环”**。下面用概念靶图厘清边界。

### 1. 上层：判别规则（共象层）

> **万物** ──【如果某套 AI 执行流同时具备 **【由模型根据每一步工具返回的实时观测结果动态决定是继续调用下一工具还是立即收手回答（决策闭环），且受 `max_steps` 硬步数上限熔断保护】**，则归为 `有界 Agentic 动态闭环 (A)`；如果不具备该共有属性，则归为 `非 A`】──> **是否为 有界 Agentic 动态闭环 (A)**

### 2. 下层：正负例与具体推测（对象层）

- **正例 1**：排查 `case3_silent_hang.log` 时，`run_agent_loop` 第 1 轮模型看到无报错后自主发出 `match_log_to_source`，拿到 `src/game_launcher.cpp:12` 后，第 2 轮根据该结果动态发出 `read_code(..., 12, 32)` 看到 `WaitForSingleObject(..., INFINITE)`，第 3 轮停止调工具直接输出根因（未超 `max_steps=5`）
  ──【具体推测：因为下一步调什么工具、何时结束完全由前一步真实观测结果驱动决策，且受 `max_steps=5` 步数熔断约束，完全具备全部【共有属性】】──> **`A`**
- **正例 2**：模型先调 `grep_code("AbortStartup")` 发现报错源于上层返回 `false`，于是第 2 轮临时决定先调 `list_source_files()` 摸清工程结构，再定位到 `config_manager.cpp`，最终在第 4 步自主退出
  ──【具体推测：因为路径并未事先写死，模型根据实时搜索反馈灵活调整探查轨迹并能在上限内收敛终止，具备全部【共有属性】】──> **`A`**
- **负例 1（易混淆边界 B：固定线性工作流 Fixed Pipeline）**：代码里写死 3 步顺序：`code = read_code("src/main.cpp"); kb = search_kb(log); return ask_llm(log + code + kb)`
  ──【具体推测：因为无论日志报错在哪个文件、工具返回了什么信息，后续步骤都被代码死板固定为“读 main.cpp -> 查 KB -> 总结”，模型没有任何决策权去追查 `render_init.cpp`，缺乏【实时观测动态驱动下一步决策】属性】──> **`非 A`（固定工作流）**
- **负例 2（易混淆边界 C：无上限 `while True:` 死循环）**：用 `while True:` 驱动模型不断调工具，不设 `max_steps` 计数器，遇到一个无限返 `tool_calls` 的抽风模型一直跑下去直到账号欠费或进程卡死
  ──【具体推测：虽然它由观测结果驱动，但缺乏硬性的步数上限看门狗保护，生产环境存在无限耗费资金与资源的重大风险，缺乏【受 `max_steps` 熔断保护】属性】──> **`非 A`（失控无界循环）**

```mermaid
flowchart LR
    W["万物 (各类大模型编排执行流)"] -->|"具备: 实时观测驱动下一步决策 且 有max_steps硬熔断保护"| Q["是否为 有界 Agentic 动态闭环 (A)"]
    P1["正例1: match_log->read_code->见INFINITE后第3步自主收尾"] -->|"观测驱动决策+有步数上限"| A["A: 有界 Agentic 动态闭环"]
    P2["正例2: 发现线索不足后临时改调list_source_files再收敛"] -->|"动态调整路径+有限步退出"| A
    N1["负例1: 代码写死 read_code('main.cpp') -> ask_llm() 固定管线"] -->|"步骤写死 观测不改变路径"| NA["非 A: 固定流水线或失控循环"]
    N2["负例2: 使用 while True 不限步数 遇抽风模型无限调用工具"] -->|"缺少max_steps熔断保护"| NA
```

### 3. 易混淆概念边界关系总结

- **关系判定**：`有界 Agentic 闭环 (A)` 与 `固定线性工作流 (B)` 在应用设计上属于**互斥的两种控制流范式**（工程原则：**固定流程能搞定的用 Pipeline 更快更省钱；只有需要翻多份未知源码的探查类任务才上 Agent Loop**）。`A` 与 `无熔断循环 (C)` 则是**安全完备 vs 危险残缺**的互斥关系。
- **判别分水岭对比表**：

| 架构模式 | 执行路径是否由每步结果决定 | 是否防死循环 | 适用场景 |
| :--- | :--- | :--- | :--- |
| **有界 Agentic 闭环 (`A`)** | ✅ 动态探索分支 | ✅ `max_steps` 熔断 | 未知代码库取证、复杂故障深挖 |
| **固定流水线 (`B`)** | ❌ 顺序写死 | ✅ 天然固定步数 | 固定步骤翻译、摘要、单表抽取 |
| **无熔断循环 (`C`)** | ✅ 动态探索 | ❌ 可能死循环 | 禁止上线 |

### 4. 未见现象验证（巩固闭环）

请先用上层判别规则判断以下 2 个新现象是否属于 `A`：
1. **新场景 1**：一个代码审查脚本，固定顺序执行：Step 1 调 `git diff` 拿变更；Step 2 把 diff 和预设规范发给 LLM 让它直接打分输出评语；不给 LLM 挂载任何工具。
2. **新场景 2**：诊断循环限制 `max_steps=6`：如果日志来自 `Config`，模型调一次 `match_log_to_source` + `read_code` 两步就停；如果日志卡死在 `main.cpp`，模型继续顺藤摸瓜追进 `game_launcher.cpp` 第 4 步才停。

<details>
<summary>💡 点击查看判别解析</summary>

1. **新场景 1 → `非 A`（固定工作流 Pipeline）**：虽然它非常实用且稳定，但所有步骤都是写死的线性流，模型没有根据中间结果自主选择工具分支的闭环。
2. **新场景 2 → `A`（有界 Agentic 动态闭环）**：执行几步、看哪些文件完全由实时工具输出动态决定，且受到 `max_steps=6` 硬熔断约束。

</details>

---

## 四、 今日动手任务逐行拆解（`exercise.py` 实战指南）

打开 [exercise.py](file:///d:/Antigravity/Agent/days/day10_manual_agent_loop/exercise.py)，完成 `run_agent_loop`：

1. **防御性复制消息队列**：`messages = list(initial_messages)`（绝不能原地 `.append` 修改调用方传入的列表）。
2. **有界步数主循环**：`for step in range(1, max_steps + 1):`
   - 调用 `assistant_msg = llm_fn(messages)`。
   - 检查 `tool_calls = assistant_msg.get("tool_calls") or []`。
   - **收敛退出分支**：若 `not tool_calls`，说明模型回答完毕，直接 `return str(assistant_msg.get("content", "")), step`。
3. **工具调用回填协议（极容易漏掉顺序！）**：
   - **必须先** `messages.append(assistant_msg)`（先把带 `tool_calls` 的助手消息存入历史，OpenAI 协议硬性要求每条 `role="tool"` 之前必须有一条对应的 assistant `tool_calls`！）。
   - 再遍历 `for tc in tool_calls:`：
     - 取出 `fn = tc.get("function", {})`、`name = str(fn.get("name", ""))`、`raw_args = fn.get("arguments", "{}")`。
     - 用昨天 Day 09 学到的安全分发思维执行 `tool_registry[name](**args)` 并转成字符串（出错转为 `{"error": ...}` JSON）。
     - 按协议追加回历史：`messages.append({"role": "tool", "tool_call_id": str(tc.get("id", "")), "content": result_str})`。
4. **熔断返回**：若 `for` 循环正常走完还没返回，说明达到最大步数限制，返回 `("MAX_STEPS_REACHED", max_steps)`。
- **验收边界陷阱提示**：
  - `verify.py` 会跑两段测试：第一段接上真正的 `CodeToolbox` 跑 3 轮真实工具检索定位 `WaitForSingleObject`；第二段用无限吐 `tool_calls` 的模拟模型测试 `max_steps=2` 时是否准确返回 `("MAX_STEPS_REACHED", 2)`。

---

## 五、 一键验收命令

```powershell
python practice.py day10
python practice.py day10 --solution
```
