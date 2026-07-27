"""MIDI 匯出測試(用 mido 讀回驗證)。"""

import mido

from midi_agent.midi_io import Composition, Note, TICKS_PER_BEAT


def _build():
    c = Composition(tempo_bpm=90, key_root="C", scale_type="natural_minor")
    mel = c.get_or_create_track("melody", program=0)
    for i, p in enumerate([60, 63, 65, 67]):
        mel.notes.append(Note(pitch=p, start_beat=i * 0.5, duration_beats=0.5, velocity=90))
    ch = c.get_or_create_track("chords", program=48)
    for p in (60, 63, 67):
        ch.notes.append(Note(pitch=p, start_beat=0, duration_beats=2, velocity=70))
    return c


def test_get_or_create_track_is_idempotent():
    c = Composition()
    a = c.get_or_create_track("x")
    b = c.get_or_create_track("x")
    assert a is b
    assert len(c.tracks) == 1


def test_save_and_read_back(tmp_path):
    c = _build()
    path = c.save(str(tmp_path / "out.mid"))
    mid = mido.MidiFile(path)
    # 第 0 軌是 meta,加上 melody / chords = 3 軌
    assert len(mid.tracks) == 3
    assert mid.ticks_per_beat == TICKS_PER_BEAT
    note_ons = sum(1 for tr in mid.tracks for m in tr if m.type == "note_on" and m.velocity > 0)
    assert note_ons == 7  # 4 melody + 3 chord


def test_tempo_meta_written(tmp_path):
    c = _build()
    mid = mido.MidiFile(c.save(str(tmp_path / "t.mid")))
    tempos = [m.tempo for tr in mid.tracks for m in tr if m.type == "set_tempo"]
    assert tempos and abs(mido.tempo2bpm(tempos[0]) - 90) < 0.5


def test_note_timing_ticks(tmp_path):
    c = Composition(tempo_bpm=120)
    tr = c.get_or_create_track("m")
    tr.notes.append(Note(pitch=60, start_beat=1.0, duration_beats=1.0))
    mid = mido.MidiFile(c.save(str(tmp_path / "one.mid")))
    # 找到 melody 軌的第一個 note_on,它的絕對 tick 應為 1 拍 = TICKS_PER_BEAT
    for track in mid.tracks:
        abs_tick = 0
        for msg in track:
            abs_tick += msg.time
            if msg.type == "note_on" and msg.velocity > 0:
                assert abs_tick == TICKS_PER_BEAT
                return
    raise AssertionError("找不到 note_on")


def test_demo_builds(tmp_path, monkeypatch):
    monkeypatch.setenv("MIDIMIDI_OUT", str(tmp_path))
    from midi_agent import demo
    comp = demo.build()
    total = sum(len(t.notes) for t in comp.tracks)
    assert total == 44
    assert {t.name for t in comp.tracks} == {"melody", "chords", "bass"}
