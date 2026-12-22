from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

SOURCE_EXTENSIONS = {".h", ".hpp", ".c", ".cpp", ".cc", ".cxx", ".txt", ".cmake"}
SKIP_DIRS = {".git", "build", ".venv", "__pycache__", ".pytest_cache"}

LOG_MACRO_RE = re.compile(
    r'LOG_(INFO|WARN|ERROR)\s*\(\s*"([^"\\]*(?:\\.[^"\\]*)*)"\s*,\s*"([^"\\]*(?:\\.[^"\\]*)*)"'
)
PRINTF_SPEC_RE = re.compile(
    r"%(?:%|[-+#0 ]*(?:\d+|\*)?(?:\.(?:\d+|\*))?(?:hh|h|ll|l|j|z|t|L)?[diuxXoXfFeEgGaAcspn])"
)
LOG_PREFIX_RE = re.compile(
    r"^(?:L\d+\s+)?(?:\[[^\]]+\]\s+\[PID:\d+\]\s+)?\[(?P<level>[A-Z]+)\]\s+\[(?P<tag>[^\]]+)\]\s+(?P<msg>.*)$"
)


@dataclass(frozen=True)
class LogTemplateEntry:
    """Indexed C++ LOG_xxx macro mapping runtime text back to source location."""

    file: str
    line: int
    level: str
    tag: str
    template: str
    pattern: re.Pattern[str]


def _unescape_c_literal(text: str) -> str:
    return text.replace(r"\"", '"').replace(r"\\", "\\")


def _printf_template_to_regex(template: str) -> re.Pattern[str]:
    """Convert a C printf format string into a compiled regex matcher."""
    parts: list[str] = ["^"]
    last_end = 0
    for match in PRINTF_SPEC_RE.finditer(template):
        literal = template[last_end : match.start()]
        if literal:
            parts.append(re.escape(literal))
        spec = match.group(0)
        if spec == "%%":
            parts.append(re.escape("%"))
        elif spec[-1] in ("d", "i", "u", "x", "X", "o"):
            parts.append(r"[-+]?(?:0[xX])?[0-9A-Fa-f]+")
        elif spec[-1] in ("f", "F", "e", "E", "g", "G", "a", "A"):
            parts.append(r"[-+]?\d+(?:\.\d+)?")
        else:
            parts.append(r".*?")
        last_end = match.end()

    tail = template[last_end:]
    if tail:
        parts.append(re.escape(tail))
    parts.append("$")
    return re.compile("".join(parts))


class CodeToolbox:
    """Bounded, read-only code & raw-log investigation tools for the diagnosis agent."""

    def __init__(self, source_root: str | Path, log_path: str | Path | None = None) -> None:
        self.source_root = Path(source_root).resolve()
        if not self.source_root.is_dir():
            raise FileNotFoundError(f"源码目录不存在: {self.source_root}")
        self.log_path = Path(log_path).resolve() if log_path else None
        self._template_index: list[LogTemplateEntry] | None = None

    def _resolve_safe_path(self, file_path: str) -> Path:
        candidate = Path(file_path)
        resolved = (candidate if candidate.is_absolute() else self.source_root / candidate).resolve()
        try:
            resolved.relative_to(self.source_root)
        except ValueError as exc:
            raise ValueError(f"越界路径被拒绝: {file_path}") from exc
        if not resolved.is_file():
            raise FileNotFoundError(f"源码文件不存在: {file_path}")
        return resolved

    def _iter_source_files(self) -> list[Path]:
        files: list[Path] = []
        for path in sorted(self.source_root.rglob("*")):
            if not path.is_file():
                continue
            if any(part in SKIP_DIRS for part in path.parts):
                continue
            if path.suffix.lower() in SOURCE_EXTENSIONS:
                files.append(path)
        return files

    def list_source_files(self) -> list[str]:
        """List relative paths of all searchable source files under source_root."""
        return [p.relative_to(self.source_root).as_posix() for p in self._iter_source_files()]

    def grep_code(
        self, pattern: str, is_regex: bool = False, max_results: int = 20
    ) -> list[dict[str, str | int]]:
        """Search C++ source files using regex or case-insensitive substring."""
        if not pattern or not pattern.strip():
            return []

        cap = max(1, min(max_results, 50))
        compiled = re.compile(pattern, re.IGNORECASE) if is_regex else None
        needle = pattern.lower()
        results: list[dict[str, str | int]] = []

        for file_path in self._iter_source_files():
            rel = file_path.relative_to(self.source_root).as_posix()
            lines = file_path.read_text(encoding="utf-8", errors="replace").splitlines()
            for line_no, text in enumerate(lines, start=1):
                matched = bool(compiled.search(text)) if compiled else (needle in text.lower())
                if matched:
                    results.append({"file": rel, "line": line_no, "text": text.strip()})
                    if len(results) >= cap:
                        return results
        return results

    def read_code(self, file_path: str, start_line: int = 1, end_line: int = 80) -> str:
        """Read a bounded slice (max 120 lines) of a source file with line numbers."""
        resolved = self._resolve_safe_path(file_path)
        lines = resolved.read_text(encoding="utf-8", errors="replace").splitlines()
        total = len(lines)
        start = max(1, start_line)
        end = min(total, max(start, end_line))
        if end - start + 1 > 120:
            end = start + 119

        rel = resolved.relative_to(self.source_root).as_posix()
        header = f"--- {rel} (L{start}-L{end} / {total}) ---"
        body = [f"L{idx:04d} | {lines[idx - 1]}" for idx in range(start, end + 1)]
        return "\n".join([header, *body])

    def build_log_template_index(self) -> list[LogTemplateEntry]:
        """Index all C++ LOG_INFO/LOG_WARN/LOG_ERROR format strings into regexes."""
        if self._template_index is not None:
            return self._template_index

        entries: list[LogTemplateEntry] = []
        for file_path in self._iter_source_files():
            if file_path.suffix.lower() not in {".h", ".hpp", ".c", ".cpp", ".cc", ".cxx"}:
                continue
            content = file_path.read_text(encoding="utf-8", errors="replace")
            rel = file_path.relative_to(self.source_root).as_posix()
            for match in LOG_MACRO_RE.finditer(content):
                level = match.group(1)
                tag = _unescape_c_literal(match.group(2))
                template = _unescape_c_literal(match.group(3))
                line_no = content.count("\n", 0, match.start()) + 1
                entries.append(
                    LogTemplateEntry(
                        file=rel,
                        line=line_no,
                        level=level,
                        tag=tag,
                        template=template,
                        pattern=_printf_template_to_regex(template),
                    )
                )

        self._template_index = entries
        return entries

    def match_log_to_source(self, log_line: str) -> list[dict[str, str | int]]:
        """Map a formatted runtime log line back to exact C++ file and line number."""
        raw = log_line.strip()
        parsed = LOG_PREFIX_RE.match(raw)
        if parsed:
            level = parsed.group("level")
            tag = parsed.group("tag")
            message = parsed.group("msg").strip()
        else:
            level = ""
            tag = ""
            message = raw

        hits: list[dict[str, str | int]] = []
        for entry in self.build_log_template_index():
            if tag and entry.tag != tag:
                continue
            if level and entry.level != level:
                continue
            if entry.pattern.match(message):
                hits.append(
                    {
                        "file": entry.file,
                        "line": entry.line,
                        "level": entry.level,
                        "tag": entry.tag,
                        "template": entry.template,
                    }
                )
        return hits

    def search_raw_log(self, query: str, max_results: int = 20) -> list[dict[str, str | int]]:
        """Search the full original log file by substring (case-insensitive)."""
        if self.log_path is None or not self.log_path.is_file():
            return []
        if not query or not query.strip():
            return []

        needle = query.lower()
        cap = max(1, min(max_results, 50))
        results: list[dict[str, str | int]] = []
        lines = self.log_path.read_text(encoding="utf-8", errors="replace").splitlines()
        for line_no, text in enumerate(lines, start=1):
            if needle in text.lower():
                results.append({"line": line_no, "text": text})
                if len(results) >= cap:
                    break
        return results
