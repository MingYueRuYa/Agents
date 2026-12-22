from __future__ import annotations

from pathlib import Path


def safe_read_cpp(
    source_root: Path,
    rel_path: str,
    start_line: int,
    end_line: int,
    max_span: int = 40,
) -> str:
    """安全读取指定范围内的 C++ 源码：拒绝路径穿越并限制最大返回行数。"""
    # TODO:
    # 1. root = source_root.resolve(); target = (root / rel_path).resolve()
    # 2. target.relative_to(root) 校验（越界时抛 ValueError）
    # 3. 限制返回行数不超过 max_span，格式化为 "L0001 | ..."
    raise NotImplementedError("请打开 exercise.py 完成今日练习")


def search_cpp_keyword(
    source_root: Path, keyword: str
) -> list[tuple[str, int, str]]:
    """在 C++ 源码 (.h / .cpp) 中搜索关键词，返回 (相对路径, 行号, 去除首尾空白的行文本)。"""
    # TODO: 递归遍历 .h / .cpp 文件，大小写不敏感搜索 keyword
    raise NotImplementedError("请打开 exercise.py 完成今日练习")
