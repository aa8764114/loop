# Loop — full video-to-practice workflow

English · [繁體中文（完整逐步說明）](WORKFLOW.zh-TW.md) · [日本語](WORKFLOW.ja.md) · [README](README.md)

This is the operating pipeline for humans and terminal AI agents. Give your agent a local English video and ask it to run all applicable steps. Separate source words, timing and semantic boundaries, then cut audio. The agent runs routine stages without asking the user to execute each command.

```mermaid
flowchart TD
 A[1. Local video] --> B[2. Extract audio]
 B --> C[3. Whisper word timings]
 C --> D[4. English source SRT]
 D --> E[5. Subtitle alignment and translation]
 D --> F[6. Rule-based draft]
 F --> G[7. AI semantic review]
 G --> H[8. Validate word order]
 H --> I[9. Align and cut MP3]
 E --> J[10. Study aids and quality checks]
 I --> J
 J --> K[11. Repeat-after practice]
 K --> L[12. Analyze and repeat]
```

## Step 1 — Input and environment

Supply a local English speech video you have permission to use. Python 3.10+, faster-whisper, FFmpeg (including ffprobe and ffplay), and a configured terminal agent are needed. Use a fresh ignored `work/<lesson>` directory per lesson. Tell Claude Code or OpenCode: “Prepare this video as a Loop lesson; execute all applicable steps in WORKFLOW.md.”

The following command runs Steps 2–4 and creates the Step 6 draft:

```bash
python loop.py prepare "/path/to/video.mp4" work/lesson
```

Optionally add `--srt "/path/to/video.en.srt"` for checked English captions; no subtitle is required.

## Step 2 — Extract audio

FFmpeg extracts a mono `audio.m4a` from the original video. This separates media decoding from speech recognition. Standalone debugging command: `ffmpeg -i video.mp4 -vn -ac 1 work/lesson/audio.m4a`.

## Step 3 — Get Whisper word timings

`tools/transcribe_words.py` uses faster-whisper small, CPU int8, English and word timestamps to produce `words.json` with start, end and text per word. CPU transcription may take several minutes or longer; allow the original process to complete. The first run may download the model.

```bash
python tools/transcribe_words.py work/lesson/audio.m4a work/lesson/words.json
```

## Step 4 — Establish the English source text

Prefer a checked matching SRT. The prepare command finds a sibling `video.en.srt` or accepts an explicit subtitle. Otherwise it generates provisional `source.en.srt` from Whisper. The agent reviews obvious errors, punctuation and uncertain terms, without inventing speech. Preserve raw `words.json` and record uncertainties in `review_notes.md`. If the source text changes, regenerate the draft in a new directory.

## Step 5 — Subtitle alignment and translation (as needed)

Skip realignment when caption timing is reliable. Otherwise run:

```bash
python tools/seg6.py work/lesson/source.en.srt work/lesson/words.json work/lesson/popups.json
python -c "import json; [print(r['text']) for r in json.load(open('work/lesson/popups.json'))]" > work/lesson/en_lines.txt
python tools/make_srt.py work/lesson/popups.json work/lesson/en_lines.txt work/lesson/aligned.en.srt
```

If translating, the agent writes one translated line per popup in order and runs `make_srt.py` with the same popups JSON. Both languages share the same timeline. The alignment uses word matching and interpolation; the caption boundary score mixes punctuation, pauses and conjunctions, targeting about 4.3 seconds per popup. Caption display boundaries are not semantic practice boundaries. Check timing before choosing the aligned English SRT as the working source; preserve the original.

## Step 6 — Generate rule-based sentence draft

Prepare already does this; for manual reruns use a new draft directory:

```bash
python tools/auto_split_sentences.py work/lesson/audio.m4a work/lesson/source.en.srt work/lesson/draft work/lesson/words.json --no-cut
```

Output: `draft/index.md`, not MP3s. Source words provide text, Whisper timings provide pause evidence. Punctuation and pauses produce a preliminary partition (about nine seconds as a soft limit), not a semantic guarantee.

## Step 7 — AI semantic boundary review (core)

Read [the review prompt](prompts/review_sentences.md), draft, source SRT and word timestamps. Merge incomplete fragments; split glued utterances; keep short complete responses. Avoid merging across long silence (around three seconds or longer) or unrelated speakers. Preserve all source words, repetitions and order; change only boundaries, case and punctuation. Output `sentences.md` as consecutive rows: `001 | 00:00.00 | Sentence text.` (the timing field is optional).

## Step 8 — Validate the source words

`python tools/validate_sentences.py work/lesson/source.en.srt work/lesson/sentences.md`

Check consecutive IDs, nonempty rows, word count and order. On failure, repair the review before cutting. Validation does not certify acoustic accuracy. Steps 8–9 are also run by:

```bash
python loop.py finish work/lesson
```

## Step 9 — Align and cut one MP3 per utterance

`resegment.py` matches reviewed words to Whisper timings and uses SRT cue anchors to limit drift over silence. Cut roughly 0.15s before and 0.45s after a sentence, constrained near the next sentence. Output `clips/001.mp3`, etc., and `clips/index.md`. Use a new directory for resegmentation so prior IDs/logs stay meaningful.

Standalone command: `python tools/resegment.py work/lesson/sentences.md work/lesson/words.json work/lesson/audio.m4a work/lesson/source.en.srt work/lesson/clips`.

## Step 10 — Study aids and quality checks

Finish produces `study.en.srt` and `transcript.md`. The agent writes `vocab.md` (useful source words/chunks, definitions and clip references), optional translated captions with identical cue timings, and `review_notes.md`. Check nonempty MP3s, clip/index counts, caption count/order and sample audio at boundaries when listening is possible; otherwise state that acoustic quality remains unverified. Deliver lesson path, clip count, caveats and play command. Pause only for permissions, missing prerequisites, no usable speech, material uncertainty or requested review.

## Step 11 — Practice

```bash
python loop.py play work/lesson
```

Space: play/stop; left/right: previous/next; up/down: speed; t: toggle text; q: save and exit. Offline playback. In the current learning routine, attempt each utterance three times, move on, and leave difficult ones for later passes. The player saves `logs/shadow_log.jsonl` and `logs/shadow_state.json`.

## Step 12 — Analyze and repeat

`python loop.py stats work/lesson` reports listening times, replays, loops and interruptions. These are activity signals, not proficiency measurements. Return to the whole lesson and evaluate transfer using new material and real conversation.

## Output and verification

All generated data stays under ignored `work/`. Do not commit third-party media or private logs. Run `python tests/smoke_test.py` for synthetic pipeline tests; real Whisper inference, acoustic quality, complete AI-agent operation and interactive playback have not been comprehensively validated. See [AGENTS.md](AGENTS.md) for agent execution rules.
