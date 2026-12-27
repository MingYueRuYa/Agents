from __future__ import annotations

import json
import re

USER_PATH_RE = re.compile(r"C:\\Users\\[^\\]+\\", re.IGNORECASE)
IPV4_RE = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
TOKEN_RE = re.compile(r"token=[A-Za-z0-9._-]+", re.IGNORECASE)


def mask_log_pii(text: str) -> str:
    """保留诊断拓扑特征的隐私脱敏（Topology-Preserving PII Redaction）：擦除用户名/IPv4/token 真值，保留目录结构与端口。

    相似概念辨析：
    - vs 破坏性擦除（Destructive Redaction）：整行删掉会连带毁掉 AppData vs Program Files 与端口号线索。
    - vs 加密（Encryption）：加密可逆但大模型看不懂密文；脱敏不可逆且保持语义拓扑。
    """
    # TODO: 依次应用 USER_PATH_RE、IPV4_RE 和 TOKEN_RE 进行替换
    raise NotImplementedError("请打开 exercise.py 完成今日练习")


class DuplicateToolGuard:
    """规范化幂等去重护栏（Canonical Idempotency Guardrail）：拦截模型以完全相同参数重复调用同一只读工具。"""

    def __init__(self) -> None:
        self._seen: set[tuple[str, str]] = set()

    def check_and_record(self, tool_name: str, args: dict) -> bool:
        """首次调用记录并返回 True；重复调用返回 False。"""
        # TODO: 用 json.dumps(args, sort_keys=True, ensure_ascii=False) 构造规范签名并查重
        raise NotImplementedError("请打开 exercise.py 完成今日练习")


if __name__ == "__main__":
    # 端到端数据流：流式读取磁盘日志文件并逐行做上传前 PII 脱敏 + 演示重复工具调用拦截护栏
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
