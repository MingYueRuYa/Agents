from __future__ import annotations

from pathlib import Path


def safe_read_cpp(
    source_root: Path,
    rel_path: str,
    start_line: int,
    end_line: int,
    max_span: int = 40,
) -> str:
    """沙箱化有界读取工具（Sandboxed & Bounded Tool）：物理规范化路径（Path Canonicalization）防路径穿越（Path Traversal），并限制最大行数 max_span。

    相似概念辨析：
    - vs 假沙箱（Fake Sandbox）：仅判 `".." in rel_path` 会被绝对路径覆盖；禁用 `str.startswith()`（防同前缀兄弟目录）。
    - vs 无界读取（Unbounded Read）：虽防越界但一次读回大文件会撑爆上下文窗口（Context Window）。
    """
    # TODO:
    # 1. root = source_root.resolve(); target = (root / rel_path).resolve()
    # 2. target.relative_to(root) 校验（越界时抛 ValueError）
    # 3. 限制返回行数不超过 max_span，格式化为 "L0001 | ..."
    raise NotImplementedError("请打开 exercise.py 完成今日练习")


def search_cpp_keyword(
    source_root: Path, keyword: str
) -> list[tuple[str, int, str]]:
    """在白名单（Allowlist）后缀 (.h / .cpp) 内搜索关键词，返回 (POSIX 相对路径, 行号, 去空白行文本)。"""
    # TODO: 递归遍历 .h / .cpp 文件，大小写不敏感搜索 keyword
    raise NotImplementedError("请打开 exercise.py 完成今日练习")
