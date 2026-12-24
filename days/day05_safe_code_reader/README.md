# Day 05：Agent 工具安全边界 —— 防越界 C++ 源码读取与搜索

> **60m 节奏**：15m 原理 → 35m [exercise.py](file:///d:/Antigravity/Agent/days/day05_safe_code_reader/exercise.py) → 10m 验收 ｜ **阅读**：《图解大模型》第 3 章前半（Transformer 数据流与上下文窗口）

**目标**：实现第 ② 层读代码工具 `safe_read_cpp` 与 `search_cpp_keyword`，防止模型路径穿越（Path Traversal）越界读系统文件或一次读爆 Token 额度。

---

## 一、大模型核心原理：Transformer 数据流与上下文窗口（Context Window）

- **数据流**：`文本 → Token ID[] → 嵌入向量（Embedding） → N 层 Transformer Block（残差流 Residual Stream） → 词表打分（Logits） → 采样 1 个 Token 拼回末尾循环`（**自回归生成 Autoregressive Generation**）。
- **第一性原理（First Principles）**：单次前向计算（Forward Pass）容量有限，**`输入 Token + 输出 Token ≤ 上下文窗口（Context Window）`** 共享同一总额度 → 上下文工程（Context Engineering）本质是资源调度（故工具必加 `max_span` 上限）。
- **C++ 类比**：固定缓冲 `Token buf[MAX_CTX]` + 预填充（**Prefill**）批量灌入 + 解码（**Decode**）逐个追加。

| 类比缺陷（Limitation） | 真实 Transformer 行为 |
| :--- | :--- |
| 标称容量 ≠ 有效容量（Effective Context） | 塞满长上下文后“两头牢、中间漏”，即**中间迷失（Lost in the Middle）/ 上下文腐化（Context Rot）** |
| 输入输出抢同一总额度 | 输入 7.9K / 8K 时输出仅剩 100 Token，JSON 半截截断（`finish_reason="length"`） |
| 追加非 `O(1)` 常数耗时 | 新 Token 须与全部历史交互，越长访存带宽压力越大、每秒吐字数（TPS）越慢 |

**概念靶图（Concept Target Diagram）：是否为 `上下文窗口 Context Window (A)`**
- **上层规则**：`万物` → 单次前向推理中注意力**能同时直接看见并参与计算**的“输入 + 本轮输出”总 Token 硬上限 = `A`；否则 = `非 A`。
- **下层正负例**：
  - 正例 1：`--ctx-size 8192` 下塞入 5,000 输入 Token 并留出 3,192 Token 生成报告 → 共享单次推理工作台预算 → `A`
  - 正例 2：塞入 80,000 行头文件（≈600K Token）报错 `maximum context length exceeded` → 击穿单次前向硬上限 → `A`
  - 反例 1：不传文档答出 `ERROR_ACCESS_DENIED = 5` → 预训练冻结权重记忆 → `非 A`
  - 反例 2：客户端 SQLite 存 50 万字聊天记录，每轮只取最近 10 轮发送 → 磁盘外存未全进单次前向 → `非 A`

**相似概念解释**：
- **权重参数记忆（Parametric Memory）**：训练期压缩进 `.gguf`/`.safetensors` 权重的只读常识，推理时不占窗口额度，但冷门事实易产生幻觉。
- **外部存储 / 检索记忆（External Storage / RAG Memory）**：保存在 SQLite、代码仓库或向量数据库（Vector Database）里的无损资料，容量可无限扩展，但**只有被检索挑进当前请求的部分**才进入上下文窗口。
- **首字延迟（Time To First Token, TTFT）vs 吐字速率（Tokens Per Second, TPS）**：Prefill（并行吃进输入）主要决定 TTFT，Decode（串行吐字）主要决定 TPS。

<details><summary>自测：产品宣传“1000 万无限记忆”，抓包发现每轮只挑 6 个文件（8K Token）发给 32K 模型。Context Window 是多少？</summary>

`32K`。1000 万是外部向量库存储量（`非 A`）。

</details>

---

## 二、C++ → Python 类比与缺陷

```cpp
fs::path root = fs::canonical(source_root);
fs::path target = fs::weakly_canonical(root / rel_path);
auto [it_r, it_t] = std::mismatch(root.begin(), root.end(), target.begin());
if (it_r != root.end()) throw std::invalid_argument("Path traversal rejected");
```

```python
root = source_root.resolve()
target = (root / rel_path).resolve()
try:
    target.relative_to(root)  # 按路径组件校验，防同前缀兄弟目录绕过
except ValueError as exc:
    raise ValueError(f"拒绝越界路径访问: {rel_path}") from exc
```

| C++ 类比 | ⚠️ 类比缺陷 | 踩坑点 |
| :--- | :--- | :--- |
| 模型工具参数 ≈ 不可信外网 RPC | 外网是恶意攻击；LLM 还会**无心幻觉**猜出 `end_line=99999` 或读到合法路径下的 `.env` / 巨型头文件 | 叠加后缀白名单（`.h`/`.cpp`）、敏感文件黑名单与 `max_span` |
| `resolve()+relative_to()` ≈ `weakly_canonical` | Windows 存在大小写/盘符/`\\?\`/Junction 差异，且校验与打开间有**检查时与使用时竞态（TOCTOU）** | **禁用 `str(target).startswith(str(root))`**（会被 `D:\repo_evil` 绕过） |

---

## 三、工程概念靶图：是否为 `沙箱化有界 Agent 工具（Sandboxed & Bounded Tool） (A)`

- **上层规则**：`万物` → 同时具备 **【`resolve()` 物理规范化（Path Canonicalization）后的根目录作用域校验 + 单次输出体积硬上限 `max_span`】** = `A`；缺一 = `非 A`。
- **下层正负例**：
  - 正例 1：`safe_read_cpp(CPP_ROOT, "src/game_launcher.cpp", 1, 200, max_span=15)` 规范化校验并截断至 15 行 → 两项俱全 → `A`
  - 正例 2：`grep_code(pattern, max_results=20)` 锁死源码后缀白名单且命中上限 20 条 → 两项俱全 → `A`
  - 反例 1：仅判 `if ".." in rel_path` 就 `(root / rel_path).read_text()` → Python `Path("D:/repo") / "C:\\Windows\\win.ini"` 会丢弃左侧根目录 → `非 A`（假沙箱）
  - 反例 2：校验了路径却直接 `return target.read_text()` 吐回 8,000 行头文件 → 缺输出上限 → `非 A`（无界工具）

**相似概念解释**：
- **假沙箱 / 黑名单校验（Fake Sandbox / Blocklist Check）**：只做 `".." not in rel_path` 等脆弱字符串检查，容易被绝对路径覆盖、`\`/`/` 混用或符号链接（Symlink）绕过。
- **无界只读工具（Unbounded Read Tool）**：虽防住了路径越界（目录安全），但未限制返回字节/行数，一次大文件读取即可撑爆上下文窗口。
- **允许列表 / 白名单（Allowlist）**：仅放行明确允许的根目录和后缀（`.h`/`.cpp`），比列举危险后缀黑名单安全得多。

<details><summary>自测：`search_raw_log(query, max_results=20)` 初始化时硬绑定唯一合法日志文件（不接收路径参数），命中 20 条即 break。属 `A` 吗？</summary>

`A`。作用域已锁死单文件且有结果硬上限。

</details>

---

## 四、动手任务（`exercise.py`，35m）

1. `safe_read_cpp(source_root, rel_path, start_line, end_line, max_span=40)`：
   - `resolve()` + `relative_to(root)` 拦截越界（抛 `ValueError`）。
   - `start = max(1, start_line)`，`end = min(len(lines), max(start, end_line), start + max(1, max_span) - 1)`。
   - 按 `f"L{idx:04d} | {lines[idx - 1]}"` 拼行返回（注意 1-based 行号 vs 0-based 下标）。
2. `search_cpp_keyword(source_root, keyword)`：遍历 `sorted(root.rglob("*"))` 过滤 `.h`/`.cpp`，忽略大小写匹配，返回 `(path.relative_to(root).as_posix(), line_no, text.strip())`。
- **边界坑**：Windows 上务必加 **`.as_posix()`** 统一产出正斜杠 `"src/game_launcher.cpp"`。

---

## 五、验收与笔记（10m）

```powershell
python practice.py day5            # 验收 exercise.py
python practice.py day5 --solution # 对照参考答案
```

**3 行笔记**：① 窗口标称≠有效，且输入输出抢总额；② `startswith` 防不住同前缀兄弟目录；③ 明天啃 Day 06：`LOG_xxx` 转正则反查 + KV Cache。
