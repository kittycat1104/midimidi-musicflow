# midimidi-musicflow

以 **LLM 為核心引擎**的 MIDI 旋律生成 agent,**模型後端可切換**(付費 Claude 或免費模型),可搭配 **GarageBand**。你用自然語言描述音樂,LLM 當「指揮」——決定調性、和弦、情緒、結構,自己生成旋律音符,再由樂理工具約束不走音,最後匯出 `.mid` 或即時彈給 GarageBand。

```
使用者意圖 ──▶ LLM (tool use 迴圈) ──▶ 工具 ──▶ output.mid ──拖進──▶ GarageBand
「lo-fi 8 小節 C 小調」   ↑ 後端可切換        set_project / suggest_chord_progression
                     claude / ollama / …    add_notes(自己作曲) / export_midi
```

## 快速開始

### 0. 離線 demo(不用任何 API key,先確認能出聲)
```bash
pip install mido
python -m midi_agent.demo
```
會在 `~/midimidi_out/demo_I_V_vi_IV.mid` 產生一段 I–V–vi–IV(C 大調、4 小節、melody+chords+bass),拖進 GarageBand 就能聽。這段不靠 LLM,純樂理生成,是你接模型後的對照組。

### 1. 用 agent 作曲
```bash
pip install -r requirements.txt
python -m midi_agent.cli --list-models          # 看有哪些後端
python -m midi_agent.cli --backend ollama "寫一段 lo-fi 8 小節,C 小調,鋼琴加貝斯"
```

## 切換模型(含免費選項)

用 `--backend` 或環境變數 `MIDIMIDI_BACKEND` 切換。定義在 [`providers.py`](midi_agent/providers.py) 的 `PRESETS`,加新模型只要加一行。

| 後端 | 模型 | 費用 | 說明 |
|------|------|------|------|
| `claude` | claude-opus-5 | 付費 | tool use 最穩,品質最佳 |
| **`ollama`** | qwen2.5:7b | **完全免費** | **本機跑、免註冊、無限用(推薦)** |
| `ollama-14b` | qwen2.5:14b | 免費 | 更聰明,建議 16GB+ RAM |
| `ollama-llama` | llama3.1:8b | 免費 | Llama 3.1 替代 |
| `gemini` | gemini-2.0-flash | 免費額度 | 需申請免費 key,工具呼叫佳 |
| `groq` | llama-3.3-70b-versatile | 免費額度 | 需申請免費 key,速度快 |
| `grok` | grok-3-mini | 付費 | xAI 的 Grok,與 `groq` 拼法易混 |

### 推薦的免費做法:Ollama(本機、完全免費)
Mac(尤其 M 系列)跑 7B 模型很順,而且離線、無用量限制、免信用卡。

```bash
brew install ollama          # 或到 ollama.com 下載
ollama pull qwen2.5:7b       # 這顆對 tool calling 支援好
pip install openai mido python-rtmidi
python -m midi_agent.cli --backend ollama "寫一段輕快的 house,A 小調,4 小節"
```
> 選 **Qwen2.5** 是因為它的 function/tool calling 比同級模型穩,agent 才叫得動工具。RAM 夠就上 `ollama-14b` 品質更好。

### 雲端免費額度替代
```bash
# Google Gemini(到 aistudio.google.com 拿免費 key)
export GEMINI_API_KEY=...
python -m midi_agent.cli --backend gemini "..."

# Groq(到 console.groq.com 拿免費 key,超快)
export GROQ_API_KEY=...
python -m midi_agent.cli --backend groq "..."
```

> ⚠️ **`groq` vs `grok` 別搞混**:`groq` 是 Groq 這家推論服務(**有免費額度**,跑 Llama);`grok` 是 xAI 的模型(**付費**)。要免費用 `groq`。

### 先自檢再作曲
換新後端(尤其免費/本機)先跑連線自檢,確認模型會叫工具:
```bash
python -m midi_agent.selfcheck --backend groq
python -m midi_agent.selfcheck --backend ollama
```
只要看到 `✅ 通過` 就代表連得上且 tool calling 正常;失敗會給對應提示(沒設 key、Ollama 沒開等)。

### 金鑰放哪裡?
金鑰**不是放在某個資料夾裡的原始碼**,有兩個位置:

- **本機作曲** → 專案根目錄的 `.env`(從 `.env.example` 複製)。已被 `.gitignore`,不會進版本庫。CLI 與 selfcheck 啟動時會自動讀取。
  ```bash
  cp .env.example .env      # 然後編輯 .env 填入 GROQ_API_KEY=...
  ```
  或直接用 shell 環境變數(優先於 .env):`export GROQ_API_KEY=...`(可寫進 `~/.zshrc`)。
- **GitHub Actions** → 跑 pytest 的 CI **不需要金鑰**(測試全離線)。若之後要讓 CI 跑需要金鑰的東西,才把它放到 **Repo → Settings → Secrets and variables → Actions → New repository secret**,在 workflow 用 `${{ secrets.GROQ_API_KEY }}` 取用。**永遠不要把金鑰 commit 進檔案。**

## 測試 / CI
```bash
pip install pytest mido
python -m pytest        # 25 個測試:樂理 / MIDI 匯出 / 工具 dispatch,全部離線
```
`.github/workflows/tests.yml` 會在每次 push / PR 於 Python 3.9 / 3.11 / 3.12 自動跑 pytest(只裝 `mido` + `pytest`,不碰金鑰)。

> **品質提醒**:免費/本機模型的 tool calling 沒有 Claude 穩,偶爾會漏叫工具或參數格式跑掉。agent 已把工具錯誤回饋給模型讓它自我修正,但若卡住,換 `ollama-14b` 或雲端免費額度通常會好很多。

## 試聽(不用 GarageBand,macOS 內建合成器)
生成完想馬上聽?用 `preview` —— 它用 macOS 內建 GM 音色即時播放並存成 `.m4a`,免安裝、免下載:
```bash
python -m midi_agent.preview                 # 播輸出目錄裡最新的 .mid
python -m midi_agent.preview ~/midimidi_out/lofi.mid
python -m midi_agent.cli --backend groq --play "寫一段 lo-fi 8 小節 C 小調"  # 產生後直接試聽
```
> 需 macOS + Xcode Command Line Tools(`swift`,`xcode-select --install`)。所有音軌會用同一種鋼琴音色播出,僅供確認旋律;要音色分離/加鼓再進 GarageBand。

## 融合 GarageBand —— 兩條路

**① 匯出 `.mid`(最穩)** — agent 呼叫 `export_midi`,把檔案拖進 GarageBand 音軌即可編輯、換音色、加鼓。

**② IAC 虛擬 MIDI 即時試聽:**
1. 開 **Audio MIDI 設定** → 視窗 → 顯示 MIDI 工作室 → 雙擊 **IAC Driver** → 勾「**裝置線上**」。
2. GarageBand 新增一軌**軟體樂器**(自動接收 IAC 的 MIDI)。
3. 需求裡加「即時試聽」,agent 就會呼叫 `play_to_garageband`(需 `python-rtmidi`)。

> GarageBand 沒有讓外掛「生成音符」的 API(那是 Logic Pro 的 Scripter 才有),所以①/②是最實際的整合方式。

## 專案結構

| 檔案 | 職責 |
|------|------|
| `midi_agent/agent.py` | 與後端無關的 tool-use 迴圈 + system prompt |
| `midi_agent/providers.py` | **模型後端抽象**:Claude / OpenAI 相容(Ollama/Gemini/Groq),`PRESETS` |
| `midi_agent/tools.py` | 工具集(純函式 + JSON schema + dispatch),不綁廠商 |
| `midi_agent/theory.py` | 純 Python 樂理:音階、和弦、羅馬級數、調性吸附 |
| `midi_agent/midi_io.py` | `Composition` 狀態、`.mid` 匯出、IAC 即時播放 |
| `midi_agent/demo.py` | 離線 I–V–vi–IV demo(不用 API) |
| `midi_agent/selfcheck.py` | 後端連線自檢(確認模型會叫工具) |
| `midi_agent/preview.py` + `_render_midi.swift` | 試聽:macOS 內建合成器播 .mid → .m4a |
| `midi_agent/cli.py` | 命令列進入點 |
| `tests/` | pytest:樂理 / MIDI / dispatch / .env / preview,全離線 |

## 生成引擎的設計(LLM 為主)
LLM 直接決定每個音符(音高/起始拍/時值/力度),透過 `add_notes` 寫入;律動穩定性靠樂理工具兜底——`suggest_chord_progression` 給調內和弦、`get_scale_notes` 給可用音、`add_notes(snap=True)` 把走音吸附回調性。因為工具與模型解耦(純 JSON schema),換模型不用改工具。想更「像人」的旋律,可在 `tools.py` 再加一個呼叫 [Magenta](https://github.com/magenta/magenta) 的工具讓 LLM 調用。
