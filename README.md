# Loop

[繁體中文](README.zh-TW.md) · English · [日本語](README.ja.md)

**[Full pipeline: Step 1–12](WORKFLOW.md)**

**Listen. Repeat. Move on. Loop.**

Loop is an AI-assisted, terminal-first repeat-after toolkit for language learners. It turns speech from media you are permitted to use into meaningful, sentence-sized clips, then lets you practice them in multiple passes without constantly managing the player.

It's an experiment in learning through sustained repetition, not a course, a pronunciation scorer, or a promise of fluency. The current pipeline targets English speech; the interface and method are not tied to a particular video.

## Why I built it

After learning Japanese through sustained exposure, I wanted to try a similar approach to English. I could sometimes follow the gist of a familiar video at normal speed, yet fail to hear individual words when I tried to reproduce a sentence. Connected speech, reductions, rhythm and word boundaries were still difficult.

Manually replaying a sentence, finding its exact position and tracking progress made practice cumbersome. Automatic subtitles were not practice-ready either: fragments cut in the middle of a thought, multiple sentences joined together, and timestamps that sometimes drifted through silence.

My working hypothesis borrows a metaphor from machine learning: familiar input is like pretraining; repeating chunks helps bridge listening and speaking; passes through the material resemble epochs; real conversations are the test of transfer. These are analogies, not equivalent learning mechanisms.

- **Narrow, enjoyable input first.** Revisit a familiar piece of speech until its meaning and rhythm are easier to follow. Choose material you actually want to hear again.
- **Listen, then repeat.** Hear a complete sentence or meaningful utterance and reproduce its rhythm, stress and sounds. You can show the text at first, then hide it. This is repeat-after (also called echo practice), not necessarily simultaneous shadowing.
- **Cover the whole material, not perfection on one sentence.** In my current routine I try each sentence exactly three times and move on even when I cannot keep up. Do not get stuck polishing a single difficult line. Return on later passes.
- **Consistency over intensity.** Short sessions you can repeat are preferable to exhausting yourself in one session. If tired, return to easier listening or rest.
- **Measure the process, not an imaginary fluency score.** Playback counts, speed, stopping and listening time are signals to investigate. They do not measure your pronunciation or language proficiency. Test transfer with unfamiliar material and real conversations.

I have used the workflow on personal English practice materials and iteratively improved the segmentation and player. I have not completed a controlled learning experiment or established that this method generalizes to spontaneous conversation. Three repeats and prioritizing coverage are my practical choices, not validated universal thresholds. Related research: [Hamada (2009), shadowing and listening](https://doi.org/10.11431/secondlanguage.8.0_27); [Hamada (2016), who benefits from shadowing?](https://eric.ed.gov/?id=EJ1084744). They are background, not validation of Loop.

## The workflow

```text
Your media (+ optional reviewed English transcript/SRT)
  -> local Whisper word timestamps
  -> rule-based sentence draft
  -> AI reviews sentence boundaries against context
  -> validate word order -> align and cut with FFmpeg
  -> terminal player -> practice logs -> next pass
```

Why AI? Speech recognition provides timing, but punctuation and silence alone cannot reliably identify semantic boundaries. A language-model agent helps correct a draft: merge fragments, split glued statements, preserve original spoken words and flag uncertainty. FFmpeg and the Python tools do the deterministic processing. **The full recommended workflow uses an AI agent; playback and analysis themselves are offline and do not call an AI API.** Manual review is possible.

## Installation

Use macOS or Linux (or WSL with working FFmpeg audio output; Windows-native curses has not been tested). Python 3.10+ is recommended. FFmpeg, ffprobe and ffplay must be on PATH.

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

The first faster-whisper run may download the small model; CPU transcription can take several minutes. The Python tools do not need a model-provider API key to transcribe locally.

### Connect your own AI agent

Choose one, install it separately, and use your own account or API credentials. Loop ships no keys, no model proxy and no fixed provider.

- **Claude Code:** [official setup](https://code.claude.com/docs/en/quickstart). Start `claude` in the Loop folder, sign in or use your own `ANTHROPIC_API_KEY` through your shell's secure credential setup.
- **OpenCode:** [provider setup](https://opencode.ai/docs/providers/). Start `opencode`, run `/connect` to connect your provider with your own credentials, and `/models` to select a model.
- Another terminal coding agent can work if it can read and edit local files and run the commands. Review the permissions it requests. Never paste API keys into project files, prompts, or Git commits. Provider usage may incur charges; only send material that you are authorized to share with that provider.

## Quick start — one video, one request

After installation, start Claude Code or OpenCode in this repository and say:

> Prepare "/path/to/my-video.mp4" as a Loop lesson. Follow AGENTS.md, run the entire workflow, and give me the ready-to-play lesson.

No subtitle file is required. A checked English SRT is optional and preferred when available. The agent runs the following stages for you, including reviewing the transcript and sentence boundaries; routine steps do not require manual confirmation:

- `python loop.py prepare "/path/to/my-video.mp4" work/my-lesson` — extract audio, local Whisper word times, source English SRT (or a provisional Whisper SRT), draft sentence list. A matching sibling `my-video.en.srt` is detected automatically; alternatively supply `--srt`.
- AI reviews the draft in context, preserves every source word and writes `work/my-lesson/sentences.md`.
- `python loop.py finish work/my-lesson` — validates word order, cuts MP3s, creates the clip index, English study SRT and transcript. The agent adds vocabulary notes, optional same-timeline translated subtitles and uncertainty notes.
- `python loop.py play work/my-lesson` — start practice; `python loop.py stats work/my-lesson` after practice.

The agent carries out all stages from one request; the Python entry point alone does not call a language-model API. The host may still ask for execution permissions. Whisper-only source text and acoustic quality are not guaranteed; the agent flags uncertainties instead of silently inventing corrections. Use a new work directory for each lesson.

### Manual / advanced workflow

Put media and a matching, reviewed English SRT in your own local work directory. Use a new directory for each video and segmentation version. All examples assume you are in the Loop repo root, with the venv active, and use media you have permission to process.

```bash
mkdir -p work/lesson
# Place speech.mp4 and speech.en.srt in work/lesson yourself.
ffmpeg -i work/lesson/speech.mp4 -vn -ac 1 work/lesson/audio.m4a
python tools/transcribe_words.py work/lesson/audio.m4a work/lesson/words.json
python tools/auto_split_sentences.py work/lesson/speech.mp4 work/lesson/speech.en.srt work/lesson/draft work/lesson/words.json --no-cut
```

If your source SRT is poor, ask your AI agent to help review the transcription against the audio; verify by listening and write a corrected English SRT first. Reliable cue timings matter for the final cut. For subtitle timing repair, use the optional caption alignment workflow below.

Start your AI agent from the repo root and give it this task:

> Read AGENTS.md and prompts/review_sentences.md. Review work/lesson/draft/index.md against work/lesson/speech.en.srt and work/lesson/words.json. Write work/lesson/sentences.md without changing the spoken words. Preserve order and split or merge at natural utterance boundaries. Flag uncertain passages and do not cut audio until I approve the result.

Review the proposed sentence list, then run:

```bash
python tools/validate_sentences.py work/lesson/speech.en.srt work/lesson/sentences.md
python tools/resegment.py work/lesson/sentences.md work/lesson/words.json work/lesson/speech.mp4 work/lesson/speech.en.srt work/lesson/clips
python tools/shadow_player.py work/lesson/clips work/lesson/logs
python tools/analyze_shadow_log.py work/lesson/logs/shadow_log.jsonl
```

The reviewed file uses `001 | 00:00.00 | Sentence text.` (the middle timing field may be empty). Validate confirms word order and count ignoring punctuation/case; it does not certify accuracy or sentence boundaries. Listen to several clips for missing words, silence and misplaced start/end. Use a new clips/logs directory when resegmenting; IDs may change.

### Player controls

| Key | Action |
|---|---|
| Space | Play / pause / resume; after completion, replay |
| ← / → | Previous / next sentence; next from last completes a loop |
| ↑ / ↓ | Change playback speed (0.50–1.00×) |
| t | Show / hide the text |
| q | Quit and save |

`shadow_log.jsonl` records playback events and `shadow_state.json` stores sentence/loop position. The player does not record your voice. It does not force three attempts; you set the pace. Plays include restarts and speed changes. Listening time counts recorded completion/stop events, not speaking, idle time or all session time.

### Optional subtitle alignment & translation

If the source English text has unreliable timestamps, create a corrected SRT (text as authority), then align it to the word timestamps:

```bash
python tools/seg6.py work/lesson/speech.en.srt work/lesson/words.json work/lesson/popups.json
python -c "import json; [print(r['text']) for r in json.load(open('work/lesson/popups.json'))]" > work/lesson/en_lines.txt
python tools/make_srt.py work/lesson/popups.json work/lesson/en_lines.txt work/lesson/aligned.en.srt
```

Ask the agent to write one translated line per caption in `work/lesson/zh_lines.txt` (or another language), in exactly the same order; then use:

```bash
python tools/make_srt.py work/lesson/popups.json work/lesson/zh_lines.txt work/lesson/aligned.zh-TW.srt
```

These SRT files share a timeline. Review them by ear; if the repaired English cue times are more reliable, use that SRT in later draft/validation/cut steps. The caption segmentation is different from a practice sentence segmentation. `split_sentences.py` offers a quick cue-based alternative, but semantic review is recommended.

## Project structure & contribution

- `loop.py`: lesson preparation, finalization, playback and statistics entry point.
- `tools/`: transcription, alignment, draft splitting, validation, final cutting, player and analysis.
- `AGENTS.md` and `prompts/`: guidance for terminal AI.
- `tests/`: synthetic smoke test (no proprietary media or API calls).
- `work/`: your local media, generated clips and logs; ignored by Git.

Run `python tests/smoke_test.py` to test the local pipeline using synthetic timings/audio. It does not exercise Whisper model inference, full human speech quality or interactive audio playback.

Contributions welcome: better boundary validation, cross-platform playback, export/import of datasets and honest, consent-based evaluation of learning outcomes. Open an issue describing the environment, reproduction steps and expected result. Do not upload someone else's media, transcripts, keys, voice recordings or private logs to issues. This project is intentionally small and experimental.

## License & privacy

[MIT](LICENSE) for the project's code and documentation. Dependencies have their own licenses. No third-party videos, audio, transcripts, subtitles or personal logs are bundled or licensed by this project. Use only material you own or have permission to process; ensure AI provider sharing is allowed. The software is provided as-is; training outcomes are not guaranteed.
