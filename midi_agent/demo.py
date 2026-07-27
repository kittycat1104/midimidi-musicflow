"""離線 demo —— 不需要任何 API key,直接用樂理工具生成 I–V–vi–IV。

    python -m midi_agent.demo

會在 ~/midimidi_out/ 產生 demo_I_V_vi_IV.mid。
展示「不靠 LLM」也能作曲:和弦來自羅馬級數,旋律是每小節在該和弦音上跑的動機。
這也是你之後接免費模型時的對照組。
"""

from __future__ import annotations

import os

from . import theory
from .midi_io import Composition, Note

KEY = "C"
SCALE = "major"
TEMPO = 96
ROMANS = ["I", "V", "vi", "IV"]  # 千古流行進行

# 每小節旋律動機:相對於「該小節和弦根音」的半音位移 + 拍點/時值。
# (位移, 起拍, 時值) —— 用和弦內音(0=根,4=三度,7=五度)加一點經過音。
MOTIF = [
    (7, 0.0, 0.5),   # 五度起
    (4, 0.5, 0.5),   # 三度
    (0, 1.0, 1.0),   # 落到根音
    (4, 2.0, 0.5),   # 三度
    (7, 2.5, 0.5),   # 五度
    (12, 3.0, 1.0),  # 高八度根音收尾
]


def build() -> Composition:
    comp = Composition(tempo_bpm=TEMPO, key_root=KEY, scale_type=SCALE)
    prog = theory.progression_from_roman(KEY, ROMANS, is_minor=False, octave=3)

    chords = comp.get_or_create_track("chords", program=48)  # String Ensemble
    bass = comp.get_or_create_track("bass", program=33)      # Electric Bass
    melody = comp.get_or_create_track("melody", program=0)   # Piano

    for bar, chord in enumerate(prog):
        bar_start = bar * 4.0
        root = chord["pitches"][0]  # 和弦根音(octave 3)

        # 和弦:整小節長音
        for p in chord["pitches"]:
            chords.notes.append(Note(pitch=p, start_beat=bar_start, duration_beats=4.0, velocity=64))

        # 貝斯:每小節根音兩下(1、3 拍),低八度
        for beat in (0.0, 2.0):
            bass.notes.append(Note(pitch=root - 12, start_beat=bar_start + beat, duration_beats=1.5, velocity=88))

        # 旋律:在和弦根音(拉高到 C5 附近)上跑動機,並吸附回調性
        mel_root = root + 24  # 高兩個八度,落在旋律音域
        for offset, beat, dur in MOTIF:
            pitch = theory.snap_to_scale(mel_root + offset, KEY, SCALE)
            melody.notes.append(
                Note(pitch=pitch, start_beat=bar_start + beat, duration_beats=dur, velocity=100)
            )

    return comp


def main() -> None:
    comp = build()
    out_dir = os.environ.get("MIDIMIDI_OUT", os.path.expanduser("~/midimidi_out"))
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "demo_I_V_vi_IV.mid")
    comp.save(path)

    prog = theory.progression_from_roman(KEY, ROMANS)
    chain = " - ".join("{}({}{})".format(c["roman"], c["root"], c["quality"]) for c in prog)
    print(f"進行:{chain}")
    print(f"速度:{TEMPO} BPM,{KEY} {SCALE},4 小節")
    print(f"音軌:melody / chords / bass,共 {sum(len(t.notes) for t in comp.tracks)} 個音符")
    print(f"已匯出:{path}")
    print("→ 把它拖進 GarageBand,或想即時聽就用 comp.play_live()(需 python-rtmidi + IAC)。")


if __name__ == "__main__":
    main()
