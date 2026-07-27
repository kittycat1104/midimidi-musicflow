"""命令列進入點。

範例:
    python -m midi_agent.cli "寫一段 lo-fi 8 小節,C 小調"
    python -m midi_agent.cli --backend ollama "寫一段輕快的 house 旋律"
    python -m midi_agent.cli --list-models
"""

from __future__ import annotations

import argparse
import sys


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="以 LLM 為核心的 MIDI 作曲 agent(模型可切換)")
    parser.add_argument("request", nargs="*", help="用自然語言描述想要的音樂")
    parser.add_argument("--backend", "-b", default=None,
                        help="模型後端 preset(claude/ollama/gemini/groq…);預設讀 MIDIMIDI_BACKEND")
    parser.add_argument("--list-models", action="store_true", help="列出可用的模型後端後結束")
    parser.add_argument("--play", action="store_true", help="產生後立即試聽(macOS 內建合成器)")
    parser.add_argument("--quiet", action="store_true", help="不印出工具呼叫過程")
    args = parser.parse_args(argv)

    if args.list_models:
        from .providers import list_presets
        print("可用後端(用 --backend 選擇):\n" + list_presets())
        return 0

    if not args.request:
        parser.error("請提供音樂需求,或用 --list-models 查看後端")

    from .providers import load_dotenv
    load_dotenv()  # 讀取專案根目錄的 .env(若有)
    from .agent import compose
    try:
        compose(" ".join(args.request), backend=args.backend, verbose=not args.quiet)
        if args.play:
            from .preview import preview
            preview()  # 試聽輸出目錄裡最新產生的 .mid
    except Exception as e:  # noqa: BLE001
        print(f"錯誤:{e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
