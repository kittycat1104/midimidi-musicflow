"""Agent 工具集 —— 純函式 + JSON schema,不綁定任何 LLM 廠商。

每個工具都是普通 Python 函式(回傳字串),外加一份 JSON schema。
providers.py 會把這些 schema 轉成各家模型(Claude / OpenAI 相容)需要的格式,
因此同一組工具可以餵給付費或免費模型。
"""

from __future__ import annotations

import json
import os

from . import theory
from .midi_io import Composition, Note, list_output_ports

# 整個 session 共用一份作品狀態。
COMPOSITION = Composition()

OUT_DIR = os.environ.get("MIDIMIDI_OUT", os.path.expanduser("~/midimidi_out"))


def reset_composition() -> None:
    global COMPOSITION
    COMPOSITION = Composition()


# ---- 工具實作(純函式,參數為關鍵字) --------------------------------------

def set_project(tempo_bpm: float, key_root: str, scale_type: str, beats_per_bar: int = 4) -> str:
    COMPOSITION.tempo_bpm = float(tempo_bpm)
    COMPOSITION.key_root = key_root
    COMPOSITION.scale_type = scale_type
    COMPOSITION.time_sig = (int(beats_per_bar), 4)
    return f"已設定:{tempo_bpm} BPM,{key_root} {scale_type},{beats_per_bar}/4 拍。"


def get_scale_notes(root: str, scale_type: str, low: str = "C4", high: str = "C6") -> str:
    notes = theory.scale_notes(root, scale_type, low, high)
    named = [f"{theory.midi_to_note_name(p)}({p})" for p in notes]
    return json.dumps({"midi_pitches": notes, "note_names": named}, ensure_ascii=False)


def suggest_chord_progression(key_root: str, romans: list, is_minor: bool = False, octave: int = 3) -> str:
    prog = theory.progression_from_roman(key_root, list(romans), bool(is_minor), int(octave))
    for c in prog:
        c["note_names"] = [theory.midi_to_note_name(p) for p in c["pitches"]]
    return json.dumps(prog, ensure_ascii=False)


def add_notes(track_name: str, notes: list, program: int = 0, snap: bool = False) -> str:
    track = COMPOSITION.get_or_create_track(track_name, program=int(program))
    for n in notes:
        pitch = int(n["pitch"])
        if snap:
            pitch = theory.snap_to_scale(pitch, COMPOSITION.key_root, COMPOSITION.scale_type)
        track.notes.append(
            Note(
                pitch=pitch,
                start_beat=float(n["start_beat"]),
                duration_beats=float(n["duration_beats"]),
                velocity=int(n.get("velocity", 96)),
            )
        )
    return f"已加入 {len(notes)} 個音符到音軌 {track_name!r}(共 {len(track.notes)} 個)。"


def describe_composition() -> str:
    info = {
        "tempo_bpm": COMPOSITION.tempo_bpm,
        "key": f"{COMPOSITION.key_root} {COMPOSITION.scale_type}",
        "time_sig": f"{COMPOSITION.time_sig[0]}/{COMPOSITION.time_sig[1]}",
        "tracks": [],
    }
    for t in COMPOSITION.tracks:
        if t.notes:
            pitches = [n.pitch for n in t.notes]
            span = f"{theory.midi_to_note_name(min(pitches))}–{theory.midi_to_note_name(max(pitches))}"
            end = max(n.start_beat + n.duration_beats for n in t.notes)
        else:
            span, end = "(空)", 0
        info["tracks"].append(
            {"name": t.name, "program": t.program, "note_count": len(t.notes), "range": span, "length_beats": end}
        )
    return json.dumps(info, ensure_ascii=False)


def clear_track(track_name: str) -> str:
    for t in COMPOSITION.tracks:
        if t.name == track_name:
            t.notes.clear()
            return f"已清空音軌 {track_name!r}。"
    return f"找不到音軌 {track_name!r}。"


def export_midi(filename: str = "output.mid") -> str:
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, filename)
    COMPOSITION.save(path)
    return f"已匯出:{path}(把它拖進 GarageBand 的音軌即可)。"


def play_to_garageband(port_name: str = "") -> str:
    return COMPOSITION.play_live(port_name or None)


def list_midi_ports() -> str:
    ports = list_output_ports()
    return json.dumps(ports, ensure_ascii=False) if ports else "(沒有可用的 MIDI 輸出埠)"


# ---- 工具 schema(給模型看的說明) ----------------------------------------

_NOTE_ITEM = {
    "type": "object",
    "properties": {
        "pitch": {"type": "integer", "description": "MIDI 音高,C4=60"},
        "start_beat": {"type": "number", "description": "絕對起始拍,0 為第一拍"},
        "duration_beats": {"type": "number", "description": "時值(拍)"},
        "velocity": {"type": "integer", "description": "力度 0-127,預設 96"},
    },
    "required": ["pitch", "start_beat", "duration_beats"],
}

TOOLS = [
    {
        "name": "set_project",
        "description": "設定整首曲子的速度、調性與拍號。開始創作前先呼叫。",
        "fn": set_project,
        "input_schema": {
            "type": "object",
            "properties": {
                "tempo_bpm": {"type": "number", "description": "速度(BPM),lo-fi≈75-90、house≈124-128"},
                "key_root": {"type": "string", "description": "主音,如 C、A、F#"},
                "scale_type": {"type": "string", "description": "音階:major/natural_minor/harmonic_minor/dorian/pentatonic_minor/blues 等"},
                "beats_per_bar": {"type": "integer", "description": "每小節拍數,預設 4"},
            },
            "required": ["tempo_bpm", "key_root", "scale_type"],
        },
    },
    {
        "name": "get_scale_notes",
        "description": "查詢某音階在指定音域內的所有可用音高,協助旋律不走音。",
        "fn": get_scale_notes,
        "input_schema": {
            "type": "object",
            "properties": {
                "root": {"type": "string"},
                "scale_type": {"type": "string"},
                "low": {"type": "string", "description": "音域下限音名,如 C4"},
                "high": {"type": "string", "description": "音域上限音名,如 C6"},
            },
            "required": ["root", "scale_type"],
        },
    },
    {
        "name": "suggest_chord_progression",
        "description": "把羅馬數字級數(如 [\"I\",\"V\",\"vi\",\"IV\"])轉成實際和弦與音高。大寫=大三、小寫=小三、後綴7=七和弦。",
        "fn": suggest_chord_progression,
        "input_schema": {
            "type": "object",
            "properties": {
                "key_root": {"type": "string"},
                "romans": {"type": "array", "items": {"type": "string"}},
                "is_minor": {"type": "boolean"},
                "octave": {"type": "integer"},
            },
            "required": ["key_root", "romans"],
        },
    },
    {
        "name": "add_notes",
        "description": "把一串音符加到指定音軌(不存在就自動建立)。這是你作曲的主要工具。",
        "fn": add_notes,
        "input_schema": {
            "type": "object",
            "properties": {
                "track_name": {"type": "string", "description": "如 melody/chords/bass"},
                "notes": {"type": "array", "items": _NOTE_ITEM},
                "program": {"type": "integer", "description": "General MIDI 音色編號,0=鋼琴 33=電貝斯 81=方波主奏"},
                "snap": {"type": "boolean", "description": "true 則把音高吸附回目前調性"},
            },
            "required": ["track_name", "notes"],
        },
    },
    {
        "name": "describe_composition",
        "description": "回報目前作品狀態(速度、調性、各軌音符數與音域),用來自我檢查。",
        "fn": describe_composition,
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "clear_track",
        "description": "清空某音軌的所有音符(想重寫某段旋律時用)。",
        "fn": clear_track,
        "input_schema": {
            "type": "object",
            "properties": {"track_name": {"type": "string"}},
            "required": ["track_name"],
        },
    },
    {
        "name": "export_midi",
        "description": "把整首曲子匯出成 .mid 檔,之後可拖進 GarageBand。",
        "fn": export_midi,
        "input_schema": {
            "type": "object",
            "properties": {"filename": {"type": "string"}},
        },
    },
    {
        "name": "play_to_garageband",
        "description": "把目前曲子即時彈給 GarageBand(需先啟用 IAC Driver 虛擬 MIDI)。",
        "fn": play_to_garageband,
        "input_schema": {
            "type": "object",
            "properties": {"port_name": {"type": "string"}},
        },
    },
    {
        "name": "list_midi_ports",
        "description": "列出可用的 MIDI 輸出埠,確認 IAC Driver 是否已啟用。",
        "fn": list_midi_ports,
        "input_schema": {"type": "object", "properties": {}},
    },
]

_BY_NAME = {t["name"]: t for t in TOOLS}


def dispatch(name: str, args: dict) -> str:
    """依名稱執行工具,回傳字串結果;工具內部錯誤會被包成錯誤訊息回傳給模型。"""
    if name not in _BY_NAME:
        return f"錯誤:未知工具 {name!r}"
    try:
        return _BY_NAME[name]["fn"](**(args or {}))
    except Exception as e:  # noqa: BLE001 — 回饋給模型讓它自我修正
        return f"錯誤:{type(e).__name__}: {e}"
