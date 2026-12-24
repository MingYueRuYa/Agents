# Day 11：轻量 RAG 入门 —— 检索历史故障知识库补齐环境归因

> **60m 节奏**：15m 原理 → 35m [exercise.py](file:///d:/Antigravity/Agent/days/day11_kb_keyword_rag/exercise.py) → 10m 验收 ｜ **阅读**：《图解大模型》第 8 章前半（语义搜索与 RAG 基础流程）

**目标**：为第 ② 层挂接 `search_known_issues`——让 Agent 结合源码定位与 [known_issues.json](file:///d:/Antigravity/Agent/knowledge_base/known_issues.json) 的环境经验（杀软误杀、双显卡切换等）给出可落地方案。

---

## 一、C++ 类比与 ⚠️ 类比缺陷

- **微调（Fine-Tuning）** ≈ 每次改配置都要重编重发 20GB `.exe` 安装包（成本高、不实时）。
- **检索增强生成（Retrieval-Augmented Generation, RAG）** ≈ 外挂可热更新的 SQLite/JSON 配置索引表（知识秒级更新、每条带 `KB-001` 来源可溯源 Grounding）。

```python
scored.sort(key=lambda item: item[0], reverse=True)
return [item[1] for item in scored[: max(1, top_k)]]
```

| 类比缺陷（Limitation） | 真实 RAG 行为 |
| :--- | :--- |
| 配置表查中即可直接 `switch` 返回 | RAG 召回的 Top-K 文本**仍须塞进 Prompt 由 LLM 综合推理**，可能存在“召回对但读偏”或“召回错带偏模型” |
| 配置文件更新立即可查 | 若升级成向量库（Vector DB），**改知识条目或换 Embedding 模型须同步重算向量索引** |

---

## 二、工程概念靶图（Concept Target Diagram）：是否为 `精确符号加权检索（Lexical / Keyword Retrieval） (A)`

- **上层规则**：`万物` → 靠**离散字面子串、错误码、API 符号或关键词权重匹配**，保证冷门错误码/函数名零漂移召回 = `A`；否则 = `非 A`。
- **下层正负例**：
  - 正例 1：`retrieve_kb("CreateProcessW win32_err=5", entries)` 对 `keywords` 精确命中 `+5.0` 稳锁 `KB-001` → 离散字面高权重锚定 → `A`
  - 正例 2：**BM25** 算法按逆文档频率（IDF）对 `"0x887A0004"`/`"vcruntime140.dll"` 给高分命中 `KB-004`/`KB-005` → 稀缺符号词项匹配 → `A`
  - 反例 1：纯稠密向量语义检索（Dense Vector Search）仅算余弦相似度，易混淆 `0x887A0004` 与 `0x887A0005` → 连续语义压缩丢刚性分辨力 → `非 A`
  - 反例 2：不做打分筛选，把 500 条 KB 全量塞进 Prompt → 无检索过滤与排序 → `非 A`

**相似概念解释**：
- **稠密向量检索（Dense Vector / Semantic Search）**：靠 Embedding 余弦相似度匹配；极擅长口语同义改写（`"双显卡闪退"` ↔ `"GPU 切换"`），但易串相似错误码。
- **稀疏词法检索（Sparse Lexical Search / BM25）**：靠精确词项重合与稀缺度（IDF）打分；死锁错误码/API 名不串码，但词面不重合即漏召回。
- **混合检索（Hybrid Search）+ 重排（Rerank）**：工业界 v0.2 标配——同时跑 BM25 与向量检索并用倒数秩融合（RRF）合并，再用精排模型（Reranker）挑出 Top-K。

<details><summary>自测：用户口述“我电脑是双显卡笔记本，一点图标卡在显卡界面就退出了”（无任何英文错误码/API），仅用今天的 `retrieve_kb` 漏召回了 `KB-004`。说明什么？</summary>

暴露了纯词法检索（`A`）的词面盲区——这正是第二阶段接入向量语义检索实现 Hybrid Search 的直接动因。

</details>

---

## 三、动手任务（`exercise.py`，35m）

实现 `retrieve_kb(query, kb_entries, top_k=2)`（顶部已给 `TOKEN_RE`）：
1. `q_lower = query.lower()`；`q_tokens = {tok for tok in TOKEN_RE.findall(q_lower) if len(tok) >= 2}`（去重防刷分）。
2. 遍历计分：`keywords` 精准命中 `+5.0`；`title + root_cause` 中每个 `q_tokens` 命中 `+1.0`；**仅 `score > 0` 才收录**。
3. 降序排序取 `[: max(1, top_k)]`。
- **边界坑**：无关查询 `"xyz_unrelated_query_999"` 必须返回空列表 `[]`（别返 0 分条目）。

---

## 四、验收与笔记（10m）

```powershell
python practice.py day11            # 验收 exercise.py
python practice.py day11 --solution # 对照参考答案
```

**3 行笔记**：① RAG 优于微调做实时知识热更新；② 纯向量易串错误码、纯词法漏同义改写；③ 明天做 Day 12 安全护栏（脱敏 + 防重复调用）。
