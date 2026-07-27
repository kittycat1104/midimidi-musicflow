"""樂理模組測試。"""

import pytest

from midi_agent import theory as t


def test_note_name_roundtrip():
    assert t.note_name_to_midi("C4") == 60
    assert t.note_name_to_midi("A4") == 69
    assert t.note_name_to_midi("C-1") == 0
    assert t.midi_to_note_name(60) == "C4"
    assert t.midi_to_note_name(69) == "A4"


def test_enharmonic_and_octaves():
    assert t.note_name_to_midi("F#3") == 54
    assert t.note_name_to_midi("Gb3") == 54  # 等音
    assert t.note_name_to_midi("Bb5") == 82


def test_scale_pitch_classes_major():
    assert t.scale_pitch_classes("C", "major") == [0, 2, 4, 5, 7, 9, 11]


def test_scale_notes_in_range_all_in_scale():
    notes = t.scale_notes("C", "major", "C4", "C5")
    assert notes[0] == 60 and notes[-1] == 72
    pcs = set(t.scale_pitch_classes("C", "major"))
    assert all(p % 12 in pcs for p in notes)


def test_snap_to_scale_moves_out_of_scale_note():
    # C 大調沒有 C#(61),應被吸附到最近的調內音
    snapped = t.snap_to_scale(61, "C", "major")
    assert snapped % 12 in set(t.scale_pitch_classes("C", "major"))
    assert abs(snapped - 61) <= 1


def test_snap_keeps_in_scale_note():
    assert t.snap_to_scale(64, "C", "major") == 64  # E 本來就在調內


def test_chord_notes():
    assert t.chord_notes("C", "maj", 4) == [60, 64, 67]
    assert t.chord_notes("A", "min7", 3) == [57, 60, 64, 67]


def test_progression_major_default_qualities():
    prog = t.progression_from_roman("C", ["I", "V", "vi", "IV"])
    got = [(c["roman"], c["root"], c["quality"]) for c in prog]
    assert got == [("I", "C", "maj"), ("V", "G", "maj"),
                   ("vi", "A", "min"), ("IV", "F", "maj")]


def test_progression_seventh_uppercase_is_dominant():
    prog = t.progression_from_roman("A", ["V7"], is_minor=True)
    assert prog[0]["quality"] == "dom7"  # 大寫級數 + 7 = 屬七
    assert prog[0]["root"] == "E"


def test_invalid_inputs_raise():
    with pytest.raises(ValueError):
        t.scale_pitch_classes("C", "does_not_exist")
    with pytest.raises(ValueError):
        t.chord_notes("C", "nope")
    with pytest.raises(ValueError):
        t.note_name_to_midi("H4")
