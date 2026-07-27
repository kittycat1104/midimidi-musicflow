"""工具 dispatch 測試(不需任何 LLM / 網路)。"""

import json

import pytest

from midi_agent import tools


@pytest.fixture(autouse=True)
def fresh():
    tools.reset_composition()
    yield


def test_set_project_updates_state():
    tools.dispatch("set_project", {"tempo_bpm": 90, "key_root": "A", "scale_type": "natural_minor"})
    assert tools.COMPOSITION.tempo_bpm == 90
    assert tools.COMPOSITION.key_root == "A"
    assert tools.COMPOSITION.scale_type == "natural_minor"


def test_add_notes_creates_track():
    tools.dispatch("add_notes", {"track_name": "melody",
                                 "notes": [{"pitch": 60, "start_beat": 0, "duration_beats": 1}]})
    tr = tools.COMPOSITION.tracks[0]
    assert tr.name == "melody"
    assert tr.notes[0].pitch == 60
    assert tr.notes[0].velocity == 96  # 預設力度


def test_add_notes_snap_forces_in_scale():
    tools.dispatch("set_project", {"tempo_bpm": 100, "key_root": "C", "scale_type": "major"})
    tools.dispatch("add_notes", {"track_name": "m", "snap": True,
                                 "notes": [{"pitch": 61, "start_beat": 0, "duration_beats": 1}]})
    pitch = tools.COMPOSITION.tracks[0].notes[0].pitch
    assert pitch % 12 in {0, 2, 4, 5, 7, 9, 11}  # C 大調音級


def test_suggest_chord_progression_returns_pitches():
    out = json.loads(tools.dispatch("suggest_chord_progression",
                                    {"key_root": "C", "romans": ["I", "V", "vi", "IV"]}))
    assert [c["root"] for c in out] == ["C", "G", "A", "F"]
    assert out[0]["pitches"] == [48, 52, 55]


def test_clear_track():
    tools.dispatch("add_notes", {"track_name": "m",
                                 "notes": [{"pitch": 60, "start_beat": 0, "duration_beats": 1}]})
    tools.dispatch("clear_track", {"track_name": "m"})
    assert tools.COMPOSITION.tracks[0].notes == []


def test_describe_composition_shape():
    tools.dispatch("add_notes", {"track_name": "m",
                                 "notes": [{"pitch": 72, "start_beat": 0, "duration_beats": 2}]})
    info = json.loads(tools.dispatch("describe_composition", {}))
    assert info["tracks"][0]["note_count"] == 1
    assert info["tracks"][0]["length_beats"] == 2


def test_export_midi_writes_file(tmp_path, monkeypatch):
    monkeypatch.setattr(tools, "OUT_DIR", str(tmp_path))
    tools.dispatch("add_notes", {"track_name": "m",
                                 "notes": [{"pitch": 60, "start_beat": 0, "duration_beats": 1}]})
    msg = tools.dispatch("export_midi", {"filename": "x.mid"})
    assert (tmp_path / "x.mid").exists()
    assert "x.mid" in msg


def test_dispatch_unknown_tool():
    assert "未知工具" in tools.dispatch("nope", {})


def test_dispatch_wraps_errors():
    # scale_type 不存在 → 工具內部丟 ValueError,dispatch 應包成錯誤字串回傳
    out = tools.dispatch("get_scale_notes", {"root": "C", "scale_type": "bogus"})
    assert out.startswith("錯誤")


def test_every_tool_has_schema_and_fn():
    for spec in tools.TOOLS:
        assert spec["name"] and callable(spec["fn"])
        assert spec["input_schema"]["type"] == "object"
