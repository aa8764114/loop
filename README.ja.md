# Loop

[繁體中文](README.zh-TW.md) · [English](README.md) · 日本語

**[動画から練習までの全工程：Step 1–12](WORKFLOW.ja.md)**

**一文を聞く、まねする、次へ進む。もう一周。**

Loop は、AI で教材を準備し、ターミナルでリピート練習を行うツールです。使用許可のある英語の音声を意味のまとまりごとに分割し、一文ずつ再生、速度変更、文字表示の切り替え、練習の再開・記録ができます。

これは開発者自身が続けている学習実験です。発音の自動採点や流暢さを保証する教材ではありません。現在の音声認識・文分割は主に英語を対象としています。

## なぜ作ったのか

私は日本語を長期間のインプットを通して学び、英語にも似た考え方を応用したいと思いました。親しんだ動画は大意や速度についていけるようになっても、一文を再現しようとすると、一語ずつ聞き取れない部分があることに気づきました。連結、弱形、強勢、リズムは文字だけでは身につけにくいものです。

繰り返すたびに再生位置を探し、字幕を確認し、進捗を記録する作業は、練習を難しくします。また、字幕の表示単位は意味のある発話単位とは限りません。途中で切れた文、複数文の結合、長い無音部分などが練習の妨げになりました。

機械学習になぞらえると、慣れ親しんだインプットは事前学習、リピートは聞く力と話す力をつなぐ練習、教材全体を一周することはエポックに似ています。実際の会話と未知の教材で、学んだことが転移するかを確認します。人間の学習と LLM の学習が同じという主張ではなく、設計のための比喩です。

- **まず慣れたインプット**：興味のある、理解可能な教材を選び、内容とリズム、語のまとまりに慣れる。
- **聞き終えてからまねる**：自然な発音・リズム・強勢・チャンクを意識する。文字表示の有無も選べる。同時に音声を追うシャドーイングとは区別できる。
- **一文の完璧さより一周**：現在は一文につき三回と決め、ついていけなくても次へ進む。難しい箇所は次の周回に預ける。
- **継続を優先**：一日だけ無理に練習するより、繰り返せる量を選ぶ。疲れたときは負担の小さいリスニングや休息に戻る。
- **行動を計測する**：再生回数、速度、停止、再生時間は練習状況の手掛かりであり、発音や理解度の測定ではない。

実際に自分の英語練習で使い、分割方法やプレイヤーを改善していますが、長期間の対照実験は行っておらず、未知の会話に必ず転移するとは確認していません。三回で次へ進み、一周を優先するのは実践上の仮説です。関連研究として [Hamada (2009)](https://doi.org/10.11431/secondlanguage.8.0_27) および [Hamada (2016)](https://eric.ed.gov/?id=EJ1084744) が挙げられますが、Loop 自体の効果を実証した研究ではありません。

## ワークフローと AI

```text
自分の音声・動画（確認済みの英語 SRT は任意）
 → Whisper の単語時刻
 → ルールベースの文分割案
 → AI による文脈・意味境界の確認
 → 単語の検証・時刻合わせ・FFmpeg で音声分割
 → ターミナルのリピート練習・ログ・次の周回
```

AI は主に教材の準備に使います。句読点やポーズだけでは意味のある文境界の判断が難しいため、前後の文脈を読み、断片を統合し、不要な結合を分割します。実際に話された単語は保持し、不確かな箇所は人が確認します。Whisper の時刻だけに依存せず正確な SRT のキューを基準にし、最後に試聴します。

推奨ワークフローには AI agent が必要ですが、プレイヤーとログ分析はオフラインで動きます。AI の確認作業を手動で行うことも可能です。

## インストール

macOS / Linux を推奨します（音声再生環境を整えた WSL も候補。Windows ネイティブの curses は未検証）。Python 3.10 以上を推奨し、FFmpeg、ffprobe、ffplay を PATH に追加してください。

```bash
git clone https://github.com/aa8764114/loop.git
cd loop
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt

# macOS: brew install ffmpeg
# Ubuntu/Debian: sudo apt install ffmpeg
ffmpeg -version
ffprobe -version
ffplay -version
```

初回の faster-whisper は small モデルを取得することがあります。CPU による文字起こしには数分以上かかる場合があります。ローカル文字起こしにクラウド API キーは不要です。

### 自分の AI agent を接続

- **Claude Code**：[公式セットアップ](https://code.claude.com/docs/en/quickstart) に従ってインストール。プロジェクトのルートで `claude` を起動し、自分のアカウントでログインするか、安全に設定した自分の `ANTHROPIC_API_KEY` を使います。
- **OpenCode**：[公式プロバイダー設定](https://opencode.ai/docs/providers/) に従い、`opencode` を起動して `/connect` で自分のプロバイダーと認証情報を登録し、`/models` でモデルを選択します。
- ファイルを読み書きしコマンドを実行できる他の agent も利用可能です。API 料金と素材の共有権限を確認し、キーをプロンプトや Git に保存しないでください。

## クイックスタート：動画ひとつ、指示ひとつ

インストール後、リポジトリのルートで Claude Code または OpenCode を起動し、次のように指示します。

> 「/path/to/my-video.mp4」を Loop の練習教材にしてください。AGENTS.md に従って全工程を実行し、すぐ練習できる状態にしてください。

字幕は必須ではありません。確認済みの英語字幕があれば優先します。AI エージェントが以下を順に実行し、通常の工程ごとに確認を求める必要はありません。

- `python loop.py prepare "/path/to/my-video.mp4" work/my-lesson`：音声抽出、ローカル Whisper の単語タイムスタンプ、英語字幕、文分割の下書き。同名の `my-video.en.srt` を自動検出し、`--srt` で別ファイルも指定できます。字幕がなければ Whisper の暫定字幕を作成します。
- AI が文脈を確認し、元の単語を保持した `work/my-lesson/sentences.md` を作成します。
- `python loop.py finish work/my-lesson`：単語順の検証、MP3 の分割、索引、英語字幕、文字起こしを生成します。AI は語彙メモ、必要に応じて同じ時間軸の翻訳字幕、確認事項も作成します。
- `python loop.py play work/my-lesson`：練習開始。練習後は `python loop.py stats work/my-lesson` で記録を確認します。

一度の指示で AI エージェントが全工程を実行します。Python 自体は言語モデル API を呼び出しません。実行権限の確認が必要な場合があります。Whisper の暫定字幕や音声との一致は保証されないため、不明点を明示します。教材ごとに新しい作業ディレクトリを使用してください。

### 手動／詳細手順

自分が処理できる権利を持つ `speech.mp4` と確認済みの英語字幕 `speech.en.srt` を、素材専用フォルダーに置きます。字幕に誤りがあれば Whisper の文字起こしを草稿に、AI と試聴で確認して、正しいテキストと信頼できる時間を持つ SRT を用意してください。

```bash
mkdir -p work/lesson
# speech.mp4 と speech.en.srt を配置
ffmpeg -i work/lesson/speech.mp4 -vn -ac 1 work/lesson/audio.m4a
python tools/transcribe_words.py work/lesson/audio.m4a work/lesson/words.json
python tools/auto_split_sentences.py work/lesson/speech.mp4 work/lesson/speech.en.srt work/lesson/draft work/lesson/words.json --no-cut
```

AI agent をプロジェクトのルートで起動し、次のように依頼します。

> AGENTS.md と prompts/review_sentences.md を読んでください。work/lesson/draft/index.md を work/lesson/speech.en.srt と work/lesson/words.json に照らし、work/lesson/sentences.md に出力してください。発話された単語と順序を保持し、意味の境界・句読点・大文字小文字だけを調整してください。長い無音部分をまたいで統合せず、不確かな箇所は示し、私の確認まで音声分割をしないでください。

文リストを確認してから実行します。

```bash
python tools/validate_sentences.py work/lesson/speech.en.srt work/lesson/sentences.md
python tools/resegment.py work/lesson/sentences.md work/lesson/words.json work/lesson/speech.mp4 work/lesson/speech.en.srt work/lesson/clips
python tools/shadow_player.py work/lesson/clips work/lesson/logs
python tools/analyze_shadow_log.py work/lesson/logs/shadow_log.jsonl
```

文リストの形式は `001 | 00:00.00 | Sentence text.`（時刻欄は空欄でも可）。検証では句読点・大文字小文字を除いた単語の順序と数を確認しますが、意味や時刻の正しさは保証しません。数文を試聴してください。再分割時は別の clips/logs ディレクトリを使用します。

| キー | 操作 |
|---|---|
| Space | 再生・一時停止・再開、終了後は再再生 |
| ← / → | 前／次の文、最後の文から次へ進むと一周完了 |
| ↑ / ↓ | 再生速度（0.50–1.00 倍） |
| t | テキスト表示／非表示 |
| q | 保存して終了 |

`shadow_log.jsonl` に再生ログ、`shadow_state.json` に文と周回の位置を保存します。声の録音機能はありません。三回という回数は自分で管理します。再生回数には再開・速度変更を含み、聴取時間は complete/stop イベントに記録された分のみで、発話時間やすべての待機時間を含みません。

### オプション：字幕の時刻修正と翻訳

テキストは正しいが時刻が不正確な SRT は単語時刻に合わせて調整できます。

```bash
python tools/seg6.py work/lesson/speech.en.srt work/lesson/words.json work/lesson/popups.json
python -c "import json; [print(r['text']) for r in json.load(open('work/lesson/popups.json'))]" > work/lesson/en_lines.txt
python tools/make_srt.py work/lesson/popups.json work/lesson/en_lines.txt work/lesson/aligned.en.srt
```

AI に字幕一つにつき翻訳一行を同じ順番で `work/lesson/ja_lines.txt` に保存させ、次を実行します。

```bash
python tools/make_srt.py work/lesson/popups.json work/lesson/ja_lines.txt work/lesson/aligned.ja.srt
```

同じ時間軸で二言語の字幕が得られます。試聴後、新しい英語 SRT の方が正確なら分割工程で使用してください。字幕の表示単位と練習の発話単位は異なります。`split_sentences.py` は簡易版ですが、意味境界の確認を推奨します。

## 構成と貢献

- `loop.py`：教材の準備、完成、再生、統計の共通入口。
- `tools/`：文字起こし、時刻合わせ、草稿、検証、分割、プレイヤー、分析。
- `AGENTS.md` と `prompts/`：AI agent 用の指示。
- `tests/`：合成した音声・時刻によるスモークテスト。`python tests/smoke_test.py`（API 不要）。Whisper 推論、人間の音声分割品質、対話式音声再生の検証は含みません。
- `work/`：各自の素材・生成物・ログ（Git の管理対象外）。

文分割の検証、クロスプラットフォーム対応、データセット管理、学習効果の客観的な検証などの貢献を歓迎します。Issue には環境と再現手順を記載し、他者の教材や認証情報、個人ログをアップロードしないでください。

コードとドキュメントは [MIT License](LICENSE) で公開します。依存ライブラリはそれぞれのライセンスに従います。第三者の動画・音声・字幕・文字起こし、個人ログは同梱しておらず、それらの使用権を付与するものではありません。自己所有または使用許可のある教材だけを使ってください。現状のまま提供され、学習成果は保証されません。
