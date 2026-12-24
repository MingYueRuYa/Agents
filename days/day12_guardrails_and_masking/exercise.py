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
