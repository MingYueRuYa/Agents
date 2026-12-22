# Day 12：工程安全护栏 —— 日志隐私脱敏与重复调用拦截

> **今日耗时预算**：60 分钟（15 分钟原理 + 35 分钟编码 + 10 分钟验收与思考）

---

## 一、 今日目标与系统位置

当你把今天学到的诊断 Agent 真正拿到自己的电脑或公司内网去跑真实日志时，立刻会撞上两道生死红线：
1. **数据隐私合规红线**：玩家日志里带有 Windows 真实用户名（`C:\Users\WangWu\...`）、公司内网 IP（`192.168.1.105`）、甚至调试打印出来的会话 `token=eyJhbGci...`！把这些信息直接发给公网大模型 API 存在严重安全隐患。
2. **Agent 鬼打墙防呆**：有时大模型陷入死胡同，会连续 5 轮拿着完全相同的参数 `read_code("src/main.cpp", 1, 40)` 反复调用同一个只读工具，白烧钱不说，还占满步数配额。

今天我们要在第 ①/② 层之间加上两道**工程安全护栏（Guardrails）**。

---

## 二、 Windows C++ 开发者深度类比（含代码对照）

做过客户端崩溃上报系统（Crash Reporter）和 RPC 网关的 C++ 工程师，对这两个设计非常亲切：

1. **PII 脱敏 (`mask_log_pii`) ≈ 客户端 Minidump/日志上传前的隐私擦除器（Scrubber）**：
   - 上报前把本机个人目录、IP、鉴权凭证替换成固定占位符，但**务必保留后面真正用于排障的路径结构与端口线索**！
2. **重复调用拦截 (`DuplicateToolGuard`) ≈ RPC 幂等去重器（Canonical Idempotency Filter）**：
   - 用规范化序列化（`json.dumps(args, sort_keys=True)`）把参数字典压成唯一签名，拦截键顺序不同但语义完全一样的重复请求。

### C++17 vs Python 并列代码对照

```cpp
// C++ 思维：先按 key 排序（nlohmann::json 默认按字典序排 key）生成规范签名查重
class DuplicateToolGuard {
    std::set<std::pair<std::string, std::string>> seen_;
public:
    bool CheckAndRecord(const std::string& tool, const nlohmann::json& args) {
        return seen_.emplace(tool, args.dump()).second;  // true=首次允许, false=重复拦截
    }
};
```

```python
# Python 写法：必须显式传 sort_keys=True！否则 Python dict 按插入顺序序列化会漏判
canonical = json.dumps(args, sort_keys=True, ensure_ascii=False)
sig = (tool_name, canonical)
if sig in self._seen:
    return False
self._seen.add(sig)
return True
```

---

## 三、 新概念精讲：《学习观》概念靶图

在工程脱敏里，新手最容易走入的误区是“**为了脱敏而把排障关键线索一起抹光**”；而在工具防重里，最容易犯的错误是“**直接用 `str(args)` 当缓存键导致键序敏感失灵**”。下面用概念靶图厘清**保留诊断拓扑特征的隐私脱敏**。

### 1. 上层：判别规则（共象层）

> **万物** ──【如果某日志脱敏方案同时具备 **【彻底抹除个人身份/主机地址/鉴权凭证的真实明文值，同时完整保留决定程序行为差异的路径层级结构、端口、文件名与错误语义】**，则归为 `保留诊断拓扑特征的隐私脱敏 (A)`；如果不具备该共有属性，则归为 `非 A`】──> **是否为 保留诊断拓扑特征的隐私脱敏 (A)**

### 2. 下层：正负例与具体推测（对象层）

- **正例 1**：把 `"Config: C:\Users\WangWu\AppData\Local\StarGame\launcher.json"` 脱敏为 `"Config: C:\Users\<USER>\AppData\Local\StarGame\launcher.json"`
  ──【具体推测：因为彻底抹除了玩家真实用户名 `WangWu`，但保留了 `C:\Users\<USER>\AppData\Local\StarGame\launcher.json` 这条极其关键的目录结构（模型依然能看出它落在用户可写 `AppData` 而不是只读的 `Program Files`），完全具备全部【共有属性】】──> **`A`**
- **正例 2**：把 `"server=192.168.1.105:8080, auth token=eyJhbGci.xyz123"` 脱敏为 `"server=<IP>:8080, auth token=token=<REDACTED>"`（或 `"<IP>:8080, auth token=<REDACTED>"`）
  ──【具体推测：因为擦除了真实内网 IP 与 Token 密钥明文，同时完整保留了 `:8080` 端口和 `"auth token=..."` 的字段上下文拓扑，具备全部【共有属性】】──> **`A`**
- **负例 1（易混淆边界 B：破坏排障线索的暴力抹除）**：只要发现一行里带路径或 IP，直接把整条路径替换成 `"[PATH_REMOVED]"`（看不出是在 `Program Files` 还是 `AppData`），或把整行删掉改成 `"[REDACTED LINE]"`
  ──【具体推测：因为当 `CreateProcessW` 报 `win32_err=5` 时，程序装在 `C:\Program Files\` 下受 UAC 权限保护还是装在 `C:\Users\...\AppData\` 是定位根因的核心线索！暴力整串抹除把排障拓扑一起毁掉了，缺乏【完整保留路径层级与错误语义】属性】──> **`非 A`（破坏性粗暴脱敏）**
- **负例 2（易混淆边界 C：漏敏不彻底的局部替换）**：只用大小写敏感的 `text.replace("C:\\Users\\WangWu\\", ...)` 替换固定名字，遇到另一位玩家 `"C:\users\ZhangSan\..."`（小写 `users` 或不同用户名）就原样泄露
  ──【具体推测：因为无法泛化拦截任意用户名与大小写变体，导致真实个人明文泄露，缺乏【彻底抹除真实敏感明文值】属性】──> **`非 A`（漏敏失效）**

```mermaid
flowchart LR
    W["万物 (各类日志隐私脱敏方案)"] -->|"具备: 彻底抹除身份/IP/凭证真值 且 保留目录层级/端口/错误拓扑"| Q["是否为 保留诊断拓扑特征的隐私脱敏 (A)"]
    P1["正例1: C:\\Users\\WangWu\\AppData\\... -> C:\\Users\\<USER>\\AppData\\..."] -->|"擦除用户名+保留AppData拓扑"| A["A: 保留拓扑特征的脱敏"]
    P2["正例2: 192.168.1.105:8080 -> <IP>:8080 且 token=xxx -> token=<REDACTED>"] -->|"擦除真值+保留端口与字段结构"| A
    N1["负例1: 把含IP或路径的整行替换为 '[REDACTED LINE]'"] -->|"连带毁掉端口和目录排障线索"| NA["非 A: 破坏拓扑或漏敏"]
    N2["负例2: 只replace固定名 'WangWu' 遇 'ZhangSan' 或小写users泄露"] -->|"未彻底抹除敏感真值"| NA
```

### 3. 易混淆概念边界关系总结

- **关系判定**：`保留诊断拓扑特征的脱敏 (A)` 与 `破坏性暴力擦除 (B)`、`漏敏失效 (C)` 属于**三元互斥关系**。好的安全护栏必须在“安全零泄露”与“AI 诊断准确率不下降”之间找到精准平衡点。
- **判别分水岭对比表**：

| 脱敏方式 | 是否泄露用户名 / IP / Token | 模型还能分清 `Program Files` vs `AppData` 和端口号吗 |
| :--- | :--- | :--- |
| **结构保留脱敏 (`A`)** | ❌ 全部擦除 | ✅ 拓扑完整保留 |
| **整段/整行暴力抹除 (`B`)** | ❌ 擦除 | ❌ 排障线索一并丢失 |
| **写死正则或漏大小写 (`C`)** | ⚠️ 换台电脑就泄露 | ✅ 保留 |

### 4. 未见现象验证（巩固闭环）

请先用上层判别规则判断以下 2 个新现象是否属于 `A`：
1. **新场景 1**：日志中有两条路径：`D:\SteamLibrary\steamapps\common\StarGame.exe` 和 `C:\Users\LiLei\Saved Games\StarGame\save.dat`，脱敏器精准把后者变成 `C:\Users\<USER>\Saved Games\StarGame\save.dat`，前者保持不变。
2. **新场景 2**：日志里出现 `[ERROR] Connect to 10.20.30.40:5432 failed (timeout)`，某脚本因为整行含有内网 IP，直接整行替换为 `"[REDACTED LINE]"`，导致后续 Agent 看不到任何端口与超时错误。

<details>
<summary>💡 点击查看判别解析</summary>

1. **新场景 1 → `A`**：精确抹除了个人用户名 `LiLei`，保留了 `Saved Games` 目录结构与非个人公共盘路径 `D:\SteamLibrary\...`。
2. **新场景 2 → `非 A`（破坏性粗暴脱敏）**：只该把 `10.20.30.40` 替换成 `<IP>`，整行删掉直接把关键故障现象抹没了。

</details>

---

## 四、 今日动手任务逐行拆解（`exercise.py` 实战指南）

打开 [exercise.py](file:///d:/Antigravity/Agent/days/day12_guardrails_and_masking/exercise.py)，顶部的三条正则已经写好，请特别留意下面的 **Python 正则替换暗坑**！

1. **`mask_log_pii(text: str) -> str`**
   - **极易踩坑点**：在 Python `re.sub(pattern, repl, text)` 中，第二个参数 `repl` 如果是普通字符串或原始字符串，里面的 `\U` 会被正则引擎当成转义序列解析从而可能报错！
   - **安全写法**：传入 `lambda` 函数作为替换参数，例如：
     ```python
     masked = USER_PATH_RE.sub(lambda _m: "C:\\Users\\<USER>\\", text)
     masked = IPV4_RE.sub("<IP>", masked)
     masked = TOKEN_RE.sub("token=<REDACTED>", masked)
     return masked
     ```
2. **`DuplicateToolGuard.check_and_record(self, tool_name: str, args: dict) -> bool`**
   - 计算规范签名：`canonical = json.dumps(args, sort_keys=True, ensure_ascii=False)`。
   - 构造二元组 `sig = (tool_name, canonical)`。
   - 若 `sig in self._seen`，直接 `return False`；否则 `self._seen.add(sig)` 并 `return True`。
- **验收边界陷阱提示**：
  - `verify.py` 会依次以 `{"file_path": "a.cpp", "start_line": 1}` 和 `{"start_line": 1, "file_path": "a.cpp"}` 两次调用 `check_and_record`——如果不加 `sort_keys=True`，`str(args)` 不相等，第二次拦截就会失效！

---

## 五、 一键验收命令

```powershell
python practice.py day12
python practice.py day12 --solution
```
