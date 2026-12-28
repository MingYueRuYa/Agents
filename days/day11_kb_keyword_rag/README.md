# Day 11：轻量 RAG 入门 —— 检索历史故障知识库补齐环境归因

> **60m 节奏**：15m 原理 → 35m [exercise.py](file:///d:/Antigravity/Agent/days/day11_kb_keyword_rag/exercise.py) → 10m 验收 ｜ **阅读**：《图解大模型》第 8 章前半（语义搜索、分块与 RAG 基础流程）👉 [渐构精读](file:///d:/Antigravity/Agent/days/day11_kb_keyword_rag/day11_图解大模型_渐构精读.md)

**目标**：为第 ② 层挂接 `search_known_issues`——结合 C++ 源码定位与 [known_issues.json](file:///d:/Antigravity/Agent/knowledge_base/known_issues.json) 运维知识库，补齐“杀软误杀、双显卡切换、运行库缺失”等代码外环境归因。
- **承接第 1 周 → 项目拼装位置**：补齐 **Day 05–06 纯看 C++ 源码的盲区**（源码只看得到 `CreateProcessW` 返回 `win32_err=5`，看不到“昨晚某杀软更新误隔离了客户端”），落地到 [src/kb_search.py](file:///d:/Antigravity/Agent/src/kb_search.py)，作为第 4 把工具挂进 Day 10 的 Agent 循环。
- **今日原理 ↔ 代码绑定（回收 Day 04 伏笔）**：回应 Day 04 留下的悬念——客户端故障查询常带 `0x887A0004`、`win32_err=5` 等精确符号，必须先用今天的**精确词法加权检索**锁死错误码不串台，阶段二再融合 **Day 04 的 Embedding 向量**覆盖口语症状描述。

---

## 一、大模型核心原理：检索增强生成（Retrieval-Augmented Generation, RAG）vs 微调（Fine-Tuning）

- **第一性原理（First Principles）**：
  - 预训练权重对私有/高频变化事实是**闭卷死记（Parametric Memory）**；**RAG** 是在推理前先去外部权威库检索出高相关片段塞进当前 Prompt，把问题变成**带参考资料的开卷阅读理解（Non-parametric Grounding）**。
  - 标准 RAG 三阶段：**① 离线索引（Indexing：文档切块 Chunking + 建倒排/向量索引）→ ② 在线检索（Retrieval + Rerank 重排取 Top-K）→ ③ 接地生成（Grounded Generation：要求模型仅据召回证据作答并标明引用 ID）**。
- **C++ 类比**：**微调（Fine-Tuning）** ≈ 每次改业务规则都要**重编重发 20GB `.exe` 安装包**；**RAG** ≈ 主程序不变，运行时**按需查询可秒级热更新的外部 SQLite / JSON 索引表**。

| 类比缺陷（Limitation） | 真实 RAG 行为与避坑 |
| :--- | :--- |
| SQLite 查主键 100% 精确命中且不带无关行 | 自然语言检索有**召回噪音（Retrieval Noise）**：若把不相关的 `KB-002` 误召回塞进 Prompt，反而可能把原本能答对的模型**带偏（Distractor Effect）**！故无相关条目时必须返回空 `[]` |
| 结构化表天生按行切好 | 非结构化长文档需先**分块（Chunking）**：切太碎会砍断“报错现象 ↔ 解决方案”上下文；切太大则语义混杂、浪费窗口 |
| 以为微调也能用来灌入每日新增工单 | 微调擅长教**稳定输出格式、领域语气或小模型能力蒸馏**，用来塞具体事实极易遗忘旧知识（灾难性遗忘）且无法附 `KB-xxx` 可验证溯源链接 |

**概念靶图（Concept Target Diagram）：是否为 `检索增强生成 RAG (A)`**
- **上层规则**：`万物` → **在推理期根据当前查询动态从外部知识源按相关度检索出局部片段，注入上下文供生成模型据证作答（无需更新模型权重）** = `A`；否则 = `非 A`。
- **下层正负例**：
  - 正例 1：Agent 提取出 `CreateProcessW win32_err=5` 后检索 `known_issues.json` 召回 Top-1 `KB-001`（杀软隔离排障步骤），注入上下文生成带 `[KB-001]` 引用的修复方案 → 动态局部检索+注入生成 → `A`
  - 正例 2：用 `BM25 + Embedding` 从 10 万篇技术文档召回前 3 段相关切片喂给本地 `Qwen-7B` 回答运维问题 → 外部按需检索+接地生成 → `A`
  - 反例 1：把 5,000 条历史客服问答做成训练集跑 **LoRA 微调（Fine-Tuning）** 更新权重，线上推理时不挂任何外部检索库直接裸答 → 改权重闭卷作答，无推理期外部检索 → `非 A（参数微调）`
  - 反例 2：不管用户问什么故障，每次都把整份知识库全文硬塞进 128K System Prompt（**全量上下文塞入 Context Stuffing**）→ 无按查询相关性检索过滤机制，库稍大即爆窗 → `非 A`

**相似概念解释**：
- **RAG vs 微调（Fine-Tuning / LoRA）**：缺**实时/私有/需溯源事实**选 RAG；缺**特定输出风格、固定 DSL 语法或端侧小模型提速**选微调；复杂企业场景可“RAG 供事实 + 微调定格式”。
- **分块（Chunking） vs 重排（Reranking）**：Chunking 决定入库颗粒度；Reranking 用交叉编码器（Cross-Encoder）对粗召回的前 20 条做精细相关性二次排序挑出前 3 条，大幅减少带偏噪音。

<details><summary>自测：公司每周都会新增十几个新版显卡驱动兼容性故障解决方案，且客服界面要求展示“参考知识编号 KB-xxx”。该用 LoRA 微调还是 RAG？</summary>

必须用 **RAG（`A`）**。支持知识秒级热增删、零训练成本，且能精确返回 `KB-xxx` 溯源编号防幻觉。

</details>

---

## 二、C++ → Python 类比与缺陷

```cpp
// C++：多信号加权打分 -> 过滤 0 分 -> 降序取 Top-K
for (const auto& e : entries) {
    double s = MatchKeywords(q, e.keywords) * 5.0 + MatchTokens(q_toks, e.text) * 1.0;
    if (s > 0.0) scored.push_back({s, &e});
}
std::partial_sort(scored.begin(), scored.begin() + std::min(k, scored.size()), scored.end(), ...);
```

```python
scored.sort(key=lambda item: item[0], reverse=True)
return [item[1] for item in scored[: max(1, top_k)]]
```

| C++ 类比 | ⚠️ 类比缺陷 | 踩坑点 |
| :--- | :--- | :--- |
| `scored.sort()` 直接排 `(score, dict)` 元组 | **Python 元组比较暗坑**！若两条记录 `score` 完全相等（如都得 `5.0` 分），`scored.sort()` 不指定 `key` 时会继续比较元组第 2 项 `dict`，而 Python `dict < dict` 直接抛 `TypeError: '<' not supported between instances of 'dict' and 'dict'`！ | **必须显式传 `key=lambda item: item[0]`** 只按分数排（Python Timsort 稳定排序会自动保持原先后顺序） |

---

## 三、工程概念靶图：是否为 `精确符号加权检索（Lexical / Keyword Retrieval） (A)`

- **上层规则**：`万物` → 靠**离散字面子串、错误码、API 名或稀缺词项（如 BM25 IDF）精确匹配计分**，保证冷门错误码零漂移召回 = `A`；否则 = `非 A`。
- **下层正负例**：
  - 正例 1：`retrieve_kb("CreateProcessW win32_err=5", entries)` 对 `keywords` 精确命中 `+5.0` 稳锁 `KB-001` → 精确符号高权重锚定 → `A`
  - 正例 2：**BM25** 按逆文档频率（IDF）对 `"0x887A0004"`/`"vcruntime140.dll"` 给高分精准命中 `KB-004`/`KB-005` → 离散稀缺词项匹配 → `A`
  - 反例 1：**纯稠密向量检索（Dense Vector Search）**仅算 Embedding 余弦相似度，把 `0x887A0004` 与 `0x887A0005` 判为 `0.97` 高相似串码 → 连续语义压缩丢字面刚性 → `非 A`
  - 反例 2：不过滤 `score == 0`，用户搜无关词也硬返前 2 条知识库干扰模型 → 污染上下文 → `非 A`

**相似概念解释与收益-短处权衡（Trade-offs）**：
- **稀疏词法检索（Sparse Lexical Search / BM25） vs 稠密向量检索（Dense Vector Search）**：前者锁死错误码/函数名不漂移但怕口语同义词；后者懂口语同义改写但易串近似错误码。
- **混合检索（Hybrid Search = BM25 + Embedding + RRF 倒数秩融合）**：工业界 v0.2 标配（路线图阶段二 Day 17–18 实战），兼顾精准锁码与口语召回，但代价是维护双套索引与重排算力开销。

| 本节技术方案 | 核心好处（收益 Pros） | 固有短处与连带代价（短板 Cons） |
| :--- | :--- | :--- |
| **外部 RAG 检索增强**<br>（vs 参数微调 Fine-Tuning） | 知识秒级热增删、零训练成本、可附 `KB-xxx` 精确溯源编号抑制幻觉。 | 1. **持续在线延迟与上下文 Token 税**：每次请求都要走一遍检索并将召回文档塞入 Prompt 重复计费（微调内化后推理 0 额外上下文）。<br>2. **检索天花板与新旧知识冲突**：一旦检索器漏召回（Recall=0）则生成必错；若库内新旧两条矛盾 `KB` 被同时召回，反而会误导模型精神分裂。 |
| **精确词法加权检索 `retrieve_kb`**<br>（子串 `+5.0` / 分词 `+1.0`） | 零向量库依赖、毫秒级响应，对 `0x887A0004`、`win32_err=5` 等精确符号 100% 锁死不串码。 | 1. **零语义泛化（词汇鸿沟）**：玩家搜口语“点开始转圈没反应”与库内“IPC 握手死锁”字面零重合时直接得 `0` 分漏召回。<br>2. **缺 IDF 惩罚与否定词盲区**：高频泛词（`error`/`failed`）与稀缺致命码在分词层同享 `+1.0` 分易抬高噪音；且搜 `"not win32_err=5"` 反而因含该子串拿高分误命中。 |

<details><summary>自测：为什么遇到无关查询 `"xyz_unrelated_query_999"` 时，`retrieve_kb` 必须返回空列表 `[]` 而不能凑够 `top_k=2` 返回 0 分条目？</summary>

0 分无关知识一旦塞进 Prompt 会变成强干扰噪音（Distractor），诱导大模型强行往无关故障上硬靠。

</details>

---

## 四、动手任务（`exercise.py`，35m —— 含端到端串联）

实现 `retrieve_kb(query, kb_entries, top_k=2)`（顶部已给 `TOKEN_RE`）：
1. `q_lower = query.lower()`；`q_tokens = {tok for tok in TOKEN_RE.findall(q_lower) if len(tok) >= 2}`（`set` 去重防重复词刷分）。
2. 遍历计分：`keywords` 子串命中 `+5.0`；`title + root_cause` 中每个 `q_tokens` 命中 `+1.0`；**仅 `score > 0` 才收录**。
3. 用 `scored.sort(key=lambda item: item[0], reverse=True)` 排序（**必写 `key=` 防同分比较 `dict` 报错！**），返回前 `max(1, top_k)` 条字典。
- 完成后可运行 `python days/day11_kb_keyword_rag/exercise.py` 查看“读磁盘故障日志提取错误行 + 加载磁盘 `known_issues.json` → 检索出对应运维修复方案”的端到端链路。

---

## 五、验收与笔记（10m）

```powershell
python practice.py day11            # 验收并查看 3 类故障 Top 命中结果
python practice.py day11 --solution # 对照参考答案
```

**3 行笔记**：① 动态事实溯源用 RAG、稳定格式蒸馏用微调；② 元组含 `dict` 排序必写 `key=lambda x: x[0]` 且过滤 0 分防噪音；③ 明天做 Day 12 多层安全护栏。
