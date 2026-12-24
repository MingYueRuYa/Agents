# 第 1 周学习内容总览：大模型直觉 + Python 工程基础与源码反查

> **对应路线图**：[ROADMAP.md](file:///d:/Antigravity/Agent/ROADMAP.md) 第 1 周（Day 01 – Day 07，每天 60 分钟）
> **设计方法论**：每个核心概念统一采用 **《学习观》概念靶图（Concept Target Diagram）+ 相似概念解释（Confusable Concepts）+ Windows C++ 类比与 ⚠️ 类比缺陷（Analogy Limitations）+ 中英术语对照**。

---

## 一、 每日动线（15-35-10）

1. **前 15m**：打开当天 `days/day0X_*/README.md`，读原理、类比缺陷与相似概念区分，做完折叠自测。
2. **中间 35m**：完成同目录 `exercise.py` 中的 `# TODO`。
3. **最后 10m**：运行 `python practice.py dayX` 验收，`git commit`，写 3 行笔记记录明天第一行代码。

---

## 二、 为什么讲类比一定要写「类比缺陷」？

类比（Analogy）是借旧模型（C++、内存、编译器）搭心智脚手架，但**任何跨领域类比都是有损映射（Lossy Mapping）**。只记“像什么”不记“哪里不像”，排障时就会被旧直觉误导（如误把 `system` 当 `.text` 硬件隔离、把 `temp=0` 当零幻觉、把 `[...]` 列表推导式当惰性 `std::views`）。

---

## 三、 第 1 周 7 天全景地图

| 天数 | 一站式手册 | 核心 LLM 概念（中英） | 主类比（C++ 视角） | 最关键类比缺陷 |
| :--- | :--- | :--- | :--- | :--- |
| **Day 01** | [day01_python_for_cpp](file:///d:/Antigravity/Agent/days/day01_python_for_cpp/README.md) | 大语言模型（LLM）；列表推导式（List Comprehension）vs 生成器表达式（Generator Expression） | 有损 `.pak` + 纯函数 DLL | 非无损查库，会产生幻觉（Hallucination） |
| **Day 02** | [day02_log_line_regex](file:///d:/Antigravity/Agent/days/day02_log_line_regex/README.md) | 判别模型（Discriminative）vs 生成模型（Generative） | `enum` 分类器 vs 程序化生成器 | 生成模型可客串分类；不保语法合法 |
| **Day 03** | [day03_session_and_dedup](file:///d:/Antigravity/Agent/days/day03_session_and_dedup/README.md) | 词元（Token）与字节对编码（BPE） | 词法分析器 Lexer | 空格/大小写变 ID；看不到单字母 |
| **Day 04** | [day04_silent_hang_detector](file:///d:/Antigravity/Agent/days/day04_silent_hang_detector/README.md) | 嵌入向量（Embedding）与余弦相似度（Cosine Similarity） | 1024 维地图坐标 `float[1024]` | 单轴无含义；跨模型坐标系不互通 |
| **Day 05** | [day05_safe_code_reader](file:///d:/Antigravity/Agent/days/day05_safe_code_reader/README.md) | 上下文窗口（Context Window）与自回归（Autoregressive） | 固定缓冲 `Token buf[MAX_CTX]` | 标称≠有效（Lost in the Middle）；无主存回源 |
| **Day 06** | [day06_log_to_cpp_mapper](file:///d:/Antigravity/Agent/days/day06_log_to_cpp_mapper/README.md) | 自注意力（Self-Attention）与 KV 缓存（KV Cache） | 软哈希查表 + 增量 `.obj` 缓存 | 前缀中间改 1 字节全作废；噪音稀释权重 |
| **Day 07** | [day07_prompt_and_first_llm_call](file:///d:/Antigravity/Agent/days/day07_prompt_and_first_llm_call/README.md) | 对话模板（Chat Template）与采样参数（`temperature`/`top_p`） | `.text`/`.data` + 无状态 RPC | **无硬件 NX 隔离**（防不住注入）；`temp=0` 不治幻觉 |

---

## 四、 周日口述自检（5 题）

1. 为什么 25 行重复警告既贵又会漏看 `ERROR`？（Token + Self-Attention Dilution + Context Window）
2. 为什么模型常数不清 `strawberry` 有几个 `r`，且中文更费 Token？（BPE Subword Tokenization）
3. 为什么 `system`/`user` 像 `.text`/`.data`，却仍防不住间接提示词注入（Indirect Prompt Injection）？（Chat Template 拼接）
4. 为什么 `temperature=0.0` 也可能“稳定地胡编”？（Greedy Decoding vs Grounding）
5. 为什么反查 C++ 源码要用模板正则而非纯 Embedding 语义检索？（Structural Invariant vs Dense Vector 误差）

---

## 五、 关联资料
- 书单：[Agent开发与大模型前置学习推荐书单（按阶段分层与避坑）.md](file:///D:/Antigravity/聊天备份/大模型与Agent开发/Agent开发与大模型前置学习推荐书单（按阶段分层与避坑）.md)
- 前置总览：[Agent开发必备的大模型前置知识（C++视角零数学版）.md](file:///D:/Antigravity/聊天备份/大模型与Agent开发/Agent开发必备的大模型前置知识（C++视角零数学版）.md)
