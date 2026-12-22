# Day 14：第 2 周毕业实战 —— 构造第 5 号新故障并用完整 Agent 自动破案

> **今日耗时预算**：60 分钟（15 分钟原理 + 35 分钟编码 + 10 分钟验收与思考）

---

## 一、 今日目标与系统位置

这是前两周 14 天微练习的**总检阅日**！
前 4 份样本日志（`case1`~`case4`）我们早就测试过了，那如果今天线上突然爆发了一个**代码库里原本就有、但之前日志集里从未出现过的第 5 号新故障**（缺少系统运行库 `vcruntime140.dll`，触发 `err_code=3001`），在不改动 [src/agent.py](file:///d:/Antigravity/Agent/src/agent.py) 一行源码的情况下，我们的三层架构能否**自主泛化破案**？

今天你要亲手伪造这份第 5 号故障日志，交给完整的 `DiagnosisAgent` 全链路跑一遍，见证前面 13 天造的所有零件协同咬合运转！

---

## 二、 Windows C++ 开发者深度类比（含代码对照）

做过游戏引擎或大型 C++ 桌面端架构的同学一定明白 **“数据驱动架构（Data-Driven Architecture）”** 与 **“硬编码面条代码（Hardcoded Spaghetti）”** 的区别：

- **硬编码脚本** ≈ 引擎里写死 `if (level == 1) LoadLevel1(); else if (level == 2) ...`，一旦策划新加第 5 关，必须改代码重编译。
- **数据驱动 Agent 架构** ≈ 引擎本身只提供通用能力原语：
  1. `log_parser.py` 负责提取任意故障日志锚点；
  2. `code_tools.py` 启动时**动态扫描** `sample_cpp_project` 编译所有 `LOG_xxx` 模板索引（自动涵盖之前没测过的 [patch_verifier.cpp](file:///d:/Antigravity/Agent/sample_cpp_project/src/patch_verifier.cpp)！）；
  3. `kb_search.py` 动态加载 [known_issues.json](file:///d:/Antigravity/Agent/knowledge_base/known_issues.json)（里面早已躺着 `KB-005`！）。
  因此**新加一种报错日志时，诊断引擎零代码修改就能泛化破案**。

### C++ 故障现场 vs 运行时构造日志对照

```cpp
// sample_cpp_project/src/patch_verifier.cpp 中的真实报错点：
LOG_ERROR("Patch", "Missing required runtime library: %s, err_code=%d",
          dll_name.c_str(), ERR_MISSING_DLL);  // ERR_MISSING_DLL = 3001
```

```text
# 你今天要在 build_missing_dll_log() 里构造的对应运行时日志：
[2026-12-12 18:00:01.055] [PID:9001] [ERROR] [Patch] Missing required runtime library: vcruntime140.dll, err_code=3001
[2026-12-12 18:00:01.057] [PID:9001] [ERROR] [Main] Startup aborted at stage=PATCH_VERIFY, exit_code=104
```

---

## 三、 新概念精讲：《学习观》概念靶图

很多初次做 AI Agent 项目的同学会有疑惑：“怎么才算一个架构及格、真正能落地的诊断系统，而不是只针对 4 个演示样例做表面功夫的玩具？”同时还要看清当前架构**能泛化到哪、超出哪条边界就必须新增工具**。下面用概念靶图厘清「架构级零代码泛化诊断」。

### 1. 上层：判别规则（共象层）

> **万物** ──【如果某故障实例处于 **【无需修改 Agent 主循环与路由代码，仅依托既有通用日志预处理、源码索引/读取工具集与外部知识库即可完成全链路定位与修复归因】** 的边界内，则归为 `架构级零代码泛化可解故障 (A)`；如果不具备该共有属性，则归为 `非 A`】──> **是否为 架构级零代码泛化可解故障 (A)**

### 2. 下层：正负例与具体推测（对象层）

- **正例 1**：今天构造的“缺少 `vcruntime140.dll`，`err_code=3001`”全新故障日志，不改 `src/` 任何一行代码，Agent 自动通过模板索引命中 `src/patch_verifier.cpp`，读取 `CheckRuntimeDll` 源码，并从知识库召回 `KB-005`
  ──【具体推测：因为该故障虽然之前从没跑过，但它的诊断信号完整落在“标准运行时日志 + C++ 源码实现 + 外部 KB”这组既有能力边界内，Agent 零改动即可泛化破案，具备全部【共有属性】】──> **`A`**
- **正例 2**：往 `known_issues.json` 新增一条 `KB-007`（描述 `ERR_PAK_CHECKSUM_MISMATCH = 3002`），然后送入一份 `Pak manifest verification failed, err_code=3002` 的新日志，Agent 直接定位到 `patch_verifier.cpp` 与 `KB-007`
  ──【具体推测：因为只需扩展数据层（KB 条目），无需改动任何一行 Agent 控制流与工具代码即完成准确归因，完全具备【共有属性】】──> **`A`**
- **负例 1（易混淆边界 B：针对已知样本写死 `if/elif` 特判的玩具脚本）**：某脚本里直接写死 `if "win32_err=5" in log: return "game_launcher.cpp" elif "2003" in log: return "config_manager.cpp"`，面对今天的 `err_code=3001` 新日志立刻彻底失明（除非回去改源码加第三个 `elif`）
  ──【具体推测：因为每增加一种故障都必须硬编码修改分发代码，完全没有通过通用模板匹配与代码搜索实现泛化，缺乏【无需修改代码依托通用工具完成定位】属性】──> **`非 A`（硬编码特判脚本）**
- **负例 2（易混淆边界 C：超出当前工具边界的内核级崩溃 Dump）**：玩家发来一个 Windows 蓝屏驱动崩溃文件 `MEMORY.DMP`（仅含十六进制栈地址与 `.sys` 内核驱动崩溃，没有任何文本日志和对应驱动源码），交给只配了文本日志与用户态 C++ 源码工具的本系统
  ──【具体推测：因为本系统当前只有“文本日志解析 + 源码检索”工具，缺少 `DbgHelp`/`cdb.exe` 符号栈解析工具与驱动源码库，无法靠现有工具链完成定位，缺乏【依托既有工具集可解】属性——这指明了后续 v1.0 必须扩展新工具的方向】──> **`非 A`（超出当前工具边界）**

```mermaid
flowchart LR
    W["万物 (各类客户端故障场景与诊断系统)"] -->|"具备: 不改Agent代码 仅靠既有通用工具+KB即可闭环破案"| Q["是否为 架构级零代码泛化可解故障 (A)"]
    P1["正例1: 新增第5号缺失vcruntime140.dll日志 Agent自动命中patch_verifier.cpp"] -->|"零改代码+通用工具泛化破案"| A["A: 架构级零代码泛化可解"]
    P2["正例2: KB新增KB-007后 零改代码即破案Pak校验失败err_code=3002"] -->|"数据驱动扩展+通用索引破案"| A
    N1["负例1: 代码里写死 if 'win32_err=5' ... elif '2003' ... 遇3001失明"] -->|"硬编码特判无泛化能力"| NA["非 A: 硬编码脚本或超边界问题"]
    N2["负例2: 仅提供纯二进制蓝屏 MEMORY.DMP 无文本日志与源码"] -->|"缺少cdb符号栈解析工具"| NA
```

### 3. 易混淆概念边界关系总结

- **关系判定**：`架构级零代码泛化可解 (A)` 把问题划分为两部分——`硬编码特判 (B)` 是**软件架构反模式**（应当被 `A` 淘汰），而 `超出工具边界的问题 (C)` 则是**系统的真实能力疆界**（告诉你什么时候该进入第 3~4 阶段去接入 `DbgHelp`、抓包分析、甚至 MCP 系统探针工具！）。
- **判别分水岭对比表**：

| 场景类别 | 是否需要改 Agent 代码 | 失败原因 | 正确演进动作 |
| :--- | :--- | :--- | :--- |
| **零代码泛化可解 (`A`)** | ❌ 无需改代码 | — | 直接通过日志 + 工具 + KB 闭环 |
| **硬编码特判脚本 (`B`)** | ✅ 见一个改一次 | 架构未做到工具化、数据驱动 | 重构为通用索引 + Agent 工具调用 |
| **超出工具边界 (`C`)** | ✅ 需新增专业工具 | 缺工具观测能力（如 `.dmp` 栈/网络抓包） | 封装新工具（如 `cdb` MCP Server） |

### 4. 未见现象验证（巩固闭环）

请先用上层判别规则判断以下 2 个新现象是否属于 `A`：
1. **新场景 1**：玩家电脑缺少 `d3dcompiler_47.dll`，日志打出 `[ERROR] [Patch] Missing required runtime library: d3dcompiler_47.dll, err_code=3001`，不改 `src/` 任何代码交给我们的 `DiagnosisAgent` 处理。
2. **新场景 2**：游戏启动过程没有落盘任何日志，只在系统目录生成了一个 80MB 的纯二进制崩溃转储 `StarGameClient.dmp`，问当前 v0.1 版 `DiagnosisAgent` 不加新工具能否定位到具体崩溃函数行号？

<details>
<summary>💡 点击查看判别解析</summary>

1. **新场景 1 → `A`**：模板 `Missing required runtime library: %s, err_code=%d` 用 `%s` 槽位匹配所有 DLL 名称，且 `KB-005` 关键词已包含 `d3dcompiler_47.dll`，零代码修改即可精准破案！
2. **新场景 2 → `非 A`（超出当前工具边界）**：当前工具集只支持文本文件读取与正则模板匹配，无法解析二进制 `.dmp` 文件格式。这恰好是 [ROADMAP.md](file:///d:/Antigravity/Agent/ROADMAP.md) 第四阶段（v1.0）给你预留的结合 Windows C++ `DbgHelp` 栈提取的杀手锏扩展方向！

</details>

---

## 四、 今日动手任务逐行拆解（`exercise.py` 实战指南）

打开 [exercise.py](file:///d:/Antigravity/Agent/days/day14_capstone_custom_fault/exercise.py)，顶部的 `DiagnosisAgent`、`DiagnosisReport` 和 `PROJECT_ROOT` 都已导入完毕，实现两个函数：

1. **`build_missing_dll_log() -> str`**
   - 构造一段包含标准前缀 `[2026-12-12 18:00:01.xxx] [PID:9001] [LEVEL] [Tag] message` 的多行字符串，确保依次包含：
     - `[INFO] [Main] Launcher starting, version=2.4.1`
     - `[INFO] [Config] Config loaded successfully, render_backend=dx11`
     - `[INFO] [Patch] Verifying runtime dependencies and pak manifest...`
     - `[ERROR] [Patch] Missing required runtime library: vcruntime140.dll, err_code=3001`
     - `[ERROR] [Main] Startup aborted at stage=PATCH_VERIFY, exit_code=104`
2. **`diagnose_custom_log(raw_log_content: str, tmp_log_path: Path) -> DiagnosisReport`**
   - 确保父目录存在并写入文件：
     ```python
     tmp_log_path.parent.mkdir(parents=True, exist_ok=True)
     tmp_log_path.write_text(raw_log_content, encoding="utf-8")
     ```
   - 实例化并运行完整 Agent：
     ```python
     agent = DiagnosisAgent()
     report, _trace = agent.run(
         symptom="双击启动提示缺组件，游戏起不来",
         log_path=tmp_log_path,
         source_root=PROJECT_ROOT / "sample_cpp_project",
         kb_path=PROJECT_ROOT / "knowledge_base" / "known_issues.json",
         mock=True,
         verbose=False,
     )
     return report
     ```
- **验收边界陷阱提示**：
  - 构造日志时注意 `Missing required runtime library: vcruntime140.dll, err_code=3001` 必须严格匹配 [patch_verifier.cpp](file:///d:/Antigravity/Agent/sample_cpp_project/src/patch_verifier.cpp) 里的 `LOG_ERROR` 模板（标点、空格、`[Patch]` Tag 不能写错），否则模板索引会回退到 `grep_code`；写入文件务必指定 `encoding="utf-8"`。

---

## 五、 一键验收命令

```powershell
python practice.py day14
python practice.py day14 --solution
```

恭喜你完成前 14 天的全部核心原理与编码闯关！接下来只要把 `.env` 中的 `LLM_API_KEY` 配好，将 `mock=True` 改成 `mock=False`（或直接运行 `python main.py --log ...`），就能看到真实大模型接管你亲手拆解过的这套工具链进行自主破案！
