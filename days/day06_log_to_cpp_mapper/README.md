# Day 06：核心难点突破 —— C++ LOG 格式化模板转正则反查源码

> **60m 节奏**：15m 原理 → 35m [exercise.py](file:///d:/Antigravity/Agent/days/day06_log_to_cpp_mapper/exercise.py) → 10m 验收 ｜ **阅读**：《图解大模型》第 3 章后半（自注意力与 KV Cache，跳过公式）

**目标**：把编译期 `printf` 模板（如 `hr=0x%08X`）自动转成正则，建立运行时日志 → `.cpp` 文件行号的确定性索引（0 Token）。

---

## 一、大模型核心原理：Self-Attention 与 KV Cache

- **Self-Attention**：每个 Token 生成 `Q`（想找什么）/ `K`（能提供什么）/ `V`（内容载荷）；用 `Q` 和所有历史 `K` 算匹配分，把历史 `V` **按百分比加权揉合**（跨行消解指代）。
- **第一性原理（KV Cache）**：因果解码下历史 Token 的 `K`/`V` 不变，缓存在显存里即可**空间换时间**（Decode 每步只算新 1 个词），但显存随 **`并发 × 上下文长度 × 层数`** 线性涨。
- **C++ 类比**：Self-Attention ≈ 软哈希查表；KV Cache ≈ 增量编译 `.obj` 缓存。

| 类比缺陷（失效点） | 真实行为与避坑 |
| :--- | :--- |
| 软加权 ≠ 精确命中 `map[k]` | 注意力权重总和恒为 100%；500 行噪音每行分 0.1% 合起来就**抢走一半焦点**（故必先降噪） |
| `.obj` 很轻 ≠ KV 省显存 | 并发长上下文下 KV Cache 常比模型权重本身更吃显存 |
| 改 1 行只重编 1 模块 ≠ 前缀全作废 | **前缀中间改 1 个 Token（如秒级时间戳），其后整段 KV 缓存全部失效！** 动态字段永远放 `user` 末尾 |

**概念靶图：是否为 `KV Cache (A)`**
- **上层规则**：`万物` → 在单次请求或共享前缀会话内，驻留复用**历史 Token 的层内中间 K/V 张量**以避免重算前缀 = `A`；否则 = `非 A`。
- **下层正负例**：
  - 正例 1：Decode 第 2~250 字时直接复用前 2,000 Prompt Token 的 K/V 张量 → 单请求复用中间 K/V → `A`
  - 正例 2：vLLM / `llama-server` 开启 Prefix Caching，20 个请求共享开头 800 Token 的 `System + 工具 Schema` K/V 块 → 跨请求共享前缀 K/V → `A`
  - 反例 1：Redis 缓存昨天 `"win32_err=5 怎么办"` 的完整回答文本 → 应用层响应缓存，非 K/V 张量 → `非 A`
  - 反例 2：加载进显存的 8GB `.gguf` 权重文件 → 训练期冻结全局参数 → `非 A`
- **关系**：KV Cache（推理中间态） vs 响应缓存（最终文本） vs 模型权重（冻结参数）。

<details><summary>自测：在 `system` 第 1 行拼入 `"当前时间：2026-12-20 20:32:49"`，后接 3,000 Token 固定手册。对 Prefix KV Cache 有何后果？</summary>

每次请求整段 3,000 Token 前缀 KV Cache **100% 全部失效**，被迫全量重算 Prefill。动态时间应移到最后一条 `user`。

</details>

---

## 二、C++ → Python 类比与缺陷

```cpp
// C++ 模板（定义期）
LOG_ERROR("Launcher", "CreateProcessW failed for %s, win32_err=%lu", exe_path.c_str(), err);
```

```python
# 等效逆向正则（运行时反查）
re.compile(r"^CreateProcessW\ failed\ for\ .*?,\ win32_err=[-+]?(?:0[xX])?[0-9A-Fa-f]+$")
```

| 模板片段 | 常见坑 | 正确编译 |
| :--- | :--- | :--- |
| `(driver=%s)` | 未转义括号变捕获组 | `\(driver=.*?\)` |
| `hr=0x%08X` | 忽略宽度修饰符 | `hr=0x[-+]?(?:0[xX])?[0-9A-Fa-f]+` |
| 整句边界 | 缺锚点短串误撞长日志 | `^...$` |

| C++ 类比 | ⚠️ 类比缺陷 | 踩坑点 |
| :--- | :--- | :--- |
| `LOG_xxx` 模板表 ≈ `.pdb` 符号表 | ① **覆盖非 100%**：抓不到动态拼接 / `ostringstream` / 跨宏转发；② **一对多歧义**：两处写同一句 `LOG_ERROR("failed: %s")` 会撞车；③ **版本漂移**：玩家旧 exe vs 最新代码无 GUID 校验 | 命中后仍须读源码上下文交 LLM 复核；多候选全列出或联查 `[tag]`；日志头宜打 `build_commit_hash` |

---

## 三、工程概念靶图：是否为 `日志模板结构不变量 (A)`

- **上层规则**：`万物` → **静态字面量经 `re.escape` 转义 + 动态参数转为类型匹配槽位 + 首尾 `^...$` 锚定整行** = `A`；否则 = `非 A`。
- **下层正负例**：
  - 正例 1：`"Probing DX11 adapter: %s (driver=%s)"` → `^Probing\ DX11\ adapter:\ .*?\ \(driver=.*?\)$` → 括号转义+非贪婪槽位+锚定 → `A`
  - 正例 2：`"D3D11CreateDevice failed on adapter '%s', hr=0x%08X"` → 精确十六进制槽位+锚定 → `A`
  - 反例 1：直接拿 `"CreateProcessW failed for C:\Program Files\..., win32_err=5"` 搜源码 → 混入运行期动态载荷 → `非 A`
  - 反例 2：直接 `template.replace("%s", ".*")` → 未转义括号且缺 `^...$` → `非 A`
- **关系**：与动态实例载荷（模板 vs 实例）、脆弱正则（质量互斥）均互斥。

<details><summary>自测：把 `LOG_INFO("Patch", "Download progress: %d%% (%s)", ...)` 编成 `r"^Download\ progress:\ [-+]?(?:0[xX])?[0-9A-Fa-f]+%\ \(.*?\)$"` 属 `A` 吗？</summary>

`A`。`%%` 正确转字面 `%`，括号已转义，占位符类型匹配且加了 `^...$`。

</details>

---

## 四、动手任务（`exercise.py`，35m）

顶部已给 `PRINTF_SPEC_RE`：
1. `printf_to_regex(fmt_template)`：用游标 `last_end = 0` 遍历 `finditer`——**只对字面量切片调 `re.escape()`**；占位符按 `"%%"` → `re.escape("%")`、整数/十六进制 (`diuxXo`) → `r"[-+]?(?:0[xX])?[0-9A-Fa-f]+"`、浮点 (`fFeEgG`) → `r"[-+]?\d+(?:\.\d+)?"`、其余 (`%s`) → 非贪婪 `r".*?"`；**循环后别漏尾部字面量 `fmt_template[last_end:]`**；首尾拼 `^` 与 `$` 并 `re.compile`。
2. `find_matching_macro(log_message, templates)`：逐个匹配，命中即返回 `(file_path, line_no)`，否则 `None`。
- **边界坑**：别用 `re.sub` 换完 `%s` 再整串 `re.escape`（会把 `.*?` 也转义掉！）。

---

## 五、验收与笔记（10m）

```powershell
python practice.py day6            # 验收 exercise.py
python practice.py day6 --solution # 对照参考答案
```

**3 行笔记**：① Prefix KV Cache 绝不能在开头放动态时间；② 模板反查有歧义/动态拼接/版本漂移；③ 明天第 1 周收官：Day 07 首调 LLM API。
