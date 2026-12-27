# 第 2 周总览：装引擎 —— 把第 1 周的日志与 C++ 工具组装成生产级诊断 Agent

> **对应路线图**：[ROADMAP.md](file:///d:/Antigravity/Agent/ROADMAP.md) 第 2 周（Day 08 – Day 14）｜ **上周基础**：[WEEK01.md](file:///d:/Antigravity/Agent/WEEK01.md)（已备好日志降噪器、C++ 源码工具与单次 API 调用）

---

## 一、 第 2 周和第 1 周是怎么严丝合缝咬合的？

**第 2 周不是另起炉灶讲空泛的大模型开发，而是把你在第 1 周亲手写好的「日志解析器 + C++ 源码工具」组装成完整的 [src/agent.py](file:///d:/Antigravity/Agent/src/agent.py) 诊断系统！**

看看第 1 周末（Day 07）留下的 **5 个半成品缺口**，正好一一对应第 2 周的 7 天代码：

| 第 1 周末（Day 07）的半成品短板 | 第 2 周哪一天补上 | 直接调用/改造了第 1 周的哪个成果 | 落地到本项目哪个文件 |
| :--- | :--- | :--- | :--- |
| ① Day 07 模型返回的是自然语言散文，UI 没法点击跳转到对应 `.cpp` 行号 | **Day 08** | 解析 Day 07 `ask_llm` 的回复文本，校验必填 `source_file` 与 `summary` | [src/report_schema.py](file:///d:/Antigravity/Agent/src/report_schema.py) |
| ② Day 07 的 C++ 源码还是人手工挑出来塞进 Prompt 的，模型不会自己查代码 | **Day 09 & Day 10** | 把 **Day 05 `safe_read_cpp`** 和 **Day 06 `find_matching_macro`** 封装成 Tool Schema，放进 30 行 `while` 循环让模型拿着 **Day 04 日志锚点** 自己翻 C++ 仓库 | [src/agent.py](file:///d:/Antigravity/Agent/src/agent.py) |
| ③ C++ 源码只能看到 `CreateProcessW` 报 `win32_err=5`，看不到“杀软误杀/双显卡切换”等客户端运维经验 | **Day 11** | 拿 Day 03/04 提取的报错码与 Day 05/06 查出的 API 名去检索 [known_issues.json](file:///d:/Antigravity/Agent/knowledge_base/known_issues.json) | [src/kb_search.py](file:///d:/Antigravity/Agent/src/kb_search.py) |
| ④ 玩家日志含 `C:\Users\真名` 和内网 IP 直接发公网泄密；且模型可能死循环重复调 `read_code` | **Day 12** | 在 **Day 03/04 日志输出后**加 PII 脱敏；在 **Day 09/10 工具分发前**拦截重复读同一段 C++ 代码 | `log_parser.py` + `agent.py` 护栏 |
| ⑤ 改一句 Prompt 不知道 4 份故障日志有没有被改崩，也不知道来了第 5 种新报错能不能破案 | **Day 13 & Day 14** | 批量跑 `sample_logs/case1~4.log` 量化评测；再造第 5 份缺 `vcruntime140.dll` 新日志，**零改代码**全链路自动破案！ | [eval/run_eval.py](file:///d:/Antigravity/Agent/eval/run_eval.py) + [main.py](file:///d:/Antigravity/Agent/main.py) |

---

## 二、 每日动线（15-35-10）

1. **前 15m**：读当天 `days/dayXX_*/README.md`（看懂该 Agent 原理如何解决上面对应的客户端诊断缺口）。
2. **中间 35m**：完成 `exercise.py` 中的 `# TODO`（直接运行 `python days/dayXX_*/exercise.py` 可看到它读取本项目真实 `.log` / `.cpp` / `known_issues.json` 向下游传数据的全过程）。
3. **最后 10m**：运行 `python practice.py dayX` 查看 **`--- 实际运行输出效果 ---`** 并验收，`git commit` + 3 行笔记。

---

## 三、 第 2 周 7 天全景地图（与第 1 周完全同构对照）

| 天数 | 一站式手册 | 本项目拼装位置（承接第 1 周哪些日志/C++ 零件） | 配套大模型 / Agent 原理（解决什么工程痛点） | C++ 主类比、核心收益与固有短处（Trade-offs） |
| :--- | :--- | :--- | :--- | :--- |
| **Day 08** | [day08_structured_json_output](file:///d:/Antigravity/Agent/days/day08_structured_json_output/README.md) | `report_schema.py`：接 **Day 07 模型回复**，剥除围栏废话并强校验 `source_file`（`.cpp` 路径）非空 | **思维链（CoT）与受限解码（Constrained Decoding）**：为何推理草稿字段要排在结论字段前面 | 强契约保 UI 跳转，但 **JSON 内推理有转义格式税、长 `reasoning` 拉高首屏延迟**，且 `{...}` 兜底易被前置 C++ 花括号误拼 |
| **Day 09** | [day09_tool_schema_and_dispatch](file:///d:/Antigravity/Agent/days/day09_tool_schema_and_dispatch/README.md) | `agent.py`（上）：把 **Day 05 `safe_read_cpp`** 写成 JSON Schema，越界报错转可读 JSON 促模型自愈重调 | **智能体-计算机接口（ACI / Poka-Yoke 防呆）**：为何给模型用的 C++ 读取工具不能用位掩码和字节偏移 | 详尽 Schema 提准确率但**每轮重传烧固定 Token 税、工具多易混淆**；一刀切捕 `Exception` **会掩盖宿主自身 Bug 诱发无效重试** |
| **Day 10** | [day10_manual_agent_loop](file:///d:/Antigravity/Agent/days/day10_manual_agent_loop/README.md) | `agent.py`（下）：输入 **Day 04 `case3` 静默卡死锚点**，循环自动调 **Day 06 反查 → Day 05 读源码** 揪出 `INFINITE` | **工作流（Workflows）vs 自主 Agent（ReAct）**：为何日志降噪固定写死（Workflow），翻 C++ 源码才用有界循环 | 固定 Workflow 0 Token 但**刚性漏检不可逆**；有界循环可追未知源码，但**历史重传呈 `O(S^2)` 累加且 `max_steps` 硬熔断会作废半程成果** |
| **Day 11** | [day11_kb_keyword_rag](file:///d:/Antigravity/Agent/days/day11_kb_keyword_rag/README.md) | `kb_search.py`：拿 **Day 03/04 错误码 + Day 06 查出的 API 名** 检索 `known_issues.json` 补齐杀软/显卡方案 | **RAG vs 微调（Fine-Tuning）& 词法 vs 向量检索**：回应 Day 04 伏笔——为何 `0x887A0004` 必须用精确符号加权防串码 | RAG 热更新有溯源但**每轮加检索延迟与上下文税**；词法加权锁死错误码，但**对口语同义词 0 召回且缺 IDF/否定词识别** |
| **Day 12** | [day12_guardrails_and_masking](file:///d:/Antigravity/Agent/days/day12_guardrails_and_masking/README.md) | 安全护栏：对 **Day 01~04 日志**擦除 `<USER>`/`<IP>`/`<REDACTED>`（保留 `AppData` 拓扑）+ 拦截重复调 **Day 05 `read_code`** | **纵深防御护栏（Layered Guardrails）与工具风险分层**：回应 Day 07 注入缺陷——安全必须在模型外代码层硬拦截 | 统一压成 `<IP>`/`<USER>` 防泄密，但**实体坍塌会抹掉双 IP 冲突或中文用户名导致 ANSI 崩溃的真凶**；精确幂等拦不住微调行号鬼打墙 |
| **Day 13** | [day13_automated_eval](file:///d:/Antigravity/Agent/days/day13_automated_eval/README.md) | `eval/run_eval.py`：加载 `eval/cases.json`，跑通 `case1~4.log` 自动检验引用的 `.cpp` 文件、分类与核心机制词召回率 | **评估驱动开发（EDD）与结果+轨迹双评测**：防止模型没调 `read_code` 瞎蒙猜对分类，杜绝凭感觉改 Prompt | 代码硬断言 0 成本可复现，但**字面匹配会误杀同义正确表达（假阴性）、漏判否定句与全量乱引刷召回（假阳性）** |
| **Day 14** | [day14_capstone_custom_fault](file:///d:/Antigravity/Agent/days/day14_capstone_custom_fault/README.md) | `main.py` 两周大合龙：构造第 5 号缺 `vcruntime140.dll` 日志，**零改代码**让 Day 01~13 全链路自动命中 `patch_verifier.cpp` + `KB-005` | **AI 工程护城河（Harness / Context / Eval 飞轮）**：为何你的 C++ 领域确定性工具链（及后续 `.dmp` 解析）才是真壁垒 | 三层架构零改代码泛化新故障且省钱可控，但**与客户端日志规范双端强耦合、存在前置裁剪级联误差且小临时任务偏重** |

---

## 四、 两周贯通毕业自检（周日 5 分钟）

1. **串起全链路**：一份 `case3_silent_hang.log` 从磁盘读入，依次流经本项目哪几个 `.py` 文件、调用了哪几个工具，最终变成结构化 Markdown 报告？
2. **首尾呼应 1（Day 03/06 ↔ Day 10）**：为什么本书推崇“前端日志切分折叠用确定性 Python Workflow（0 Token），中间查未知 C++ 调用链才用 5 步有界 Agent Loop”？
3. **首尾呼应 2（Day 04 ↔ Day 11）**：为什么客户端故障检索既需要 Day 11 的精确错误码/API 符号匹配，又需要在第二阶段升级为 `BM25 + Day 04 Embedding` 混合检索？
4. **首尾呼应 3（Day 05/07 ↔ Day 12）**：Day 07 点破了“Chat Template 无硬件 NX 隔离”，Day 05 和 Day 12 分别在输入侧和工具执行侧加了哪几道确定性代码护栏来兜底？
5. **首尾呼应 4（Day 08 ↔ Day 13）**：如果没有 Day 08 的强契约结构化字段（`cited_files`、`category`），Day 13 的自动化回归评测器还能稳定跑起来吗？
