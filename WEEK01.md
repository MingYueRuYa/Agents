# 第 1 周学习内容总览：大模型直觉 + Python 工程基础与源码反查

> **对应路线图**：[ROADMAP.md](file:///d:/Antigravity/Agent/ROADMAP.md) 第 1 周（Day 01 – Day 07，每天 60 分钟）
> **设计方法论**：每个核心概念统一采用 **《学习观》概念靶图（上层共象规则 + 下层正反例与具体推测）+ Windows C++ 工程类比 + ⚠️ 类比缺陷（失效边界）+ 未见现象验证**。

---

## 一、 每日材料结构与「15-35-10」动线

第 1 周的 **LLM 原理（《图解大模型》对应章节 + 类比缺陷）** 与 **编码实战（C++/Python 对照 + 工程规范靶图 + `exercise.py`）** 已全部合并进各自的 `days/day0X_*/README.md`，每天只需打开**一个目录**：

1. **前 15 分钟**：读当天 `README.md` 的「二、大模型核心原理 + 三、工程类比缺陷」。
2. **中间 35 分钟**：按「五、动手任务逐行拆解」完成同目录 `exercise.py` 中的 `# TODO`。
3. **最后 10 分钟**：运行 `python practice.py dayX` 一键验收，`git commit`，写 3 行笔记记录**明天第一行代码改什么**。

---

## 二、 为什么讲类比一定要同时写「类比缺陷」？

类比是用你已经懂的旧模型（Windows C++、内存、调试器、编译器）快速搭起“心智脚手架”，但**一切跨领域类比都是有损映射**。如果只记“像什么”不记“哪里不像”，到了真实排障时就会被类比反噬——例如把 `system` 当成硬件 `.text` 段而忽略提示词注入，把 `temperature=0` 当成“不会胡编”，或者把 `Context Window` 当成 L1 Cache 而忽略“超窗直接失忆 + 塞满会稀释注意力”。

用**概念靶图**看“好类比”的边界：
- **好类比**：借用旧知识快速理解核心机制，同时**显式标出旧模型在哪几条属性上会误导新问题**。
- **坏类比（误导性类比）**：把相似点当成等价关系，导致用旧经验错误预测新系统的边界行为。

---

## 三、 第 1 周 7 天全景地图

| 天数 | 今日一站式手册（原理 + 靶图 + 类比缺陷 + 实战） | 核心 LLM 概念（对应《图解大模型》） | 主类比（C++ 视角） | 最致命的类比缺陷（一眼避坑） |
| :--- | :--- | :--- | :--- | :--- |
| **Day 01** | [day01_python_for_cpp/README.md](file:///d:/Antigravity/Agent/days/day01_python_for_cpp/README.md) | 大模型全景直觉（第 1 章前半） | 压缩了互联网的有损 `.pak` 纯函数黑盒 DLL | 不是无损查库，会“记混”编造 API |
| **Day 02** | [day02_log_line_regex/README.md](file:///d:/Antigravity/Agent/days/day02_log_line_regex/README.md) | 判别模型 vs 生成模型（第 1 章后半） | `enum` 分类器 vs 程序化代码生成器 | 生成模型不保语法合法；且也能“客串”分类 |
| **Day 03** | [day03_session_and_dedup/README.md](file:///d:/Antigravity/Agent/days/day03_session_and_dedup/README.md) | Token 分词与 BPE（第 2 章前半） | 带字典压缩的词法分析器 Lexer | 前导空格/大小写会切出不同 ID；模型看不到单字母 |
| **Day 04** | [day04_silent_hang_detector/README.md](file:///d:/Antigravity/Agent/days/day04_silent_hang_detector/README.md) | Embedding 语义向量（第 2 章后半） | 高维游戏地图上的 `float pos[1024]` 坐标 | 单轴无可读含义；不同模型坐标系绝不互通 |
| **Day 05** | [day05_safe_code_reader/README.md](file:///d:/Antigravity/Agent/days/day05_safe_code_reader/README.md) | Transformer 数据流与上下文窗口（第 3 章前半） | 固定容量环形缓冲 `Token buf[MAX_CTX]` | 标称容量≠有效容量（中间易漏）；无“主存”回源 |
| **Day 06** | [day06_log_to_cpp_mapper/README.md](file:///d:/Antigravity/Agent/days/day06_log_to_cpp_mapper/README.md) | 自注意力与 KV Cache（第 3 章后半） | 软哈希查表 + 增量编译 `.obj` 缓存 | 中间改 1 字节整段前缀 KV 失效；噪音会稀释权重 |
| **Day 07** | [day07_prompt_and_first_llm_call/README.md](file:///d:/Antigravity/Agent/days/day07_prompt_and_first_llm_call/README.md) | 提示结构、角色与采样参数（第 6 章前半） | `.text`/`.data` 分离 + 无状态 RPC + 温度旋钮 | **无硬件隔离**（仍会被注入）；`temp=0` 不治幻觉 |

---

## 四、 第 1 周通关自检（周日花 5 分钟口述）

不看文档，如果你能用自己的话回答下面 5 题，第 1 周就算真正建构成功：

1. 为什么把 25 行重复警告直接喂给大模型既贵又会漏看 `ERROR`？（串联 **Token + 自注意力稀释 + 上下文窗口**）
2. 为什么大模型经常数不清 `strawberry` 有几个 `r`，且同一行中文比英文更费 Token？（**BPE Token**）
3. 为什么 `system` 和 `user` 看起来像 `.text` 和 `.data`，却仍防不住日志里夹带的提示词注入？（**Chat Template 拼接缺陷**）
4. 为什么 `temperature=0.0` 也可能“非常稳定地胡编”？（**采样参数 vs 模型知识/概率分布**）
5. 为什么反查 C++ 源码必须把 `LOG_ERROR("%s %08X")` 转成带 `re.escape` 和 `^...$` 的正则，而不是直接拿日志原文做 Embedding 语义检索？（**精确结构不变量 vs 动态载荷 & 语义相似度局限**）

---

## 五、 关联资料
- 配套书单：[Agent开发与大模型前置学习推荐书单（按阶段分层与避坑）.md](file:///D:/Antigravity/聊天备份/大模型与Agent开发/Agent开发与大模型前置学习推荐书单（按阶段分层与避坑）.md)
- 零数学前置总览：[Agent开发必备的大模型前置知识（C++视角零数学版）.md](file:///D:/Antigravity/聊天备份/大模型与Agent开发/Agent开发必备的大模型前置知识（C++视角零数学版）.md)
