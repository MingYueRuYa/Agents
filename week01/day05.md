# Day 05 学习卡：Transformer 数据流与上下文窗口 + 工具安全类比缺陷

> **今日耗时**：60 分钟（**15m 读本卡** → **35m 改 [exercise.py](file:///d:/Antigravity/AI大模型开发/days/day05_safe_code_reader/exercise.py)** → **10m 验收与笔记**）
> **配套阅读**：《图解大模型》**第 3 章（前半：Transformer 输入输出流与上下文窗口）**（跳过矩阵公式，只看数据怎么进出）
> **配套动手文档**：[day05_safe_code_reader/README.md](file:///d:/Antigravity/AI大模型开发/days/day05_safe_code_reader/README.md)

---

## 一、 今日 LLM 核心概念：Transformer 数据流与 Context Window（上下文窗口）

### 1. 直白定义与第一性原理

把 Day 03（Token）和 Day 04（Embedding）串起来，就是整条 **Transformer 推理流水线**：

`文本` → `Tokenizer 切出 Token ID[]` → `查 Embedding 表变浮点向量序列` → `经过 N 层 Transformer Block（残差流逐层加工）` → `输出全词表 Logits 打分` → `采样选出 1 个新 Token` → **`拼回输入序列末尾，再跑下一轮`**（自回归循环），直到吐出结束符 `EOS` 或撞上长度上限。

而 **Context Window（上下文窗口）** 就是这条流水线的**单次物理工作台最大尺寸**：`输入 Token 数 + 本轮生成输出 Token 数 ≤ Context Window`。

> **第一性原理推导链**：
> `底层事实`：Transformer 没有跨请求的持久记忆，单次前向推理只能同时处理有限长度的 Token 序列（受显存、算力与位置编码训练范围限制）。
> → `必然推论`：所有你希望模型“本轮看见”的东西（System Prompt + 工具说明 + 历史对话 + 日志 + 源码切片 + 模型即将生成的回复）全都在抢同一块定额预算。
> → `实践结论`：**上下文工程（Context Engineering）就是资源调度！** 这就是今天 `safe_read_cpp` 必须加 `max_span` 行数硬上限的原因——一次塞进 8,000 行头文件就会瞬间挤爆工作台。

---

### 2. C++ 类比与 ⚠️ 类比缺陷

> **主类比**：把 `Transformer + Context Window` 想象成 **“一块固定大小的栈上环形工作缓冲 `Token buf[MAX_CTX]` + 两个阶段的函数：`Prefill()` 一次性并行把输入全部灌进去，`Decode()` 每轮从末尾读出全词表得分，挑 1 个新 Token 追加到 `buf` 末尾。”**

- **为什么像（帮助上手）**：
  - 它直观说明了为什么模型“只认 `buf` 里此刻放着的东西”，以及为什么多轮对话本质上是宿主把旧消息也继续留在 `buf` 里重传。
  - 它清晰分开了 **Prefill（算首字延迟 TTFT）** 和 **Decode（算逐字吐字速度 TPS）**。

- **⚠️ 类比缺陷（这 3 个地方照搬 C++ 缓冲直觉会踩坑）**：

| 类比失效点 | 误信 `Token buf[MAX_CTX]` 类比的错误预期 | 真实 Transformer 行为 |
| :--- | :--- | :--- |
| **1. 标称容量 ≠ 有效容量** | `buf[128000]` 第 0 格和第 60000 格的读写精度都是 100%，放满也不影响质量 | 哪怕标称 128K 窗口，塞进几万 Token 的冗杂代码后常出现 **“两头记得牢、中间漏掉”（Lost in the Middle / Context Rot）**。**能塞下 ≠ 能看准！** |
| **2. 不是原地覆写，且输入输出抢总额度** | 以为 `input` 可以塞满 `MAX_CTX`，`output` 另外有独立缓冲区 | 大多数模型是 **`input + output ≤ MAX_CTX` 共享同一个总额度**！如果输入占了 7,900/8,192，回复写到第 292 个 Token（JSON 一半！）就会被强制截断（`finish_reason="length"`）。 |
| **3. 吞吐不是常数 `O(1)` 追加** | 以为在 `buf` 末尾 push 1 个元素永远一样快 | 每生成 1 个新 Token，它都要回头跟 `buf` 里前面所有 Token 做交互（注意力），越到长上下文，显存和访存带宽压力越大，**TPS 会随长度肉眼可见地变慢**。 |

---

### 3. 《学习观》概念靶图：到底什么是 `Context Window（上下文窗口）`？

#### 上层（共象层：判别规则）

> **万物** → 如果某容量/记忆概念具备【**在单次前向推理中，Transformer 注意力能够同时直接看见并参与计算的“当前输入 Token + 本轮新生成输出 Token”的最大总容量硬上限**】这一共有属性，则归为 `Context Window（上下文窗口） (A)`；如果不具备该共有属性，则归为 `非 A` → **是否为 Context Window (A)**

#### 下层（对象层：正反例与具体推测）

- **正例 1**：某本地部署模型 `qwen2.5` 启动参数设为 `--ctx-size 8192`。本轮把 3,000 Token 降噪日志 + 1,500 Token `game_launcher.cpp` 切片 + 500 Token 系统指令发进去，留出 3,192 Token 供模型输出诊断报告。
  → *具体推测*：这 5,000 输入 Token 和最多 3,192 输出 Token 全部处于单次推理可直接注意计算的总预算 8,192 内，具备全部【共有属性】 → 归为 **`A（Context Window）`**。

- **正例 2**：调用未限幅的读代码工具把一个 80,000 行的 DirectX SDK 头文件（约 600K Token）直接塞回 128K 模型，接口立刻报错 `maximum context length exceeded`。
  → *具体推测*：报错精确印证了“单次推理能同时处理的输入+输出总 Token 硬上限”被击穿，体现的正是【Context Window 硬边界】 → 归为 **`A（Context Window 触发边界）`**。

- **负例 1（易混淆边界 B：预训练权重里的“参数知识”）**：不喂任何文档，直接问模型“Win32 错误码 `ERROR_ACCESS_DENIED` 是几？”，它立刻答出 `5`。
  → *具体推测*：数字 `5` 是训练阶段压进浮点权重矩阵的长期统计记忆，不需要占用你这轮上下文窗口传入，缺乏【单次推理工作台 Token 容量上限】属性 → 归为 **`非 A（权重参数记忆）`**。

- **负例 2（易混淆边界 C：Chat 客户端 SQLite 历史库）**：某个 AI 桌面客户端声称“永久记住你过去 1 年的 50 万字聊天记录”，实际存在本地 SQLite 里，每轮只取最近 10 轮或检索出的 3 条片段拼进 API 请求。
  → *具体推测*：50 万字存在磁盘数据库里，并未在单次 Transformer 前向计算中全部同时参与注意力，缺乏【单次推理同时看见并计算】属性 → 归为 **`非 A（外部持久化存储 / 检索记忆）`**。

```mermaid
flowchart LR
    W["万物（各类AI '记忆/容量' 概念）"] -->|"具备: 单次推理直接参与计算的 输入+输出 Token 硬上限"| Q["是否为 Context Window (A)"]
    P1["正例1: --ctx-size 8192 内同时装5000输入+预留3192输出"] -->|"单次推理工作台共享上限"| A["A: Context Window"]
    P2["正例2: 塞入80000行头文件触发 max context exceeded"] -->|"击穿单次前向计算硬上限"| A
    N1["负例1: 不传文档直接答出 ERROR_ACCESS_DENIED=5"] -->|"冻结权重记忆 非窗口数据"| NA["非 A: 权重记忆/外存"]
    N2["负例2: 客户端SQLite存50万字 但每轮只发最近10轮"] -->|"磁盘外存 未全部进单次前向"| NA
```

#### 易混淆概念关系总结

| “记忆”层次 | 存在哪里 | 容量量级 | 会不会遗忘/截断 | 与 `Context Window` 的关系 |
| :--- | :--- | :--- | :--- | :--- |
| **Context Window (`A`)** | 推理显存工作区（KV Cache） | 8K ~ 200K+ Token | **超窗硬截断；塞满会稀释中间** | 本身（类似“工作桌面面积”） |
| **权重参数记忆 (`B`)** | 磁盘/显存里的 `.gguf` 权重 | 数十 GB 有损压缩 | 训练后冻结，冷门易幻觉 | 互斥（类似“脑中旧常识”） |
| **外部存储/RAG (`C`)** | SQLite / 向量库 / 本地代码仓 | GB ~ TB 级无损 | 磁盘不丢，靠**检索挑进窗口** | 互补（类似“书架”，先翻页再放桌面） |

---

## 二、 今日工程类比补充：⚠️ 类比缺陷清单

对照 [day05_safe_code_reader/README.md](file:///d:/Antigravity/AI大模型开发/days/day05_safe_code_reader/README.md) 中的两个核心安全类比：

| 已有 C++ 类比 | ⚠️ 类比缺陷（哪里和传统 C++ 不一样） | 真实踩坑场景 |
| :--- | :--- | :--- |
| **大模型生成的工具参数 ≈ 不可信外网 RPC 请求包** | 传统外网攻击者是**有意构造恶意 payload**；而 LLM 既可能因日志夹带文本遭受**间接提示词注入**（被动变坏），**更常是因为“无心幻觉”**编造一个看似极其合理但越界/超大的请求（比如猜一个 `end_line=99999` 或拼接不存在的子目录）。而且即便路径“合法落在仓库内”，也可能是 `.env` 密钥或 `third_party/` 大文件！ | 生产级工具除了防 `../`，还应叠加上**目录/后缀白名单**（只读 `.h`/`.cpp`）、**敏感文件黑名单**（拒绝 `.env`/`.pem`）和 **`max_span` 行数封顶**。 |
| **`resolve() + relative_to()` ≈ `weakly_canonical + mismatch`** | 1. **Windows 特有路径陷阱**：大小写不敏感、盘符切换、`\\?\` 长路径前缀、NTFS Junction/软链接都可能让单纯字符串前缀比较翻车（必须用组件级 `relative_to`，不要用 `str(target).startswith(str(root))`！如 `D:\repo_evil` 会骗过 `startswith("D:\repo")`！）。<br>2. **TOCTOU 竞态**：先校验路径再打开文件，如果中间有其他进程替换了软链接，依然存在微秒级竞态窗口。 | 写完 `target.relative_to(root)` 之后，再确认 `target.is_file()` 且后缀在白名单内；高安全场景还需要 OS 级沙箱/容器或只读低权限账号兜底。 |

---

## 三、 未见现象验证（巩固闭环）

先用上层判别规则判断，再点开解析：

1. **新场景 1**：某 AI 编程助手宣传“拥有 1000 万 Token 无限记忆”，但抓包发现它实际上是把代码库索引到向量库里，每次提问只挑最相关的 6 个文件（约 8,000 Token）放进 API 请求发给 32K 模型。它的 **Context Window** 是 1000 万还是 32K？
2. **新场景 2**：同事写安全校验 `if str(target).startswith(str(root)):`，假设 `root = Path("D:/repo")`，攻击者/模型传入 `"../repo_secrets/key.txt"`，展开成 `"D:/repo_secrets/key.txt"`。能拦住吗？

<details>
<summary>💡 点击查看判别解析</summary>

1. **新场景 1 → `32K`（不是 1000 万）**：1000 万是**外部向量库存储量（`非 A`）**，真正单次前向推理能同时注意到的物理桌面面积依然只有 32K。
2. **新场景 2 → 拦不住！高危漏洞！** `"D:/repo_secrets/key.txt".startswith("D:/repo")` 返回 `True`！这正是字符串前缀对比的经典坑。Python 的 `target.relative_to(root)` 按**路径组件（path parts）**比较，会直接正确抛 `ValueError`。

</details>

---

## 四、 动手与收尾（35m + 10m）

1. 完成 [exercise.py](file:///d:/Antigravity/AI大模型开发/days/day05_safe_code_reader/exercise.py) 中的 `safe_read_cpp`（`resolve + relative_to + max_span + L0001 | ...`）和 `search_cpp_keyword`（记得 `.as_posix()`）。
2. 终端验收：`python practice.py day5`。
3. **今日 3 行笔记模板**：① Context Window ≠ 权重记忆 ≠ 外存数据库，且标称≠有效；② `startswith` 挡不住同前缀兄弟目录，`relative_to` 才行；③ 明天啃 Day 06：自注意力/KV Cache + 最核心的 `LOG_xxx` 转正则反查源码！
