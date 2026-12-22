from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

DAY_DIR = Path(__file__).resolve().parent


def _load_target(use_solution: bool):
    file_path = DAY_DIR / ("solution.py" if use_solution else "exercise.py")
    mod_name = f"{DAY_DIR.name}_{'solution' if use_solution else 'exercise'}"
    spec = importlib.util.spec_from_file_location(mod_name, file_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载模块: {file_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = module
    spec.loader.exec_module(module)
    return module


def run_verification(use_solution: bool = False) -> tuple[str, str]:
    try:
        target = _load_target(use_solution)

        payload = target.build_chat_payload(
            model="deepseek-chat",
            symptom="游戏一直起不来",
            log_digest="L0050 [ERROR] CreateProcessW failed, win32_err=5",
            code_snippet="L0056 | LOG_ERROR(\"Launcher\", \"CreateProcessW failed...\");",
        )
        assert payload["model"] == "deepseek-chat"
        assert 0.0 <= float(payload["temperature"]) <= 0.2, "工程诊断任务 temperature 应控制在 0.2 以内"
        msgs = payload["messages"]
        assert len(msgs) == 2 and msgs[0]["role"] == "system" and msgs[1]["role"] == "user"
        user_text = msgs[1]["content"]
        assert "游戏一直起不来" in user_text
        assert "win32_err=5" in user_text
        assert "CreateProcessW" in user_text

        captured: list[dict] = []

        def fake_http_send(req: dict) -> dict:
            captured.append(req)
            return {
                "choices": [
                    {"message": {"role": "assistant", "content": "  定位为权限拒绝 win32_err=5  "}}
                ]
            }

        answer = target.ask_llm(payload, fake_http_send)
        assert len(captured) == 1
        assert answer == "定位为权限拒绝 win32_err=5"
        return "passed", "✅ Day 07 通关！已掌握 OpenAI 兼容协议报文构造与调用链路。"
    except NotImplementedError as exc:
        return "todo", f"⏳ 尚未完成：{exc}"
    except AssertionError as exc:
        return "failed", f"❌ 验收未通过：{exc}"
    except Exception as exc:
        return "failed", f"❌ 运行出错 ({type(exc).__name__})：{exc}"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--solution", action="store_true")
    args = parser.parse_args()
    status, msg = run_verification(use_solution=args.solution)
    print(msg)
    raise SystemExit(0 if status == "passed" else (2 if status == "todo" else 1))
