"""midimidi —— 以 LLM 為核心的 MIDI 旋律生成 agent(模型可切換),可搭配 GarageBand。"""

from __future__ import annotations

__all__ = ["compose"]


def compose(*args, **kwargs):
    """延遲載入 agent(免費/離線路徑不必先裝 anthropic/openai)。"""
    from .agent import compose as _compose
    return _compose(*args, **kwargs)
