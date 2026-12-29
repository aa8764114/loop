# Loop — 動画からリピート練習までの全工程

[English](WORKFLOW.md) · [繁體中文](WORKFLOW.zh-TW.md) · 日本語 · [README](README.ja.md)

この文書は、人間とターミナル AI エージェントのための実行手順です。元の単語、時刻、意味上の文境界を分けて処理し、最後に音声を分割します。

```mermaid
flowchart TD
 A[1. 動画] --> B[2. 音声抽出]
 B --> C[3. Whisper 単語時刻]
 C --> D[4. 英語字幕]
 D --> E[5. 字幕時刻修正と翻訳]
 D --> F[6. 自動文分割案]
 F --> G[7. AI 意味境界の確認]
 G --> H[8. 単語順検証]
 H --> I[9. MP3 分割]
 E --> J[10. 教材と品質確認]
 I --> J
 J --> K[11. リピート練習]
 K --> L[12. 分析と次の周回]
```

## Step 1 — 入力と環境

使用許可のあるローカル英語動画、Python 3.10+、faster-whisper、FFmpeg（ffprobe、ffplay を含む）、設定済みの Claude Code または OpenCode を用意します。教材ごとに新しい `work/<lesson>` を使います。AI に「この動画を Loop 教材にし、WORKFLOW.md の全工程を実行して」と指示します。

`python loop.py prepare "/path/to/video.mp4" work/lesson` で Step 2–4 と Step 6 の下書きをまとめて生成します。確認済み字幕があれば `--srt "/path/to/video.en.srt"` を指定できます。

## Step 2 — 音声抽出
FFmpeg で動画からモノラルの `audio.m4a` を抽出します。

## Step 3 — Whisper 単語タイムスタンプ
`transcribe_words.py` は faster-whisper small、CPU int8、英語の単語タイムスタンプから `words.json`（start/end/text）を生成します。長い音声は時間がかかるため、処理を途中で再起動しないでください。

## Step 4 — 英語原文の確認
確認済み字幕を優先。字幕がない場合は Whisper の単語から暫定 `source.en.srt` を生成します。AI は明らかな誤りを確認し、根拠のない修正をせず、不確かな箇所を記録します。元の words.json を保存します。原文修正後は下書きを再生成します。

## Step 5 — 字幕の時刻修正・翻訳（必要時）
時刻が信頼できる場合は省略します。必要な場合は `seg6.py` で `popups.json` を生成し、`make_srt.py` で英文字幕を生成します。翻訳は一幕一行・同じ時刻で作成します。字幕表示は約 4.3 秒を目標にし、意味上の練習単位とは区別します。詳細コマンドは [英語版](WORKFLOW.md) または [README](README.ja.md) を参照してください。

## Step 6 — 自動文分割の下書き
`auto_split_sentences.py --no-cut` により `draft/index.md` を生成します。句読点、ポーズ、約9秒の目安を使います。この段階では MP3 は作成せず、意味の完全性も保証されません。

## Step 7 — AI による意味境界確認（中核）
[レビュー指示](prompts/review_sentences.md) に従い、断片を結合し、不自然に結合された文を分割します。短くても完結した発話は保存し、長い無音（約3秒以上）や無関係な話者をまたいで結合しません。元の単語と順序を維持し、`sentences.md` に連番で保存します。形式：`001 | 00:00.00 | Sentence text.`。

## Step 8 — 単語順序の検証
`validate_sentences.py` で連番、単語数、順序を検証し、失敗した場合は修正します。音響的な正確性の保証ではありません。Step 8–9 は `python loop.py finish work/lesson` で実行できます。

## Step 9 — 時刻合わせと MP3 分割
`resegment.py` で逐語タイムスタンプを SRT のキューと合わせ、無音をまたぐずれを抑えます。文頭約0.15秒前、文末約0.45秒後まで（次の文に近い場合は制限）切り出し、`clips/001.mp3` などと `clips/index.md` を作成します。分割を変更する場合は新しいフォルダーを使います。

## Step 10 — 教材作成と品質確認
finish は `study.en.srt`、`transcript.md` を出力します。AI は語彙メモ `vocab.md`、必要な翻訳字幕、`review_notes.md` を作成します。MP3 と索引の件数、空ファイル、字幕の順序を確認し、可能なら試聴します。できない場合は明示します。通常は途中で利用者に個別操作を求めません。

## Step 11 — リピート練習
`python loop.py play work/lesson`。Space で再生・停止、左右で文移動、上下で速度、t で文字表示、q で終了。現在の練習方法は一文三回で次へ進むことです。オフライン再生で、ログと進捗を保存します。

## Step 12 — 分析と次の周回
`python loop.py stats work/lesson`。再生・中断・周回・聴取時間を確認します。学習能力そのものの測定ではありません。新しい教材や会話で転移を確認します。

すべての教材は Git 対象外の work/ に保存します。合成素材のテストは `python tests/smoke_test.py`。実際の Whisper 推論、音声品質、AI の全工程実行、対話式再生は全面的に検証されていません。AI の実行ルールは [AGENTS.md](AGENTS.md) を参照してください。
