# Loop

繁體中文 · [English](README.md) · [日本語](README.ja.md)

**[完整影片到跟讀管線：Step 1–12](WORKFLOW.zh-TW.md)**

**聽一句、跟一句、往下走，再刷一圈。**

Loop 是一個以 AI 輔助準備素材、在終端機練習的 repeat-after（聽完再跟讀）工具。它把自己有權使用的英文口語素材變成語意完整的一句一音檔，提供逐句播放、語速調整、字幕切換、續練和練習紀錄。

這是我正在使用並迭代的學習實驗，不是課程、不會評分發音，也不是已經證明能讓所有人流利的方案。目前切句和轉錄主要針對英文口語。

## 為什麼做這個工具？

我先前透過長期接觸、反覆聽日文走到能在生活中使用的階段，希望把相近的思路應用於英語。後來發現，即使能在熟悉影片中跟上大意與速度，一旦要求自己重複其中一句，還是常常聽不清楚每個字。英語的弱讀、連音、重音和節奏，不能只靠看單字拼寫解決。

手動拉播放進度、停止、重播、找字幕、記進度，讓真正練習的阻力太大。按照原字幕行切出的音檔還可能斷在子句中間、把不相關的句子黏在一起，或跨過長靜音。這些原本不必要的摩擦，才是想交給 AI 與工具解決的部分。

我的方法借用機器學習的比喻：大量熟悉輸入像預訓練，跟讀像是聽到聲音後練習輸出的橋樑，每刷完全部句子一次就像一個 epoch，學到的東西能否轉移，則要透過真實對話和新素材驗證。人腦並不是 LLM，這是一個思考框架，不是等同的生理機制。

- **先大量熟悉輸入**：選自己真的喜歡、理解難度適中的內容，持續接觸，先熟悉內容、節奏與語塊。
- **聽完再跟讀**：著重複現聽到的聲音、重音、節奏與語塊，而非只追求語速。初期可以看字，熟悉後再隱藏。
- **整圈優先於單句完美**：我目前每句固定練習三次，不管跟不跟得上都前進；難句留給下一圈。這是我借用二八法則、避免單句磨到耗盡動力的實務做法。
- **連續性比暴衝重要**：安排能持續的練習量，累了就回到較輕鬆的聽力輸入或休息。
- **量測行為，不假裝量測語言能力**：播放次數、語速、中斷及聽時長只能幫我找出疑似卡點，不能等同理解率、發音品質或真正口說能力。

目前我確實把工具用於自己的英語跟讀，並反覆改善切句。但整套學習路線仍在進行中，沒有完成長期對照實驗，也沒有證明熟悉素材的表現會完全轉移到陌生母語者的對話。固定三遍和整圈優先都是實務策略，不是科學定律。可參考 [Hamada（2009）跟讀與聽力](https://doi.org/10.11431/secondlanguage.8.0_27)、[Hamada（2016）跟讀適用對象與效果](https://eric.ed.gov/?id=EJ1084744)；這些研究不是對 Loop 的直接驗證。

## 流程與 AI 的角色

```text
自己的影音（可選：已校正英語 SRT）
 → Whisper 逐字時間戳
 → 規則式自動切句草稿
 → AI 檢查語意完整度
 → 字詞驗證、對齊、FFmpeg 切句
 → 終端機跟讀、log、下一圈
```

AI 主要用於**準備教材**：規則只會看標點和停頓，無法可靠判斷語意；AI 要檢查前後文、併回碎片、拆開多句、保留原話並標記不確定處。Whisper 的時間戳仍需以可靠字幕 cue 為錨點，最後抽聽確認。

完整推薦流程使用 AI agent，但播放器與統計腳本本身不需要 API，練習時可離線。也可以手動完成 AI 審查的部分。

## 安裝

推薦 macOS、Linux；或音訊環境已設定的 WSL（原生 Windows 的 curses 尚未測試）。建議 Python 3.10+。安裝 FFmpeg、ffprobe、ffplay，並確認可由 PATH 執行。

```bash
git clone https://github.com/aa8764114/loop.git
cd loop
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt

# macOS: brew install ffmpeg
# Ubuntu / Debian: sudo apt install ffmpeg
ffmpeg -version
ffprobe -version
ffplay -version
```

第一次使用 faster-whisper 可能需要下載 small 模型，CPU 轉錄可能耗時數分鐘。這一步使用本機模型，不需要雲端 AI 金鑰。

### AI agent：連接自己的帳號或 API Key

- **Claude Code**：[官方安裝及登入說明](https://code.claude.com/docs/en/quickstart)，在專案根目錄執行 `claude`，登入自己的帳號，或透過安全的環境變數設定自己的 `ANTHROPIC_API_KEY`。
- **OpenCode**：[官方 provider 說明](https://opencode.ai/docs/providers/)，在專案根目錄執行 `opencode`，輸入 `/connect` 連接自己的模型供應商及 API Key，使用 `/models` 選擇模型。
- 其他能讀寫專案與執行終端機指令的 AI agent 也可使用。確認要分享給供應商的素材有對應權限，並留意 API 費用。不要把金鑰放入程式、Git 或 prompt。

## 快速開始：一部影片，一句指令

安裝完成後，在專案根目錄啟動 Claude Code 或 OpenCode，直接說：

> 把「/path/to/my-video.mp4」製成 Loop 跟讀教材。依照 AGENTS.md 完整執行，讓我可以直接開始練習。

不用事先準備字幕。若有校正過的英文字幕則優先使用。AI 會替你依序執行（包含語意審查），一般步驟不需要逐項確認：

- `python loop.py prepare "/path/to/my-video.mp4" work/my-lesson`：抽音軌、本機 Whisper 逐字時間戳、英文字幕與斷句草稿。自動使用同名 `my-video.en.srt`，或以 `--srt` 指定；沒有字幕就由 Whisper 產生暫定版本。
- AI 檢查前後文、保留來源字詞，寫入 `work/my-lesson/sentences.md`。
- `python loop.py finish work/my-lesson`：核對字詞順序、切割 MP3、產生句子索引、英文字幕與逐字稿。AI 再整理單字片語、依需求製作同時間軸翻譯字幕，以及待確認事項。
- `python loop.py play work/my-lesson`：開始跟讀；練習後用 `python loop.py stats work/my-lesson` 看紀錄。

一條指令由 AI agent 負責串起整個流程；Python 入口本身不直接呼叫語言模型 API。AI 工具仍可能要求執行權限。沒有原字幕時，Whisper 文字和時間軸並非保證正確；AI 必須標記不確定處。每個教材使用新的工作目錄。

### 手動／進階流程

每個素材建立獨立工作資料夾，放入自己有權處理的 `speech.mp4` 與經核對的英文字幕 `speech.en.srt`。若原始字幕有錯，先用 Whisper 轉錄草稿、AI 與耳朵校對，得到忠於原話且時間可靠的 SRT。

```bash
mkdir -p work/lesson
# 將 speech.mp4、speech.en.srt 放入 work/lesson
ffmpeg -i work/lesson/speech.mp4 -vn -ac 1 work/lesson/audio.m4a
python tools/transcribe_words.py work/lesson/audio.m4a work/lesson/words.json
python tools/auto_split_sentences.py work/lesson/speech.mp4 work/lesson/speech.en.srt work/lesson/draft work/lesson/words.json --no-cut
```

接著在終端機開啟 AI agent，給它指示：

> 讀取 AGENTS.md 及 prompts/review_sentences.md。依據 work/lesson/speech.en.srt 與 work/lesson/words.json，審查 work/lesson/draft/index.md，輸出 work/lesson/sentences.md。只調整語意句界、大小寫、標點，保留實際說過的所有字及原本順序。不跨長靜音併句，標記不確定處，等待我確認後再切檔。

確認後執行：

```bash
python tools/validate_sentences.py work/lesson/speech.en.srt work/lesson/sentences.md
python tools/resegment.py work/lesson/sentences.md work/lesson/words.json work/lesson/speech.mp4 work/lesson/speech.en.srt work/lesson/clips
python tools/shadow_player.py work/lesson/clips work/lesson/logs
python tools/analyze_shadow_log.py work/lesson/logs/shadow_log.jsonl
```

句子清單格式是 `001 | 00:00.00 | Sentence text.`（中間時間欄可省略內容）。驗證腳本會核對字詞順序及數量，不代表語意或時間正確。抽聽幾句；重切新版素材時使用不同 clips、logs 目錄，避免句號對不上。

| 按鍵 | 功能 |
|---|---|
| 空白鍵 | 播放／暫停／續播，播完可重播 |
| ← / → | 上一句／下一句，最後一句往右算完成一圈 |
| ↑ / ↓ | 調整語速（0.50–1.00 倍） |
| t | 顯示／隱藏文字 |
| q | 離開並保存進度 |

播放紀錄存為 `shadow_log.jsonl`，目前位置存為 `shadow_state.json`。不錄使用者聲音，三遍由自己控制；次數包含重啟播放與語速切換，統計聽時長僅計有 complete/stop 事件的播放時間，不包含說話及全部待機時間。

### 選用：字幕重新對齊與翻譯

如果英文字幕的原文已校對、但時間軸不準，可重新對齊：

```bash
python tools/seg6.py work/lesson/speech.en.srt work/lesson/words.json work/lesson/popups.json
python -c "import json; [print(r['text']) for r in json.load(open('work/lesson/popups.json'))]" > work/lesson/en_lines.txt
python tools/make_srt.py work/lesson/popups.json work/lesson/en_lines.txt work/lesson/aligned.en.srt
```

請 AI 依每幕順序翻譯，每幕一行寫入 `work/lesson/zh_lines.txt`（也可改成日文或其他語言），再執行：

```bash
python tools/make_srt.py work/lesson/popups.json work/lesson/zh_lines.txt work/lesson/aligned.zh-TW.srt
```

兩份字幕共用同一時間軸。確認音字對應後，若新英文 SRT 較準，可拿來切跟讀素材。字幕框的長度和語意句界並不相同。`split_sentences.py` 也可做快速按字幕切句，但品質較不穩定。

## 檔案與開源

- `loop.py`：教材準備、完成、播放及統計的統一入口。
- `tools/`：轉錄、對齊、草稿、自動驗證、切檔、播放器、統計。
- `AGENTS.md`、`prompts/`：給終端機 AI 的工作指示。
- `tests/`：使用合成時間軸與音訊的測試；執行 `python tests/smoke_test.py`，不呼叫 API。不涵蓋完整 Whisper 模型推論、真人語音切句品質及互動音訊播放。
- `work/`：自己的素材、音檔及練習紀錄，Git 預設忽略。

歡迎透過 Issues、Pull Requests 改良語意切句驗證、跨平台播放、資料集管理與客觀學習成效量測。回報問題時提供環境、重現方式與預期結果，不要上傳無權散布的教材、金鑰或私密練習紀錄。

本專案程式與文件採 [MIT 授權](LICENSE)。各依賴套件適用其原授權。本專案不包含任何第三方影片、音檔、字幕、逐字稿及個人日誌，也不授予那些內容的使用權。請使用自己擁有或獲准處理的素材。軟體按現況提供，學習成效不保證。
