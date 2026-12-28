# Day 14：第 2 周毕业实战 —— 构造第 5 号新故障并用完整 Agent 自动破案

> **60m 节奏**：15m 原理 → 35m [exercise.py](file:///d:/Antigravity/Agent/days/day14_capstone_custom_fault/exercise.py) → 10m 验收与两周总复盘 ｜ **阅读**：Chip Huyen《AI工程：大模型应用开发实战》导论（AI 系统护城河与数据飞轮）👉 [渐构精读](file:///d:/Antigravity/Agent/days/day14_capstone_custom_fault/day14_图解大模型_渐构精读.md)

**目标**：在不修改 [src/agent.py](file:///d:/Antigravity/Agent/src/agent.py) 一行源码的前提下，构造从未在样本日志出现过的第 5 号故障（缺 `vcruntime140.dll`, `err_code=3001`），验证三层架构自主泛化破案！
- **承接第 1~2 周 → 14 天总合龙**：你亲手构造一份全新 `.log` 文件喂给 [main.py](file:///d:/Antigravity/Agent/main.py) / `DiagnosisAgent`，亲眼见证 14 天所有零件自动咬合：**Day 01~04 状态机切分抽报错 → Day 06 正则自动命中从未测过的 `src/patch_verifier.cpp` → Day 05 读出 `CheckRuntimeDll` 源码 → Day 11 召回 `KB-005` → Day 08 渲染出完整证据链报告**！
- **今日原理 ↔ 代码绑定**：这就是你作为 **Windows C++ 工程师转 AI 应用开发**的真正护城河——不是写一句裸 Prompt，而是用 **C++ 领域确定性解析/反查工具 + 受控 Agent Harness + 自动化日志回归 Eval** 造出网页版 ChatGPT 根本做不到的专业诊断系统。

---

## 一、大模型核心原理：AI 应用工程护城河（Harness、Context 与 Eval 数据飞轮）

- **第一性原理（First Principles）**：
  - 基座大模型（Foundation Model）本身是公用商品（家家都能调 DeepSeek / GPT / Qwen API） → **单纯调一次裸 API 没有任何工程壁垒**。
  - Chip Huyen 总结的 **AI 应用真正护城河** 在模型外围的三件事：**① 领域专属上下文与确定性工具链（Context & Domain Tools，如你的 C++ `LOG_xxx` 模板反查器与未来 `.dmp` 解析器）+ ② 可靠运行时驾驭层（Agent Harness：降噪、沙箱、自愈分发、脱敏护栏）+ ③ 持续回流坏案例的自动化评测飞轮（Eval Flywheel）**。
- **C++ 类比**：基座大模型 ≈ **第三方物理引擎内核（Havok / PhysX DLL）**；你的 Agent 系统 ≈ **整套游戏引擎管线（资源预处理 + 场景索引 + 安全沙箱 + 自动化回归冒烟台）**。

| 类比缺陷（Limitation） | 真实 AI 系统演进规律 |
| :--- | :--- |
| 升级新版物理引擎 DLL 只提速、不改变接口行为 | **模型漂移（Model Drift）**：云端模型升级小版本或切开源量化模型后，遵循指令习惯与工具调用偏好可能突变——**必须跑一遍 Day 13 Eval 全绿才敢切流上线** |
| 以为“等明年更强模型出来，我的预处理和工具就白写了” | 恰恰相反：再强的云端模型也看不见用户本机未上传的 50MB 原始噪音、C++ 私有仓库行号和离线 `.dmp` 堆栈；**高质量上下文供给与确定性工具只会放大强模型上限** |

**概念靶图（Concept Target Diagram）：是否为 `高护城河 AI 工程系统 Defensible AI Engineering System (A)`**
- **上层规则**：`万物` → 同时具备 **【领域确定性预处理与私有工具取证（Grounding）+ 模型外围安全/容错驾驭层（Harness & Guardrails）+ 可量化回归的 Eval 闭环】** = `A`；否则 = `非 A`。
- **下层正负例**：
  - 正例 1：本项目的三层诊断引擎——0 Token 状态机日志降噪 → 模板正则反查 C++ 源码 + 沙箱限幅精读 + 知识库 RAG + PII 脱敏与幂等防重 → Pydantic 强校验报告 + `eval/run_eval.py` 回归基线 → 三项俱全 → `A`
  - 正例 2：阶段四结合你 Windows C++ 杀手锏的端云协同工具——客户端 `DbgHelp` 提取 `.dmp` 调用栈与 DX 环境、本地脱敏后交由受控 Agent 联查源码与历史库，点击报告直接跳 IDE 行号 → 深厚领域工具壁垒+完整闭环 → `A`
  - 反例 1：**薄套壳应用（Thin Wrapper）**——前端收用户粘贴的一整段日志，后端不做任何清洗、无源码工具、无 Eval，直接拼一句 `"帮我看看怎么报错了："` 转发给 OpenAI API → 零壁垒、高幻觉、一换模型就失控 → `非 A`
  - 反例 2：堆砌了最时髦的 5 个多智能体框架互相聊天，但连最基本的路径穿越保护、步数熔断和 10 条黄金评测集都没有 → 复杂度高却脆弱不可控 → `非 A`

**相似概念解释**：
- **模型中心开发（Model-Centric AI） vs 系统/数据中心 AI 工程（System & Data-Centric AI Engineering）**：前者聚焦预训练架构与调权重（算法岗）；后者聚焦上下文供给、工具编排、护栏、延迟成本优化与评测飞轮（**AI 应用工程岗核心竞争力**）。
- **智能体驾驭层（Agent Harness）**：包裹在裸 LLM 外面的整套宿主基础设施（会话状态管理、Prompt 组装、工具路由、错误自愈、超时熔断、护栏与 Trace 观测）。

<details><summary>自测：面试官问“你的日志诊断 Agent 和把日志直接贴进网页版 ChatGPT 有什么本质区别？”请用今天的三层护城河一句话回答。</summary>

网页版拿不到私有 C++ 仓库与内部历史故障库且会被刷屏噪音淹没；本系统通过 **① 状态机降噪与 C++ `LOG` 模板确定性反查源码（精准上下文供给）+ ② 沙箱/PII 脱敏/步数熔断驾驭层（安全可控）+ ③ 多维正交 Eval 回归基线（可量化迭代）**，把不可靠的自由聊天变成了可验证的工程诊断流水线。

</details>

---

## 二、C++ 故障现场 vs 数据驱动泛化（Data-Driven Generalization）

- **硬编码面条脚本（Hardcoded Spaghetti）**：`if "win32_err=5" ... elif "2003" ...` —— 每出一种新错都要改代码重发版。
- **数据驱动 Agent 架构**：`log_parser.py` 抽任意锚点 + `code_tools.py` 动态扫 C++ 仓库建全量 `LOG_xxx` 索引（早已覆盖从未测过的 [patch_verifier.cpp](file:///d:/Antigravity/Agent/sample_cpp_project/src/patch_verifier.cpp)）+ `kb_search.py` 动态查 [known_issues.json](file:///d:/Antigravity/Agent/knowledge_base/known_issues.json)（已含 `KB-005`）→ **零改引擎代码即可破案未知新故障！**

```cpp
// sample_cpp_project/src/patch_verifier.cpp (此前 case1~4 从未触发过的真实源码分支)
LOG_ERROR("Patch", "Missing required runtime library: %s, err_code=%d", dll_name.c_str(), ERR_MISSING_DLL); // 3001
```

| C++ 类比 | ⚠️ 类比缺陷 | 演进方向 |
| :--- | :--- | :--- |
| 数据驱动引擎零改代码通吃一切关卡 | **观测工具决定能力疆界**：现有工具只懂文本日志与 `.cpp` 源码；若遇无日志的纯二进制 `.dmp` 崩溃或内核蓝屏，不扩展新工具无法破案 | 阶段四用 C++ `DbgHelp`/`cdb.exe` 封装 `.dmp` 栈解析 **MCP Server** 拓宽疆界 |

---

## 三、工程概念靶图：是否为 `架构级零代码泛化可解故障（Zero-Code-Change Generalizable Fault） (A)`

- **上层规则**：`万物` → **不改 Agent 主循环与路由代码，仅依托既有通用日志预处理、源码索引/读取工具与外部知识库即可完成闭环归因** = `A`；否则 = `非 A`。
- **下层正负例**：
  - 正例 1：新送入“缺 `vcruntime140.dll, err_code=3001`”日志，零改 `src/` 即自动反查命中 `src/patch_verifier.cpp` 并召回 `KB-005` → 既有工具+KB 闭环 → `A`
  - 正例 2：仅在 `known_issues.json` 新增 `KB-007`（`err_code=3002`），零改代码即破案 Pak 校验失败 → 数据驱动扩展 → `A`
  - 反例 1：脚本写死 `if/elif` 特判 4 个已知错误码，遇 `3001` 直接失明 → 硬编码反模式 → `非 A`
  - 反例 2：仅提供 80MB 纯二进制 `StarGameClient.dmp`（无文本日志、无符号解析工具）→ 超出当前工具观测边界 → `非 A`

**相似概念解释与收益-短处权衡（Trade-offs）**：
- **零样本工具泛化（Zero-Shot Tool Generalization） vs 超出工具边界（Out-of-Tool-Boundary）**：前者证明架构解耦成功；后者不是 Bug，而是提示该给 Agent 增加新感官（新 Tool / MCP Server）的清晰信号。

| 架构范式对比 | 核心好处（收益 Pros） | 固有短处与连带代价（短板 Cons） |
| :--- | :--- | :--- |
| **重型三层领域驾驭架构**<br>（确定性预处理 + C++ 专属工具链 + 护栏 + 强契约 + Eval，vs 裸调长窗口 LLM） | 1. 0 Token 挡掉 90%+ 刷屏噪音，账单可控。<br>2. 精准对齐私有 `.cpp` 行号与内部 `KB` 溯源，零改代码泛化同模态新故障。<br>3. 隐私合规且具备量化回归基线。 | 1. **双端强耦合维护税**：日志正则、完结里程碑字面量与 `LOG_xxx` 宏扫描深度绑定客户端规范——一旦上游 C++ 团队改了日志头格式或换用流式日志库，宿主解析层若未同步更新即静默失明。<br>2. **流水线级联单点脆弱性（Cascading Bottleneck）**：前置确定性层一旦切错会话或漏筛非标锚点，误差沿流水线不可逆传递，下游 Agent 无法越过前置裁剪自救。<br>3. **基建重度与多轮 RTT 延迟**：对偶发几百行小日志的一次性临时排障，开发维护全套工具链与多轮调用的往返延迟远高于直接扔给长窗口推理模型。 |

<details><summary>自测：如果玩家缺失的是 `d3dcompiler_47.dll`（同样打印 `Missing required runtime library: d3dcompiler_47.dll, err_code=3001`），需要改 Python 代码吗？</summary>

完全不需要（`A`）。Day 06 的 `%s` 槽位自动通配任意 DLL 名称，且 `KB-005` 已覆盖常见运行库缺失修复方案。

</details>

---

## 四、动手任务（`exercise.py`，35m —— 两周大合龙）

1. `build_missing_dll_log() -> str`：按标准格式 `[2026-12-12 18:00:01.xxx] [PID:9001] [LEVEL] [Tag] message` 依次拼出 `Launcher starting` → 配置加载 → `Verifying runtime dependencies...` → **`[ERROR] [Patch] Missing required runtime library: vcruntime140.dll, err_code=3001`** → `Startup aborted at stage=PATCH_VERIFY, exit_code=104`。
2. `diagnose_custom_log(raw_log_content, tmp_log_path) -> DiagnosisReport`：`mkdir(parents=True, exist_ok=True)` + `write_text(..., encoding="utf-8")` → 调用 `DiagnosisAgent().run(..., mock=True, verbose=False)` 返回完整 `DiagnosisReport`。
- 完成后直接运行 `python days/day14_capstone_custom_fault/exercise.py` 打印完整的 **Markdown 破案报告（含日志行 → C++ 源码行证据链 → 修复建议）**！

---

## 五、验收与第 2 周毕业（10m）

```powershell
python practice.py day14            # 毕业验收并查看破案报告摘要
python practice.py all --solution   # 一键检阅 14 天全绿通关看板
```

**毕业下一步**：
1. 回到 [WEEK02.md](file:///d:/Antigravity/Agent/WEEK02.md) 口述 5 道毕业自检题。
2. 复制 `.env.example` 为 `.env` 填入真实 `LLM_API_KEY`，运行 `python main.py --log sample_logs/case3_silent_hang.log --symptom "游戏一直起不来"`，亲眼见证真实大模型接管你亲手拆解过的整套工具链自主破案！
