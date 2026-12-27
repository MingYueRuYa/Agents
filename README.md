# 日志 + C++ 源码 故障根因诊断 Agent (v0.1)

面向 **Windows C++ 桌面/客户端研发转 AI 应用开发** 的实战起步工程。
输入「用户现象描述（例如：`游戏一直起不来`）+ 运行日志文件」，系统通过 **确定性日志预处理 + Agent 主动检索 C++ 源码 + 历史故障知识库**，输出带「日志行号 -> C++ 源码文件与行号 -> 根因结论 -> 修复建议」的结构化诊断报告。

---

## 一、 核心架构（三层流水线）

```text
[用户现象: "游戏一直起不来"] + [原始日志文件]
        │
        ▼
① 日志预处理层 (src/log_parser.py) —— 0 Token 消耗
   ├─ 会话切分：定位最后一次 "Launcher starting"，剥离历史成功启动干扰
   ├─ 刷屏折叠：合并连续重复日志（如心跳超时刷屏）
   └─ 锚点提取：ERROR/WARN 上下文 + 末尾 40 行（捕获“无报错静默卡死”）
        │
        ▼
② 根因诊断 Agent (src/agent.py) —— Tool Calling 闭环
   ├─ match_log_to_source : 扫描 C++ LOG_xxx 宏建模板索引，解决 %s/%d 反查失配
   ├─ grep_code           : 纯 Python 精确检索 C++ 源码静态锚点
   ├─ read_code           : 按行精读函数实现（带越界保护与行数上限）
   ├─ search_raw_log      : 回查完整原始日志细节
   └─ search_known_issues : 检索环境/驱动/杀软等代码外经验库
        │
        ▼
③ 结构化报告层 (src/report_schema.py)
   └─ 输出 JSON 校验后的 Markdown 诊断报告（根因、置信度、证据链、修复建议）
```

### 架构收益与工程权衡边界（v0.1 已知短处与演进方向）

没有任何架构是无代价的“银弹”，本工程三层设计在换取低成本与高确定性的同时，也明确承担并标注了以下工程权衡：
- **第 ① 层（确定性日志预处理）**：**收益**是 `0 Token` 毫秒级削减 90%+ 刷屏噪音且不丢无 `ERROR` 静默卡死现场；**短处**是强依赖日志格式与完结里程碑约定（上游改日志头需同步改正则）、紧邻折叠对 `A,B,A,B` 交替刷屏无效且属有损时间摘要、慢速正常加载中途导出的日志会被静态误判为卡死。
- **第 ② 层（有界 Agent + 模板反查 + 词法 KB）**：**收益**是精确锁死 `.cpp` 行号与十六进制错误码不串码，且靠 `max_steps` 与沙箱锁死安全成本边界；**短处**是多轮循环存在 `O(S^2)` 历史重传延迟、`max_span=40` 截断长函数需多轮拼读、纯词法 KB 检索缺乏口语同义泛化（阶段二引入 `BM25 + Embedding` 混合检索补齐），且仅覆盖文本日志而暂未解析二进制 `.dmp`（阶段四引入 `DbgHelp` MCP 补齐）。
- **第 ③ 层（强契约 JSON + 确定性代码 Eval）**：**收益**是下游 UI 可直接点击跳转源码且 `0` 成本回归测试；**短处**是 JSON 内嵌推理存在轻微“格式税”，且关键词确定性断言对同义改写有假阴性盲区。

---

## 二、 目录结构与学习映射

| 路径 | 职责 | 对应的 AI 工程核心概念 |
| :--- | :--- | :--- |
| [main.py](file:///d:/Antigravity/Agent/main.py) | 命令行入口 | CLI 编排与参数驱动 |
| [src/config.py](file:///d:/Antigravity/Agent/src/config.py) | 环境变量与 `.env` 加载 | 模型配置与密钥隔离 |
| [src/log_parser.py](file:///d:/Antigravity/Agent/src/log_parser.py) | 日志切分、去重、摘要 | 上下文工程（Context Engineering）降噪 |
| [src/code_tools.py](file:///d:/Antigravity/Agent/src/code_tools.py) | `LOG_xxx` 模板反查、源码搜索/精读 | Agentic Code Search 与工具安全边界 |
| [src/kb_search.py](file:///d:/Antigravity/Agent/src/kb_search.py) | 历史故障知识库检索 | 轻量检索增强（RAG 前置基础） |
| [src/llm_client.py](file:///d:/Antigravity/Agent/src/llm_client.py) | OpenAI SDK / `httpx` 双模式客户端 | 兼容协议调用与 Tool Calling 解析 |
| [src/agent.py](file:///d:/Antigravity/Agent/src/agent.py) | 多步推理循环与 `--mock` 离线闭环 | ReAct / Function Calling 状态循环 |
| [src/report_schema.py](file:///d:/Antigravity/Agent/src/report_schema.py) | 诊断报告 Schema 与渲染 | 结构化输出（Structured Outputs） |
| [sample_cpp_project/](file:///d:/Antigravity/Agent/sample_cpp_project) | 迷你 Windows C++17 游戏启动器源码 | 模拟真实客户端工程 |
| [sample_logs/](file:///d:/Antigravity/Agent/sample_logs) | 4 份典型启动失败/卡死日志 | 报错/配置/静默卡死/DXGI 故障样本 |
| [knowledge_base/known_issues.json](file:///d:/Antigravity/Agent/knowledge_base/known_issues.json) | 6 条历史环境与程序故障经验 | 外部领域知识库 |
| [eval/run_eval.py](file:///d:/Antigravity/Agent/eval/run_eval.py) | 自动化评测脚本 | AI 应用回归评测（Eval） |
| [days/](file:///d:/Antigravity/Agent/days) | `day01`~`day14` 每日 1 小时微练习 | 小步快跑拆解核心技术点 |
| [practice.py](file:///d:/Antigravity/Agent/practice.py) | 每日闯关进度看板与自动验收器 | Rustlings 式即时反馈学习 |
| [ROADMAP.md](file:///d:/Antigravity/Agent/ROADMAP.md) | 16 周每天 1 小时学习打卡清单 | 转型总路线图 |

---

## 三、 每日 1 小时闯关微练习（`days/day01` ~ `day14`）

为了避免每天只有 1 小时却面对整套工程无从下手，我们把整套「日志 + C++ 源码诊断 Agent」切割成了 **14 个 45~60 分钟可独立完成的微任务**（每天只需手写 10~25 行核心逻辑）：

```powershell
# 1. 查看 14 天闯关总进度看板
python practice.py list

# 2. 完成当天的 days/day01_.../exercise.py 后一键验收
python practice.py day1

# 3. 卡住时先运行参考答案对比效果
python practice.py day1 --solution
```

---

## 四、 快速开始（PowerShell）

### 1. 零成本离线演示（无需 API Key，不消耗 Token）

离线 `--mock` 模式会**真实调用**日志解析、模板反查、源码读取和知识库检索工具，完整跑通诊断链路：

```powershell
# 案例 1：杀软拦截 / 权限拒绝 (win32_err=5)
python main.py --log sample_logs/case1_access_denied.log --symptom "游戏一直起不来" --mock

# 案例 3：无任何 ERROR 日志的静默卡死 (WaitForSingleObject INFINITE)
python main.py --log sample_logs/case3_silent_hang.log --symptom "游戏一直起不来，卡住没反应" --mock
```

### 2. 运行单元测试与自动化评测（Eval）

```powershell
python -m pytest -v
python eval/run_eval.py --mock
```

### 3. 接入真实大模型（DeepSeek / 通义千问 / OpenAI）

1. 复制 `.env.example` 为 `.env`，填入你的 `LLM_API_KEY` 与 `LLM_BASE_URL`、`LLM_MODEL`。
2. （可选）安装完整依赖包：`pip install -r requirements.txt`（未安装时，`src/llm_client.py` 也会自动降级使用内置 `httpx` 调用 `/chat/completions`）。
3. 去掉 `--mock` 运行真实 Agent 推理与评测：

```powershell
python main.py --log sample_logs/case3_silent_hang.log --symptom "游戏一直起不来，卡在启动界面"
python eval/run_eval.py
```

---

## 五、 学习建议

请对照 [ROADMAP.md](file:///d:/Antigravity/Agent/ROADMAP.md)，每天固定 1 小时按 **“15 分钟看概念 + 35 分钟改代码 + 10 分钟提交笔记”** 的节奏推进，从手写改写本工程的工具和 Prompt 开始，逐步演进到 `LangGraph`、混合检索 `RAG`、Windows `MCP Server` 与 `Qt/C++` 桌面壳。
