"""模型後端抽象層 —— 一套工具,可切換付費(Claude)或免費模型。

支援兩種後端:
  • AnthropicProvider    —— Claude(付費,tool use 品質最佳)
  • OpenAICompatProvider —— 任何 OpenAI 相容端點:
        - Ollama(本機,完全免費,免註冊)  ← 推薦的免費選項
        - Google Gemini 免費額度
        - Groq 免費額度

用 preset 名稱切換(見 PRESETS)。每個 provider 都跑同一個 tool-use 迴圈,
只是訊息/工具格式不同。
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Callable

# ---- Provider 介面 ---------------------------------------------------------


@dataclass
class Preset:
    backend: str          # "anthropic" 或 "openai"
    model: str
    base_url: str = ""    # openai 後端用;anthropic 留空
    api_key_env: str = "" # 讀哪個環境變數當金鑰
    default_key: str = "" # 免金鑰的本機服務(如 Ollama)用的佔位值
    note: str = ""


# 一次調整這裡就能切模型。用 MIDIMIDI_BACKEND 環境變數或 CLI --backend 選擇。
PRESETS: dict[str, Preset] = {
    # 付費、品質最佳
    "claude": Preset("anthropic", "claude-opus-5",
                     api_key_env="ANTHROPIC_API_KEY",
                     note="付費;tool use 最穩"),

    # 免費:本機 Ollama(推薦)。先 `ollama pull qwen2.5:7b`
    "ollama": Preset("openai", "qwen2.5:7b",
                     base_url="http://localhost:11434/v1",
                     default_key="ollama",
                     note="本機、完全免費、免註冊;需先裝 Ollama"),
    "ollama-14b": Preset("openai", "qwen2.5:14b",
                         base_url="http://localhost:11434/v1",
                         default_key="ollama",
                         note="更聰明,需較多 RAM(建議 16GB+)"),
    "ollama-llama": Preset("openai", "llama3.1:8b",
                           base_url="http://localhost:11434/v1",
                           default_key="ollama",
                           note="Llama 3.1 替代選項"),

    # 免費額度:雲端(需去官網申請免費 API key)
    "gemini": Preset("openai", "gemini-2.0-flash",
                     base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
                     api_key_env="GEMINI_API_KEY",
                     note="Google 免費額度;工具呼叫佳"),
    "groq": Preset("openai", "llama-3.3-70b-versatile",
                   base_url="https://api.groq.com/openai/v1",
                   api_key_env="GROQ_API_KEY",
                   note="Groq 免費額度;速度快(注意:不是 xAI 的 Grok)"),

    # xAI 的 Grok(付費;拼法與 Groq 容易搞混,一併列出)
    "grok": Preset("openai", "grok-3-mini",
                   base_url="https://api.x.ai/v1",
                   api_key_env="XAI_API_KEY",
                   note="xAI Grok(付費);OpenAI 相容"),
}

DEFAULT_BACKEND = os.environ.get("MIDIMIDI_BACKEND", "claude")


def load_dotenv(path: str = ".env") -> None:
    """讀取專案根目錄的 .env(KEY=VALUE),把金鑰灌進環境變數。

    不依賴 python-dotenv;已存在的環境變數優先(setdefault),所以 shell 裡
    export 的值不會被 .env 覆蓋。
    """
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            # 去掉行內註解(前面有空白的 #...),避免把註解當成值
            val = val.split(" #", 1)[0].strip().strip('"').strip("'")
            if val:  # 空值(只有註解或留白)就不設,免得蓋掉真正的環境變數
                os.environ.setdefault(key.strip(), val)


class Provider:
    """所有後端的共同介面。run() 跑完整個 tool-use 迴圈並回傳最終文字。"""

    def run(self, system: str, user_request: str, tools: list,
            dispatch: Callable[[str, dict], str], on_event=None) -> str:
        raise NotImplementedError


def _emit(on_event, kind: str, payload) -> None:
    if on_event:
        on_event(kind, payload)


# ---- Anthropic(Claude)----------------------------------------------------


class AnthropicProvider(Provider):
    def __init__(self, model: str, api_key_env: str):
        import anthropic  # 延遲載入,免費路徑不需要它
        key = os.environ.get(api_key_env)
        self.client = anthropic.Anthropic(api_key=key) if key else anthropic.Anthropic()
        self.model = model

    def run(self, system, user_request, tools, dispatch, on_event=None) -> str:
        anthropic_tools = [
            {"name": t["name"], "description": t["description"], "input_schema": t["input_schema"]}
            for t in tools
        ]
        messages = [{"role": "user", "content": user_request}]
        final_text = ""
        for _ in range(40):  # 迴圈上限,避免失控
            resp = self.client.messages.create(
                model=self.model,
                max_tokens=8000,
                thinking={"type": "adaptive"},
                system=system,
                tools=anthropic_tools,
                messages=messages,
            )
            messages.append({"role": "assistant", "content": resp.content})
            tool_results = []
            for block in resp.content:
                if block.type == "text" and block.text.strip():
                    final_text = block.text
                    _emit(on_event, "text", block.text)
                elif block.type == "tool_use":
                    _emit(on_event, "tool", (block.name, block.input))
                    result = dispatch(block.name, block.input)
                    tool_results.append(
                        {"type": "tool_result", "tool_use_id": block.id, "content": result}
                    )
            if resp.stop_reason != "tool_use":
                break
            messages.append({"role": "user", "content": tool_results})
        return final_text


# ---- OpenAI 相容(Ollama / Gemini / Groq …)-------------------------------


class OpenAICompatProvider(Provider):
    def __init__(self, model: str, base_url: str, api_key_env: str = "", default_key: str = ""):
        try:
            from openai import OpenAI
        except ImportError as e:
            raise RuntimeError("免費/本機後端需要 openai 套件:pip install openai") from e
        key = os.environ.get(api_key_env) if api_key_env else None
        key = key or default_key or "not-needed"
        self.client = OpenAI(base_url=base_url, api_key=key)
        self.model = model

    def run(self, system, user_request, tools, dispatch, on_event=None) -> str:
        oai_tools = [
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t["description"],
                    "parameters": t["input_schema"],
                },
            }
            for t in tools
        ]
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": user_request},
        ]
        final_text = ""
        for _ in range(40):
            resp = self.client.chat.completions.create(
                model=self.model, messages=messages, tools=oai_tools, temperature=0.7
            )
            choices = resp.choices or []
            if not choices:  # 廠商偶爾回空 choices,防呆
                break
            msg = choices[0].message
            messages.append(msg.model_dump(exclude_none=True))
            if msg.content and msg.content.strip():
                final_text = msg.content
                _emit(on_event, "text", msg.content)
            tool_calls = msg.tool_calls or []  # 有些回應 tool_calls=None
            if not tool_calls:
                break
            for call in tool_calls:
                name = call.function.name
                try:
                    args = json.loads(call.function.arguments or "{}")
                except json.JSONDecodeError:
                    args = {}
                _emit(on_event, "tool", (name, args))
                result = dispatch(name, args)
                messages.append({"role": "tool", "tool_call_id": call.id, "content": result})
        return final_text


# ---- 工廠 ------------------------------------------------------------------


def get_provider(name: str | None = None) -> Provider:
    # 在呼叫時才讀環境變數,確保 load_dotenv() 之後 .env 的 MIDIMIDI_BACKEND 生效
    name = name or os.environ.get("MIDIMIDI_BACKEND", "claude")
    if name not in PRESETS:
        raise ValueError(f"未知後端 {name!r}。可用:{', '.join(PRESETS)}")
    p = PRESETS[name]
    if p.backend == "anthropic":
        return AnthropicProvider(p.model, p.api_key_env)
    return OpenAICompatProvider(p.model, p.base_url, p.api_key_env, p.default_key)


def list_presets() -> str:
    lines = []
    for key, p in PRESETS.items():
        free = "免費" if p.default_key or "gemini" in key or "groq" in key else "付費"
        lines.append(f"  {key:14s} {p.model:26s} [{free}] {p.note}")
    return "\n".join(lines)
