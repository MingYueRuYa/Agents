# Day 02：正则命名捕获与 dataclass —— 日志行转强类型结构体

> **60m 节奏**：15m 原理 → 35m [exercise.py](file:///d:/Antigravity/Agent/days/day02_log_line_regex/exercise.py) → 10m 验收 ｜ **阅读**：《图解大模型》第 1 章后半（判别 vs 生成）

**目标**：把每行纯文本拆成带字段名的 `ParsedLog`（`line_no`/`pid`/`level`/`tag`/`message`），供后续会话切分和源码反查使用。

---

## 一、大模型核心原理：判别模型 vs 生成模型

- **第一性原理**：判别模型只学类别边界 `P(y|x)`（输出封闭标签/分数，廉价可控）；生成模型学条件分布 `P(下一个词|上下文)`（开放采样新序列，强但易漂移/幻觉）→ **轻量判别/正则前置，生成大模型后置。**
- **C++ 类比**：判别模型 ≈ `enum Severity classify(LogLine)`；生成模型 ≈ 程序化代码/文本生成器。

| 类比缺陷（失效点） | 真实模型行为 |
| :--- | :--- |
| 边界非绝对互斥 | 生成模型可“客串”分类（只输出 `"YES"`/`"NO"`），只是成本高 |
| 分类器 ≠ 硬 `if-else` | 学的是统计分界面，输入分布偏移时分数会翻转 |
| 生成器 ≠ AST 模板 | 不加受限解码（Grammar/JSON Schema），随时可能漏引号或多废话 |

**概念靶图：是否为 `生成模型 (A)`**
- **上层规则**：`万物` → 按条件分布**采样合成开放式新内容序列**（文本/代码/图像）= `A`；仅输出封闭类别或固定标量/向量 = `非 A`。
- **下层正负例**：
  - 正例 1：读 15 条 `ParsedLog` 生成 300 字中文根因报告 → 逐 Token 合成开放新文本 → `A`
  - 正例 2：据注释 `# parse windows log line` 从零生成正则和函数体 → 合成新代码序列 → `A`
  - 反例 1：BERT 分类头输出 `{"INFO": 0.02, "WARN": 0.11, "ERROR": 0.87}` → 封闭标签概率 → `非 A`（判别模型）
  - 反例 2：`bge-small-zh` 将日志编码为 512 维浮点数组 → 只产坐标不生成文字 → `非 A`（表示/编码模型）
- **关系**：目标互斥（封闭判定 vs 开放生成）；分水岭是“是否采样合成新序列”。

<details><summary>自测：用 Qwen-7B 且要求“只输出 账单/闪退/账号 之一”，模型本身属哪类？任务属哪类？</summary>

模型本身是 `生成模型 (A)`；任务是通过 Prompt 让它客串**判别分类**（仍需防多吐废话）。

</details>

---

## 二、C++ → Python 类比与缺陷

```cpp
struct ParsedLog { int line_no; std::string pid, level, tag, message; };
static const std::regex kLogRe(R"(^\[([^\]]+)\]\s+\[PID:(\d+)\]\s+\[([A-Z]+)\]\s+\[([^\]]+)\]\s+(.*)$)");
```

```python
@dataclass
class ParsedLog:
    line_no: int; pid: str; level: str; tag: str; message: str

LOG_PATTERN = re.compile(
    r"^\[(?P<ts>[^\]]+)\]\s+\[PID:(?P<pid>\d+)\]\s+\[(?P<level>[A-Z]+)\]\s+\[(?P<tag>[^\]]+)\]\s+(?P<msg>.*)$"
)
```

| C++ 类比 | ⚠️ 类比缺陷 | 踩坑点 |
| :--- | :--- | :--- |
| `@dataclass` ≈ `struct` | 非连续值内存；**Type Hints 运行期不校验**；赋值是浅引用 | `ParsedLog(line_no="abc")` 不报错；运行期强校验需用 `Pydantic`（Day 08） |
| `re.compile` ≈ `static std::regex` | Python `re` 是**回溯型 NFA**，非线性 DFA | 嵌套量词如 `(a+)+$` 会触发 ReDoS 指数卡死；用互斥字符类 `[^\]]+` |
| `(?P<name>)` ≈ 成员名 | 名字拼错无编译期检查 | 靠 `verify.py` 覆盖运行期 `match.group("pid")` |

---

## 三、工程概念靶图：是否为 `防御性结构化解析 (A)`

- **上层规则**：`万物` → 正常行严格映射强类型字段，且**遇异构脏行既不崩溃也不静默丢弃，而是显式打标保留原文** = `A`；否则 = `非 A`。
- **下层正负例**：
  - 正例 1：标准 `[PID:4812] [ERROR] [Launcher] ...` 行提取填入 `ParsedLog` → 严格字段契约 → `A`
  - 正例 2：裸崩溃行 `"  Unhandled C++ exception 0xC0000005  "` 降级为 `ParsedLog(line_no=99, pid="", level="RAW", tag="", message="...")` → 不崩不丢+显式打标 → `A`
  - 反例 1：直接 `line.split("] ")[3]` 硬索引，遇脏行抛 `IndexError` → 缺乏降级兜底 → `非 A`（脆弱解析）
  - 反例 2：正则不匹配就 `return None` 跳过 → 吞掉关键堆栈线索 → `非 A`（有损丢弃）
- **关系**：与脆弱解析、静默丢弃两两互斥；分水岭是异常行的处理出路（崩溃 / 丢弃 / 打标保留）。

<details><summary>自测：用 `try/except: return None` 包裹正则，遇格式不符悄悄跳过，属 `A` 吗？</summary>

`非 A`（静默丢弃）。虽不崩，但丢了最关键的裸崩溃堆栈行。

</details>

---

## 四、动手任务（`exercise.py`，35m）

实现 `parse_single_line(line_no, raw_line) -> ParsedLog`：
1. `cleaned = raw_line.rstrip("\r\n")`（只去行尾换行）。
2. `match = LOG_PATTERN.match(cleaned)`；未命中返回 `ParsedLog(line_no, "", "RAW", "", cleaned.strip())`。
3. 命中则用 `match.group("pid" / "level" / "tag" / "msg")` 构造返回。
- **边界坑**：保留 Windows 管道/反斜杠路径（如 `\\.\pipe\StarGame_AC_IPC`），别二次转义或切分 `message`。

---

## 五、验收与笔记（10m）

```powershell
python practice.py day2            # 验收 exercise.py
python practice.py day2 --solution # 对照参考答案
```

**3 行笔记**：① 判别 vs 生成分水岭是是否合成开放新序列；② `@dataclass` 无运行期类型检查；③ 明天做 Day 03 会话切分与 RLE 折叠。
