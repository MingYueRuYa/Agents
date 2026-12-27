from __future__ import annotations

import json
import re

USER_PATH_RE = re.compile(r"C:\\Users\\[^\\]+\\", re.IGNORECASE)
IPV4_RE = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
TOKEN_RE = re.compile(r"token=[A-Za-z0-9._-]+", re.IGNORECASE)


def mask_log_pii(text: str) -> str:
    """对日志中的 Windows 用户名路径、IPv4 地址和 token 进行脱敏。"""
    masked = USER_PATH_RE.sub(lambda _m: "C:\\Users\\<USER>\\", text)
    masked = IPV4_RE.sub("<IP>", masked)
    masked = TOKEN_RE.sub("token=<REDACTED>", masked)
    return masked


class DuplicateToolGuard:
    """拦截模型以完全相同参数重复调用同一工具。"""

    def __init__(self) -> None:
        self._seen: set[tuple[str, str]] = set()

    def check_and_record(self, tool_name: str, args: dict) -> bool:
        """首次调用记录并返回 True；重复调用返回 False。"""
        canonical = json.dumps(args, sort_keys=True, ensure_ascii=False)
        sig = (tool_name, canonical)
        if sig in self._seen:
            return False
        self._seen.add(sig)
        return True


if __name__ == "__main__":
    from pathlib import Path

    log_file = Path(__file__).resolve().parent.parent.parent / "sample_logs" / "case1_access_denied.log"
    with log_file.open("r", encoding="utf-8", errors="replace") as f:
        user_path_lines = [ln.strip() for ln in f if "Users" in ln]

    print(f"=== Day 12 端到端护栏演示 ({log_file.name}) ===")
    for raw_ln in user_path_lines:
        print("  [脱敏前]", raw_ln)
        print("  [脱敏后]", mask_log_pii(raw_ln))

    guard = DuplicateToolGuard()
    print("  [幂等护栏] 第 1 次读 a.cpp:", guard.check_and_record("read_code", {"file_path": "a.cpp", "start_line": 1}))
    print("  [幂等护栏] 键序反转重复读:", guard.check_and_record("read_code", {"start_line": 1, "file_path": "a.cpp"}))
