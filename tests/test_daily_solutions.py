from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DAYS_ROOT = PROJECT_ROOT / "days"
DAY_DIRS = sorted(
    [p for p in DAYS_ROOT.iterdir() if p.is_dir() and (p / "verify.py").is_file()],
    key=lambda p: p.name,
)


def _load_verify(day_dir: Path):
    mod_name = f"pytest_verify_{day_dir.name}"
    spec = importlib.util.spec_from_file_location(mod_name, day_dir / "verify.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = module
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("day_dir", DAY_DIRS, ids=[d.name for d in DAY_DIRS])
def test_daily_reference_solution_passes(day_dir: Path) -> None:
    verify_mod = _load_verify(day_dir)
    status, message = verify_mod.run_verification(use_solution=True)
    assert status == "passed", f"{day_dir.name} 参考答案验收失败: {message}"


@pytest.mark.parametrize("day_dir", DAY_DIRS, ids=[d.name for d in DAY_DIRS])
def test_daily_starter_exercise_starts_as_todo(day_dir: Path) -> None:
    verify_mod = _load_verify(day_dir)
    status, _message = verify_mod.run_verification(use_solution=False)
    assert status in {"todo", "passed"}, f"{day_dir.name} 初始练习状态异常: {status}"


@pytest.mark.parametrize("day_dir", DAY_DIRS, ids=[d.name for d in DAY_DIRS])
def test_daily_readme_depth_and_concept_target_diagram(day_dir: Path) -> None:
    readme_path = day_dir / "README.md"
    assert readme_path.is_file(), f"{day_dir.name} 缺少 README.md"

    text = readme_path.read_text(encoding="utf-8")
    lines = text.splitlines()
    assert len(lines) >= 95, f"{day_dir.name}/README.md 内容过短 ({len(lines)} 行)"

    first_non_empty = next((ln.strip() for ln in lines if ln.strip()), "")
    assert first_non_empty.startswith("# Day "), (
        f"{day_dir.name}/README.md 首行必须为 '# Day ...'，实际: {first_non_empty}"
    )

    required_markers = [
        "概念靶图",
        "万物",
        "正例",
        "负例",
        "未见现象",
        "```mermaid",
        "flowchart LR",
        "<details>",
        "C++",
    ]
    for marker in required_markers:
        assert marker in text, f"{day_dir.name}/README.md 缺少关键教学要素: {marker}"

    mermaid_start = text.index("```mermaid")
    mermaid_end = text.index("```", mermaid_start + len("```mermaid"))
    mermaid_block = text[mermaid_start:mermaid_end]
    assert "<br" not in mermaid_block.lower(), (
        f"{day_dir.name}/README.md 的 Mermaid 图不应包含 HTML <br> 标签"
    )

