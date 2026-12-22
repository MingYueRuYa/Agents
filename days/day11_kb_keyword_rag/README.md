# Day 11：轻量 RAG 入门 —— 检索历史故障知识库补齐环境归因

> **今日耗时预算**：60 分钟（15 分钟原理 + 35 分钟编码 + 10 分钟验收与思考）

---

## 一、 今日目标与系统位置

C++ 源码能告诉你“程序在哪里失败了”（例如 `CreateProcessW` 返回 `win32_err=5`），但**源码本身往往不包含“玩家电脑上的真实外部诱因与客服排障方案”**：
- 为什么突然大面积 `win32_err=5`？可能是昨晚某款杀软更新了特征库，误隔离了 `StarGameClient.exe`。
- 为什么 `hr=0x887A0004`？可能是双显卡笔记本默认跑在了核显上，需要在 Windows 图形设置里切独显。

这就是我们在第 ② 层中挂接 **`search_known_issues`（轻量 RAG 知识库检索）** 的意义：让 Agent 一手拿源码证据，一手查历史运维经验库，给出普通程序员都能照做的解决方案。

---

## 二、 Windows C++ 开发者深度类比（含代码对照）

做桌面软件架构时，很多同学听过 **微调（Fine-Tuning）** 和 **RAG（检索增强生成）**，用 C++ 工程视角一秒看穿区别：

1. **微调（Fine-Tuning）≈ 每次改配置都要重新编译并重发一个 20GB 的 `.exe` 安装包**：
   - 今晚新爆发一个杀软误杀问题，明天你还得重训模型权重，成本极高且无法即时生效。
2. **RAG ≈ 程序运行时外挂一个可热更新的 SQLite / JSON 配置索引表**：
   - 把已知故障写进 [known_issues.json](file:///d:/Antigravity/Agent/knowledge_base/known_issues.json)，推理前按错误码和症状实时检索出最相关的 Top-2 条目塞进上下文，知识秒级热更新，且每条答案都有 `KB-001` 来源可追溯！

### C++17 vs Python 并列代码对照

```cpp
// C++ 思维：多信号加权打分 + 过滤零分 + std::partial_sort 取 Top-K
std::vector<ScoredEntry> scored;
for (const auto& entry : kb_entries) {
    double score = 0.0;
    for (const auto& kw : entry.keywords) {
        if (q_lower.find(ToLower(kw)) != std::string::npos) score += 5.0;
    }
    for (const auto& tok : q_tokens) {
        if (haystack.find(tok) != std::string::npos) score += 1.0;
    }
    if (score > 0.0) scored.push_back({score, &entry});
}
std::sort(scored.begin(), scored.end(), [](auto& a, auto& b){ return a.score > b.score; });
```

```python
# Python 写法：元组排序 key=lambda item: item[0], reverse=True 后直接切片 [:top_k]
scored.sort(key=lambda item: item[0], reverse=True)
return [item[1] for item in scored[: max(1, top_k)]]
```

---

## 三、 新概念精讲：《学习观》概念靶图

一提到 RAG，很多教程就会让人直接盲目上向量数据库（Embedding），结果一遇到错误码排查就翻车——因为 `0x887A0004` 和 `0x887A0005` 在语义向量空间里距离极其接近，但实际上是完全不同的两个 DXGI 错误！下面用概念靶图厘清**精确符号加权检索（Lexical Retrieval）**与**纯稠密向量语义检索（Dense Vector Search）**的边界。

### 1. 上层：判别规则（共象层）

> **万物** ──【如果某检索策略具备 **【依赖字面精确子串、错误码、API 符号或关键词权重进行离散词项匹配，从而保证精确错误码/函数名零漂移召回】**，则归为 `精确符号加权检索 (A)`；如果不具备该共有属性，则归为 `非 A`】──> **是否为 精确符号加权检索 (A)**

### 2. 下层：正负例与具体推测（对象层）

- **正例 1**：在 `retrieve_kb("CreateProcessW win32_err=5", entries)` 中，对 `keywords` 精确命中给予 `+5.0` 高权重，使 `KB-001` 稳居第一，不会因为其他条目也含 `"CreateProcess"` 或 `"启动失败"` 而错位
  ──【具体推测：因为依靠 `win32_err=5` 与 `CreateProcessW` 的离散字面精确匹配和高权重锚定，保证错误码绝对不漂移，具备全部【共有属性】】──> **`A`**
- **正例 2**：工业级检索引擎中的 **BM25 算法** 针对 `"0x887A0004"`、`"vcruntime140.dll"` 等低频高区分度符号赋予极高逆文档频率（IDF）权重，精准命中 `KB-004` / `KB-005`
  ──【具体推测：因为 BM25 本质上也是基于词频与精确词项匹配的统计排序模型，能够死死咬住冷门错误码与 DLL 文件名，具备全部【共有属性】】──> **`A`**
- **负例 1（易混淆边界 B：纯稠密向量语义检索 Pure Dense Vector Search）**：把每条知识库转成 1536 维浮点数向量存入向量库，查询 `"hr=0x887A0004"` 时仅计算余弦相似度；当遇到口语化查询 `"双显卡笔记本一进游戏就闪退"`（零代码关键词）时向量检索能成功召回显卡条目，但在区分 `0x887A0004` 与 `0x887A0005` 时容易混淆
  ──【具体推测：因为纯向量检索把离散字符压缩成了连续语义空间，对同义改写极强却丢失了精确字面十六进制码的刚性分辨力，缺乏【离散词项精确匹配保证错误码零漂移】属性】──> **`非 A`（稠密语义检索）**
- **负例 2（易混淆边界 C：全量无筛选塞入 Prompt）**：懒得写检索打分，每次不管用户问什么都把整份 `known_issues.json`（假设生产环境有 500 条）全量拼进 Prompt 喂给模型
  ──【具体推测：因为根本不存在依据查询词的相关性打分与过滤机制，属于暴力上下文灌入，缺乏【词项匹配与排序过滤】属性】──> **`非 A`（全量暴力注入）**

```mermaid
flowchart LR
    W["万物 (各类 RAG 知识库检索策略)"] -->|"具备: 离散字面/错误码/API名匹配加权 且 保证精确符号零漂移"| Q["是否为 精确符号加权检索 (A)"]
    P1["正例1: keywords精准子串+5分 命中 'win32_err=5' 锁定 KB-001"] -->|"精准词项高权重锚定"| A["A: 精确符号加权检索"]
    P2["正例2: BM25按IDF高权重精准召回 'vcruntime140.dll'"] -->|"稀缺符号字面匹配"| A
    N1["负例1: 纯Embedding余弦相似度检索 易混淆0x887A0004与0x887A0005"] -->|"连续语义压缩 易漂移错误码"| NA["非 A: 纯向量检索或暴力注入"]
    N2["负例2: 不做检索 把500条KB全量塞进Prompt上下文"] -->|"无筛选无排序"| NA
```

### 3. 易混淆概念边界关系总结

- **关系判定**：`精确符号加权检索 (A)` 与 `纯向量语义检索 (B)` 属于**能力互补的互斥技术路线**——技术研发场景中，**单一路线都有盲区，所以工业界 v0.2 标准方案总是“混合检索（Hybrid Search = 精确词法 A + 向量语义 B）+ Rerank 重排”**！
- **判别分水岭对比表**：

| 检索方案 | 搜 `"0x887A0004"` / `"err_code=2003"` | 搜 `"双显卡画面初始化挂了"`（无任何代码词） |
| :--- | :--- | :--- |
| **精确符号加权 (`A`)** | ✅ 极准（绝对不串码） | ⚠️ 弱（词面不重合就漏召回） |
| **纯向量语义 (`B`)** | ⚠️ 易串近似错误码 | ✅ 极强（擅长同义语义映射） |
| **混合检索 (`A + B`)** | ✅ 精准锁码 | ✅ 同义词也能捞回 |

### 4. 未见现象验证（巩固闭环）

请先用上层判别规则判断以下 2 个新现象是否属于 `A`：
1. **新场景 1**：用户输入 `"AntiCheat WaitForSingleObject INFINITE"`，`retrieve_kb` 精确命中 `KB-003` 的关键词列表，返回 `KB-003` 作为 Top-1。
2. **新场景 2**：客服转来一句用户口述 `"我电脑是双显卡笔记本，一点图标好像卡在显卡界面就退出了"`，里面没有任何 `D3D11CreateDevice`、`0x887A0004`、`105` 等字眼，只用今天的 `retrieve_kb` 去搜，发现 `KB-004` 得分很低甚至被漏掉。

<details>
<summary>💡 点击查看判别解析</summary>

1. **新场景 1 → `A`**：完美命中了精确函数名和宏常量关键词，体现了符号检索的确定性优势。
2. **新场景 2 → 这恰恰暴露了纯词法检索（`A`）的边界，需要 `非 A`（向量语义检索 `B`）来补齐！** 因为用户自然语言描述里没有和 `KB-004` 重合的英文技术词（`KB-004` 只有 `"显卡"` 可匹配），这正是你在第 2 阶段升级为 `BM25 + Embedding` 混合检索的直接动因。

</details>

---

## 四、 今日动手任务逐行拆解（`exercise.py` 实战指南）

打开 [exercise.py](file:///d:/Antigravity/Agent/days/day11_kb_keyword_rag/exercise.py)，顶部的 `TOKEN_RE` 已帮你分好英文错误码/文件路径与连续中文词，实现 `retrieve_kb(query, kb_entries, top_k=2)`：

1. **提取查询词**：
   - `q_lower = query.lower()`
   - `q_tokens = {tok for tok in TOKEN_RE.findall(q_lower) if len(tok) >= 2}`（用 `set` 去重，避免查询词重复出现刷高分）。
2. **遍历打分**：
   - 对每条 `entry`，初始化 `score = 0.0`。
   - **关键词精准命中加权**：`for kw in entry.get("keywords", []):` 若 `str(kw).lower() in q_lower:` 则 `score += 5.0`。
   - **正文词项重叠加分**：拼合 `text = f"{entry.get('title', '')} {entry.get('root_cause', '')}".lower()`，遍历 `q_tokens`，命中一个 `score += 1.0`。
   - **过滤零分**：只有 `if score > 0:` 才加入 `scored.append((score, entry))`。
3. **排序与截断**：
   - `scored.sort(key=lambda item: item[0], reverse=True)`
   - `return [item[1] for item in scored[: max(1, top_k)]]`。
- **验收边界陷阱提示**：
  - `verify.py` 会传入完全无关的查询 `"xyz_unrelated_query_999"`，必须返回空列表 `[]`（千万别把 `score == 0` 的条目也排进去返回）。

---

## 五、 一键验收命令

```powershell
python practice.py day11
python practice.py day11 --solution
```
