from __future__ import annotations

import argparse
import sys
from pathlib import Path

from src.agent import DiagnosisAgent
from src.report_schema import render_report_markdown


def _configure_stdio() -> None:
    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        if stream and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="日志 + C++ 源码 故障根因诊断 Agent (v0.1)"
    )
    parser.add_argument(
        "--log",
        required=True,
        help="待分析的运行日志文件路径，例如 sample_logs/case3_silent_hang.log",
    )
    parser.add_argument(
        "--symptom",
        default="游戏一直起不来",
        help="用户描述的问题现象（默认: 游戏一直起不来）",
    )
    parser.add_argument(
        "--source",
        default="sample_cpp_project",
        help="C++ 源码根目录（默认: sample_cpp_project）",
    )
    parser.add_argument(
        "--kb",
        default="knowledge_base/known_issues.json",
        help="历史故障知识库 JSON 路径（默认: knowledge_base/known_issues.json）",
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="使用离线确定性模式运行（真实调用本地工具，不请求外部 LLM API）",
    )
    parser.add_argument(
        "--save-report",
        default="",
        help="可选：将生成的 Markdown 诊断报告保存到指定路径",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="隐藏逐步工具调用轨迹日志",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    args = build_parser().parse_args(argv)

    agent = DiagnosisAgent()
    report, trace = agent.run(
        symptom=args.symptom,
        log_path=Path(args.log),
        source_root=Path(args.source),
        kb_path=Path(args.kb),
        mock=args.mock,
        verbose=not args.quiet,
    )

    markdown = render_report_markdown(report, trace=None if args.quiet else trace)
    print("\n" + markdown)

    if args.save_report:
        out_path = Path(args.save_report)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(markdown, encoding="utf-8")
        print(f"\n[已保存报告至] {out_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
