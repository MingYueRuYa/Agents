# Day 12：工程安全护栏（Guardrails）—— 日志隐私脱敏与重复调用拦截

> **60m 节奏**：15m 原理 → 35m [exercise.py](file:///d:/Antigravity/Agent/days/day12_guardrails_and_masking/exercise.py) → 10m 验收 ｜ **阅读**：OpenAI《A Practical Guide to Building Agents》前半（Guardrails 与风险分层）

**目标**：在第 ①/② 层间筑起两道护栏——**个人身份信息脱敏（PII Masking / Redaction）**防隐私外泄 + **规范化幂等去重（Canonical Deduplication）**防 Agent 死循环刷工具。

---

## 一、C++ 类比与 ⚠️ 类比缺陷

- `mask_log_pii` ≈ 客户端崩溃上报（Crash Reporter）上传前的**隐私擦除器（Scrubber）**。
- `DuplicateToolGuard` ≈ RPC 网关的**规范化幂等去重过滤器（Canonical Idempotency Filter）**。

```python
# 必须显式 sort_keys=True！Python dict 按插入序序列化，不排序会漏判键序不同的相同参数
canonical = json.dumps(args, sort_keys=True, ensure_ascii=False)
sig = (tool_name, canonical)
```

| 类比缺陷（Limitation） | 真实场景 |
| :--- | :--- |
| 正则脱敏 ≠ 100% 零泄露 | 非标准密码/自由文本里的姓名/中文地址很难全靠正则兜住；高合规场景需**本地私有部署或分层审核** |
| 幂等去重 ≠ 跨所有工具安全 | 只拦截“参数完全相同的只读重复查询”；若工具本身有外部状态变化，两次调用语义可能不同 |

---

## 二、工程概念靶图（Concept Target Diagram）：是否为 `保留诊断拓扑特征的隐私脱敏（Topology-Preserving Redaction） (A)`

- **上层规则**：`万物` → **彻底抹除身份/IP/凭证真实明文值，同时保留路径层级、端口、文件名与错误语义** = `A`；否则 = `非 A`。
- **下层正负例**：
  - 正例 1：`C:\Users\WangWu\AppData\Local\StarGame\launcher.json` → `C:\Users\<USER>\AppData\Local\StarGame\launcher.json` → 抹除用户名且保留 `AppData` 拓扑 → `A`
  - 正例 2：`192.168.1.105:8080, token=eyJhbGci.xyz` → `<IP>:8080, token=<REDACTED>` → 擦除真值且保留 `:8080` 端口 → `A`
  - 反例 1：发现含 IP/路径直接把整行替换成 `[REDACTED LINE]` → 毁掉 `Program Files` vs `AppData` 与端口线索 → `非 A`
  - 反例 2：只写大小写敏感的 `replace("C:\\Users\\WangWu\\", ...)` → 换 `ZhangSan` 或小写 `users` 即泄露 → `非 A`

**相似概念解释**：
- **破坏性擦除（Destructive Redaction）**：整段/整行删掉或换成无意义占位符；虽零泄露，但把决定权限/端口归因的拓扑线索一并销毁。
- **漏敏失效（Under-Redaction / PII Leak）**：写死样例名或漏忽略大小写，泛化到真实玩家机器时明文外泄。
- **假名化 / 占位符替换（Pseudonymization / Masking） vs 加密（Encryption）**：脱敏是不可逆替换成 `<USER>`/`<IP>` 供外部大模型阅读（保留结构）；加密仍可凭密钥还原原文，大模型看不懂密文。
- **护栏（Guardrails）**：涵盖输入侧（PII 脱敏、防注入）、执行侧（工具权限/幂等防重/人机审批 HITL）和输出侧（合规过滤/Schema 校验）。

<details><summary>自测：日志 `Connect to 10.20.30.40:5432 failed (timeout)` 被脚本整行替换为 `[REDACTED LINE]`。属 `A` 吗？</summary>

`非 A`（破坏性擦除）。只需把 `10.20.30.40` 换成 `<IP>`，保留 `:5432` 与 `timeout` 故障线索。

</details>

---

## 三、动手任务（`exercise.py`，35m）

1. `mask_log_pii(text)`：**Python `re.sub` 暗坑**——替换串里的 `\U` 会被正则引擎当转义解析！用 `lambda` 写法：
   - `USER_PATH_RE.sub(lambda _m: "C:\\Users\\<USER>\\", text)` → `IPV4_RE.sub("<IP>", ...)` → `TOKEN_RE.sub("token=<REDACTED>", ...)`。
2. `DuplicateToolGuard.check_and_record(tool_name, args)`：用 `json.dumps(args, sort_keys=True, ensure_ascii=False)` 构造 `(tool_name, canonical)` 签名查重（已见返 `False`，首次记录返 `True`）。
- **边界坑**：测试会交替传 `{"file_path": "a.cpp", "start_line": 1}` 与键序反转版，不加 `sort_keys=True` 必挂。

---

## 四、验收与笔记（10m）

```powershell
python practice.py day12            # 验收 exercise.py
python practice.py day12 --solution # 对照参考答案
```

**3 行笔记**：① 脱敏要“擦真值、保拓扑”；② `re.sub` 用 `lambda` 防 `\U` 转义坑，`json.dumps` 必传 `sort_keys=True`；③ 明天做 Day 13 自动化评测 Eval。
