# 第 1 周总览：造零件 —— 日志降噪管线、C++ 源码取证工具与首次 API 通电

> **对应路线图**：[ROADMAP.md](file:///d:/Antigravity/Agent/ROADMAP.md) 第 1 周（Day 01 – Day 07）｜ **下周承接**：[WEEK02.md](file:///d:/Antigravity/Agent/WEEK02.md)（把本周零件装进 `src/agent.py` 自动循环）

---

## 一、 两周是怎么串成**同一个项目**的？（消除割裂感）

整个 14 天从头到尾只开发**同一个工程**——当前仓库下的 **「Windows 客户端日志 + C++ 源码故障诊断 Agent」**（[main.py](file:///d:/Antigravity/Agent/main.py) → `src/` 7 个模块）：

```text
【第 1 周：造零件 + 单次通电】（解决“原始脏日志与庞大 C++ 仓库没法直接喂给大模型”）
  Day 01~04 ──► src/log_parser.py  ：0-Token 流式体检、正则拆结构体、会话状态机切分、折叠刷屏、抓静默卡死锚点
  Day 05~06 ──► src/code_tools.py  ：给 Agent 造两把本地取证刀——防越界限幅读 C++ 源码 + printf 宏转正则反查行号
  Day 07    ──► src/llm_client.py  ：第一次通电！把「Day 03/04 降噪日志 + Day 05/06 C++ 源码」拼进 messages 发给大模型
                     │
                     ▼ （第 1 周末的短板：代码还得靠人手塞、回复是散文、没查运维库、没脱敏、也不会多步自动追查）
【第 2 周：装引擎 + 护栏评测】（把第 1 周的日志和 C++ 工具真正装进自动 Agent 闭环）
  Day 08    ──► src/report_schema.py：把 Day 07 模型回复解析为含 C++ source_file 的强契约报告结构体
  Day 09~10 ──► src/agent.py        ：把 Day 05/06 的 C++ 工具包成 Schema，手写 30 行循环让模型自己看日志锚点翻源码！
  Day 11    ──► src/kb_search.py    ：查完 C++ 源码错误码后，再查 known_issues.json 补齐“杀软/双显卡”环境修复建议
  Day 12    ──► log_parser + agent  ：发日志前擦除 C:\Users\真名/IP/token + 拦截模型死循环重复读同一段 C++ 源码
  Day 13~14 ──► eval/ + main.py     ：跑 4 份故障日志自动化评测，并构造第 5 号缺 DLL 新日志零改代码全自动破案！
```

> **关于第 1 周「15m 读书原理」与「35m 动手代码」的关系说明**：
> 前 6 天代码故意**不调大模型**（铁律：能用确定性代码 0-Token 算准的日志清洗与宏反查，绝不花钱让 LLM 瞎猜）；同时利用每天前 15 分钟顺读《图解大模型》第 1–3 章，提前看懂**为什么日志必须这样降噪、工具必须这样限幅**（其中 Day 04 的 Embedding 同时为第 2 周 Day 11 RAG 与“为何错误码反查不能用纯向量”埋下伏笔）。

---

## 二、 每日动线（15-35-10）

1. **前 15m**：读当天 `days/day0X_*/README.md`（原理 + C++ 类比与 **⚠️ 类比缺陷** + 概念靶图 + 相似概念中英辨析）。
2. **中间 35m**：写同目录 `exercise.py`（可直接运行 `python days/day0X_*/exercise.py` 看底部 `__main__` 读磁盘文件与传数据）。
3. **最后 10m**：运行 `python practice.py dayX` 查看 **`--- 实际运行输出效果 ---`** 并验收，`git commit` + 3 行笔记。

---

## 三、 第 1 周 7 天全景地图（项目模块线 × 大模型原理线）

| 天数 | 一站式手册 | 本项目拼装位置（`src/` 模块 & 数据流） | 配套《图解大模型》原理（为何在这天学） | C++ 主类比、核心收益与固有短处（Trade-offs） |
| :--- | :--- | :--- | :--- | :--- |
| **Day 01** | [day01_python_for_cpp](file:///d:/Antigravity/Agent/days/day01_python_for_cpp/README.md) | `log_parser.py` 预检：流式读取 `.log`、统计级别与短路找首条 `ERROR` | **LLM 概率生成本质**（第 1 章前）：明白模型会幻觉，精确计数/筛行必须本地 0-Token 做 | 有损 `.pak` 纯函数；`()` 省 `O(M)` 内存且短路极快，但**多次复搜重扫 `O(K·N)` 极慢、无下标/二分、单步切换更慢且出 `with` 悬垂** |
| **Day 02** | [day02_log_line_regex](file:///d:/Antigravity/Agent/days/day02_log_line_regex/README.md) | `log_parser.py` 解析：把原始日志行拆成 `ParsedLog(pid, level, tag, msg)`，裸崩溃栈降级保留为 `RAW` | **判别模型 vs 生成模型**（第 1 章后）：建立“前端窄口提取分类 + 后端生成推理”分层直觉 | `@dataclass` ≈ `struct`（运行期不验类型，`slots` 省内存但禁动态属性/限多继承）；`RAW` 保崩溃栈但大段乱码透传有爆窗风险 |
| **Day 03** | [day03_session_and_dedup](file:///d:/Antigravity/Agent/days/day03_session_and_dedup/README.md) | `log_parser.py` 降噪（上）：`(PID+Start+End)` 状态机切出故障会话 + `(x25)` 折叠刷屏警告 | **Token 与 BPE 分词**（第 2 章前）：时间戳与 25 行重复警告极烧 Token，不先压扁既贵又稀释重点 | 优先挑异常桶防重开冲刷，但**有误抓陈旧故障与 `O(N)` 驻留代价**；紧邻折叠属有损时间摘要，且**对 `A,B,A,B` 交替刷屏 0% 压缩** |
| **Day 04** | [day04_silent_hang_detector](file:///d:/Antigravity/Agent/days/day04_silent_hang_detector/README.md) | `log_parser.py` 降噪（下）：捕获 0-ERROR **静默卡死**，锁定末行 `anchor_line` 传给 Day 06 | **Embedding 语义向量**（第 2 章后）：为下周 Day 11 RAG 铺路，并点破 `err=5` 与 `err=6` 余弦极近——**反查源码不能靠纯向量**！ | 里程碑法 0 Token 抓死锁，但**正常慢加载中途截图/强杀会被误判为卡死**，且末行可能因异步缓冲/多线程滞后于真 PC |
| **Day 05** | [day05_safe_code_reader](file:///d:/Antigravity/Agent/days/day05_safe_code_reader/README.md) | `code_tools.py` 工具 1&2：搜索 C++ 关键词 + `resolve/relative_to` 防越界、`max_span` 限幅读 `.cpp` | **Transformer 流与上下文窗口**（第 3 章前）：`输入+输出<=窗口` 且长文中间迷失，故读源码工具**必加行数硬上限** | `max_span=40` 防爆窗，但**腰斩百行长函数视野且迫使多轮调用增加 RTT 与重传税**；`resolve` 误拦仓外合法软链接 |
| **Day 06** | [day06_log_to_cpp_mapper](file:///d:/Antigravity/Agent/days/day06_log_to_cpp_mapper/README.md) | `code_tools.py` 工具 3（核心）：将 C++ `LOG_xxx("%s %08X")` 编译为正则，拿 Day 04 锚点直达 `.cpp` 行号 | **自注意力与 KV Cache**（第 3 章后）：精准只喂命中行可防噪音分走注意力权重、防长文撑爆 KV 显存 | KV Cache 省算力但**吃显存且前缀刚性**；模板正则 0 Token 直达行号，但**`O(T)` 遍历、首条命中会遮蔽同名模板且漏动态拼接** |
| **Day 07** | [day07_prompt_and_first_llm_call](file:///d:/Antigravity/Agent/days/day07_prompt_and_first_llm_call/README.md) | `llm_client.py` 首次合龙：把 **Day 03/04 日志摘要 + Day 05/06 C++ 源码** 装进 `system/user` 调大模型 | **Chat Template 与采样参数**（第 6 章前）：角色分离与 `temperature<=0.2` 稳定输出，衔接第 2 周自动 Agent | `temp<=0.2` 稳输出但**锁死单一错误路径、不治无证幻觉**；严禁猜测降假阳性但**易致过度拒答**，且角色无硬件 NX 隔离 |

---

## 四、 周日口述自检（答出即无缝进入 [WEEK02.md](file:///d:/Antigravity/Agent/WEEK02.md)）

1. 追一条客户端日志的数据流：原始 `.log` 经过 Day 02 → Day 03 → Day 04 → Day 06 → Day 05 → Day 07，每一步输入什么、产出什么？
2. 为什么 25 行重复警告既烧钱又会漏看 `ERROR`？（串联 **BPE Token + 自注意力权重总和 100% 稀释 + Context Window**）
3. 为什么反查 `hr=0x887A0004` 对应的 C++ 源码必须用 Day 06 模板正则，而不能直接用 Day 04 的 Embedding 向量相似度？
4. 为什么 `system`/`user` 看似 `.text`/`.data`，却防不住玩家日志里的恶意用户名注入（引出下周 Day 12 Guardrails）？
5. Day 07 跑通后还有哪 3 个工程短板，迫使我们在第 2 周引入结构化输出（Day 08）、Agent Loop（Day 09–10）和 Eval（Day 13）？
