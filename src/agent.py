from __future__ import annotations

import json
import re
from pathlib import Path

from src.code_tools import CodeToolbox
from src.config import AppConfig
from src.kb_search import KnowledgeBase
from src.llm_client import OpenAICompatClient
from src.log_parser import LogSummary, analyze_log_file
from src.report_schema import DiagnosisReport, EvidenceItem, parse_report_json

SYSTEM_PROMPT = """你是一位资深的 Windows C++ 客户端架构与故障根因诊断专家。
你的任务是根据「用户反馈的现象」、「预处理后的日志摘要」以及你主动调用工具查到的「C++ 源码」和「历史故障知识库」，定位程序到底出了什么问题。

必须严格遵守以下排查 SOP：
1. **先看日志再查源码**：
   - 若日志中有 `ERROR`/`FATAL`：优先取最核心的错误日志，用 `match_log_to_source` 反查 C++ 源码位置；若未直接命中，剥离日志中的路径、数字、错误码等动态参数，用静态关键词调 `grep_code` 搜索。
   - 若日志中 **0 条 ERROR**（静默卡死/无响应）：立即取最后一条正常日志（Tail 末尾行），通过 `match_log_to_source` 或 `grep_code` 定位其源码位置，**重点检查紧随其后的同步 IO、WaitForSingleObject(..., INFINITE)、管道握手、网络阻塞或静默 return false**。
2. **精读上下文**：定位到源文件后，必须调用 `read_code` 查看函数体、分支条件与注释，不可仅凭日志猜测结论。
3. **区分噪音**：高频重复的 `WARN`（如 CDN 心跳重试）往往只是伴随噪音，要追踪到真正导致进程退出或阻塞的根因。
4. **印证历史经验**：使用 `search_known_issues` 查询错误码或症状，结合环境因素（杀软、驱动、旧配置、运行库）给出可执行修复建议。
5. **输出格式**：完成取证后，**仅输出一个合法的 JSON 对象**（不要额外闲聊），严格符合以下字段结构：
{
  "summary": "一句话总结根因",
  "root_cause": "详细说明触发链路：日志现象 -> 代码执行路径 -> 为何进入失败或卡死分支",
  "category": "本地环境缺失 / 权限或安全软件拦截 / 配置损坏或版本不兼容 / 图形驱动或硬件兼容 / 同步阻塞或死锁 / 程序 Bug",
  "confidence": "高 / 中 / 低",
  "evidence_chain": [
    {
      "log_line": 42,
      "log_excerpt": "原始日志关键片段",
      "source_file": "src/xxx.cpp",
      "source_line": 88,
      "analysis": "该行源码做了什么、为何导致当前现象"
    }
  ],
  "suggested_fixes": ["用户可执行的解决步骤", "研发侧代码改进建议"],
  "follow_up_questions": ["若证据不足需用户补充的信息（证据充分可为空数组）"],
  "matched_kb_ids": ["KB-001"]
}
"""

TOOLS_SCHEMA: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "match_log_to_source",
            "description": "根据运行时日志行（如 '[ERROR] [Config] ...'）自动匹配 C++ 源码中的 LOG_xxx 宏，直接定位源文件和行号。",
            "parameters": {
                "type": "object",
                "properties": {
                    "log_line": {
                        "type": "string",
                        "description": "一条完整的日志内容或 '[LEVEL] [Tag] message' 片段",
                    }
                },
                "required": ["log_line"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "grep_code",
            "description": "在 C++ 源码目录中检索关键词或正则表达式（自动跳过构建目录，最多返回 20 条）。",
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {"type": "string", "description": "要搜索的静态文本或正则"},
                    "is_regex": {"type": "boolean", "description": "是否作为正则解析，默认 false"},
                },
                "required": ["pattern"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_code",
            "description": "按行号范围精读指定 C++ 源码文件（单次最多读取 120 行）。",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {"type": "string", "description": "相对源码根目录的路径，例如 src/game_launcher.cpp"},
                    "start_line": {"type": "integer", "description": "起始行号（从 1 开始）"},
                    "end_line": {"type": "integer", "description": "结束行号"},
                },
                "required": ["file_path", "start_line", "end_line"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_raw_log",
            "description": "当摘要不够时，按关键词回查完整原始日志文件并返回对应行号。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "日志搜索关键词"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_known_issues",
            "description": "检索历史故障知识库（包含错误码、杀软拦截、显卡兼容、反作弊卡死等排查经验）。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "错误码、函数名或故障现象关键词"},
                    "top_k": {"type": "integer", "description": "返回条目数，默认 3"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_source_files",
            "description": "列出当前 C++ 源码工程下的所有文件相对路径。",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]

IMPORTANT_CODE_TOKEN_RE = re.compile(
    r"(?:0x[0-9A-Fa-f]+|win32_err=\d+|err_code=\d+|render_backend|dx9_legacy|"
    r"CreateProcessW|D3D11CreateDevice|WaitForSingleObject|INFINITE|AntiCheat|"
    r"vcruntime140\.dll|d3dcompiler_47\.dll|StarGameClient\.exe|11_1|ERROR_ACCESS_DENIED)"
)


class DiagnosisAgent:
    """Orchestrates log preprocessing, tool-calling C++ code search, and structured reporting."""

    def __init__(self, config: AppConfig | None = None) -> None:
        self.config = config or AppConfig.from_env()

    def _execute_tool(
        self,
        tool_name: str,
        args: dict,
        toolbox: CodeToolbox,
        kb: KnowledgeBase,
    ) -> tuple[str, str]:
        if tool_name == "match_log_to_source":
            hits = toolbox.match_log_to_source(str(args.get("log_line", "")))
            summary = f"命中 {len(hits)} 处源码"
            return json.dumps(hits, ensure_ascii=False), summary

        if tool_name == "grep_code":
            hits = toolbox.grep_code(
                pattern=str(args.get("pattern", "")),
                is_regex=bool(args.get("is_regex", False)),
            )
            summary = f"命中 {len(hits)} 行"
            return json.dumps(hits, ensure_ascii=False), summary

        if tool_name == "read_code":
            content = toolbox.read_code(
                file_path=str(args.get("file_path", "")),
                start_line=int(args.get("start_line", 1)),
                end_line=int(args.get("end_line", 80)),
            )
            line_count = max(0, len(content.splitlines()) - 1)
            return content, f"读取 {line_count} 行源码"

        if tool_name == "search_raw_log":
            hits = toolbox.search_raw_log(query=str(args.get("query", "")))
            return json.dumps(hits, ensure_ascii=False), f"日志命中 {len(hits)} 行"

        if tool_name == "search_known_issues":
            hits = kb.search_known_issues(
                query=str(args.get("query", "")),
                top_k=int(args.get("top_k", 3)),
            )
            ids = [h.get("id", "") for h in hits]
            return json.dumps(hits, ensure_ascii=False), f"命中知识库 {ids}"

        if tool_name == "list_source_files":
            files = toolbox.list_source_files()
            return json.dumps(files, ensure_ascii=False), f"共 {len(files)} 个文件"

        return json.dumps({"error": f"未知工具: {tool_name}"}, ensure_ascii=False), "未知工具"

    def run(
        self,
        symptom: str,
        log_path: str | Path,
        source_root: str | Path,
        kb_path: str | Path,
        mock: bool = False,
        verbose: bool = True,
    ) -> tuple[DiagnosisReport, list[dict]]:
        summary = analyze_log_file(log_path)
        toolbox = CodeToolbox(source_root=source_root, log_path=log_path)
        kb = KnowledgeBase(kb_path=kb_path)

        if mock:
            return self._run_deterministic_mock(
                symptom=symptom,
                summary=summary,
                toolbox=toolbox,
                kb=kb,
                verbose=verbose,
            )

        return self._run_live_llm(
            symptom=symptom,
            summary=summary,
            toolbox=toolbox,
            kb=kb,
            verbose=verbose,
        )

    def _run_live_llm(
        self,
        symptom: str,
        summary: LogSummary,
        toolbox: CodeToolbox,
        kb: KnowledgeBase,
        verbose: bool,
    ) -> tuple[DiagnosisReport, list[dict]]:
        client = OpenAICompatClient(self.config)
        trace: list[dict] = []

        messages: list[dict] = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"用户描述的问题现象：{symptom}\n\n"
                    f"以下是经过预处理的最近一次启动日志摘要：\n\n{summary.format_for_llm()}"
                ),
            },
        ]

        for step in range(1, self.config.max_steps + 1):
            resp = client.chat(messages=messages, tools=TOOLS_SCHEMA, tool_choice="auto")

            if not resp.tool_calls:
                report = parse_report_json(resp.content)
                return report, trace

            assistant_tool_calls = []
            for tc in resp.tool_calls:
                assistant_tool_calls.append(
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {"name": tc.name, "arguments": tc.arguments_json},
                    }
                )
            messages.append(
                {
                    "role": "assistant",
                    "content": resp.content or "",
                    "tool_calls": assistant_tool_calls,
                }
            )

            for tc in resp.tool_calls:
                try:
                    args = json.loads(tc.arguments_json or "{}")
                except json.JSONDecodeError:
                    args = {}

                try:
                    output_str, result_summary = self._execute_tool(
                        tc.name, args, toolbox=toolbox, kb=kb
                    )
                except Exception as exc:
                    output_str = json.dumps({"error": str(exc)}, ensure_ascii=False)
                    result_summary = f"执行异常: {exc}"

                args_preview = json.dumps(args, ensure_ascii=False)
                if len(args_preview) > 90:
                    args_preview = args_preview[:87] + "..."

                trace_item = {
                    "step": step,
                    "tool": tc.name,
                    "args_preview": args_preview,
                    "result_summary": result_summary,
                }
                trace.append(trace_item)
                if verbose:
                    print(f"[Step {step}] 调用 {tc.name}({args_preview}) -> {result_summary}")

                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": output_str,
                    }
                )

        # Max steps reached: force final structured summary without tools
        messages.append(
            {
                "role": "user",
                "content": "已达到最大取证步数上限，请立即基于已查到的全部证据输出最终 DiagnosisReport JSON。",
            }
        )
        final_resp = client.chat(messages=messages, tools=None)
        return parse_report_json(final_resp.content), trace

    def _run_deterministic_mock(
        self,
        symptom: str,
        summary: LogSummary,
        toolbox: CodeToolbox,
        kb: KnowledgeBase,
        verbose: bool,
    ) -> tuple[DiagnosisReport, list[dict]]:
        """Offline deterministic agent that invokes real log/code/KB tools."""
        trace: list[dict] = []
        step = 0

        def record_step(tool: str, args: dict, result_summary: str) -> None:
            nonlocal step
            step += 1
            args_preview = json.dumps(args, ensure_ascii=False)
            if len(args_preview) > 90:
                args_preview = args_preview[:87] + "..."
            trace.append(
                {
                    "step": step,
                    "tool": tool,
                    "args_preview": args_preview,
                    "result_summary": result_summary,
                }
            )
            if verbose:
                print(f"[Mock Step {step}] 调用 {tool}({args_preview}) -> {result_summary}")

        # 1. Select primary target log line(s) from real LogSummary
        abort_record = next(
            (r for r in summary.error_records if r.tag == "Main" and "Startup aborted" in r.message),
            None,
        )
        primary_error = next(
            (r for r in summary.error_records if r is not abort_record),
            abort_record,
        )

        evidence_chain: list[EvidenceItem] = []
        collected_code_text = ""
        target_excerpt = ""
        target_line_no: int | None = None

        if primary_error is not None:
            target_line_no = primary_error.line_no
            target_excerpt = f"[{primary_error.level}] [{primary_error.tag}] {primary_error.message}"
        elif summary.last_normal_log:
            target_line_no = int(summary.last_normal_log["line_no"])
            target_excerpt = (
                f"[{summary.last_normal_log['level']}] "
                f"[{summary.last_normal_log['tag']}] "
                f"{summary.last_normal_log['message']}"
            )

        # 2. Match target log line to exact C++ source file & line
        if target_excerpt:
            hits = toolbox.match_log_to_source(target_excerpt)
            record_step(
                "match_log_to_source",
                {"log_line": target_excerpt},
                f"命中 {len(hits)} 处源码",
            )
            if not hits:
                anchor = target_excerpt.split("]")[-1].strip()[:24]
                grep_hits = toolbox.grep_code(anchor)
                record_step("grep_code", {"pattern": anchor}, f"命中 {len(grep_hits)} 行")
                hits = grep_hits

            if hits:
                primary_hit = hits[0]
                src_file = str(primary_hit["file"])
                src_line = int(primary_hit["line"])
                code_block = toolbox.read_code(
                    src_file, max(1, src_line - 12), src_line + 28
                )
                record_step(
                    "read_code",
                    {
                        "file_path": src_file,
                        "start_line": max(1, src_line - 12),
                        "end_line": src_line + 28,
                    },
                    f"读取 {len(code_block.splitlines()) - 1} 行源码",
                )
                collected_code_text += "\n" + code_block
                evidence_chain.append(
                    EvidenceItem(
                        log_line=target_line_no,
                        log_excerpt=target_excerpt,
                        source_file=src_file,
                        source_line=src_line,
                        analysis=self._explain_code_context(
                            code_block=code_block,
                            has_errors=summary.has_errors,
                            target_excerpt=target_excerpt,
                        ),
                    )
                )

        # 3. Also map Startup aborted line in main.cpp if present
        if abort_record is not None and abort_record is not primary_error:
            abort_excerpt = f"[{abort_record.level}] [{abort_record.tag}] {abort_record.message}"
            abort_hits = toolbox.match_log_to_source(abort_excerpt)
            record_step(
                "match_log_to_source",
                {"log_line": abort_excerpt},
                f"命中 {len(abort_hits)} 处源码",
            )
            if abort_hits:
                hit = abort_hits[0]
                abort_code = toolbox.read_code(
                    str(hit["file"]), max(1, int(hit["line"]) - 5), int(hit["line"]) + 30
                )
                record_step(
                    "read_code",
                    {
                        "file_path": str(hit["file"]),
                        "start_line": max(1, int(hit["line"]) - 5),
                        "end_line": int(hit["line"]) + 30,
                    },
                    f"读取 {len(abort_code.splitlines()) - 1} 行源码",
                )
                collected_code_text += "\n" + abort_code
                evidence_chain.append(
                    EvidenceItem(
                        log_line=abort_record.line_no,
                        log_excerpt=abort_excerpt,
                        source_file=str(hit["file"]),
                        source_line=int(hit["line"]),
                        analysis="主启动流程捕获到前置阶段返回 false，触发 AbortStartup 中止退出。",
                    )
                )

        # 4. Query KnowledgeBase using tokens gathered from real log & read code
        tokens = IMPORTANT_CODE_TOKEN_RE.findall(f"{target_excerpt}\n{collected_code_text}")
        kb_query = " ".join(dict.fromkeys([symptom, *tokens]))
        kb_hits = kb.search_known_issues(kb_query, top_k=2)
        kb_ids = [str(item["id"]) for item in kb_hits]
        record_step(
            "search_known_issues",
            {"query": kb_query[:80], "top_k": 2},
            f"命中知识库 {kb_ids}",
        )

        # 5. Synthesize DiagnosisReport strictly from real retrieved artifacts
        report = self._build_mock_report(
            symptom=symptom,
            summary=summary,
            evidence_chain=evidence_chain,
            kb_hits=kb_hits,
            code_text=collected_code_text,
        )
        return report, trace

    @staticmethod
    def _explain_code_context(
        code_block: str, has_errors: bool, target_excerpt: str
    ) -> str:
        if not has_errors and "WaitForSingleObject" in code_block and "INFINITE" in code_block:
            return (
                "日志在此处中断且无后续 ERROR；源码紧接着调用 WaitForSingleObject(evt, INFINITE) "
                "无限期等待 ipc_ready_event_ 信号，未设置超时与兜底重启逻辑，导致静默卡死。"
            )
        if "CreateProcessW" in code_block and "win32_err=5" in target_excerpt:
            return (
                "源码调用 Windows API CreateProcessW 拉起游戏主程序失败，GetLastError() 返回 5 "
                "(ERROR_ACCESS_DENIED)，通常由杀软/EDR拦截或缺少可执行权限引起。"
            )
        if "ValidateRenderBackend" in code_block and "err_code=2003" in target_excerpt:
            return (
                "ConfigManager::ValidateRenderBackend 仅允许 'dx11' 或 'dx12'，"
                "当读取到旧版残留值（如 dx9_legacy）时直接记录 ERR_INVALID_RENDER_BACKEND(2003) 并返回 false。"
            )
        if "D3D11CreateDevice" in code_block and "0x887A0004" in target_excerpt:
            return (
                "RenderInit::ProbeGraphicsDevice 枚举 DXGI 默认 0 号显卡且硬性要求 "
                "D3D_FEATURE_LEVEL_11_1（无 11_0 降级回退），在核显或旧驱动上返回 DXGI_ERROR_UNSUPPORTED (0x887A0004)。"
            )
        return "已定位到对应日志打印点及关联 C++ 处理分支，需结合上下文逻辑与运行环境进一步确认。"

    @staticmethod
    def _build_mock_report(
        symptom: str,
        summary: LogSummary,
        evidence_chain: list[EvidenceItem],
        kb_hits: list[dict],
        code_text: str,
    ) -> DiagnosisReport:
        primary_kb = kb_hits[0] if kb_hits else None
        kb_ids = [str(item["id"]) for item in kb_hits]

        if not summary.has_errors and "WaitForSingleObject" in code_text:
            category = "同步阻塞或死锁"
        elif "ERROR_ACCESS_DENIED" in code_text or "win32_err=5" in (
            evidence_chain[0].log_excerpt if evidence_chain else ""
        ):
            category = "权限或安全软件拦截"
        elif "ValidateRenderBackend" in code_text:
            category = "配置损坏或版本不兼容"
        elif "D3D11CreateDevice" in code_text:
            category = "图形驱动或硬件兼容"
        else:
            category = "程序逻辑/环境异常"

        if primary_kb:
            summary_text = str(primary_kb["title"])
            root_cause = (
                f"用户反馈「{symptom}」。经日志分析（PID={summary.latest_pid or '未知'}，"
                f"ERROR数={len(summary.error_records)}）并对照 C++ 源码证据链定位："
                f"{primary_kb['root_cause']}"
            )
            fixes = [
                line.strip()
                for line in str(primary_kb.get("resolution", "")).split(";")
                if line.strip()
            ]
            if not fixes:
                fixes = [str(primary_kb.get("resolution", "请参考对应知识库处理"))]
        else:
            summary_text = "已定位到关键源码位置，但知识库未命中完全匹配的已知条目"
            root_cause = f"用户反馈「{symptom}」，请结合证据链中的源码行进行进一步分析。"
            fixes = ["结合证据链检查相关配置、运行环境及代码分支条件。"]

        return DiagnosisReport(
            summary=summary_text,
            root_cause=root_cause,
            category=category,
            confidence="高" if evidence_chain and primary_kb else "中",
            evidence_chain=evidence_chain,
            suggested_fixes=fixes,
            follow_up_questions=[],
            matched_kb_ids=kb_ids,
        )
