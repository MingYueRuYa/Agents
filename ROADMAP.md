# 16 周（每天 1 小时）Windows C++ 转 AI 应用开发实战路线图

> **核心策略**：用 Python 主流 AI 技术栈拿通用入场券，用「Windows 桌面底层能力 + 日志源码诊断 / 端云协同 Agent」做简历杀手锏。

---

## 一、 每日 60 分钟铁律

### 1. 「四不学」负面清单（省下 300 小时弯路，同时看清取舍代价）
- [ ] **不啃深度学习数学与模型训练**：不推反向传播公式、不从零训权重，聚焦上下文工程、工具编排、检索与评测。（*代价边界：放弃底层算法/推理内核调优岗位；第 4 周遇到量化与余弦检索时通过 Day 17 30 行体感脚本按需补直觉*）
- [ ] **不从头背 Python 语法书**：用 C++ 工程直觉快速映射，只学 `dict`/推导式、`Type Hints`、`Pydantic`、`asyncio`。（*代价边界：初期易被 CPython 引用语义、惰性游标耗尽、GIL 与 C++ 值语义差异绊倒，故每课专设「C++ 类比缺陷与收益-短处对比」排雷*）
- [ ] **前 3 周不用重型编排框架**：先吃透本项目 `src/agent.py` 的原生 30 行 Tool Calling 循环，再上 `LangGraph`。（*代价边界：手写循环无内置状态持久化快照、并发分支图与断点恢复 HITL，第 8 周业务分支复杂化后即切换 `LangGraph`*）
- [ ] **不死磕 Web 前端**：测试 UI 用 `Chainlit` / `Streamlit`，或用你擅长的 `Qt / C++` 直接调本地 API。（*代价边界：快速框架定制复杂多面板交互受限，产品化交付优先走你擅长的 `Qt / C++` 端云协同桌面壳*）

### 2. 「15-35-10」每日微闭环
1. **前 15 分钟**：只读今天要改的那 1 个模块或 1 节文档。
2. **中间 35 分钟**：写代码 / 改 Prompt / 跑评测，让最小功能跑起来。
3. **最后 10 分钟（最关键）**：`git commit` 并写 3 行笔记，写明**明天第一行代码改什么**。

---

## 二、 第 1–2 周每日 1 小时闯关清单（`python practice.py list` 查看进度）

> 每天打开对应目录的 `README.md` + 配套阅读（合计 **15 分钟原理**）→ 填写 `exercise.py` 中的 `# TODO`（35 分钟动手）→ 运行 `python practice.py dayX`（10 分钟一键验收）。参考答案在同目录 `solution.py`。
> 配套读物说明：**《图解大模型》**=《图解大模型：生成式AI原理与实战》（第 4–5 章速览/跳过，第 10–12 章训练微调按“四不学”暂略读）；**Anthropic 短文**=《Building Effective Agents》；**OpenAI 短文**=《A Practical Guide to Building Agents》。完整分层书单见 [Agent开发与大模型前置学习推荐书单（按阶段分层与避坑）.md](file:///D:/Antigravity/聊天备份/大模型与Agent开发/Agent开发与大模型前置学习推荐书单（按阶段分层与避坑）.md)。

### 第 1 周：Python 工程基础、日志降噪与源码反查核心（全景总览与自检：[WEEK01.md](file:///d:/Antigravity/Agent/WEEK01.md)）
- [ ] **Day 01**｜[day01_python_for_cpp](file:///d:/Antigravity/Agent/days/day01_python_for_cpp/README.md)：用 `dict` 与列表推导式统计日志级别与报错行
  - 📖 阅读（15m）：《图解大模型》**第 1 章**（前半：大模型全景直觉）｜[渐构精读](file:///d:/Antigravity/Agent/days/day01_python_for_cpp/day01_图解大模型_渐构精读.md)
- [ ] **Day 02**｜[day02_log_line_regex](file:///d:/Antigravity/Agent/days/day02_log_line_regex/README.md)：正则命名捕获与 `@dataclass` 解析日志结构体
  - 📖 阅读（15m）：《图解大模型》**第 1 章**（后半：判别模型 vs 生成模型）｜[渐构精读](file:///d:/Antigravity/Agent/days/day02_log_line_regex/day02_图解大模型_渐构精读.md)
- [ ] **Day 03**｜[day03_session_and_dedup](file:///d:/Antigravity/Agent/days/day03_session_and_dedup/README.md)：上下文降噪（上）——切分最新启动会话 & 折叠刷屏警告
  - 📖 阅读（15m）：《图解大模型》**第 2 章**（前半：**Token 分词**——看懂为何刷屏日志要先降噪）｜[渐构精读](file:///d:/Antigravity/Agent/days/day03_session_and_dedup/day03_图解大模型_渐构精读.md)
- [ ] **Day 04**｜[day04_silent_hang_detector](file:///d:/Antigravity/Agent/days/day04_silent_hang_detector/README.md)：上下文降噪（下）——捕获“无 ERROR 静默卡死”锚点
  - 📖 阅读（15m）：《图解大模型》**第 2 章**（后半：**Embedding 向量**——只看图建立数字坐标直觉）｜[渐构精读](file:///d:/Antigravity/Agent/days/day04_silent_hang_detector/day04_图解大模型_渐构精读.md)
- [ ] **Day 05**｜[day05_safe_code_reader](file:///d:/Antigravity/Agent/days/day05_safe_code_reader/README.md)：Agent 工具安全边界——拦截 `../` 越界与行数限幅
  - 📖 阅读（15m）：《图解大模型》**第 3 章**（前半：Transformer 输入输出流与上下文窗口）｜[渐构精读](file:///d:/Antigravity/Agent/days/day05_safe_code_reader/day05_图解大模型_渐构精读.md)
- [ ] **Day 06**｜[day06_log_to_cpp_mapper](file:///d:/Antigravity/Agent/days/day06_log_to_cpp_mapper/README.md)：核心难点突破——将 C++ `LOG_xxx("%s %08X")` 转正则反查源码
  - 📖 阅读（15m）：《图解大模型》**第 3 章**（后半：自注意力与 KV Cache 直觉，跳过公式）｜[渐构精读](file:///d:/Antigravity/Agent/days/day06_log_to_cpp_mapper/day06_图解大模型_渐构精读.md)
- [ ] **Day 07**｜[day07_prompt_and_first_llm_call](file:///d:/Antigravity/Agent/days/day07_prompt_and_first_llm_call/README.md)：第一次调用大模型 API——组装 `messages` 与诊断 System Prompt
  - 📖 阅读（15m）：《图解大模型》**第 6 章**（前半：提示结构、角色与采样参数）｜[渐构精读](file:///d:/Antigravity/Agent/days/day07_prompt_and_first_llm_call/day07_图解大模型_渐构精读.md)

### 第 2 周：结构化输出、手写 Agent 循环、RAG、护栏与 Eval（全景总览与自检：[WEEK02.md](file:///d:/Antigravity/Agent/WEEK02.md)）
- [ ] **Day 08**｜[day08_structured_json_output](file:///d:/Antigravity/Agent/days/day08_structured_json_output/README.md)：结构化输出——从模型回复中鲁棒提取与校验 JSON 报告
  - 📖 阅读（15m）：《图解大模型》**第 6 章**（后半：格式约束、思维链 CoT 与降幻觉）｜[渐构精读](file:///d:/Antigravity/Agent/days/day08_structured_json_output/day08_图解大模型_渐构精读.md)
- [ ] **Day 09**｜[day09_tool_schema_and_dispatch](file:///d:/Antigravity/Agent/days/day09_tool_schema_and_dispatch/README.md)：Function Calling（上）——定义工具 JSON Schema 与防崩分发器
  - 📖 阅读（15m）：Anthropic **《Building Effective Agents》**（前半：Workflow vs Agent 与工具设计）＋《图解大模型》第 7 章前半｜[渐构精读](file:///d:/Antigravity/Agent/days/day09_tool_schema_and_dispatch/day09_图解大模型_渐构精读.md)
- [ ] **Day 10**｜[day10_manual_agent_loop](file:///d:/Antigravity/Agent/days/day10_manual_agent_loop/README.md)：Function Calling（下）——手写 30 行 `while` 循环跑通多步 Agent
  - 📖 阅读（15m）：Anthropic **《Building Effective Agents》**（后半：组合模式与最简循环）＋速览《图解大模型》**第 7 章**（工具与 Agent 小节）｜[渐构精读](file:///d:/Antigravity/Agent/days/day10_manual_agent_loop/day10_图解大模型_渐构精读.md)
- [ ] **Day 11**｜[day11_kb_keyword_rag](file:///d:/Antigravity/Agent/days/day11_kb_keyword_rag/README.md)：轻量 RAG 入门——检索历史故障知识库补齐环境归因
  - 📖 阅读（15m）：《图解大模型》**第 8 章**（前半：语义搜索与 RAG 基础流程）｜[渐构精读](file:///d:/Antigravity/Agent/days/day11_kb_keyword_rag/day11_图解大模型_渐构精读.md)
- [ ] **Day 12**｜[day12_guardrails_and_masking](file:///d:/Antigravity/Agent/days/day12_guardrails_and_masking/README.md)：工程安全护栏——日志路径/IP/Token 脱敏与重复调用拦截
  - 📖 阅读（15m）：OpenAI **《A Practical Guide to Building Agents》**（前半：Guardrails 护栏与风险分层）＋《AI工程》5.3 节｜[渐构精读](file:///d:/Antigravity/Agent/days/day12_guardrails_and_masking/day12_图解大模型_渐构精读.md)
- [ ] **Day 13**｜[day13_automated_eval](file:///d:/Antigravity/Agent/days/day13_automated_eval/README.md)：AI 应用的单元测试——编写自动化评测器（Eval）量化准确率
  - 📖 阅读（15m）：OpenAI **《A Practical Guide to Building Agents》**（后半：人工接管、失败处理与验证闭环）＋《图解大模型》8.2/12.4 评估｜[渐构精读](file:///d:/Antigravity/Agent/days/day13_automated_eval/day13_图解大模型_渐构精读.md)
- [ ] **Day 14**｜[day14_capstone_custom_fault](file:///d:/Antigravity/Agent/days/day14_capstone_custom_fault/README.md)：第 2 周毕业实战——构造第 5 号新故障并用完整 Agent 自动破案
  - 📖 阅读（15m）：复盘第 1–2 周笔记，并将《AI工程：大模型应用开发实战》（Chip Huyen）放到案头，第 15 天起按需查读 Eval / RAG / 部署章｜[渐构精读](file:///d:/Antigravity/Agent/days/day14_capstone_custom_fault/day14_图解大模型_渐构精读.md)

> 通关 Day 14 后，可仿照 `days/dayXX_*` 的四件套结构继续按天扩展 `day15+`：
> - **Day 15**｜FastAPI SSE 接口｜📖 顺读《图解大模型》**第 9 章**（前半：多模态大模型直觉）
> - **Day 16**｜Chainlit 上传界面｜📖 顺读《图解大模型》**第 9 章**（后半：CLIP 图文同空间直觉，衔接 `local_mm_search`）
> - **Day 17**｜向量点积/量化误差/RRF 30 行纯 Python 体感实验（详见下方第二阶段前置补课）｜📖 重温《图解大模型》**第 8 章**（后半：Rerank 与 RAG 进阶）
> - **Day 18**｜Qdrant 混合检索｜**Day 19**｜LangGraph 状态机重构

---

## 三、 四阶段演进蓝图（v0.1 -> v1.0）

### 第一阶段（第 1–3 周｜约 21h）—— v0.1 原生 Tool Calling 与服务化
- [ ] 吃透 `openai` SDK / `httpx` 原生请求与流式输出（`stream=True`）。
- [ ] 用 `FastAPI` 为本诊断引擎封装 `POST /diagnose` SSE 流式接口（实时推送“正在查哪行代码”）。
- [ ] 用 `Chainlit` 搭一个支持拖拽上传 `.log` 文件的对话界面。
- **里程碑 1**：本地可交互的 Web 诊断助手 Demo 上线。

### 第二阶段（第 4–7 周｜约 28h）—— v0.2 企业级大日志处理与混合 RAG
- [ ] **前置补课｜Day 17（1 小时，零重框架体感实验，不上代码前先锁概念）**：在接入向量库与本地量化部署前，用约 30 行纯 Python 脚本跑通三项直觉实验（**此时先不写脚本，推进到本课再生成**）；📖 配套阅读：《图解大模型》**第 8 章**（后半：Rerank 与 RAG 进阶）＋ [AI与RAG零基础6大核心概念（Embedding_余弦_CLIP_量化_向量检索_RRF）.md](file:///D:/Antigravity/聊天备份/大模型与Agent开发/AI与RAG零基础6大核心概念（Embedding_余弦_CLIP_量化_向量检索_RRF）.md)：
  - 实验 ① **向量点积与余弦相似度**：用 3 维模拟数组亲算“同义” vs “无关”的夹角分数（理解 Embedding 与余弦、以及 CLIP 双塔同空间比对原理）；
  - 实验 ② **量化误差对比**：对比原始浮点权重与低比特整数映射的压缩比及还原误差（理解 ONNX/`FP16`/`INT8`/`Q4_K_M` 为何省显存且偶发小瑕疵）；
  - 实验 ③ **RRF 倒数秩融合**：构造刻度不同的两路模拟榜单（如 BM25 `0~25` vs 余弦 `0.3~0.9`），对比“原始分直接相加”与 `1 / (60 + rank)` 排名差异；
  - **通关验收**：能口头解释 6 个概念及 **字面倒排 vs 语义向量检索（HNSW 近邻图）** 的适用边界，顺带看懂 `local_mm_search` 的 L2/RRF 设计。
- [ ] 增强 `log_parser.py`：支持 50MB+ 大日志流式扫描、多文件压缩包（`.zip`）自动解压、敏感 IP/用户名自动脱敏。
- [ ] 升级 `kb_search.py`：引入本地 `Qdrant` / `Chroma`，实现 **BM25 关键词 + Embedding 向量混合检索 + Rerank 重排**。
- [ ] 用 `eval/run_eval.py` 对比“纯向量”与“混合检索 + Rerank”在 20 条故障问题上的命中率差异。
- [ ] 用 Docker 本地部署 `Dify`，对比手写代码与低代码平台的模块设计差异。
- **里程碑 2**：有量化检索召回率对比数据的知识库管线。

### 第三阶段（第 8–11 周｜约 28h）—— v0.3 LangGraph 状态机、Langfuse 与评测闭环
- [ ] 用 `LangGraph` 重构 `src/agent.py` 的排查状态机：
  `日志分诊路由 -> (显式报错分支 / 无报错卡死分支) -> 源码取证 -> 历史库印证 -> 证据不足反问 / 输出报告`。
- [ ] 增加 **Human-in-the-Loop**：当需要读取高敏感目录或执行本机诊断命令（如 `tasklist` / `dxdiag`）前挂起等待用户确认。
- [ ] 接入开源 `Langfuse` 记录每次诊断的 Trace、单次耗时与 Token 成本；实现“小模型日志初筛 + 强模型根因推理”路由。
- [ ] 扩充 `eval/cases.json` 至 15+ 真实/高仿真案例，建立回归评测基线。
- **里程碑 3**：可观测、可控容错、有完整 Eval 报告的生产级诊断 Agent。

### 第四阶段（第 12–16 周｜约 35h）—— v1.0 结合 C++ 功底的产品化毕设
- [ ] 将 `CodeToolbox` 与 Windows 本机环境探针封装为标准 **MCP Server**（支持挂载到主流 AI IDE 与客户端）。
- [ ] **杀手锏交付（二选一或结合）**：
  - **方向 A（端云协同桌面工具）**：用 `Qt / C++` 写 Windows 桌面壳（拖入日志包、自动采集本机 DX/VC++ 运行库环境、正则脱敏后通过 SSE 请求后端、诊断结果点击源码行直接跳转本地代码）。
  - **方向 B（C++ Crash Dump + 日志联合诊断）**：集成 Windows `DbgHelp` / `cdb.exe` 自动提取 `.dmp` 调用栈，连同日志与源码一并交给 Agent 做联合归因。
- [ ] 整理 GitHub 仓库（架构图、演示 GIF、Eval 指标表）、重构简历并梳理高频 AI 应用系统设计面试题。
- **里程碑 4**：可对外演示的差异化代表作 + 求职转化。
