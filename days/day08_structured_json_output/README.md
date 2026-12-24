# Day 08：结构化输出（Structured Output）—— 鲁棒提取与校验 JSON 报告

> **60m 节奏**：15m 原理 → 35m [exercise.py](file:///d:/Antigravity/Agent/days/day08_structured_json_output/exercise.py) → 10m 验收 ｜ **阅读**：《图解大模型》第 6 章后半（格式约束、CoT 与降幻觉）

**目标**：实现第 ③ 层报告解析器——把大模型回复变成下游代码/UI/Eval 可直接消费的严格 JSON 对象（`SimpleReport`）。

---

## 一、C++ 类比与 ⚠️ 类比缺陷

把模型输出当成 **TCP/串口收到的带噪数据帧（Noisy Frame）**：剥除帧头尾噪音（Markdown 围栏）→ 反序列化（Deserialization）→ 校验业务不变量（Invariant Assertion）。

```cpp
// C++：截取首尾 { ... } -> nlohmann::json::parse -> 校验必填非空
auto l = raw.find('{'), r = raw.rfind('}');
if (l == std::string::npos || r <= l) throw std::invalid_argument("No JSON found");
return raw.substr(l, r - l + 1);
```

```python
fence = JSON_FENCE_RE.search(text)
candidate = fence.group(1) if fence else text[text.find("{") : text.rfind("}") + 1]
data = json.loads(candidate)
```

| 类比缺陷（Limitation） | 真实 LLM 行为 |
| :--- | :--- |
| 串口帧头有固定字节（如 `0xAA 0x55`） | 大模型无硬帧头：常多回 `"好的，结果如下："`、```` ```json ```` 或截断半截（`finish_reason="length"`） |
| 语法校验 ≠ 业务校验 | `{"summary": "", "source_file": ""}` 语法完全合法，但会打崩下游 UI 跳转 |

---

## 二、工程概念靶图（Concept Target Diagram）：是否为 `业务契约完备的结构化解析（Contract-Complete Structured Parsing） (A)`

- **上层规则**：`万物` → 同时具备 **【抗包裹噪声剥离提取 + JSON 语法与顶层 `dict` 类型校验 + 必填字段非空校验 + 可选字段默认值补齐】** = `A`；否则 = `非 A`。
- **下层正负例**：
  - 正例 1：`"好的：\n```json\n{\"summary\":\"IPC 死锁\",\"category\":\"同步阻塞\",\"source_file\":\"src/game_launcher.cpp\"}\n```"` 剥离围栏与废话，验必填非空，补默认 `confidence="中"` → 四项俱全 → `A`
  - 正例 2：裸 JSON 经顶层 `isinstance(dict)` 与必填非空校验后映射为 `SimpleReport` → 四项俱全 → `A`
  - 反例 1：只包一层 `json.loads()`，直接放行 `{"summary": "", "source_file": "a.cpp"}` 或数组 `[1, 2, 3]` → 缺类型与业务非空校验 → `非 A`
  - 反例 2：裸调 `json.loads(raw_text)`，不剥离围栏与前导文本 → 遇 ```` ```json ```` 直接 `JSONDecodeError` → `非 A`

**相似概念解释**：
- **仅语法校验（Syntax-Only Parsing）**：只确保符合 JSON 语法规范，不检查顶层类型或必填字段是否为空字符串/`null`。
- **模式校验（Schema Validation，如 `Pydantic`）**：在反序列化之上自动做字段类型、必填项、枚举值与默认值的运行期强校验。
- **受限解码 / 约束解码（Constrained Decoding / Grammar）**：推理引擎侧在采样前用有限状态机（FSM）将破坏 JSON 语法的 Token 概率置 0，从源头避免格式错误。
- **思维链（Chain-of-Thought, CoT）**：让模型先输出推理过程再给结论（注意：若直接塞进 JSON 字段或先推理后围栏，剥离层必须能容忍前置思考文字）。

<details><summary>自测：大模型返回 `{"summary": "未知原因", "source_file": ""}`，代码只检查 `"source_file" in data` 即放行，属 `A` 吗？</summary>

`非 A`。键存在（`in data`）不等于值非空（`.strip()`），放行空文件名会导致下游跳转报错。

</details>

---

## 三、动手任务（`exercise.py`，35m）

实现 `parse_llm_report(raw_text) -> SimpleReport`（`JSON_FENCE_RE` 与 `SimpleReport` 已就绪）：
1. **提取载荷**：优先 `JSON_FENCE_RE.search(raw_text.strip())` 取 `group(1)`；否则截取首个 `{` 到末个 `}`（无则 `raise ValueError`）。
2. **反序列化与类型校验**：`json.loads(candidate)`（`JSONDecodeError` 转 `ValueError`），并验 `isinstance(data, dict)`。
3. **必填非空**：`summary` 与 `source_file` 均须 `.strip()` 非空，否则 `raise ValueError`。
4. **默认值兜底**：`category = str(data.get("category") or "未知").strip()`、`confidence = str(data.get("confidence") or "中").strip()`（用 `or` 同时兜住 `null` 和 `""`）。

---

## 四、验收与笔记（10m）

```powershell
python practice.py day8            # 验收 exercise.py
python practice.py day8 --solution # 对照参考答案
```

**3 行笔记**：① 语法合法≠业务合法；② 用 `data.get(k) or default` 同时兜 `None` 和 `""`；③ 明天做 Day 09 Function Calling 工具 Schema 与安全分发。
