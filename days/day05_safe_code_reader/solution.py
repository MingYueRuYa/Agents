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
    root = source_root.resolve()
    target = (root / rel_path).resolve()
    try:
        target.relative_to(root)
    except ValueError as exc:
        raise ValueError(f"拒绝越界路径访问: {rel_path}") from exc

    if not target.is_file():
        raise FileNotFoundError(f"文件不存在: {rel_path}")

    lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
    start = max(1, start_line)
    end = min(len(lines), max(start, end_line), start + max(1, max_span) - 1)
    return "\n".join(f"L{idx:04d} | {lines[idx - 1]}" for idx in range(start, end + 1))


def search_cpp_keyword(
    source_root: Path, keyword: str
) -> list[tuple[str, int, str]]:
    """在 C++ 源码 (.h / .cpp) 中搜索关键词，返回 (相对路径, 行号, 去除首尾空白的行文本)。"""
    root = source_root.resolve()
    needle = keyword.lower()
    hits: list[tuple[str, int, str]] = []

    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in {".h", ".cpp"}:
            continue
        rel = path.relative_to(root).as_posix()
        for line_no, text in enumerate(
            path.read_text(encoding="utf-8", errors="replace").splitlines(), start=1
        ):
            if needle in text.lower():
                hits.append((rel, line_no, text.strip()))
    return hits


if __name__ == "__main__":
    cpp_root = Path(__file__).resolve().parent.parent.parent / "sample_cpp_project"
    hits = search_cpp_keyword(cpp_root, "WaitForSingleObject")
    print(f"=== Day 05 端到端取证 | 搜索 'WaitForSingleObject' 命中 {len(hits)} 处 ===")
    if hits:
        rel_file, line_no, matched_line = hits[0]
        print(f"  [Step 1] 命中位置: {rel_file}:{line_no} -> {matched_line}")
        snippet = safe_read_cpp(cpp_root, rel_file, max(1, line_no - 4), line_no + 6, max_span=15)
        print(f"  [Step 2] 传递 ({rel_file}, L{max(1, line_no - 4)}~L{line_no + 6}) 给 safe_read_cpp 读出源码:\n{snippet}")
