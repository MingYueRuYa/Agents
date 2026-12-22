# Day 04：上下文降噪（下）—— 捕获“无报错静默卡死”现场

> **60m 节奏**：15m 原理 → 35m [exercise.py](file:///d:/Antigravity/Agent/days/day04_silent_hang_detector/exercise.py) → 10m 验收 ｜ **阅读**：《图解大模型》第 2 章后半（Embedding 向量）

**目标**：应对 [case3_silent_hang.log](file:///d:/Antigravity/Agent/sample_logs/case3_silent_hang.log) 这类 **0 条 `ERROR`** 的卡死现场，以“是否到达正常完结里程碑”判定并锁定最后一行作源码锚点。

---

## 一、大模型核心原理：Embedding 语义向量

- **第一性原理**：Tokenizer 给的整数 ID 毫无语义距离（`Access=8412` 与 `Apple=8413` 相邻）→ 神经网络需把离散符号映射成**固定维连续浮点坐标**并经训练让**同义对象夹角接近** → 让余弦相似度替代死板字面匹配（RAG 检索基石）。
- **C++ 类比**：给词/句在 1024 维游戏地图里分配 `float pos[1024]` 世界坐标；方向越像越近。

| 类比缺陷（失效点） | 真实 Embedding 行为 |
| :--- | :--- |
| 高维无可读 XYZ 轴 | 语义分布式叠加，单看 `vec[0]` 无意义；高维常用夹角余弦而非欧氏距离 |
| 非死常量坐标 | 经 Transformer 上下文层后坐标随语境变（`Retry lock` vs `door lock`） |
| 跨模型坐标绝不互通 | 维度相同也不能混算点积；**换 Embedding 模型必须重建向量库** |

**概念靶图：是否为 `Embedding 语义向量 (A)`**
- **上层规则**：`万物` → 训练产出的固定维连续浮点数组，且同模型空间内**几何夹角保留语义相似关系** = `A`；否则 = `非 A`。
- **下层正负例**：
  - 正例 1：同模型编码 `"Access denied"` 与 `"权限不足"`，字符零重叠但余弦 `> 0.85` → 几何保留跨语言同义 → `A`
  - 正例 2：`"D3D11CreateDevice failed"` 近 `"显卡初始化失败"`、远 `"西红柿炒蛋步骤"` → 距离反映技术语义 → `A`
  - 反例 1：Token ID（`Access=8412, Apple=8413`）或 One-Hot 稀疏数组 → 无语义距离 → `非 A`
  - 反例 2：日志多一个空格就彻底剧变的 `SHA-256` 哈希 → 雪崩效应摧毁相似性 → `非 A`
- **关系与伏笔**：Embedding 擅长模糊同义，但 **`win32_err=5` 与 `win32_err=6` 余弦可高达 0.97**——精确错误码反查仍须靠正则/BM25（Day 06 / 混合 RAG）。

<details><summary>自测：把旧库 `text-embedding-3-small`(1536维) 向量留着，新查询换另一个 1536 维模型算余弦，行吗？</summary>

不行。不同模型坐标系独立错位，算出来的分数全是垃圾，必须全量重建索引。

</details>

---

## 二、C++ → Python 类比与缺陷

```cpp
struct IncidentDigest { bool has_error, is_silent_hang; std::string anchor_line; std::vector<std::string> tail_lines; };
```

```python
cleaned = [line.strip() for line in session_lines if line.strip()]
tail_lines = cleaned[-tail_n:] if tail_n > 0 else []
errors = [line for line in cleaned if "[ERROR]" in line]
```

| C++ 类比 | ⚠️ 类比缺陷 | 踩坑点 |
| :--- | :--- | :--- |
| 最后一行 `LOG_INFO` ≈ 线程卡死前 PC 路标 | ① **异步缓冲未 Flush**，日志可能滞后几十行；② **多线程交错**，末行可能是心跳线程打的；③ 无输出也可能是无声崩溃而非死锁 | 最终产品化须配合 `.dmp` 调用栈（路线图阶段四） |

---

## 三、工程概念靶图：是否为 `静默卡死日志现场 (A)`

- **上层规则**：`万物` → 单次启动日志**全篇无显式 `[ERROR]`/`FATAL`，且末行未到达 `handoff finished cleanly`** = `A`；否则 = `非 A`。
- **下层正负例**：
  - 正例 1：`case3_silent_hang.log` 全篇 9 行 `INFO`，停在 `Waiting for AntiCheat IPC handshake...` → 无报错且未达终点 → `A`
  - 正例 2：停在 `Verifying runtime dependencies and pak manifest...` 后中断 → 无报错且未达终点 → `A`
  - 反例 1：`case2_config_corrupt.log` 含 `err_code=2003` 的 `[ERROR]` 且未完结 → 已有显式报错 → `非 A`（显式报错分支）
  - 反例 2：含 `WARN` 但末行打出 `Launcher handoff finished cleanly` → 已正常完结 → `非 A`
- **关系**：与显式报错中止、正常完结构成三元互斥完备划分；分水岭是“先查 `[ERROR]`，再查完结里程碑”。

<details><summary>自测：日志完全为空（0 行），算 `A` 吗？</summary>

边界特例（`非 A` 兜底）。无最后一行可作锚点，防 `cleaned[-1]` 抛 `IndexError`，安全返回全 `False` 与 `anchor_line=""`。

</details>

---

## 四、动手任务（`exercise.py`，35m）

实现 `detect_incident(session_lines, tail_n=4) -> IncidentDigest`：
1. 滤空行得 `cleaned`；`tail_lines = cleaned[-tail_n:] if tail_n > 0 else []`（**Python 里 `cleaned[-0:]` 会返回整个列表！**）。
2. 优先找 `[ERROR]`：非空返回 `(True, False, errors[0], tail_lines)`。
3. 再看 `cleaned` 非空且末行不含 `"handoff finished cleanly"`：返回 `(False, True, cleaned[-1], tail_lines)`。
4. 其余（正常完结或空日志）返回 `(False, False, "", tail_lines)`。

---

## 五、验收与笔记（10m）

```powershell
python practice.py day4            # 验收 exercise.py
python practice.py day4 --solution # 对照参考答案
```

**3 行笔记**：① Embedding 不可跨模型混算、精确错误码慎用纯语义；② 末行 `LOG_INFO` 可能因异步/多线程滞后；③ 明天做 Day 05 沙箱读源码 + 上下文窗口。
