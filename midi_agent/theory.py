"""輕量樂理工具 —— 音階、和弦、調性約束。

只用純 Python 實作,不依賴 music21,讓 Agent 能快速查詢音階與和弦,
並把「走音」的音高吸附回調性內。
"""

from __future__ import annotations

# ---- 音名 <-> MIDI 音高 ----------------------------------------------------

NOTE_TO_SEMITONE = {
    "C": 0, "C#": 1, "DB": 1, "D": 2, "D#": 3, "EB": 3, "E": 4,
    "F": 5, "F#": 6, "GB": 6, "G": 7, "G#": 8, "AB": 8, "A": 9,
    "A#": 10, "BB": 10, "B": 11,
}
SEMITONE_TO_NOTE = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def note_name_to_midi(name: str) -> int:
    """把像 'C4'、'F#3'、'Bb5' 的音名轉成 MIDI 音高(C4 = 60)。"""
    name = name.strip()
    # 找出音名與八度的分界(最後的數字,允許負號)
    for i, ch in enumerate(name):
        if ch.isdigit() or ch == "-":
            pitch_class, octave = name[:i], int(name[i:])
            break
    else:
        raise ValueError(f"無法解析音名: {name!r}")
    key = pitch_class.upper()
    if key not in NOTE_TO_SEMITONE:
        raise ValueError(f"未知音名: {pitch_class!r}(可用 C..B,含 #/b)")
    return NOTE_TO_SEMITONE[key] + (octave + 1) * 12


def midi_to_note_name(pitch: int) -> str:
    return f"{SEMITONE_TO_NOTE[pitch % 12]}{pitch // 12 - 1}"


# ---- 音階 ------------------------------------------------------------------

SCALES = {
    "major": [0, 2, 4, 5, 7, 9, 11],
    "natural_minor": [0, 2, 3, 5, 7, 8, 10],
    "harmonic_minor": [0, 2, 3, 5, 7, 8, 11],
    "melodic_minor": [0, 2, 3, 5, 7, 9, 11],
    "dorian": [0, 2, 3, 5, 7, 9, 10],
    "phrygian": [0, 1, 3, 5, 7, 8, 10],
    "lydian": [0, 2, 4, 6, 7, 9, 11],
    "mixolydian": [0, 2, 4, 5, 7, 9, 10],
    "pentatonic_major": [0, 2, 4, 7, 9],
    "pentatonic_minor": [0, 3, 5, 7, 10],
    "blues": [0, 3, 5, 6, 7, 10],
}


def scale_pitch_classes(root: str, scale_type: str) -> list[int]:
    if scale_type not in SCALES:
        raise ValueError(f"未知音階: {scale_type!r};可用: {', '.join(SCALES)}")
    r = NOTE_TO_SEMITONE[root.upper()]
    return sorted({(r + iv) % 12 for iv in SCALES[scale_type]})


def scale_notes(root: str, scale_type: str, low="C3", high="C6") -> list[int]:
    """回傳指定音域內、屬於該音階的所有 MIDI 音高。"""
    pcs = set(scale_pitch_classes(root, scale_type))
    lo, hi = note_name_to_midi(low), note_name_to_midi(high)
    return [p for p in range(lo, hi + 1) if p % 12 in pcs]


def snap_to_scale(pitch: int, root: str, scale_type: str) -> int:
    """把任意音高吸附到最近的調內音(平手時往下)。"""
    pcs = scale_pitch_classes(root, scale_type)
    best, best_dist = pitch, 99
    for cand in range(pitch - 6, pitch + 7):
        if cand % 12 in pcs:
            d = abs(cand - pitch)
            if d < best_dist:
                best, best_dist = cand, d
    return best


# ---- 和弦 ------------------------------------------------------------------

CHORD_QUALITIES = {
    "maj": [0, 4, 7],
    "min": [0, 3, 7],
    "dim": [0, 3, 6],
    "aug": [0, 4, 8],
    "maj7": [0, 4, 7, 11],
    "min7": [0, 3, 7, 10],
    "dom7": [0, 4, 7, 10],
    "m7b5": [0, 3, 6, 10],
    "sus2": [0, 2, 7],
    "sus4": [0, 5, 7],
    "add9": [0, 4, 7, 14],
}


def chord_notes(root: str, quality: str = "maj", octave: int = 4) -> list[int]:
    if quality not in CHORD_QUALITIES:
        raise ValueError(f"未知和弦類型: {quality!r};可用: {', '.join(CHORD_QUALITIES)}")
    base = note_name_to_midi(f"{root}{octave}")
    return [base + iv for iv in CHORD_QUALITIES[quality]]


# ---- 羅馬數字級數 -> 和弦 ---------------------------------------------------

# 大調每一級的預設三和弦類型
_MAJOR_DEGREE_QUALITY = ["maj", "min", "min", "maj", "maj", "min", "dim"]
_MINOR_DEGREE_QUALITY = ["min", "dim", "maj", "min", "min", "maj", "maj"]
_ROMAN = {"I": 0, "II": 1, "III": 2, "IV": 3, "V": 4, "VI": 5, "VII": 6}


def progression_from_roman(
    key_root: str, romans: list[str], is_minor: bool = False, octave: int = 4
) -> list[dict]:
    """把 ['I','V','vi','IV'] 之類的級數轉成一串和弦(音高列表)。

    小寫視為小三和弦,大寫視為大三和弦;若不指定則用該調級數的預設類型。
    後綴 '7' 代表七和弦。
    """
    scale = SCALES["natural_minor" if is_minor else "major"]
    root_semi = NOTE_TO_SEMITONE[key_root.upper()]
    default_q = _MINOR_DEGREE_QUALITY if is_minor else _MAJOR_DEGREE_QUALITY
    out = []
    for token in romans:
        seventh = token.endswith("7")
        core = token[:-1] if seventh else token
        degree = _ROMAN[core.upper()]
        degree_root_semi = (root_semi + scale[degree]) % 12
        degree_root = SEMITONE_TO_NOTE[degree_root_semi]
        if core.isupper():
            quality = "maj"
        elif core.islower():
            quality = "min"
        else:
            quality = default_q[degree]
        if seventh:
            # 大寫級數 + 7 慣例上是屬七(dominant),小寫是小七,減三是半減七
            quality = {"maj": "dom7", "min": "min7", "dim": "m7b5"}.get(quality, "dom7")
        out.append(
            {
                "roman": token,
                "root": degree_root,
                "quality": quality,
                "pitches": chord_notes(degree_root, quality, octave),
            }
        )
    return out
