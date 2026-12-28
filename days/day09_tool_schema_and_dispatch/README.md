# Day 09：函数调用（Function Calling）（上）—— 工具 Schema 与安全分发器

> **60m 节奏**：15m 原理 → 35m [exercise.py](file:///d:/Antigravity/Agent/days/day09_tool_schema_and_dispatch/exercise.py) → 10m 验收 ｜ **阅读**：Anthropic《Building Effective Agents》前半（Workflow vs Agent 与 ACI 工具防呆设计）👉 [渐构精读](file:///d:/Antigravity/Agent/days/day09_tool_schema_and_dispatch/day09_图解大模型_渐构精读.md)

**目标**：掌握 **函数调用（Function Calling / Tool Calling）** 协议本质与 **ACI 工具接口设计**，编写工具 JSON Schema 与可促模型自愈的安全分发器 `dispatch_tool`。
- **承接第 1 周 → 项目拼装位置**：把你在 **Day 05 写好的 `safe_read_cpp`（读本机 C++ 源码）** 和 **Day 06 `find_matching_macro`（日志反查源码行）** 真正暴露给大模型！对应 [src/agent.py](file:///d:/Antigravity/Agent/src/agent.py) 的工具声明与本地路由分发层。
- **今日原理 ↔ 代码绑定**：Day 07 里 C++ 源码还得靠人手工挑出来塞进 Prompt；今天用 **ACI 防呆 Schema + 自愈错误分发** 给第 1 周的本地工具装上标准插头（比如模型传了 `../README.md` 触发 Day 05 的 `ValueError` 时，转成可读 JSON 让模型下轮自动改传 `src/game_launcher.cpp`）。

---

## 一、大模型核心原理：智能体-计算机接口（Agent-Computer Interface, ACI）与防呆设计

- **第一性原理（First Principles）**：
  - **云端/推理侧 LLM 永不直接执行本机代码**！所谓调用工具，只是模型看懂你传的 `tools` JSON Schema 后，吐出一段 `tool_calls=[{name, arguments}]` 文本并停机（`finish_reason="tool_calls"`），由宿主进程本地执行后再作为 `role="tool"` 消息喂回下一轮。
  - Anthropic 核心洞见：**花在打磨 ACI（工具签名、描述、防错反馈）上的精力，回报率远高于反复雕花 System Prompt**——因为模型只能靠工具名、参数说明和报错返回值来认识外部世界。
- **C++ 类比**：Tool Schema ≈ **给外部调用者看的 `.h` 头文件 / IDL 接口契约**；ACI 防呆（Poka-Yoke）≈ **强类型防误用 API 设计（如用 `std::chrono::milliseconds` 代替裸 `int`）**。

| 类比缺陷（Limitation） | 真实 ACI 设计准则（与写给人的 C++ API 相反！） |
| :--- | :--- |
| C++ API 偏爱精简缩写与位掩码（`flags = 0x04 \| 0x10`） | 给 LLM 的参数必须**语义自解释、扁平化、显式枚举**（绝不用魔法数字位掩码，用 `"level": "ERROR"`） |
| C++ 底层接口常让调用方自己算偏移量/行差 | 不要让不擅长算术的 LLM 算字节偏移或 diff 行数，接口应直接收 `start_line` / `end_line` 并自动夹紧范围 |
| 传统 RPC 报错返回错误码 `ERR_4002` 即可 | 模型看不懂私有裸错误码！工具报错必须返回**带修正指引的可读文本**（如 `"file_path 必须是相对仓库根目录的路径，请去掉前缀 ../"`） |

**概念靶图（Concept Target Diagram）：是否为 `防呆型智能体工具接口 Poka-Yoke ACI (A)`**
- **上层规则**：`万物` → 工具的 Schema 与返回值具备 **【参数名与边界约束自解释（降低模型首次传参出错率）+ 失败时返回具体可读修正提示（支持下轮自我纠错）】** = `A`；否则 = `非 A`。
- **下层正负例**：
  - 正例 1：`read_code(file_path, start_line, end_line)` 明确注明“相对仓库根目录路径，行号从 1 开始，单次最多返回 40 行”，传错路径时返回 `{"error": "拒绝越界路径 '../a'，请传入如 'src/main.cpp' 的仓库内相对路径"}` → 契约清晰+可读纠错提示 → `A`
  - 正例 2：`grep_code(pattern)` 自动忽略 `.git` 目录并截断前 20 条，结果超限时附带提示 `"已截断前 20 条，请缩小关键词范围"` → 防爆窗+引导下一步动作 → `A`
  - 反例 1：定义 `op(m: int, p: str, a: int, b: int)`，注释全空，失败只返回 `{"code": -3}` → 参数缩写无语义且错误码不可读，模型只能瞎猜 → `非 A`
  - 反例 2：直接把 `bash(cmd: str)` 裸露给诊断 Agent 去查代码，无路径限制也无输出行数截断 → 自由度过高易读爆上下文或执行危险命令 → `非 A`

**相似概念解释**：
- **人机界面（Human-Computer Interface, HCI） vs 智能体-计算机接口（ACI）**：HCI 面向人的视觉点击与记忆，ACI 面向无状态 Token 模型的上下文阅读与少算术容错。
- **函数调用（Function Calling） vs 模型上下文协议（Model Context Protocol, MCP）**：Function Calling 是单次模型 API 层的工具 JSON 约定；MCP 是把本地/远程工具服务标准化暴露给任意 AI 客户端的通用传输协议（阶段四实战）。

<details><summary>自测：给 Agent 设计源码修改工具，方案甲要求传入“修改起始字符绝对字节偏移 offset 与字节长度 len”；方案乙要求传入“原代码精确片段 target_text 与替换片段 replacement”。哪个符合 `A（Poka-Yoke ACI）`？</summary>

方案乙（`A`）。BPE 分词下的大模型根本数不准字符/字节偏移（Day 03 原理），方案甲必频繁改错位置；方案乙顺应模型擅长文本搬运的天性且可在找不到唯一匹配时报错提示。

</details>

---

## 二、C++ → Python 类比与缺陷

| Function Calling 组件 | Windows C++ 类比 | 真实运行位置 |
| :--- | :--- | :--- |
| Tool JSON Schema | `.h` 函数声明 / IDL 定义 | 随请求发给云端模型“阅读” |
| 模型返回的 `tool_calls` | 远程发回的 RPC 请求报文 | 仅是一段文本指令，未执行 |
| `dispatch_tool()` 分发器 | 本机 `WndProc` / RPC `DispatchTable` | **仅在本机宿主进程运行** |

```python
if name not in registry:
    return json.dumps({"error": f"未知工具: {name}"}, ensure_ascii=False)
try:
    args = json.loads(arguments_json or "{}")
    result = registry[name](**args)
except Exception as exc:
    return json.dumps({"error": f"工具执行异常: {exc}"}, ensure_ascii=False)
```

| C++ 类比 | ⚠️ 类比缺陷 | 踩坑点 |
| :--- | :--- | :--- |
| 传统 RPC 客户端按 IDL 编译期强校验 | 模型可能幻觉出不存在的工具名、少传必填键或吐半截损坏 JSON `"{bad"` | 分发器必须兜底未知工具、`JSONDecodeError`、非 `dict` 参数与业务 `Exception` |

---

## 三、工程概念靶图：是否为 `模型自愈型工具异常反馈（Self-Healing Tool Error Feedback） (A)`

- **上层规则**：`万物` → 遇幻觉参数或业务异常时，**仅拦截应用层 `Exception` 保宿主循环存活 + 将具体错误原因包装为结构化文本喂回模型促其纠错重试** = `A`；否则 = `非 A`。
- **下层正负例**：
  - 正例 1：`read_code("../README.md")` 抛 `ValueError`，分发器返回 `{"error": "工具执行异常: 越界路径"}`，模型下轮改传 `"src/game_launcher.cpp"` → 保循环+促自愈 → `A`
  - 正例 2：收到损坏参数 `"{bad json"` 或未知工具 `"search_google"`，返回明确 `{"error": ...}` JSON → 保循环+可读线索 → `A`
  - 反例 1：不包 `try-except`，参数键拼错抛 `TypeError` 直接崩出宿主进程 → 击穿主循环 → `非 A`
  - 反例 2：`except Exception: return ""` 静默返回空串，或写 `except BaseException:` 把 `Ctrl+C` (`KeyboardInterrupt`) 也吞掉 → 掩盖错误或劫持系统终止信号 → `非 A`

**相似概念解释与收益-短处权衡（Trade-offs）**：
- **无保护裸调用（Uncaught Dispatch）**：任由工具异常向上炸穿进程，导致前几步已花钱收集的上下文全丢。
- **静默吞错（Silent Swallowing）**：返回空串让模型误以为“文件本身为空”，诱发死循环或幻觉。
- **`Exception` vs `BaseException`**：`KeyboardInterrupt` 与 `SystemExit` 直接继承自 `BaseException`，业务分发器**只能捕获 `Exception`**。

| 本节 ACI 与分发机制 | 核心好处（收益 Pros） | 固有短处与连带代价（短板 Cons） |
| :--- | :--- | :--- |
| **详尽自解释的 Poka-Yoke Tool Schema** | 降低模型算术与猜参负担，大幅提升单工具首次调用准确率。 | **常驻上下文税与多工具混淆**：`tools` 定义在 Agent 循环**每一轮请求中都会全量重传计费**；描述越长、挂载工具越多（如 >15 个），不仅持续挤占留给源码/日志的窗口，还会导致相似工具选错率陡增（Tool Confusion）。 |
| **`dispatch_tool` 捕 `Exception` 转 JSON 促模型自愈** | 保住宿主循环不崩溃，让模型看懂越界/类型报错后在下轮自动改参重试。 | **掩盖宿主自身 Bug 并诱发空转烧钱**：一刀切捕获 `Exception` 会把“模型传错参数（可自愈）”与“宿主代码内部 Bug（如 `NameError`）或磁盘/权限硬故障（不可自愈）”混为一谈喂给模型，误导模型反复换参白烧多轮 Token，且掩盖了本该立即告警的后端缺陷。 |

<details><summary>自测：模型把 `start_line` 传成字符串 `"10"` 触发 `TypeError`，`dispatch_tool` 返回 `{"error": "工具执行异常: ..."}` 让模型下轮改成整数 `10`。属 `A` 吗？</summary>

`A`。保住了主循环并提供了清晰的运行期类型纠错反馈。

</details>

---

## 四、动手任务（`exercise.py`，35m —— 含端到端串联）

1. `build_read_code_tool_schema() -> dict`：返回标准 OpenAI Tool Schema（`"type": "function"`，`name="read_code"`，`properties` 含 `file_path: string`、`start_line: integer`、`end_line: integer` 及 `required`）。
2. `dispatch_tool(name, arguments_json, registry) -> str`：查工具名 → `json.loads(arguments_json or "{}")` 并验 `dict` → 调 `registry[name](**args)`（仅捕 `Exception`）→ 非 `str` 结果用 `json.dumps(..., ensure_ascii=False)` 返回。
- 完成后可运行 `python days/day09_tool_schema_and_dispatch/exercise.py` 查看绑定真实 Day 05 `safe_read_cpp` 读磁盘 C++ 源码与越界自愈反馈的完整流程。

---

## 五、验收与笔记（10m）

```powershell
python practice.py day9            # 验收并查看 Schema 与 4 类分发输出
python practice.py day9 --solution # 对照参考答案
```

**3 行笔记**：① 打磨 ACI 工具防呆接口比死磕 Prompt 更有效；② 分发器只捕 `Exception` 并返可读 `{"error": ...}`；③ 明天手写 30 行 Day 10 Agent Loop。
