from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _load_dotenv_file(env_path: Path) -> None:
    """Load key=value pairs from .env without requiring python-dotenv."""
    try:
        from dotenv import load_dotenv  # type: ignore

        load_dotenv(dotenv_path=env_path, override=False)
        return
    except ImportError:
        pass

    if not env_path.is_file():
        return

    for raw_line in env_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


@dataclass(frozen=True)
class AppConfig:
    """Runtime configuration for LLM calls and agent bounds."""

    api_key: str
    base_url: str
    model: str
    max_steps: int = 8
    timeout_seconds: int = 60

    @classmethod
    def from_env(cls, project_root: Path | None = None) -> "AppConfig":
        root = project_root or Path(__file__).resolve().parent.parent
        _load_dotenv_file(root / ".env")

        api_key = os.environ.get("LLM_API_KEY", "").strip()
        base_url = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com/v1").strip().rstrip("/")
        model = os.environ.get("LLM_MODEL", "deepseek-chat").strip()
        max_steps = int(os.environ.get("MAX_AGENT_STEPS", "8"))
        timeout_seconds = int(os.environ.get("LLM_TIMEOUT_SECONDS", "60"))

        return cls(
            api_key=api_key,
            base_url=base_url,
            model=model,
            max_steps=max(1, max_steps),
            timeout_seconds=max(5, timeout_seconds),
        )
