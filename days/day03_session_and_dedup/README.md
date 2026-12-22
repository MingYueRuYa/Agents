# Day 03：上下文降噪（上）—— 会话切分与刷屏折叠

> **60m 节奏**：15m 原理 → 35m [exercise.py](file:///d:/Antigravity/Agent/days/day03_session_and_dedup/exercise.py) → 10m 验收 ｜ **阅读**：《图解大模型》第 2 章前半（Token 分词）

**目标**：切掉 [case1_access_denied.log](file:///d:/Antigravity/Agent/sample_logs/case1_access_denied.log) 中昨天 `PID:3102` 的旧会话，并将连续 25 行刷屏 `WARN` 折叠为 1 行 `(x25)`。

---

## 一、大模型核心原理：Token 与 BPE 子词分词

- **第一性原理**：按字符切序列太长，按整词切词表爆炸且新词变 `UNK` → 折中用 **BPE 子词切分**并映射为词表整数 ID → **计费、窗口上限、模型感知的最小原子全是 Token（不是字符/行数）**。
- **C++ 类比**：带高频字典压缩的词法分析器 **Lexer**（`char*` → `uint32_t token_ids[]`）。

| 类比缺陷（失效点） | 真实 Tokenizer 行为 |
| :--- | :--- |
| 缺乏语义边界稳定性 | 对空格/大小写敏感：`"error"`、`" error"`、`"Error"` 往往切成不同 ID |
| 无法下钻到单字符 | 模型只见 ID 不见内部字母，天生数不清 `strawberry` 有几个 `r` |
| 各家词表互不兼容 | GPT / DeepSeek / Qwen 的 Token 切法与 ID 均不同，不可混用计数 |

**概念靶图：是否为 `Token（词元） (A)`**
- **上层规则**：`万物` → 由目标模型专属 Tokenizer 按子词规则切出，并在词表中**一一对应唯一整数 ID 的最小原子** = `A`；否则 = `非 A`。
- **下层正负例**：
  - 正例 1：`"CreateProcessW"` 被切为 `["Create", "Process", "W"]` 3 个词表 ID → 专属 BPE 最小原子 → `A`
  - 正例 2：`"[2026-12-12 14:20:10.120]"` 被拆成十几个数字与标点 ID → 难怪 25 行刷屏极其烧 Token → `A`
  - 反例 1：把 `"strawberry"` 当成 10 个独立字母 `s,t,r...` → 人眼字符粒度，非词表原子 → `非 A`
  - 反例 2：把无空格中文 `"游戏一直起不来"` 当作 1 个 Token → 误用空格分词边界 → `非 A`
- **关系**：Token ≠ 字符 ≠ 空格词（生僻汉字 1 字可占 2–3 Token；英文经验值 100 词 ≈ 130 Token）。

<details><summary>自测：“100 个汉字在 GPT-4o 和 DeepSeek 里一定都算 100 个 Token”，对吗？</summary>

错。既混淆了字符与 Token，又忽略了不同模型词表互不兼容。须用目标模型 Tokenizer 实测。

</details>

---

## 二、C++ → Python 类比与缺陷

```cpp
// C++：逆向找最近启动帧 + 双指针 RLE 折叠
for (int i = lines.size() - 1; i >= 0; --i)
    if (lines[i].find(marker) != std::string::npos) return {lines.begin() + i, lines.end()};
```

```python
# Python：倒序 range + 切片一步到位
for idx in range(len(lines) - 1, -1, -1):
    if marker in lines[idx]:
        return list(lines[idx:])
return list(lines)
```

| C++ 类比 | ⚠️ 类比缺陷 | 踩坑点 |
| :--- | :--- | :--- |
| Context Window ≈ L1 Cache | **无主存回源**（超窗直接截断/报错）；且未满时垃圾也会**稀释注意力** | 不能以为“128K 够大就把 1000 行全塞进去” |
| 重复折叠 ≈ RLE 游程编码 | 真 RLE 严格无损；本任务剥了中间时间戳只留 `(x25)`，属**有损时间摘要** | 若第 25 次突然卡了 30s 抖动信息会丢；进阶可保留首尾时间段 |

---

## 三、工程概念靶图：是否为 `保因果序的日志降噪 (A)`

- **上层规则**：`万物` → **完整保留最后一次启动的时序因果链，且仅合并连续紧邻的重复行** = `A`；否则 = `非 A`。
- **下层正负例**：
  - 正例 1：从第 14 行 `PID:4812 Launcher starting` 起切掉前 13 行旧会话 `PID:3102` → 保留单次完整因果链 → `A`
  - 正例 2：第 19~43 行紧邻的 25 条 CDN 超时折叠为 1 行 `... (x25)` → 仅合并连续紧邻重复 → `A`
  - 反例 1：用 `set()` 或 `dict.fromkeys()` 全局去重 → 打乱顺序或合并跨阶段重试，篡改因果 → `非 A`
  - 反例 2：暴力截取 `lines[-5:]` → 砍掉前置配置与渲染参数线索 → `非 A`
- **关系**：与全局去重、固定末尾截断互斥；分水岭是“保单次完整时序且仅合并紧邻”。

<details><summary>自测：第 10 行 `[WARN] Retry lock`、第 11 行 `[INFO] Lock acquired`、第 12 行 `[WARN] Retry lock`，合并 10/12 行为 `(x2)` 属 `A` 吗？</summary>

`非 A`。中间隔着 `Lock acquired`，非连续紧邻，合并会篡改真实时序因果。

</details>

---

## 四、动手任务（`exercise.py`，35m）

顶部已提供 `_strip_timestamp(line)`：
1. `slice_latest_launch(lines, marker="Launcher starting")`：倒序找最后一个含 `marker` 的下标并返回 `list(lines[idx:])`；整份无标记则兜底 `list(lines)`（别返空）。
2. `collapse_repeats(lines)`：先过滤空行；双指针比较 `_strip_timestamp()` 键，连续 `count > 1` 输出 `f"{first_line} (x{count})"`（注意括号前有空格）。

---

## 五、验收与笔记（10m）

```powershell
python practice.py day3            # 验收 exercise.py
python practice.py day3 --solution # 对照参考答案
```

**3 行笔记**：① Token 是专属词表原子 ID；② 日志折叠是有损时间摘要；③ 明天做 Day 04 静默卡死锚点 + Embedding 向量。
