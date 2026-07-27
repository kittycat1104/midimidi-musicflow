// 用 macOS 內建 GM 音色即時播放 .mid,同時擷取成音檔(邊放邊錄)。
// 會從預設輸出裝置發聲。由 preview.py 呼叫。
// 用法: swift _render_midi.swift <in.mid> <out.wav>
import AVFoundation
import Foundation

let args = CommandLine.arguments
guard args.count >= 3 else {
    FileHandle.standardError.write("usage: render <in.mid> <out.wav>\n".data(using: .utf8)!); exit(1)
}
let midiURL = URL(fileURLWithPath: args[1])
let outURL = URL(fileURLWithPath: args[2])
let bankURL = URL(fileURLWithPath: "/System/Library/Components/CoreAudio.component/Contents/Resources/gs_instruments.dls")

let engine = AVAudioEngine()
let sampler = AVAudioUnitSampler()
engine.attach(sampler)
let fmt = AVAudioFormat(standardFormatWithSampleRate: 44100, channels: 2)!
engine.connect(sampler, to: engine.mainMixerNode, format: fmt)

do { try sampler.loadSoundBankInstrument(at: bankURL, program: 0, bankMSB: 0x79, bankLSB: 0x00) }
catch { FileHandle.standardError.write("load bank failed: \(error)\n".data(using: .utf8)!); exit(2) }

let sequencer = AVAudioSequencer(audioEngine: engine)
do { try sequencer.load(from: midiURL, options: []) }
catch { FileHandle.standardError.write("load midi failed: \(error)\n".data(using: .utf8)!); exit(3) }
for t in sequencer.tracks { t.destinationAudioUnit = sampler }

let tapFormat = engine.mainMixerNode.outputFormat(forBus: 0)
var outFile: AVAudioFile?
do { outFile = try AVAudioFile(forWriting: outURL, settings: tapFormat.settings) }
catch { FileHandle.standardError.write("open out failed: \(error)\n".data(using: .utf8)!); exit(5) }

engine.mainMixerNode.installTap(onBus: 0, bufferSize: 4096, format: tapFormat) { buf, _ in
    try? outFile?.write(from: buf)
}

do {
    try engine.start()
    sequencer.prepareToPlay()
    try sequencer.start()
} catch { FileHandle.standardError.write("start failed: \(error)\n".data(using: .utf8)!); exit(4) }

let dur = (sequencer.tracks.map { $0.lengthInSeconds }.max() ?? 4.0) + 3.0  // 尾巴留 3 秒收殘響
Thread.sleep(forTimeInterval: dur)

engine.mainMixerNode.removeTap(onBus: 0)  // removeTap 後保證不再有 tap 回呼
sequencer.stop()
engine.stop()
outFile = nil            // 釋放 → 觸發 deinit,寫回正確的 WAV 檔頭長度
Thread.sleep(forTimeInterval: 0.3)
print("ok \(String(format: "%.1f", dur))s -> \(outURL.path)")
