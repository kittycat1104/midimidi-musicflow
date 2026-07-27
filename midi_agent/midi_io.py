"""MIDI 輸出 —— 匯出 .mid 檔,以及即時送到 GarageBand(透過 IAC 虛擬 MIDI)。"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import mido

TICKS_PER_BEAT = 480


@dataclass
class Note:
    pitch: int          # MIDI 音高 0-127
    start_beat: float   # 起始拍(0 = 第一拍)
    duration_beats: float
    velocity: int = 96  # 力度 0-127


@dataclass
class Track:
    name: str
    program: int = 0    # General MIDI 音色編號(0 = Acoustic Grand Piano)
    channel: int = 0
    notes: list[Note] = field(default_factory=list)


@dataclass
class Composition:
    """整首曲子的狀態:速度、拍號、所有音軌。Agent 的工具會直接修改它。"""

    tempo_bpm: float = 120.0
    key_root: str = "C"
    scale_type: str = "major"
    time_sig: tuple[int, int] = (4, 4)
    tracks: list[Track] = field(default_factory=list)

    def get_or_create_track(self, name: str, program: int = 0, channel: int = 0) -> Track:
        for t in self.tracks:
            if t.name == name:
                return t
        t = Track(name=name, program=program, channel=channel)
        self.tracks.append(t)
        return t

    # ---- 匯出 .mid ---------------------------------------------------------

    def to_midi_file(self) -> mido.MidiFile:
        mid = mido.MidiFile(ticks_per_beat=TICKS_PER_BEAT)

        # 第 0 軌放速度/拍號 meta
        meta = mido.MidiTrack()
        meta.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(self.tempo_bpm), time=0))
        meta.append(
            mido.MetaMessage(
                "time_signature",
                numerator=self.time_sig[0],
                denominator=self.time_sig[1],
                time=0,
            )
        )
        mid.tracks.append(meta)

        for tr in self.tracks:
            mtrack = mido.MidiTrack()
            mtrack.append(mido.MetaMessage("track_name", name=tr.name, time=0))
            mtrack.append(mido.Message("program_change", program=tr.program, channel=tr.channel, time=0))

            # 把每個音符拆成 note_on / note_off 兩個絕對時間事件,再排序轉成 delta
            events: list[tuple[int, mido.Message]] = []
            for n in tr.notes:
                on = int(round(n.start_beat * TICKS_PER_BEAT))
                off = int(round((n.start_beat + n.duration_beats) * TICKS_PER_BEAT))
                events.append((on, mido.Message("note_on", note=n.pitch, velocity=n.velocity, channel=tr.channel)))
                events.append((off, mido.Message("note_off", note=n.pitch, velocity=0, channel=tr.channel)))

            events.sort(key=lambda e: e[0])
            prev = 0
            for abs_tick, msg in events:
                msg.time = abs_tick - prev
                prev = abs_tick
                mtrack.append(msg)
            mid.tracks.append(mtrack)

        return mid

    def save(self, path: str) -> str:
        self.to_midi_file().save(path)
        return path

    # ---- 即時送 GarageBand -------------------------------------------------

    def play_live(self, port_name: str | None = None) -> str:
        """把所有音軌合併後即時彈給一個 MIDI 輸出埠(通常是 IAC Driver)。

        GarageBand 只要建一個軟體樂器軌,就會收到這些音符並可錄音/試聽。
        """
        port = _open_output(port_name)
        sec_per_beat = 60.0 / self.tempo_bpm

        # 合併所有音軌的 on/off 事件,依時間排序
        events: list[tuple[float, mido.Message]] = []
        for tr in self.tracks:
            for n in tr.notes:
                events.append((n.start_beat, mido.Message("note_on", note=n.pitch, velocity=n.velocity, channel=tr.channel)))
                events.append((n.start_beat + n.duration_beats, mido.Message("note_off", note=n.pitch, velocity=0, channel=tr.channel)))
            port.send(mido.Message("program_change", program=tr.program, channel=tr.channel))
        events.sort(key=lambda e: e[0])

        clock = 0.0
        try:
            for beat, msg in events:
                wait = (beat - clock) * sec_per_beat
                if wait > 0:
                    time.sleep(wait)
                    clock = beat
                port.send(msg)
        finally:
            # 收尾:關掉所有還在響的音,避免 hanging note
            for ch in range(16):
                port.send(mido.Message("control_change", control=123, value=0, channel=ch))
            port.close()
        return f"已即時送出 {len(events) // 2} 個音符到 {port.name!r}"


def list_output_ports() -> list[str]:
    return mido.get_output_names()


def _open_output(port_name: str | None):
    names = mido.get_output_names()
    if not names:
        raise RuntimeError(
            "找不到任何 MIDI 輸出埠。請到「Audio MIDI 設定 → MIDI Studio」"
            "雙擊 IAC Driver 並勾選「裝置線上」。"
        )
    if port_name is None:
        # 優先找 IAC
        for n in names:
            if "IAC" in n:
                return mido.open_output(n)
        return mido.open_output(names[0])
    for n in names:
        if port_name.lower() in n.lower():
            return mido.open_output(n)
    raise RuntimeError(f"找不到符合 {port_name!r} 的 MIDI 埠。可用: {names}")
