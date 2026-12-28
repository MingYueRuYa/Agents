# Day 12：工程安全护栏（Guardrails）—— 日志隐私脱敏与重复调用拦截

> **60m 节奏**：15m 原理 → 35m [exercise.py](file:///d:/Antigravity/Agent/days/day12_guardrails_and_masking/exercise.py) → 10m 验收 ｜ **阅读**：OpenAI《A Practical Guide to Building Agents》前半（多层护栏与工具风险分层）👉 [渐构精读](file:///d:/Antigravity/Agent/days/day12_guardrails_and_masking/day12_图解大模型_渐构精读.md)

**目标**：建立生产级 Agent 安全纵深——实现**个人身份信息脱敏（PII Redaction）**防日志隐私外泄 + **规范化幂等去重（Canonical Deduplication）**防 Agent 鬼打墙刷爆工具。
- **承接第 1 周 → 项目拼装位置**：直接加固第 1 周的两处隐患——① 在 **Day 01~04 日志摘要**发往 Day 07 公网 API 前，擦除 `C:\Users\玩家真名\AppData\...`、内网 IP 与 `token=`（同时保留 `AppData` vs `Program Files` 权限排障目录拓扑！）；② 在 **Day 09–10 分发器**前拦截模型死循环重复调 **Day 05 `read_code`**。
- **今日原理 ↔ 代码绑定（回收 Day 07 缺陷）**：Day 07 点破了“Chat Template 把 `system` 与 `user` 拼在同一条流里，无硬件 NX 隔离”，所以隐私保护与防死循环**绝不能靠 Prompt 劝导，必须落到今天的确定性 Python 护栏代码里**。

---

## 一、大模型核心原理：纵深防御护栏（Layered Guardrails）与工具风险分层（Tool Risk Tiering）

- **第一性原理（First Principles）**：
  - LLM 靠软概率服从指令且无硬件指令/数据隔离（Day 07 原理） → **写在 System Prompt 里的“严禁泄密、严禁删库”永远可能被越狱或幻觉击穿**。
  - OpenAI 工程铁律：安全边界必须落在**模型外部的确定性代码层（Guardrails）**，并按**输入护栏（Input：脱敏/防注入）→ 执行护栏（Execution：工具风险分层 + 幂等限流 + 高危人工确认 HITL）→ 输出护栏（Output：合规校验/防凭据回显）**三层联防。
- **C++ 类比**：多层 Guardrails ≈ **内核态系统调用鉴权 + 网络边界防火墙（WAF）**；工具风险分层 ≈ **用户态只读 API vs 需 UAC 弹窗提权的高危管理 API**。

| 类比缺陷（Limitation） | 真实 Agent 安全边界 |
| :--- | :--- |
| 传统 WAF 靠确定性攻击签名拦 SQL 注入 | 自然语言提示词注入（Prompt Injection）变体无限、无 100% 特征边界；**绝不能假设输入分类器能拦住全部注入**，核心靠下游工具最小权限兜底 |
| 进程拿到句柄后默认拥有该句柄全部读写权 | Agent 工具必须按风险拆分为三级：**低风险只读（自动放行，如 `read_code`）**、**中风险可逆写（记审计日志）**、**高风险不可逆/外部副作用（必挂起等待人类确认 Human-in-the-Loop）** |

**概念靶图（Concept Target Diagram）：是否为 `确定性工程护栏 Deterministic Guardrail (A)`**
- **上层规则**：`万物` → **独立于主推理模型的概率自觉之外，在宿主代码或专用策略层对输入、工具调用或输出实施不可被主模型绕过的硬拦截/脱敏/审批控制** = `A`；否则 = `非 A`。
- **下层正负例**：
  - 正例 1：日志发送给云端 API 前，宿主代码先跑 `mask_log_pii` 擦除真实用户名、IP 与 `token=` 明文 → 模型根本接触不到敏感真值 → `A`
  - 正例 2：Agent 请求调用高危工具 `kill_process(pid=4812)` 或重复第 2 次调用相同参数 `read_code("a.cpp", 1)` 时，宿主分发器直接挂起弹窗求人工批准 / 拦截返回缓存提示 → 宿主代码硬控制 → `A`
  - 反例 1：只往 System Prompt 里加一句“如果日志里有用户的 token 和密码，请你假装没看见，千万别输出” → 敏感明文已发往云端且仅靠模型软自觉 → `非 A（软提示劝导）`
  - 反例 2：把数据库 `DROP TABLE` 权限直接赋给 Agent 连接账号，仅在工具 `description` 里写“非紧急情况不要删表” → 无最小权限与人工审批硬门槛 → `非 A`

**相似概念解释**：
- **基于规则的护栏（Rule/Code-based Guardrails） vs 基于模型的护栏（LLM-based Guardrails）**：正则脱敏、路径白名单、幂等去重、步数上限属前者（0 延迟、100% 确定）；用轻量独立审核小模型检测越狱意图/毒性输出属后者（覆盖语义变体，但有误报/漏报，常与代码护栏叠加）。
- **人机协同审批（Human-in-the-Loop, HITL）**：面对高危/高成本/低置信度操作时，Agent 保存当前状态挂起（Suspend），经人类点击批准（Approve）或修改参数后再恢复执行（路线图阶段三 `LangGraph` 核心能力）。

<details><summary>自测：为了让诊断 Agent 能自动帮玩家修电脑，工程师给它挂了一个 `run_cmd_as_admin(cmd: str)` 工具且全自动执行，只在 System Prompt 写了“只允许执行 `sfc /scannow`”。这符合护栏设计吗？</summary>

严重违规（`非 A`）。一旦玩家日志夹带间接提示词注入，就能以管理员权限在机器上执行任意恶意命令！应改为**无参枚举白名单工具 `run_sfc_scan()` + 执行前弹 HITL 用户确认框**。

</details>

---

## 二、C++ → Python 类比与缺陷

- `mask_log_pii` ≈ 崩溃上报器（Crash Reporter）上传前的**隐私擦除器（PII Scrubber）**。
- `DuplicateToolGuard` ≈ RPC 网关的**规范化幂等过滤器（Canonical Idempotency Filter）**。

```cpp
// C++ nlohmann::json 默认按 std::map 字典序排 key，dump() 天然规范化
bool CheckAndRecord(const std::string& tool, const nlohmann::json& args) {
    return seen_.emplace(tool, args.dump()).second;
}
```

```python
# Python dict 保持插入顺序！不传 sort_keys=True 时 {"a":1,"b":2} 与 {"b":2,"a":1} 序列化字符串不同！
canonical = json.dumps(args, sort_keys=True, ensure_ascii=False)
sig = (tool_name, canonical)
```

| C++ 类比 | ⚠️ 类比缺陷 | 踩坑点 |
| :--- | :--- | :--- |
| 正则擦除 ≈ 100% 零隐私残留 | 自由文本里的姓名/私密路径/自定义密钥格式很难全靠几条正则穷举；高涉密日志应走**内网本地部署模型（如 `llama.cpp` / `vLLM`）** | 公网 API 必先脱敏；严禁把原始未脱敏日志落入第三方调试平台 |
| `re.sub(pat, repl, s)` ≈ 纯字面替换 | **Python `re.sub` 替换串转义坑**！若 `repl` 写成字符串 `"C:\\Users\\<USER>\\"`，正则引擎会把 `\U` 解析为反向引用/转义抛 `re.error: bad escape \U`！ | 含反斜杠路径替换**统一传 `lambda _m: "C:\\Users\\<USER>\\"`** |

---

## 三、工程概念靶图：是否为 `保留诊断拓扑特征的隐私脱敏（Topology-Preserving Redaction） (A)`

- **上层规则**：`万物` → **彻底抹除身份/IP/凭证真实明文值，同时保留决定故障归因的路径层级、端口、文件名与错误语义** = `A`；否则 = `非 A`。
- **下层正负例**：
  - 正例 1：`C:\Users\WangWu\AppData\Local\StarGame\launcher.json` → `C:\Users\<USER>\AppData\Local\StarGame\launcher.json` → 擦除真名且保留 `AppData` 可写目录拓扑 → `A`
  - 正例 2：`192.168.1.105:8080, token=eyJhbGci.xyz` → `<IP>:8080, token=<REDACTED>` → 擦除真值且保留 `:8080` 端口 → `A`
  - 反例 1：发现含 IP/路径直接整行替换成 `[REDACTED LINE]` → 毁掉 `Program Files`（受 UAC 保护）vs `AppData` 及端口超时线索 → `非 A`（破坏性擦除）
  - 反例 2：只写大小写敏感 `replace("C:\\Users\\WangWu\\", ...)` → 换 `ZhangSan` 或小写 `c:\users\` 即明文外泄 → `非 A`（漏敏失效）

**相似概念解释与收益-短处权衡（Trade-offs）**：
- **脱敏/假名化（Masking / Pseudonymization） vs 加密（Encryption）**：脱敏不可逆但保留文本结构供 LLM 推理；加密可凭密钥还原但变成乱码，LLM 无法直接分析。
- **幂等去重（Idempotency Guard）**：仅用于**无副作用只读工具**在单次会话内的重复调用拦截。

| 本节确定性护栏 | 核心好处（收益 Pros） | 固有短处与连带代价（短板 Cons） |
| :--- | :--- | :--- |
| **正则结构化 PII 脱敏**<br>（统一替换为 `<USER>` / `<IP>` / `<REDACTED>`） | 0 延迟在出网前物理抹除敏感明文，且保留 `AppData` vs `Program Files` 权限拓扑与端口号。 | 1. **实体坍塌毁灭排障线索（Entity Collapsing）**：把所有地址全压成同一个 `<IP>` 会掩盖“代理 IP 与网关 IP 配反 / `127.0.0.1` 绑定错误”等差异；把中文或含空格用户名 `C:\Users\张三 (Admin)\` 抹成纯英文 `<USER>` 会**直接消灭窄字符 `CreateProcessA` 编码崩溃的真凶特征**（进阶宜用 `<IP_1>`/`<IP_2>` 编号伪名 + `<USER:non-ascii>` 属性标签）。<br>2. **正则覆盖盲区**：固定规则难 100% 穷举自由文本中的非标密钥与姓名（高涉密场景仍须私有化本地部署模型）。 |
| **精确签名幂等去重**<br>（`DuplicateToolGuard`） | 0 Token 即刻斩断模型用完全相同参数原地死循环刷只读工具。 | 1. **误杀时变状态查询与瞬时故障重试**：若工具上次因临时超时报错，或查的是动态变化的实时日志/进程状态，永久拦截会封死正当恢复路径。<br>2. **防不住“微调参数鬼打墙”**：模型被拦住 `read_code(1, 40)` 后，常会改成 `read_code(2, 41)`、`read_code(3, 42)` 绕过精确 JSON 签名继续空转烧步数。 |

<details><summary>自测：为什么同一会话内如果玩家两处日志分别访问了 `C:\Users\Alice\a.cfg` 和 `D:\Games\StarGame\b.cfg`，把前者脱敏为 `C:\Users\<USER>\a.cfg` 而保留后者原样是合理的？</summary>

`D:\Games\StarGame\` 不含个人身份信息（PII）且代表公共游戏安装盘目录结构，保留两者拓扑差异正好帮助 Agent 判断权限问题出在用户目录还是安装盘。

</details>

---

## 四、动手任务（`exercise.py`，35m —— 含端到端串联）

1. `mask_log_pii(text)`：依次用 `USER_PATH_RE.sub(lambda _m: "C:\\Users\\<USER>\\", text)`、`IPV4_RE.sub("<IP>", ...)`、`TOKEN_RE.sub("token=<REDACTED>", ...)` 完成结构保留脱敏。
2. `DuplicateToolGuard.check_and_record(tool_name, args)`：用 `json.dumps(args, sort_keys=True, ensure_ascii=False)` 生成规范签名 `(tool_name, canonical)` 查重（首次记入集合返 `True`，重复返 `False`）。
- 完成后可运行 `python days/day12_guardrails_and_masking/exercise.py` 查看“读取真实 `case1_access_denied.log` 全文做上传前脱敏扫描 + 拦截重复读代码请求”的端到端效果。

---

## 五、验收与笔记（10m）

```powershell
python practice.py day12            # 验收并查看脱敏前后对比与幂等拦截输出
python practice.py day12 --solution # 对照参考答案
```

**3 行笔记**：① 真护栏必须在模型外部确定性代码层落地 + 工具按风险分级；② `re.sub` 替换 Windows 路径用 `lambda` 防 `\U` 转义，`json.dumps` 必加 `sort_keys=True`；③ 明天做 Day 13 自动化评测 Eval。
