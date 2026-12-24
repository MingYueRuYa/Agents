# Day 09：函数调用（Function Calling）（上）—— 工具 Schema 与安全分发器

> **60m 节奏**：15m 原理 → 35m [exercise.py](file:///d:/Antigravity/Agent/days/day09_tool_schema_and_dispatch/exercise.py) → 10m 验收 ｜ **阅读**：Anthropic《Building Effective Agents》前半（Workflow vs Agent 与工具设计）

**目标**：掌握 **工具调用（Tool Calling / Function Calling）** 的本质——云端模型**永不直接运行本机代码**，只生成“调用指令 JSON”，真正执行与回填错误全由本机宿主（Host）完成。

---

## 一、C++ 类比与 ⚠️ 类比缺陷

| Function Calling 概念 | Windows C++ 类比 | 运行位置 |
| :--- | :--- | :--- |
| Tool JSON Schema | `.h` 函数声明 / IDL 接口定义 | 发给云端模型阅读 |
| `tool_calls` 响应 | 远程发回的 RPC 请求结构体 | 仅是一段文本指令 |
| `dispatch_tool()` 分发器（Dispatcher） | `WndProc` / RPC `DispatchTable` | **仅在本机进程运行** |

```python
if name not in registry:
    return json.dumps({"error": f"未知工具: {name}"}, ensure_ascii=False)
try:
    args = json.loads(arguments_json or "{}")
    result = registry[name](**args)
except Exception as exc:
    return json.dumps({"error": f"工具执行异常: {exc}"}, ensure_ascii=False)
```

| 类比缺陷（Limitation） | 真实行为 |
| :--- | :--- |
| 传统 RPC 客户端严格按 IDL 传参 | 大模型可能**幻觉（Hallucinate）**编造不存在的工具名、拼错参数键或吐残缺 JSON（如 `"{bad json"`） |
| 传统 RPC 异常通常直接抛给上层中断 | Agent 场景应把应用异常转为可读 JSON 喂回模型，让其**自我修正（Self-Correction）** |

---

## 二、工程概念靶图（Concept Target Diagram）：是否为 `模型自愈型工具异常反馈（Self-Healing Tool Error Feedback） (A)`

- **上层规则**：`万物` → 遇幻觉参数或业务异常时，**拦截应用层 `Exception` 保宿主循环存活 + 将具体可读原因结构化喂回模型以便纠错重试** = `A`；否则 = `非 A`。
- **下层正负例**：
  - 正例 1：`read_code("../README.md")` 抛 `ValueError`，分发器返回 `{"error": "工具执行异常: 越界路径"}`，模型下轮改传 `"src/game_launcher.cpp"` → 保循环+促自愈 → `A`
  - 正例 2：残缺参数 `"{bad json"` 或幻觉工具 `"search_google"`，返回明确 `{"error": ...}` JSON → 保循环+清晰线索 → `A`
  - 反例 1：不写 `try-except`，参数键拼错直接抛 `TypeError` 崩出宿主进程 → 击穿主循环 → `非 A`
  - 反例 2：捕获异常后静默 `return ""` → 模型分不清“结果为空”还是“传参有误” → `非 A`

**相似概念解释**：
- **无保护裸调用（Uncaught Dispatch）**：不拦截 `Exception`，模型一次幻觉拼写错误就能炸掉多步上下文。
- **静默吞错（Silent Swallowing）**：`except: return ""` 虽防崩溃，但抹掉了错误线索，易诱导模型死循环重试或凭空编造结论。
- **系统信号透传（`BaseException` vs `Exception`）**：`KeyboardInterrupt`/`SystemExit` 属进程终止信号（继承 `BaseException` 而非 `Exception`），**绝不能**用 `except BaseException:` 吞掉！
- **工作流（Workflow）vs 智能体（Agent）**：Anthropic 区分——前者靠预定义代码路径编排，后者由 LLM 动态决定工具与控制流（Day 10 详拆）。

<details><summary>自测：分发器写 `except BaseException:`，按 `Ctrl+C` 时把 `KeyboardInterrupt` 序列化成 JSON 喂给模型继续跑。属 `A` 吗？</summary>

`非 A`。只能捕获应用层 `Exception`，必须放行 `BaseException` 系统终止信号。

</details>

---

## 三、动手任务（`exercise.py`，35m）

1. `build_read_code_tool_schema() -> dict`：返回标准 OpenAI Tool Schema（`"type": "function"`，`function` 含 `name="read_code"`、`description`、`parameters` 定义 `file_path: string`、`start_line: integer`、`end_line: integer` 及 `required`）。
2. `dispatch_tool(name, arguments_json, registry) -> str`：查工具名 → `json.loads(arguments_json or "{}")` 并验 `dict` → `registry[name](**args)`（仅捕获 `Exception`）→ 非 `str` 结果用 `json.dumps(..., ensure_ascii=False)` 序列化。
- **边界坑**：测试会传 `"{bad json"` 与未知工具名，返回值须可被 `json.loads` 解出 `"error"` 键且中文不转 `\uXXXX`。

---

## 四、验收与笔记（10m）

```powershell
python practice.py day9            # 验收 exercise.py
python practice.py day9 --solution # 对照参考答案
```

**3 行笔记**：① 模型不运行代码，只发调用 JSON；② 分发器只捕 `Exception` 并返明确 `{"error": ...}`；③ 明天手写 30 行 Day 10 Agent Loop。
