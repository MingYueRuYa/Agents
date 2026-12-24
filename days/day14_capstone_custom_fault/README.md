# Day 14：第 2 周毕业实战 —— 构造第 5 号新故障并用完整 Agent 自动破案

> **60m 节奏**：15m 原理 → 35m [exercise.py](file:///d:/Antigravity/Agent/days/day14_capstone_custom_fault/exercise.py) → 10m 验收 ｜ **阅读**：复盘第 1–2 周笔记，并将《AI工程：大模型应用开发实战》置于案头按需查读

**目标**：在不改 [src/agent.py](file:///d:/Antigravity/Agent/src/agent.py) 一行源码的前提下，伪造一份从未测过的第 5 号故障日志（缺 `vcruntime140.dll`, `err_code=3001`），让完整 `DiagnosisAgent` 自主泛化（Generalize）破案。

---

## 一、C++ 类比与 ⚠️ 类比缺陷

- **硬编码脚本（Hardcoded Spaghetti）** ≈ `if (level == 1) LoadLevel1();`——每加一关都要改代码重编译。
- **数据驱动架构（Data-Driven Architecture）** ≈ `log_parser.py` 抽锚点 + `code_tools.py` 动态扫源码建索引（自动覆盖 [patch_verifier.cpp](file:///d:/Antigravity/Agent/sample_cpp_project/src/patch_verifier.cpp)）+ `kb_search.py` 动态读 [known_issues.json](file:///d:/Antigravity/Agent/knowledge_base/known_issues.json)（已含 `KB-005`）→ **零改引擎代码即可泛化破案。**

```cpp
// sample_cpp_project/src/patch_verifier.cpp
LOG_ERROR("Patch", "Missing required runtime library: %s, err_code=%d", dll_name.c_str(), ERR_MISSING_DLL); // 3001
```

| 类比缺陷（Limitation） | 真实 Agent 边界 |
| :--- | :--- |
| 数据驱动≠万能通用 | **观测工具能力有硬疆界**：无 `DbgHelp`/`cdb.exe` 工具时，即使日志/KB 设计再优雅也解不了纯二进制 `.dmp` 崩溃 |

---

## 二、工程概念靶图（Concept Target Diagram）：是否为 `架构级零代码泛化可解故障（Zero-Code-Change Generalizable Fault） (A)`

- **上层规则**：`万物` → **不改 Agent 主循环与路由代码，仅依托既有通用预处理、源码索引/读取工具与外部知识库即可完成定位归因** = `A`；否则 = `非 A`。
- **下层正负例**：
  - 正例 1：新增“缺 `vcruntime140.dll, err_code=3001`”日志，零改 `src/` 即自动命中 `src/patch_verifier.cpp` 并召回 `KB-005` → 既有工具+KB 闭环 → `A`
  - 正例 2：只往 `known_issues.json` 加 `KB-007`（`err_code=3002`），零改代码即破案 `Pak manifest verification failed` → 数据驱动扩展 → `A`
  - 反例 1：脚本写死 `if "win32_err=5" ... elif "2003" ...`，遇 `3001` 失明 → 需改代码加特判 → `非 A`（硬编码反模式）
  - 反例 2：仅给纯二进制蓝屏 `MEMORY.DMP`（无文本日志与内核驱动源码）→ 缺符号栈解析工具 → `非 A`（超出工具边界）

**相似概念解释**：
- **硬编码特判脚本（Hardcoded Special-Case Script）**：架构反模式——每遇新故障都要加 `elif`，应当通过通用工具+数据驱动重构淘汰。
- **能力疆界 / 超出工具边界（Out-of-Tool-Boundary Problem）**：并非架构缺陷，而是提示需要扩展新工具（例如路线图阶段四用 `DbgHelp`/`cdb.exe` 封装 `.dmp` 调用栈解析 **MCP Server**）。
- **泛化能力（Generalization）**：系统在未见过的新输入样本上依然保持正确工作的能力；检验架构是否“非玩具”的试金石。

<details><summary>自测：① 玩家缺 `d3dcompiler_47.dll` 打出同样 `err_code=3001` 模板日志；② 无任何文本日志只有 80MB 纯二进制 `StarGameClient.dmp`。各属哪类？</summary>

① `A`（`%s` 槽位泛化匹配所有 DLL 名且 `KB-005` 已覆盖）；② `非 A`（超出当前文本工具边界，需阶段四新增 `.dmp` 解析工具）。

</details>

---

## 三、动手任务（`exercise.py`，35m）

1. `build_missing_dll_log() -> str`：按标准格式 `[2026-12-12 18:00:01.xxx] [PID:9001] [LEVEL] [Tag] message` 依次构造启动 → 配置加载 → `Verifying runtime dependencies...` → **`[ERROR] [Patch] Missing required runtime library: vcruntime140.dll, err_code=3001`** → `Startup aborted at stage=PATCH_VERIFY, exit_code=104`。
2. `diagnose_custom_log(raw_log_content, tmp_log_path) -> DiagnosisReport`：`mkdir` + UTF-8 写文件 → 调 `DiagnosisAgent().run(..., mock=True, verbose=False)` 返回 `report`。
- **边界坑**：标点、空格、`[Patch]` Tag 须严格匹配 `patch_verifier.cpp` 模板；写文件务必传 `encoding="utf-8"`。

---

## 四、验收与毕业（10m）

```powershell
python practice.py day14            # 验收 exercise.py
python practice.py day14 --solution # 对照参考答案
```

通关后配置 `.env` 的 `LLM_API_KEY`，改 `mock=False`（或直接 `python main.py --log ...`）即可让真实大模型接管你亲手搭好的工具链破案！
