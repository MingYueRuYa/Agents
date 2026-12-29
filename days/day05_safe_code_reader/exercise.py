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
    root = source_root.resolve()
    target = (root/rel_path).resolve()
    try:
        target.relative_to(root)
    except ValueError as exc:
        raise ValueError(f"拒绝越界路径访问：{rel_path}") from exc

    if not target.is_file():
        raise FileNotFoundError(f"文件不存在: {rel_path}")

    lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
    start = max(1, start_line)
    end = min(len(lines), max(start, end_line), start + max(1, max_span)-1)
    return "\n".join(f"L{idx:04d} | {lines[idx-1]}" for idx in range(start, end + 1))

def search_cpp_keyword(
    source_root: Path, keyword: str
) -> list[tuple[str, int, str]]:
    """在白名单（Allowlist）后缀 (.h / .cpp) 内搜索关键词，返回 (POSIX 相对路径, 行号, 去空白行文本)。"""
    # TODO: 递归遍历 .h / .cpp 文件，大小写不敏感搜索 keyword
    root = source_root.resolve()
    needle = keyword.lower()
    hits: list[tuple[str, int ,str]] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in {".h", ".cpp"}:
            continue
        rel = path.relative_to(root).as_posix()
        for line_no, text in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), start=1):
            if needle in text.lower():
                hits.append((rel, line_no, text.strip()))
    return hits


if __name__ == "__main__":
    # 端到端数据流：search_cpp_keyword (搜索定位文件与行号) -> 传参给 safe_read_cpp (读取周围源码上下文)
    cpp_root = Path(__file__).resolve().parent.parent.parent / "sample_cpp_project"
    hits = search_cpp_keyword(cpp_root, "WaitForSingleObject")
    print(f"=== Day 05 端到端取证 | 搜索 'WaitForSingleObject' 命中 {len(hits)} 处 ===")
    if hits:
        rel_file, line_no, matched_line = hits[0]
        print(f"  [Step 1] 命中位置: {rel_file}:{line_no} -> {matched_line}")
        snippet = safe_read_cpp(cpp_root, rel_file, max(1, line_no - 4), line_no + 6, max_span=15)
        print(f"  [Step 2] 传递 ({rel_file}, L{max(1, line_no - 4)}~L{line_no + 6}) 给 safe_read_cpp 读出源码:\n{snippet}")
