# Day 08：结构化输出（Structured Output）—— 鲁棒提取与校验 JSON 报告

> **60m 节奏**：15m 原理 → 35m [exercise.py](file:///d:/Antigravity/Agent/days/day08_structured_json_output/exercise.py) → 10m 验收 ｜ **阅读**：《图解大模型》第 6 章后半（格式约束、思维链 CoT 与降幻觉）👉 [渐构精读](file:///d:/Antigravity/Agent/days/day08_structured_json_output/day08_图解大模型_渐构精读.md)

**目标**：实现第 ③ 层报告解析器——把大模型回复变成下游代码、桌面 UI 跳转与 Eval 可直接消费的强契约对象 `SimpleReport`。
- **承接第 1 周 → 项目拼装位置**：接过 **Day 07 `ask_llm` 返回的自然语言回复**，落地到 [src/report_schema.py](file:///d:/Antigravity/Agent/src/report_schema.py) —— 强制提取校验它定位出的 C++ `source_file`（如 `src/game_launcher.cpp`）与故障 `summary`，供桌面 UI 点击跳转源码及 **Day 13 自动化评测器**读取！
- **今日原理 ↔ 代码绑定**：模型分析复杂 C++ 死锁时常先吐一段 **CoT 推理文字**再给 ```` ```json ```` 块（或偶发漏可选字段），因此应用层解析器必须抗噪剥离并强校验核心 `.cpp` 路径非空。

---

## 一、大模型核心原理：思维链（Chain-of-Thought, CoT）与受限解码（Constrained Decoding）

- **第一性原理（First Principles）**：
  - Transformer 单步前向计算深度固定 → 复杂多跳归因必须靠**先吐出中间推理词元（CoT / Scratchpad）放进上下文**当“外置工作内存”，后面吐结论 Token 时才能通过自注意力读取前面的推导结果。
  - 纯靠 Prompt 写“只准输出 JSON”是软概率约束；**受限解码（Constrained Decoding / Grammar）**是在采样前用有限状态机（FSM）把破坏 JSON 语法的候选 Token 概率硬置为 `0`。
- **C++ 类比**：CoT ≈ 递归/复杂计算前先在**栈缓冲（Scratchpad Buffer）写中间变量**；受限解码 ≈ **编译期 BNF 语法分析器逐字符过滤非法输入**。

| 类比缺陷（Limitation） | 真实 LLM 行为与避坑 |
| :--- | :--- |
| 语法合法 ≠ 语义/业务合法 | 受限解码能 100% 保证括号引号闭合，但拦不住模型输出 `{"summary": "", "source_file": "不存在.cpp"}` 或撞上 `max_tokens` 半截断流 |
| 先锁死结果字段会压扁推理（CoT 冲突） | 若 JSON 第 1 个字段就是 `"category"` 且无思考草稿，模型被迫在推理前先拍脑袋定结论；**Schema 应把 `"reasoning"` 字段排在结论字段前面**（或允许先思考再输出 ```` ```json ```` 围栏） |
| CoT 文字 ≠ 模型真实内部电路 | 思维链偶尔会出现“先暗定答案再编造合理化借口（Post-hoc Rationalization）”，最终仍须靠源码行号证据硬校验 |

**概念靶图（Concept Target Diagram）：是否为 `受限解码 Constrained Decoding (A)`**
- **上层规则**：`万物` → 在推理引擎**采样阶段利用形式语法状态机（FSM / CFG / Regex）实时屏蔽（Mask）违反目标语法的候选 Token** = `A`；否则 = `非 A`。
- **下层正负例**：
  - 正例 1：`llama-server` / OpenAI 开启 `response_format={"type": "json_schema", ...}`，在生成 `{"confidence": ` 后将非 `"高"|"中"|"低"` 枚举词元的采样概率全部置 `0` → 引擎侧 FSM 实时掩码 → `A`
  - 正例 2：vLLM 挂载 `xgrammar` / `Outlines` 正则语法器，强制模型只能按 `^L\d{4}$` 格式吐出行号 → 采样前屏蔽非法 Token → `A`
  - 反例 1：在 System Prompt 里连写三遍“求求你只输出合法 JSON，不要加任何解释！” → 仅改变先验概率，未在采样器层屏蔽非法 Token → `非 A`（软提示约束）
  - 反例 2：模型吐完一整段带 ```` ```json ```` 的自由文本后，Python 用正则 + `Pydantic` 解析校验，失败则报错重试 → 事后应用层校验，非采样期掩码 → `非 A`（事后解析校验）

**相似概念解释**：
- **思维链（Chain-of-Thought, CoT） vs 推理模型思考块（Reasoning `<think>`）**：两者都用中间草稿 Token 换取推理深度；前者靠 Prompt/字段引导，后者经强化学习（RL）原生训练出长思考链。
- **JSON 模式（JSON Mode） vs 结构化输出（Structured Outputs / JSON Schema）**：JSON Mode 只保证“是个合法 JSON”（键名可能乱写）；Structured Outputs 进一步强制符合指定字段名、类型与枚举。
- **纵深配合**：线上最佳实践是 **“引擎侧 Schema 约束（防语法错）+ 应用层 `parse_llm_report` 抗噪与业务非空校验（兼容无受限解码的第三方模型并拦空壳值）”**。

<details><summary>自测：把 JSON Schema 设计为 `{"is_bug": bool, "analysis": str}`，发现准确率不如 `{"analysis": str, "is_bug": bool}`。为什么？</summary>

自回归从左到右逐字生成：前者强迫模型在第 1 个字段还没展开分析时就先定死 `true/false`，后面 `analysis` 只能硬圆；后者让 `analysis` 充当 CoT 草稿后再填 `is_bug`。

</details>

---

## 二、C++ → Python 类比与缺陷

把模型返回文本当成 **串口/TCP 收到的带噪数据帧（Noisy Frame）**：剥除帧头尾噪音（围栏/客套话）→ 反序列化（Deserialization）→ 校验业务不变量（Invariant Assertion）。

```cpp
auto l = raw.find('{'), r = raw.rfind('}');
if (l == std::string::npos || r <= l) throw std::invalid_argument("No JSON found");
auto data = nlohmann::json::parse(raw.substr(l, r - l + 1));
```

```python
fence = JSON_FENCE_RE.search(text)
candidate = fence.group(1) if fence else text[text.find("{") : text.rfind("}") + 1]
data = json.loads(candidate)
```

| C++ 类比 | ⚠️ 类比缺陷 | 踩坑点 |
| :--- | :--- | :--- |
| 串口帧头有固定魔数（`0xAA 0x55`） | 模型无硬帧头：常带前置 CoT 思考、```` ```json ```` 围栏，或因 `finish_reason="length"` 缺右括号 `}` | 优先取 ```` ```json ```` 围栏，再兜底首尾 `{...}`，异常统一转 `ValueError` |
| `json.loads` 成功 ≈ 数据可用 | `{"summary": "", "source_file": ""}` 或 `[1, 2]` 语法完全合法，但会打崩下游 UI 跳转 | 必验 `isinstance(data, dict)` + 必填字段 `.strip()` 非空 |

---

## 三、工程概念靶图：是否为 `业务契约完备的结构化解析（Contract-Complete Structured Parsing） (A)`

- **上层规则**：`万物` → 同时具备 **【抗包裹噪声剥离提取 + JSON 语法与顶层 `dict` 校验 + 必填字段非空校验 + 可选字段默认值兜底】** = `A`；缺一 = `非 A`。
- **下层正负例**：
  - 正例 1：剥离 `"好的：\n```json\n{...}\n```"`，验 `summary`/`source_file` 非空，缺失 `confidence` 补 `"中"` → 四项俱全 → `A`
  - 正例 2：裸 JSON 经顶层 `dict` 与必填非空校验后映射为 `SimpleReport` → 四项俱全 → `A`
  - 反例 1：只调 `json.loads()` 直接放行 `{"summary": "", "source_file": "a.cpp"}` 或 `[1, 2]` → 缺类型与业务非空校验 → `非 A`
  - 反例 2：裸调 `json.loads(raw_text)` 不剥围栏 → 遇 ```` ```json ```` 直接崩 → `非 A`

**相似概念解释与收益-短处权衡（Trade-offs）**：
- **仅语法校验（Syntax-Only Parsing）**：只管 JSON 格式合法，不管顶层是不是对象、关键字段是不是空串/`null`。
- **运行期模式校验（Runtime Schema Validation，如 `Pydantic`）**：主工程 [src/report_schema.py](file:///d:/Antigravity/Agent/src/report_schema.py) 用手写契约解析器实现零依赖校验；生产大型工程中也常用 `Pydantic BaseModel` 自动完成类型转换与必填校验。

| 本节技术方案 | 核心好处（收益 Pros） | 固有短处与连带代价（短板 Cons） |
| :--- | :--- | :--- |
| **强制 JSON 结构化输出 / 受限解码 + 前置 `reasoning` 字段** | 100% 保证 JSON 语法闭合与字段类型契约，供桌面 UI 跳转与自动化 Eval 直接消费；前置 `reasoning` 避免模型未思考先拍脑袋定结论。 | 1. **格式税损智（Format Tax）**：强迫模型在 JSON 字符串内一边推理复杂 C++ 死锁一边兼顾 `\"`、Windows 路径 `\\` 与 `\n` 转义，会分散注意力降低深度推理上限（常弱于“自由思考 + 二段式提取”）。<br>2. **Token 账单与首屏延迟翻倍**：长 `reasoning` 字段吐完前下游拿不到 `summary` 核心结论，且引擎侧 FSM 语法掩码会增加每步采样计算开销。 |
| **围栏正则提取 + 首尾 `{...}` 切片兜底** | 零第三方依赖，兼容不支持原生 `json_schema` 受限解码的各类开源/私有模型接口。 | **多花括号跨块误拼风险**：若模型未加 ```` ```json ```` 围栏，且在前置分析文字中顺手写了 C++ 代码块（如 `if (err) { return; }`）再输出裸 JSON，`find("{") ~ rfind("}")` 会把两处花括号贪婪拼成非法字符串导致解析报错。 |

<details><summary>自测：模型返回 `{"summary": "死锁", "source_file": "a.cpp", "confidence": null}`，用 `data.get("confidence", "中")` 兜底会得到 `"中"` 吗？</summary>

不会！键存在且值为 `None` 时 `dict.get` 会直接返回 `None`；必须写 `data.get("confidence") or "中"` 才能同时兜住缺失、`None` 和 `""`。

</details>

---

## 四、动手任务（`exercise.py`，35m —— 含端到端串联）

实现 `parse_llm_report(raw_text) -> SimpleReport`（`JSON_FENCE_RE` 与 `SimpleReport` 已就绪）：
1. **提取载荷**：优先 `JSON_FENCE_RE.search(raw_text.strip())` 取 `group(1)`；否则截取首个 `{` 到末个 `}`（无则 `raise ValueError`）。
2. **反序列化与类型校验**：`json.loads(candidate)`（捕获 `JSONDecodeError` 转 `ValueError`），并验 `isinstance(data, dict)`。
3. **必填非空与默认兜底**：`summary` 与 `source_file` `.strip()` 为空则抛 `ValueError`；`category` / `confidence` 用 `or "未知"` / `or "中"` 补默认。
- 完成后可运行 `python days/day08_structured_json_output/exercise.py` 体验“读磁盘日志 → 模拟模型带围栏回复 → 解析为强类型报告”全流程。

---

## 五、验收与笔记（10m）

```powershell
python practice.py day8            # 验收并查看实际解析输出
python practice.py day8 --solution # 对照参考答案
```

**3 行笔记**：① Schema 中把推理草稿字段放在结论字段前；② 受限解码保语法、应用层校验保业务非空；③ 明天做 Day 09 工具 ACI 设计与自愈分发。
