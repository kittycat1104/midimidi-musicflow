"""後端連線自檢 —— 確認選定的模型能連上、而且會叫工具。

    python -m midi_agent.selfcheck --backend groq
    python -m midi_agent.selfcheck --backend ollama

送一個極簡需求,只要模型有呼叫到 set_project 就算通過。用來在正式作曲前
確認免費/本機後端的 tool calling 正常。
"""

from __future__ import annotations

import argparse
import sys

from . import tools
from .providers import get_provider, load_dotenv

PROBE = "請只做一件事:呼叫 set_project 把速度設 100、調性設 C major,然後回覆「ok」。不要做別的。"


def selfcheck(backend: str | None) -> bool:
    tools.reset_composition()
    provider = get_provider(backend)
    # flush=True 確保這行一定先於後續(可能來自 stderr 的)錯誤訊息印出
    print(f"→ 後端 {backend or '(預設)'} / 模型 {getattr(provider, 'model', '?')}", flush=True)

    called: list[str] = []

    def on_event(kind, payload):
        if kind == "tool":
            name, args = payload
            called.append(name)
            print(f"  ⚙️  模型呼叫了 {name}({dict(args)})", flush=True)
        elif kind == "text" and payload.strip():
            print(f"  💬 {payload.strip()[:80]}", flush=True)

    provider.run(
        "你是一個會使用工具的 MIDI 助手。嚴格照指示,只呼叫被要求的工具。",
        PROBE, tools.TOOLS, tools.dispatch, on_event,
    )

    if "set_project" in called:
        print("✅ 通過:後端可連線,且 tool calling 正常。")
        return True
    print("❌ 未通過:模型沒有呼叫 set_project(可能不支援 tool calling,或參數格式跑掉)。")
    print("   建議改用 ollama-14b,或雲端免費額度(gemini/groq)。")
    return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="模型後端連線自檢")
    parser.add_argument("--backend", "-b", default=None, help="preset 名稱(見 cli --list-models)")
    args = parser.parse_args(argv)
    load_dotenv()  # 讀取專案根目錄的 .env(若有)
    try:
        ok = selfcheck(args.backend)
    except Exception as e:  # noqa: BLE001
        print(f"❌ 連線/設定錯誤:{type(e).__name__}: {e}", file=sys.stderr)
        _hint(args.backend, e)
        return 2
    return 0 if ok else 1


def _hint(backend, err):
    msg = str(err).lower()
    if backend and backend.startswith("ollama"):
        if "connection" in msg or "refused" in msg:
            print("   提示:Ollama 沒在跑?先 `ollama serve`,並確認已 `ollama pull qwen2.5:7b`。", file=sys.stderr)
    elif backend in ("groq", "gemini", "grok"):
        if "api_key" in msg or "authentication" in msg or "401" in msg:
            env = {"groq": "GROQ_API_KEY", "gemini": "GEMINI_API_KEY", "grok": "XAI_API_KEY"}[backend]
            print(f"   提示:請先 `export {env}=你的金鑰`。", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
