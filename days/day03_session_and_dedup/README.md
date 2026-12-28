# Day 03：上下文降噪（上）—— 会话切分与刷屏折叠

> **60m 节奏**：15m 原理 → 35m [exercise.py](file:///d:/Antigravity/Agent/days/day03_session_and_dedup/exercise.py) → 10m 验收 ｜ **阅读**：《图解大模型》第 2 章前半（Token 分词）👉 [渐构精读](file:///d:/Antigravity/Agent/days/day03_session_and_dedup/day03_图解大模型_渐构精读.md)

**目标**：切掉 [case1_access_denied.log](file:///d:/Antigravity/Agent/sample_logs/case1_access_denied.log) 中昨天 `PID:3102` 的旧会话，并将连续 25 行刷屏 `WARN` 折叠为 1 行 `(x25)`（上下文工程 Context Engineering）。
- **项目拼装位置**：对应 [src/log_parser.py](file:///d:/Antigravity/Agent/src/log_parser.py) 的 `extract_sessions` + `_collapse_repeats`（接 Day 02 行记录 → 产出高信噪比单次故障会话 → 传给 Day 04 抽定位锚点）。
- **今日原理 ↔ 代码绑定**：看懂 **BPE Token 分词** 就直接明白今天为什么要写去重代码——每行毫秒时间戳都会被拆成十几个 Token，25 行重复警告不压扁不仅白烧钱，还会在 Day 07/10 挤爆预算。

---

## 一、大模型核心原理：词元（Token）与字节对编码（Byte Pair Encoding, BPE）

- **第一性原理（First Principles）**：按字符切序列太长，按整词切词表爆炸且新词变未知符（`UNK`）→ 折中用 **BPE 子词切分（Subword Tokenization）**并映射为词表整数 ID → **计费、窗口上限、模型感知的最小原子全是 Token（不是字符/行数）**。
- **C++ 类比**：带高频字典压缩的词法分析器 **Lexer**（`char*` → `uint32_t token_ids[]`）。

| 类比缺陷（Limitation） | 真实分词器（Tokenizer）行为 |
| :--- | :--- |
| 缺乏语义边界稳定性 | 对空格/大小写敏感：`"error"`、`" error"`、`"Error"` 往往切成不同 ID |
| 无法下钻到单字符 | 模型只见 ID 不见内部字母，天生数不清 `strawberry` 有几个 `r` |
| 各家词表（Vocabulary）互不兼容 | GPT / DeepSeek / Qwen 的 Token 切法与 ID 均不同，不可混用计数 |

**概念靶图（Concept Target Diagram）：是否为 `Token（词元） (A)`**
- **上层规则**：`万物` → 由目标模型专属分词器（Tokenizer）按子词规则切出，并在词表中**一一对应唯一整数 ID 的最小原子** = `A`；否则 = `非 A`。
- **下层正负例**：
  - 正例 1：`"CreateProcessW"` 被切为 `["Create", "Process", "W"]` 3 个词表 ID → 专属 BPE 最小原子 → `A`
  - 正例 2：`"[2026-12-12 14:20:10.120]"` 被拆成十几个数字与标点 ID → 难怪 25 行刷屏极其烧 Token → `A`
  - 反例 1：把 `"strawberry"` 当成 10 个独立字母 `s,t,r...` → 人眼字符粒度，非词表原子 → `非 A`
  - 反例 2：把无空格中文 `"游戏一直起不来"` 当作 1 个 Token → 误用空格分词边界 → `非 A`

**相似概念解释**：
- **字符（Character / Unicode Code Point）**：人眼看到的单个字母或汉字；生僻汉字经 UTF-8 字节回退（Byte Fallback）可占 2–3 个 Token。
- **单词（Word / Whitespace Token）**：按空格分隔的词；对中文无空格语言失效。英文经验值：100 个常见单词 ≈ 130 个 Token。
- **子词词元（Subword Token, BPE）**：介于字符与整词之间的高频碎片——**好处**是兼顾固定词表大小（消灭 `UNK` 未知词）与序列压缩率；**短处**是对前导空格/大小写极度敏感导致同词异 ID、遮蔽内部字符结构（让模型数不清字母/算不准字节偏移）且跨模型词表绝不互通。

<details><summary>自测：“100 个汉字在 GPT-4o 和 DeepSeek 里一定都算 100 个 Token”，对吗？</summary>

错。既混淆了字符与 Token，又忽略了不同模型词表互不兼容。须用目标模型 Tokenizer 实测。

</details>

---

## 二、C++ → Python 类比与缺陷

```cpp
// C++：按起止标志顺序分桶的会话生命周期状态机 (OPEN -> CLOSED_CLEAN / CLOSED_ABORTED) + 双指针 RLE 折叠
enum class Status { Open, ClosedClean, ClosedAborted };
struct Session { std::vector<std::string> lines; Status st = Status::Open; bool err = false; };
// 遇 start（如 enter main）开新桶；遇 clean_end（如 leave main）/ abort_end 封口；
// 不按 PID/TID 分桶，避免把同一次启动内的多线程日志撕裂；倒序优先挑 (st != ClosedClean || err) 的异常桶
```

```python
# Python：倒序优先选最近一次非正常完结（OPEN 卡死/闪退、CLOSED_ABORTED 或含 ERROR）会话
for sess in reversed(sessions):
    if sess.status != "CLOSED_CLEAN" or sess.has_error:
        return list(sess.lines)
return list(sessions[-1].lines)
```

| C++ 类比 | ⚠️ 类比缺陷 | 踩坑点 |
| :--- | :--- | :--- |
| 上下文窗口（Context Window）≈ CPU L1 Cache | **无主存回源**（超窗直接截断/报错）；且未满时垃圾也会**稀释注意力（Attention Dilution）** | 不能以为“128K 够大就把 1000 行全塞进去” |
| 会话切分 `lines[last_start:]` ≈ 环形缓冲找最新帧头 | **只看开始标志、未看结束标志**（仅在“最后一次必是故障”玩具假设下成立） | ① 崩溃后玩家重开成功（含正常结束标志）会冲掉真故障会话；② 结束标志后的退出期脏日志会混入；③ 若误把多线程日志里的 `[thread TID]` 当 PID 分桶，会把 1 次启动撕成碎片（应按 `start + end` 标志如 `enter main` / `leave main` 顺序分桶，并倒序优先选未正常完结/含错误的会话） |
| 重复折叠 ≈ 游程编码（Run-Length Encoding, RLE） | 真 RLE 可 **100% 还原原文（无损 Lossless）**（如 `AAAAABBC` → `5A2B1C`）；本任务去掉了变化的时间戳只留第 1 行时间 + `(x25)`，无法还原第 2~25 行的真实时间点，属**有损时间摘要（Lossy Summary）** | 均匀每 0.1s 超时 vs 第 25 次骤卡 30s 会压成同一行；生产可保留首尾时间段 `[10.120~42.420] (x25)` |

---

## 三、工程概念靶图：是否为 `保因果序的日志降噪（Order-Preserving Deduplication） (A)`

- **上层规则**：`万物` → **完整保留最后一次启动生命周期的时序因果链（Causal Order），且仅合并连续紧邻的重复行** = `A`；否则 = `非 A`。
- **下层正负例**：
  - 正例 1：从第 14 行 `PID:4812 Launcher starting` 起切掉前 13 行旧会话 `PID:3102` → 保留单次完整因果链 → `A`
  - 正例 2：第 19~43 行紧邻的 25 条 CDN 超时折叠为 1 行 `... (x25)` → 仅合并连续紧邻重复 → `A`
  - 反例 1：用 `set()` 或 `dict.fromkeys()` 全局去重 → 打乱顺序或合并跨阶段重试，篡改因果 → `非 A`
  - 反例 2：暴力截取 `lines[-5:]` → 砍掉前置配置与渲染参数线索 → `非 A`

**相似概念解释与收益-短处权衡（Trade-offs）**：
- **全局无序去重（Global Deduplication）**：如 `set()`/`dict.fromkeys()`，把跨时间阶段的相同日志合并并丢频次，破坏“事件 A 之后又发生事件 B”的因果序。
- **固定末尾截断（Tail Truncation）**：如 `lines[-5:]`，只留尾部几行，会砍掉启动初的显卡后端、配置文件等前置环境线索。
- **会话切分状态机（Lifecycle-Aware Session Slicing）**：按 `(Start + Clean/Abort End)` 特殊起止标志（如 `enter main` / `leave main`）顺序分桶封口，**不按 PID/线程 ID 分桶**，天然聚合单次启动内的多线程日志；保留无结束标志的崩溃/卡死 `OPEN` 会话，且不被后续正常重开冲刷。

| 本节降噪机制 | 核心好处（收益 Pros） | 固有短处与连带代价（短板 Cons） |
| :--- | :--- | :--- |
| **会话状态机（按起止标志分桶 + 倒序优先选异常/未完结桶）** | 防止玩家崩溃后重开成功冲刷掉故障现场；避免把 `[thread TID]` 等子线程标识误当会话键撕裂同一启动会话。 | 1. **陈旧故障误报（Stale Session Trap）**：若早上旧错已修好、玩家下午询问最新正常会话中的非致命问题，会跳过最新会话误抓旧账。<br>2. **无跨进程并发隔离**：假设同一日志文件内各会话串行写入；若多个进程真并发交错写同一文件，相邻行会混入同一桶。<br>3. **内存驻留代价**：需在内存维护各会话桶（`O(N)` 空间），牺牲了 Day 01 纯单遍 `O(1)` 内存流式特性。 |
| **紧邻重复折叠 `collapse_repeats` `(xN)`** | 0 Token 压扁单点高频刷屏（25 行变 1 行），防止重复警告烧钱并稀释注意力权重。 | 1. **有损时间摘要**：抹去第 2~N 行的时间戳分布，无法区分“均匀每 0.1s 重试”与“最后一次突然卡死 30s”。<br>2. **交替刷屏与序号刷屏 0% 压缩**：双指针仅比较紧邻行——遇 `A, B, A, B...` 乒乓交替日志或带递增序号 `seq=1, 2...` 的刷屏完全折不掉。 |

<details><summary>自测：第 10 行 `[WARN] Retry lock`、第 11 行 `[INFO] Lock acquired`、第 12 行 `[WARN] Retry lock`，合并 10/12 行为 `(x2)` 属 `A` 吗？</summary>

`非 A`。中间隔着 `Lock acquired`，非连续紧邻，合并会篡改真实时序因果。

</details>

---

## 四、动手任务（`exercise.py`，35m）

顶部已提供 `_strip_timestamp(line)` 与 `_SessionBucket`：
1. `slice_latest_launch(lines, marker="Launcher starting", clean_end_marker="Launcher handoff finished cleanly", abort_end_marker="Startup aborted")`（对于真实日志 `games.log`，调用时传 `marker="enter main", clean_end_marker="leave main"`）：
   - 按**特殊开始/结束标志**顺序分桶维护状态机（`OPEN` → `CLOSED_CLEAN` / `CLOSED_ABORTED`）：**不按 PID / 线程 ID 分桶**（避免同一启动内的多线程日志被拆碎）；遇 `marker`（如 `enter main`）开新桶；遇 `clean_end_marker`（如 `leave main`）封口为 `CLOSED_CLEAN`，遇 `abort_end_marker` 封口为 `CLOSED_ABORTED`；已封口桶忽略非错误的退出期尾噪音（防误判静默卡死）；整份开头无 `marker` 时兜底创建隐式 `OPEN` 桶承接日志。
   - 倒序优先返回第一个 `status != "CLOSED_CLEAN" or has_error` 的异常会话，全为 `CLOSED_CLEAN` 且无错误才返回最后一个。
2. `collapse_repeats(lines)`：先过滤空行；双指针比较 `_strip_timestamp()` 键，连续 `count > 1` 输出 `f"{first_line} (x{count})"`（注意括号前有空格）。

---

## 五、验收与笔记（10m）

```powershell
python practice.py day3            # 验收 exercise.py
python practice.py day3 --solution # 对照参考答案
```

**3 行笔记**：① Token 是专属词表原子 ID；② 日志折叠是有损时间摘要；③ 明天做 Day 04 静默卡死锚点 + Embedding 向量。
