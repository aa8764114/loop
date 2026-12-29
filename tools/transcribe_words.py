# -*- coding: utf-8 -*-
"""Transcribe English speech with local faster-whisper and write word timestamps.
Usage: python tools/transcribe_words.py AUDIO WORDS_JSON
"""
import json, sys

if len(sys.argv) != 3 or "--help" in sys.argv:
    print("Usage: python tools/transcribe_words.py AUDIO WORDS_JSON")
    sys.exit(0 if "--help" in sys.argv else 2)
audio = sys.argv[1]
out = sys.argv[2]

from faster_whisper import WhisperModel

model = WhisperModel("small", device="cpu", compute_type="int8")
segments, info = model.transcribe(
    audio,
    language="en",
    beam_size=5,
    vad_filter=False,
    word_timestamps=True,
)

words = []
for seg in segments:
    for w in (seg.words or []):
        words.append({"start": round(w.start, 3), "end": round(w.end, 3), "text": w.word})

with open(out, "w", encoding="utf-8") as f:
    json.dump(words, f, ensure_ascii=False)

print("OK words:", len(words), "duration:", info.duration)
