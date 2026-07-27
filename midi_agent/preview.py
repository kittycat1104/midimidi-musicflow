"""試聽 —— 用 macOS 內建 GM 合成器即時播放 .mid,同時存成 .m4a。

    python -m midi_agent.preview [檔案.mid]

沒給檔名就播輸出目錄(MIDIMIDI_OUT,預設 ~/midimidi_out)裡最新的 .mid。
macOS 專用:用系統內建音色庫(gs_instruments.dls)+ swift,不需 GarageBand、不需下載。
所有音軌會用同一種鋼琴音色播出(僅供確認旋律);要分離音色/加鼓再進 GarageBand。
"""

from __future__ import annotations

import argparse
import glob
import os
import platform
import shutil
import subprocess
import sys

from .tools import OUT_DIR

_SWIFT_RENDERER = os.path.join(os.path.dirname(__file__), "_render_midi.swift")
_DLS = "/System/Library/Components/CoreAudio.component/Contents/Resources/gs_instruments.dls"


def latest_midi(directory: str | None = None) -> str | None:
    """回傳目錄裡最新修改的 .mid;沒有則 None。"""
    directory = directory or OUT_DIR
    files = glob.glob(os.path.join(directory, "*.mid"))
    return max(files, key=os.path.getmtime) if files else None


def preview(midi_path: str | None = None, *, to_m4a: bool = True) -> str:
    """播放並算成音檔,回傳產生的音檔路徑。"""
    if platform.system() != "Darwin":
        raise RuntimeError("preview 只支援 macOS(使用系統內建 GM 合成器)。")
    if shutil.which("swift") is None:
        raise RuntimeError("找不到 swift。請安裝 Xcode Command Line Tools:xcode-select --install")
    if not os.path.exists(_DLS):
        raise RuntimeError(f"找不到系統內建音色庫:{_DLS}")

    midi_path = midi_path or latest_midi()
    if not midi_path or not os.path.exists(midi_path):
        raise FileNotFoundError(f"找不到要試聽的 .mid(請給檔名,或先產生到 {OUT_DIR})。")

    wav = os.path.splitext(midi_path)[0] + ".preview.wav"
    print(f"♪ 播放並算圖:{os.path.basename(midi_path)}(約需該曲長度,會從喇叭發聲)")
    r = subprocess.run(["swift", _SWIFT_RENDERER, midi_path, wav],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"算圖失敗:{(r.stderr or '').strip() or '未知錯誤'}")

    out = wav
    if to_m4a and shutil.which("afconvert"):
        m4a = os.path.splitext(midi_path)[0] + ".m4a"
        c = subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "160000", wav, m4a],
                           capture_output=True, text=True)
        if c.returncode == 0:
            os.remove(wav)  # wav 較大,轉完就刪
            out = m4a
        else:
            print(f"(轉 m4a 失敗,保留 wav:{(c.stderr or '').strip()})", file=sys.stderr)
    print(f"✅ 已存試聽音檔:{out}")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="試聽 .mid(macOS 內建合成器)")
    parser.add_argument("midi", nargs="?", help="要試聽的 .mid;省略則用輸出目錄最新的")
    parser.add_argument("--keep-wav", action="store_true", help="保留 wav,不轉成 m4a")
    args = parser.parse_args(argv)
    try:
        preview(args.midi, to_m4a=not args.keep_wav)
    except Exception as e:  # noqa: BLE001
        print(f"錯誤:{e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
