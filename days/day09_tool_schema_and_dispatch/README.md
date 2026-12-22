# Day 09：Function Calling（上）—— 定义工具 Schema 与安全分发器

> **今日耗时预算**：60 分钟（15 分钟原理 + 35 分钟编码 + 10 分钟验收与思考）

---

## 一、 今日目标与系统位置

这是理解现代 **AI Agent（智能体）** 最关键的一步！很多新手以为“给大模型配了工具，就是大模型自己在我们电脑上运行函数”——**完全错误**。

大模型始终跑在云端 GPU 上，它既看不见你硬盘上的 `sample_cpp_project`，也无权调用你的操作系统 API。Function Calling 的本质是：**你发一份“可用工具说明书（JSON Schema）”给模型，模型只负责吐出“我想调用哪个函数 + JSON 参数”；真正执行函数并把结果/报错塞回给模型的，是你本机的 Python 宿主进程。**

---

## 二、 Windows C++ 开发者深度类比（含代码对照）

做过 Win32 桌面消息循环或 RPC 服务的 C++ 工程师，一眼就能看穿 Function Calling 的三件套映射：

| AI Function Calling 概念 | Windows C++ 工程类比 | 真实执行位置 |
| :--- | :--- | :--- |
| **`Tool JSON Schema`** | **`.h` 头文件里的函数声明 / IDL 接口定义** | 随请求发给云端模型“阅读” |
| **模型返回的 `tool_calls`** | **远程顾问发回的一条 RPC 指令结构体**（`{函数名, 参数JSON}`） | 仅是一段文本指令，尚未运行 |
| **`dispatch_tool()` 分发器** | **本机 `WndProc` / RPC `DispatchTable` 路由分发** | **只在你的本机进程中运行** |

### C++17 vs Python 并列代码对照

```cpp
// C++ 思维：命令分发器必须拦截业务异常并把错误码发回给调用方，不能炸掉主循环
std::string DispatchTool(const std::string& name, const nlohmann::json& args,
                         const std::unordered_map<std::string, ToolFn>& registry) {
    auto it = registry.find(name);
    if (it == registry.end()) return R"({"error": "unknown tool"})";
    try {
        return it->second(args);
    } catch (const std::exception& e) {
        return nlohmann::json({{"error", e.what()}}).dump();  // 返回错误文本让模型修正重试
    }
}
```

```python
# Python 写法：统一异常兜底转为 {"error": ...} JSON 字符串
if name not in registry:
    return json.dumps({"error": f"未知工具: {name}"}, ensure_ascii=False)
try:
    args = json.loads(arguments_json or "{}")
    result = registry[name](**args)
except Exception as exc:
    return json.dumps({"error": f"工具执行异常: {exc}"}, ensure_ascii=False)
```

---

## 三、 新概念精讲：《学习观》概念靶图

在写工具分发器时，新手写出来的代码往往在“一遇到异常就程序崩溃”和“静默吞错不给模型提示”之间摇摆。下面用概念靶图建立**模型自愈型工具异常反馈**的判别标准。

### 1. 上层：判别规则（共象层）

> **万物** ──【如果某工具分发机制在遇到模型幻觉参数或业务异常时同时具备 **【拦截应用层异常 (`Exception`) 保住宿主循环不崩溃 + 把具体可读的错误原因包装为结构化结果喂回给大模型以便自我纠错重试】**，则归为 `模型自愈型工具异常反馈 (A)`；如果不具备该共有属性，则归为 `非 A`】──> **是否为 模型自愈型工具异常反馈 (A)**

### 2. 下层：正负例与具体推测（对象层）

- **正例 1**：模型调用 `read_code` 时传了越界路径 `"../README.md"`，本地工具抛出 `ValueError("越界路径")`，`dispatch_tool` 捕获它并返回 `'{"error": "工具执行异常: 越界路径"}'` 作为 `tool` 消息发给模型，模型下一轮立刻修正为 `"src/game_launcher.cpp"`
  ──【具体推测：因为拦截了应用异常保护 Agent 循环不断裂，又把明确的错误原因反馈给了模型使其得以自愈修正，完全具备全部【共有属性】】──> **`A`**
- **正例 2**：模型发回了残缺 JSON 参数 `"{bad json"`，或者幻觉调用了不存在的工具 `"search_google"`，`dispatch_tool` 返回 `'{"error": "参数 JSON 解析失败: ..."}'` 或 `'{"error": "未知工具: search_google"}'`
  ──【具体推测：因为把协议解析错误和工具名幻觉都转换成了机器/模型可读的明确错误信息并保住主循环存活，具备全部【共有属性】】──> **`A`**
- **负例 1（易混淆边界 B：异常直接击穿宿主崩溃）**：分发器直接写 `args = json.loads(arguments_json); return registry[name](**args)`，完全不包 `try-except`
  ──【具体推测：因为一旦模型拼错一个参数键名（引发 `TypeError`）或拼错工具名（引发 `KeyError`），整个 Python 诊断进程当场异常退出，前几轮收集的上下文全丢，缺乏【保住宿主循环不崩溃】属性】──> **`非 A`（无保护裸调用）**
- **负例 2（易混淆边界 C：静默返回空字符串掩盖错误）**：写了 `try ... except Exception: return ""` 来防止崩溃，但不告诉模型到底出了什么错
  ──【具体推测：因为返回空字符串后，模型分不清“文件确实是空的”还是“我传的参数错了”，结果可能用完全一样的错误参数死循环重试或直接瞎编结论，缺乏【将具体错误原因喂回模型以便自愈】属性】──> **`非 A`（静默吞错）**

```mermaid
flowchart LR
    W["万物 (各类 Agent 工具分发异常处处理方式)"] -->|"具备: 拦截Exception保循环存活 且 返还明确可读错误助模型自愈"| Q["是否为 模型自愈型工具异常反馈 (A)"]
    P1["正例1: 捕获越界ValueError 返还{'error':'越界路径'}促模型改传合法路径"] -->|"保循环+促自愈"| A["A: 模型自愈型异常反馈"]
    P2["正例2: 捕获残缺JSON与未知工具名 返还明确错误描述JSON"] -->|"保循环+明确提示"| A
    N1["负例1: 不做try-except 模型传错参数直接抛TypeError崩出程序"] -->|"直接击穿宿主进程"| NA["非 A: 裸崩或吞错处理"]
    N2["负例2: try-except捕获异常后静默 return '' 不说明原因"] -->|"模型不知错在哪无法纠错"| NA
```

### 3. 易混淆概念边界关系总结

- **关系判定**：`模型自愈型工具异常反馈 (A)` 与 `裸崩退出 (B)`、`静默吞错 (C)` 属于**三元互斥关系**。只有 `A` 能在分布式、非确定性的大模型推理流中实现高鲁棒性。
- **判别分水岭对比表**：

| 异常处理模式 | 模型传错参数会崩溃吗 | 模型知道错在哪里吗 | 下一轮自愈成功率 |
| :--- | :--- | :--- | :--- |
| **自愈型反馈 (`A`)** | ❌ 不会 | ✅ 收到结构化 `{"error": ...}` | 高（模型会改参数重调） |
| **裸调不拦截 (`B`)** | ✅ 直接崩溃 | ❌ 进程已死 | 0% |
| **静默吞错返回空 (`C`)** | ❌ 不会 | ❌ 误以为结果为空 | 极低（易盲目重复或幻觉） |

### 4. 未见现象验证（巩固闭环）

请先用上层判别规则判断以下 2 个新现象是否属于 `A`：
1. **新场景 1**：模型调用 `read_code` 时不小心把 `start_line` 传成了字符串 `"ten"` 而不是整数，`dispatch_tool` 捕获 `TypeError` 并返回 `{"error": "start_line 必须是整数，当前触发 TypeError..."}`，下一轮模型果然改成了 `10`。
2. **新场景 2**：开发者偷懒在 `dispatch_tool` 里写了 `except BaseException:`，结果用户按下 `Ctrl+C`（触发 `KeyboardInterrupt`）想中断卡住的脚本时，竟然被当成工具错误序列化成 JSON 喂给了大模型继续跑！

<details>
<summary>💡 点击查看判别解析</summary>

1. **新场景 1 → `A`**：完美捕获了运行期参数类型异常并给出了清晰修正线索，模型成功自愈。
2. **新场景 2 → `非 A`（危险的宽泛异常吞没）**：注意上面判别规则特地写了**拦截应用层异常 `Exception`**，绝不能写 `except BaseException:`！`KeyboardInterrupt` 和 `SystemExit` 属于系统终止信号，必须放行透传出去让程序正常响应用户 `Ctrl+C` 中断。

</details>

---

## 四、 今日动手任务逐行拆解（`exercise.py` 实战指南）

打开 [exercise.py](file:///d:/Antigravity/Agent/days/day09_tool_schema_and_dispatch/exercise.py)，实现两个函数：

1. **`build_read_code_tool_schema() -> dict`**
   - 返回精确的 OpenAI 工具声明字典：
     - `"type": "function"`
     - `"function"`: 包含 `"name": "read_code"`、`"description": "..."`、`"parameters"`：
       - `"type": "object"`
       - `"properties"`: 定义 `"file_path"`（`"type": "string"`）、`"start_line"`（`"type": "integer"`）、`"end_line"`（`"type": "integer"`）
       - `"required": ["file_path", "start_line", "end_line"]`
2. **`dispatch_tool(name: str, arguments_json: str, registry: dict[str, Callable]) -> str`**
   - 第一步：检查 `if name not in registry:` -> `return json.dumps({"error": f"未知工具: {name}"}, ensure_ascii=False)`。
   - 第二步：`try: args = json.loads(arguments_json or "{}")`（捕获 `json.JSONDecodeError` 并返回 error JSON），再校验 `if not isinstance(args, dict):` 返回 error JSON。
   - 第三步：`try: result = registry[name](**args)`（捕获 `Exception` 返回 error JSON）。
   - 第四步：若 `isinstance(result, str)` 直接返回 `result`，否则 `return json.dumps(result, ensure_ascii=False)`。
- **验收边界陷阱提示**：
  - `verify.py` 会专门测试 `arguments_json = "{bad json"` 和未知工具名，必须保证不会抛未捕获异常且返回值可以被 `json.loads` 解析出 `"error"` 键。
  - 返回字典中文字段时记得传 `ensure_ascii=False`，否则中文会被转成 `\uXXXX` 影响阅读和调试。

---

## 五、 一键验收命令

```powershell
python practice.py day9
python practice.py day9 --solution
```
