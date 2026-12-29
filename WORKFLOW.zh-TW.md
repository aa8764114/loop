# Loop 教材製作管線：從影片到跟讀練習

[English](WORKFLOW.md) · 繁體中文 · [日本語](WORKFLOW.ja.md) · [README](README.zh-TW.md)

本文件是完整的操作順序，供人閱讀及終端機 AI agent 執行。原則是文字、時間與語意分開處理，最後才切音檔；一般步驟由 AI 一次完成，不需要使用者逐項操作。

```mermaid
flowchart TD
  A[1. 本機影片] --> B[2. 抽取音軌]
  B --> C[3. Whisper 逐字時間戳]
  C --> D[4. 英文原文與字幕]
  D --> E[5. 字幕時間軸與翻譯]
  D --> F[6. 自動斷句草稿]
  F --> G[7. AI 語意審查]
  G --> H[8. 字詞驗證]
  H --> I[9. 語意對齊與 MP3 切割]
  E --> J[10. 逐字稿、單字表與品質檢查]
  I --> J
  J --> K[11. 開始跟讀]
  K --> L[12. 分析紀錄與下一圈]
```

## Step 1 — 接收影片與準備環境
- 輸入：使用者有權處理的本機英文口語影片，例如 `/path/to/video.mp4`。校正過的英文 SRT 可選；不是必要條件。
- Python 3.10+、faster-whisper、FFmpeg（ffprobe、ffplay）及已設定的 Claude Code 或 OpenCode。
- 一部影片一個獨立的 `work/<lesson>`，避免讀到其他影片的快取或覆寫練習紀錄。
- 給 AI 一句指令：「把這部影片做成 Loop 跟讀教材，完整執行 WORKFLOW.md。」
- 以下 Step 2、3、4 的初始字幕與 Step 6 草稿由入口指令一次完成：
  `python loop.py prepare "/path/to/video.mp4" work/lesson`。有已校正字幕時加 `--srt "/path/to/video.en.srt"`。

## Step 2 — 抽取音軌
- 工具：FFmpeg；輸出 `audio.m4a`，單聲道音訊。
- 個別指令（除錯用）：`ffmpeg -i video.mp4 -vn -ac 1 work/lesson/audio.m4a`。
- 目的：把影音與語音辨識分開，無需重複處理影片。

## Step 3 — Whisper 逐字時間戳
- 工具：`tools/transcribe_words.py`；faster-whisper small、CPU int8、英文、word_timestamps。
- 輸入音軌，輸出 `words.json`：每一個辨識詞含 `start`、`end`、`text`。
- 個別指令：`python tools/transcribe_words.py work/lesson/audio.m4a work/lesson/words.json`。
- CPU 處理較長影片需等待數分鐘或更久，首次可能下載模型；不要因 agent 的短 timeout 重複啟動。

## Step 4 — 確立英文原文
- 已核對的英文 SRT 優先使用；prepare 會自動偵測同名 `video.en.srt`，或接受 `--srt`。
- 若只有影片，prepare 從 Whisper 的逐字資料建立暫定 `source.en.srt`。AI 檢查拼寫、標點與明顯辨識問題；不憑空改寫原話。不確定的人名、專有詞或聽不清楚的句子記在 `review_notes.md`，不假裝完全正確。
- 保留原始 `words.json`，作為語音時間來源；字幕文字為後續詞序驗證依據。
- 如果改動來源 SRT，重新產出 Step 6 草稿到新資料夾。

## Step 5 — 字幕時間軸與翻譯（按需要）
原字幕時間準確時可直接使用；若時間不準，才使用 `seg6.py` 重新對齊：
1. `python tools/seg6.py work/lesson/source.en.srt work/lesson/words.json work/lesson/popups.json`
2. 抽出 popups 的 text 欄，每幕一行存為 `en_lines.txt`；可用 README 的 Python 指令。
3. `python tools/make_srt.py work/lesson/popups.json work/lesson/en_lines.txt work/lesson/aligned.en.srt`。
4. AI 如需翻譯，逐幕對應寫入 `zh_lines.txt`，再用同一份 popups 生成 `aligned.zh-TW.srt`（其他語言同理）。
原則：同一時間軸，不跳幕、不併幕；重新對齊採逐字匹配與內插、標點／停頓／連接詞混合評分。目標每幕約 4.3 秒。這是可讀的**字幕幕**，不是跟讀的**語意句**。先抽查時間可靠性，再決定是否用 aligned.en.srt 取代工作用 source.en.srt；保留原檔。

## Step 6 — 規則式自動斷句草稿
- 工具：`auto_split_sentences.py --no-cut`。輸入 audio.m4a、source.en.srt、words.json，輸出 `draft/index.md`，不切 MP3。
- 個別指令：`python tools/auto_split_sentences.py work/lesson/audio.m4a work/lesson/source.en.srt work/lesson/draft work/lesson/words.json --no-cut`。
- 以校正文字為準，Whisper 提供時間及停頓提示；句尾標點或符合停頓條件時切分，約 9 秒為軟上限。規則不能保證語意完整。

## Step 7 — AI 語意斷句審查（核心）
- 讀取 `prompts/review_sentences.md`、草稿、來源字幕及逐字時間。
- 拆開黏在一起的多句；合併被切斷的子句、片段；短但完整的句子保留。不要跨約 3 秒以上靜音或不同發話輪次任意合併。
- 保留全部來源字詞、重複詞及原順序，只調整句界、大小寫與標點。不得自行翻譯或改寫英文原話。
- 輸出 `sentences.md`，格式 `001 | 00:00.00 | Sentence text.`，時間欄可以留空。
- 規則與 AI 的分工是本專案核心：用 AI 判斷語意，用確定性程式做切割。

## Step 8 — 驗證字詞
- `python tools/validate_sentences.py work/lesson/source.en.srt work/lesson/sentences.md`
- 核對編號連續、非空及字詞順序、數量一致；不通過先修正，不切音檔。
- 不代表語音時間或語意已正確。Step 8–9 由 `python loop.py finish work/lesson` 串起。

## Step 9 — 語意對齊與 FFmpeg 切割
- `resegment.py` 以 reviewed sentences 對齊 Whisper 逐字時間，並使用 SRT cue 當錨點，避免跨靜音漂移。
- 切點約為句首前 0.15 秒、句尾後 0.45 秒（靠近下一句時受限制）。
- 輸出 `clips/001.mp3`、`002.mp3`……及 `clips/index.md`。一句一音檔；重切用新的資料夾，不能沿用舊句號的練習紀錄。
- 個別指令：`python tools/resegment.py work/lesson/sentences.md work/lesson/words.json work/lesson/audio.m4a work/lesson/source.en.srt work/lesson/clips`。

## Step 10 — 生成學習資料及品質檢查
- finish 自動輸出 `study.en.srt` 與 `transcript.md`。AI 另外依原文、句號整理 `vocab.md`（核心單字、片語、意思），如需要逐幕翻譯成使用者語言、保留字幕時間軸。
- 驗證 MP3 數量與 index 行數一致、檔案非空、字幕／翻譯 cue 數量與順序一致。抽聽句首句尾與長停頓；無法試聽則明確記在 `review_notes.md`。
- 最終交付教材路徑、句數、待確認事項及啟動指令。一般步驟由 agent 完成，不需人手操作；缺依賴、無可用語音、重大不確定性或權限確認例外。

## Step 11 — 開始跟讀
`python loop.py play work/lesson`
- 空白鍵播放／停止，左右鍵換句，上下鍵調速，t 切換文字，q 儲存進度離開。
- 目前採每句三遍就換，難句留到下一圈。播放不需要 AI API。
- 寫入 `logs/shadow_log.jsonl`、`logs/shadow_state.json`，下次可以續練。

## Step 12 — 分析與下一圈
`python loop.py stats work/lesson`
- 比較各圈聽時長、重播次數及中斷率；是練習行為指標，不等於語言能力測驗。
- 回到完整一輪，再逐步改善；以新素材和真實對話驗證學習轉移。

## 檔案及測試
所有素材、字幕、逐字稿、音檔、練習紀錄都留在 Git 忽略的 work/。不公開第三方素材或秘密金鑰。使用 `python tests/smoke_test.py` 驗證合成素材；實際 Whisper 模型、真實影片的切句品質、AI agent 端到端與互動播放未完成全面測試。
