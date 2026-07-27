"""preview.latest_midi 測試(不需 swift / 音訊裝置,CI 可跑)。"""

import os
import time

from midi_agent.preview import latest_midi


def _touch(path, when=None):
    open(path, "wb").close()
    if when:
        os.utime(path, (when, when))


def test_latest_midi_picks_newest(tmp_path):
    a = tmp_path / "a.mid"
    b = tmp_path / "b.mid"
    _touch(str(a), when=time.time() - 100)
    _touch(str(b), when=time.time())
    assert latest_midi(str(tmp_path)) == str(b)


def test_latest_midi_ignores_non_mid(tmp_path):
    _touch(str(tmp_path / "x.wav"))
    _touch(str(tmp_path / "y.m4a"))
    assert latest_midi(str(tmp_path)) is None


def test_latest_midi_empty_dir(tmp_path):
    assert latest_midi(str(tmp_path)) is None


def test_swift_renderer_bundled():
    # 打包的 Swift 算圖器要跟著套件一起存在
    import midi_agent.preview as p
    assert os.path.exists(p._SWIFT_RENDERER)
    assert p._SWIFT_RENDERER.endswith("_render_midi.swift")
