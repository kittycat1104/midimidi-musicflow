"""MIDI 作曲 Agent —— LLM 為核心引擎,後端可切換(付費 Claude 或免費模型)。

LLM 扮演「指揮」:決定調性/和弦/情緒/結構,自己生成旋律音符,
呼叫 tools.py 的工具查樂理、下音符、匯出 MIDI。旋律由模型生成,樂理工具約束不走音。
"""

from __future__ import annotations

from . import tools
from .providers import get_provider

SYSTEM_PROMPT = """\
你是一位專業的 MIDI 作曲家 agent。使用者用自然語言描述想要的音樂,你負責把它做出來。

工作方式:
1. 先呼叫 set_project 決定速度、調性、拍號(依風格判斷:lo-fi≈75-90 BPM、house≈124-128 BPM 等)。
2. 需要和弦時,用 suggest_chord_progression 取得級數對應的實際音高;
   需要確認音階內可用音時,用 get_scale_notes。
3. 你自己創作旋律 —— 決定每個音符的音高、起始拍、時值、力度,透過 add_notes 寫入。
   旋律要有樂句起伏、動機重複與變化,不要只是音階上下跑。
4. 分軌處理:melody / chords / bass 各自一軌,拍點對齊。
5. 完成後用 describe_composition 自我檢查,再用 export_midi 匯出 .mid 檔。
   若使用者要求即時試聽,才呼叫 play_to_garageband。

**產出量要求(務必遵守):**
- 一定要做滿使用者要求的完整小節數。例如「8 小節」= 32 拍(4/4),start_beat 要一路排到 31 附近,不能只做 1-2 小節就收。
- 每次 add_notes 盡量一次帶入整軌的所有音符(用絕對拍排好),不要每軌只給 3-4 個音符。
- 音符密度:melody 每小節約 4-8 個音、bass 每小節約 2-4 個音、chords 每小節換一次和弦(整小節長音)。
- 最後「務必」呼叫 export_midi 才算完成;沒匯出就不算做完。

音高規範:MIDI 音高,C4=60。旋律通常落在 C4–C6,貝斯在 C2–C3。
拍點以「絕對拍」表示,0 為第一拍;4/4 一小節 4 拍。
保持簡潔、行動導向 —— 直接呼叫工具,不要冗長解釋。完成後用一兩句話交代你做了什麼。
"""


def compose(request: str, *, backend: str | None = None, verbose: bool = True) -> str:
    """跑一次完整的作曲流程。

    Args:
        request: 自然語言需求。
        backend: 模型後端 preset 名稱(claude/ollama/gemini/groq…);
            省略則用環境變數 MIDIMIDI_BACKEND,再省略則 "claude"。
        verbose: 印出過程。
    """
    tools.reset_composition()
    provider = get_provider(backend)

    def on_event(kind, payload):
        if not verbose:
            return
        if kind == "text":
            print(payload)
        elif kind == "tool":
            name, args = payload
            s = ", ".join(f"{k}={v!r}" for k, v in dict(args).items())
            print(f"  ⚙️  {name}({s if len(s) < 90 else s[:87] + '...'})")

    return provider.run(SYSTEM_PROMPT, request, tools.TOOLS, tools.dispatch, on_event)
