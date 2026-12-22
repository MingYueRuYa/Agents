# Day 08：结构化输出 —— 从模型回复中鲁棒提取与校验 JSON 报告

> **今日耗时预算**：60 分钟（15 分钟原理 + 35 分钟编码 + 10 分钟验收与思考）

---

## 一、 今日目标与系统位置

来到第 ③ 层（结构化报告层）！
如果你要把 AI 诊断结果接入公司内部的工单系统、Qt 桌面界面（点击证据直接跳转到对应 C++ 文件第 X 行）、或者做自动化 Eval 打分，**纯自然语言散文是没法直接被下游代码消费的**，你必须拿到严格的 JSON 对象。

但现实中的大模型很“调皮”：就算你让它“只输出 JSON”，它也经常在前面客气一句 `“好的，分析结果如下：”`，并用 ```` ```json ... ``` ```` 代码块包住，甚至偶尔漏掉某个非关键字段。今天我们要写一个**工程级抗噪 JSON 解析与契约校验器**。

---

## 二、 Windows C++ 开发者深度类比（含代码对照）

把模型输出文本当成**从串口或 TCP Socket 收到的一包带噪音的数据帧**：
1. **剥离前后导噪音（Frame Delimiting）**：就像找帧头 `0xAA 0x55` 和帧尾一样，先尝试用正则提取 Markdown ```` ```json ... ``` ```` 围栏里的内容；如果没有围栏，再扫描第一个 `{` 到最后一个 `}` 之间的有效载荷。
2. **反序列化（Deserialization）**：`json.loads()` 把文本字节流转成 Python `dict`。
3. **业务不变量校验（Invariant Assertion）**：JSON 语法合法不代表业务合法！如果模型返回了 `{"summary": "", "source_file": ""}` 这种空壳 JSON，必须在解析层直接当成解析失败拦截（抛出 `ValueError`），同时为可省略的 `confidence` 补上默认值 `"中"`。

### C++17 vs Python 并列代码对照

```cpp
// C++ 思维：提取帧载荷 -> nlohmann::json::parse -> 校验必填字段非空
std::string ExtractPayload(const std::string& raw) {
    auto l = raw.find('{');
    auto r = raw.rfind('}');
    if (l == std::string::npos || r <= l) throw std::invalid_argument("No JSON found");
    return raw.substr(l, r - l + 1);
}
```

```python
# Python 写法：优先匹配 ```json ... ``` 围栏，再兜底截取 { ... }
fence = JSON_FENCE_RE.search(text)
candidate = fence.group(1) if fence else text[text.find("{") : text.rfind("}") + 1]
data = json.loads(candidate)
```

---

## 三、 新概念精讲：《学习观》概念靶图

很多初学者写了 `json.loads(resp.content)` 一跑通就以为搞定了结构化输出，直到上线后被空字段和 Markdown 围栏轮番打崩。下面用概念靶图厘清「业务契约完备的结构化报告」。

### 1. 上层：判别规则（共象层）

> **万物** ──【如果某解析器对模型返回文本的处理同时具备 **【先抗包裹噪声剥离提取有效载荷、再验证 JSON 语法与顶层为对象类型、进而校验必填业务字段非空并对可选字段补齐默认值】**，则归为 `业务契约完备的结构化解析 (A)`；如果不具备该共有属性，则归为 `非 A`】──> **是否为 业务契约完备的结构化解析 (A)**

### 2. 下层：正负例与具体推测（对象层）

- **正例 1**：模型回复 `"好的，分析结果如下：\n```json\n{\"summary\": \"IPC 死锁\", \"category\": \"同步阻塞\", \"source_file\": \"src/game_launcher.cpp\"}\n```\n以上请参考。"`，解析器先剥除前导废话与围栏，校验 `summary` 和 `source_file` 均非空，并把缺失的可选字段 `confidence` 自动补齐为 `"中"`，返回 `SimpleReport`
  ──【具体推测：因为同时完成了抗围栏噪声提取、JSON 合法解析、必填字段非空校验与可选字段默认值补齐，完全具备全部【共有属性】】──> **`A`**
- **正例 2**：模型直接返回裸 JSON 字符串 `'{"summary": "权限拒绝", "category": "安全拦截", "source_file": "src/game_launcher.cpp", "confidence": "高"}'`，解析器验证顶层为 `dict` 且核心字段非空后精确映射到 `SimpleReport`
  ──【具体推测：因为经由完整的多层校验通道确认顶层类型与所有业务必填字段契约有效，具备全部【共有属性】】──> **`A`**
- **负例 1（易混淆边界 B：仅语法合法的空壳放行）**：模型返回 `'{"summary": "", "source_file": "a.cpp"}'` 或顶层数组 `'[1, 2, 3]'`，某解析器只包了一层 `json.loads()` 不抛异常就直接放行下游使用
  ──【具体推测：因为虽然 JSON 语法完全合法，但允许空字符串 `summary` 或错误顶层类型流向下游界面/评测器，缺乏【顶层类型校验与必填业务字段非空校验】属性】──> **`非 A`（仅语法校验）**
- **负例 2（易混淆边界 C：脆弱的裸 `json.loads(raw_text)`）**：要求模型“只准输出 JSON”，代码里直接写 `data = json.loads(raw_text)` 没有任何围栏/废话剥离
  ──【具体推测：因为只要模型在开头多回了一个 `"好的："` 或包了一层 Markdown 代码块就会立刻触发 `JSONDecodeError` 崩溃，缺乏【抗包裹噪声剥离提取】属性】──> **`非 A`（脆弱直接反序列化）**

```mermaid
flowchart LR
    W["万物 (各类 LLM 输出 JSON 解析逻辑)"] -->|"具备: 抗噪提取 + JSON语法与对象类型校验 + 必填非空 + 默认值补齐"| Q["是否为 业务契约完备的结构化解析 (A)"]
    P1["正例1: 剥离前后废话与```json围栏 校验必填并补默认confidence='中'"] -->|"抗噪+契约校验+默认值"| A["A: 业务契约完备的结构化解析"]
    P2["正例2: 校验裸JSON顶层为dict且必填非空后映射SimpleReport"] -->|"语法+业务契约完备"| A
    N1["负例1: 直接放行 {'summary': '', 'source_file': 'a.cpp'}"] -->|"只验JSON语法 放行空壳业务字段"| NA["非 A: 脆弱或残缺解析"]
    N2["负例2: 直接 json.loads(raw_text) 不处理围栏与前导文本"] -->|"遇Markdown围栏直接崩溃"| NA
```

### 3. 易混淆概念边界关系总结

- **关系判定**：`业务契约完备的结构化解析 (A)` 在防御纵深上**严格包含并超越** `仅语法合法解析 (B)` 与 `裸字符串反序列化 (C)`。工程中常使用 `Pydantic BaseModel` 来自动化实现第三层的类型与必填校验。
- **判别分水岭对比表**：

| 解析层能力 | 能否抗 ```` ```json ```` 废话 | 能否拦住 `[1,2]` 或空 `summary` | 缺失非必填字段会崩吗 |
| :--- | :--- | :--- | :--- |
| **完备结构化解析 (`A`)** | ✅ 围栏正则 + `{...}` 兜底 | ✅ 校验 `isinstance(dict)` + 非空 | ❌ 自动补默认值 |
| **仅 `json.loads` (`C`)** | ❌ 遇任何废话直接崩 | ❌ 返回 `list` 也放行 | ❌ 取键时抛 `KeyError` |

### 4. 未见现象验证（巩固闭环）

请先用上层判别规则判断以下 2 个新现象是否属于 `A`：
1. **新场景 1**：大模型回复了不带围栏但前后有汉字的内容：`"经过排查结果如下：\n{\"summary\":\"缺少VC运行库\",\"source_file\":\"src/patch_verifier.cpp\"}\n希望能帮到你"`，解析器截取第一个 `{` 到最后一个 `}` 成功解析，并给缺失的 `category` 和 `confidence` 补上默认值 `"未知"`、`"中"`。
2. **新场景 2**：大模型返回了 `{"summary": "未知原因", "source_file": ""}`，解析函数只检查了 `"source_file" in data`（键存在即放行），结果前端 UI 收到空文件名跳转报错。

<details>
<summary>💡 点击查看判别解析</summary>

1. **新场景 1 → `A`**：没有 Markdown 围栏也能用 `{...}` 边界成功剥离前后汉字，校验核心字段非空并优雅补齐可选字段默认值。
2. **新场景 2 → `非 A`**：只检查键是否存在（`in data`）而不检查值是否非空（`.strip()`），放行了空壳字段，违背了“必填业务字段非空校验”的共有属性。

</details>

---

## 四、 今日动手任务逐行拆解（`exercise.py` 实战指南）

打开 [exercise.py](file:///d:/Antigravity/Agent/days/day08_structured_json_output/exercise.py)，`JSON_FENCE_RE` 和 `SimpleReport` 已就绪，请按 4 步完成 `parse_llm_report(raw_text: str) -> SimpleReport`：

1. **提取候选 JSON 字符串**：
   - 先用 `fence = JSON_FENCE_RE.search(raw_text.strip())`。若命中，取 `candidate = fence.group(1)`。
   - 若未命中，找 `start = text.find("{")` 和 `end = text.rfind("}")`；如果 `start == -1 or end <= start`，直接 `raise ValueError("未找到 JSON 对象")`，否则取 `text[start : end + 1]`。
2. **反序列化与顶层类型检查**：
   - `try: data = json.loads(candidate)`，捕获 `json.JSONDecodeError` 统一转为 `raise ValueError(...)`。
   - 检查 `if not isinstance(data, dict): raise ValueError(...)`。
3. **校验必填业务字段非空**：
   - `summary = str(data.get("summary", "")).strip()`
   - `source_file = str(data.get("source_file", "")).strip()`
   - `if not summary or not source_file: raise ValueError(...)`
4. **填充可选字段默认值并构造返回**：
   - `category = str(data.get("category") or "未知").strip()`
   - `confidence = str(data.get("confidence") or "中").strip()`
   - 返回 `SimpleReport(summary=summary, category=category, source_file=source_file, confidence=confidence)`。
- **验收边界陷阱提示**：
  - 注意用 `data.get("confidence") or "中"` 而不是 `data.get("confidence", "中")`——因为模型有时会显式返回 `{"confidence": null}` 或 `{"confidence": ""}`，用 `or "中"` 能把 `None` 和空串也一起兜住！

---

## 五、 一键验收命令

```powershell
python practice.py day8
python practice.py day8 --solution
```
