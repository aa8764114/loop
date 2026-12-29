#!/usr/bin/env python3
"""Loop lesson preparation and playback. AI agent reviews text between prepare and finish."""
import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def run(*args):
    subprocess.run([str(a) for a in args], check=True)

def tool(name, *args):
    run(sys.executable, ROOT / "tools" / name, *args)

def stamp(seconds):
    ms = round(max(0, seconds) * 1000)
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"

def words_to_srt(words_path, dest):
    """Build provisional cues from Whisper words; never invent words."""
    words = json.loads(words_path.read_text(encoding="utf-8"))
    cues, group = [], []
    for w in words:
        if not str(w["text"]).strip():
            continue
        start, end = float(w["start"]), float(w["end"])
        if not (math.isfinite(start) and math.isfinite(end) and 0 <= start <= end):
            raise ValueError("Invalid word timestamps")
        if group and (start - group[-1]["end"] >= .65 or end - group[0]["start"] > 6 or len(group) >= 25):
            cues.append(group); group = []
        group.append({"start": start, "end": end, "text": str(w["text"]).strip()})
        if re.search(r'[.!?]["\']?$', group[-1]["text"]):
            cues.append(group); group = []
    if group:
        cues.append(group)
    if not cues:
        raise ValueError("No English speech detected; cannot prepare a lesson.")
    dest.write_text("".join(f"{i}\n{stamp(g[0]['start'])} --> {stamp(max(g[-1]['end'],g[0]['start']+.01))}\n{' '.join(w['text'] for w in g)}\n\n"
                            for i,g in enumerate(cues,1)),encoding="utf-8")

def lesson_dir(path):
    path = Path(path).expanduser().resolve()
    work = (ROOT / "work").resolve()
    if not path.is_relative_to(work) or path == work:
        raise ValueError("Lesson directory must be a child of this project's ignored work/ directory.")
    return path

def prepare(media, lesson, srt=None, words=None):
    media = Path(media).expanduser().resolve(strict=True)
    lesson = lesson_dir(lesson)
    if not media.is_file():
        raise ValueError("Provide a local media file.")
    if lesson.exists():
        raise ValueError("Use a new lesson directory; existing work is never overwritten.")
    for program in ("ffmpeg","ffprobe","ffplay"):
        if not shutil.which(program):
            raise ValueError(f"Missing program: {program}")
    lesson.mkdir(parents=True)
    print("Preparing", lesson, flush=True)
    audio = lesson/"audio.m4a"
    run("ffmpeg","-v","error","-i",media,"-vn","-ac","1",audio)
    # --words supports precomputed timestamps (also permits offline smoke tests).
    if words:
        shutil.copyfile(Path(words).expanduser(),lesson/"words.json")
    else:
        tool("transcribe_words.py",audio,lesson/"words.json")
    source = lesson/"source.en.srt"
    sidecar = media.with_suffix(".en.srt")
    if srt or sidecar.is_file():
        shutil.copyfile(Path(srt).expanduser() if srt else sidecar,source)
        provenance = "provided subtitle"
    else:
        words_to_srt(lesson/"words.json",source)
        provenance = "unreviewed local Whisper transcription"
    (lesson/"lesson.json").write_text(json.dumps({"subtitle_source":provenance},indent=2))
    tool("auto_split_sentences.py",audio,source,lesson/"draft",lesson/"words.json","--no-cut")
    print("AI review next: source.en.srt, words.json, draft/index.md -> sentences.md; then finish.")

def finish(lesson):
    lesson = lesson_dir(lesson)
    source = lesson/"source.en.srt"
    reviewed = lesson/"sentences.md"
    if not reviewed.is_file():
        raise ValueError("AI review missing: produce sentences.md before finishing.")
    tool("validate_sentences.py",source,reviewed)
    tool("resegment.py",reviewed,lesson/"words.json",lesson/"audio.m4a",source,lesson/"clips")
    clips = sorted((lesson/"clips").glob("*.mp3"))
    rows = [line for line in (lesson/"clips/index.md").read_text(encoding="utf-8").splitlines()
            if re.match(r"^\d+\s*\|",line)]
    if not clips or len(clips) != len(rows) or any(p.stat().st_size == 0 for p in clips):
        raise ValueError("Clip/index output incomplete.")
    # Study captions are separate from semantic repeat-after clips.
    shutil.copyfile(source, lesson/"study.en.srt")
    (lesson/"transcript.md").write_text("# English transcript\n\n"+"\n".join(rows)+"\n",encoding="utf-8")
    print(f"Ready: {len(clips)} clips. Start: python loop.py play \"{lesson.relative_to(ROOT)}\"")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    prep=sub.add_parser("prepare",help="Extract audio, transcribe, and create a draft")
    prep.add_argument("media")
    prep.add_argument("lesson")
    prep.add_argument("--srt",help="Optional local checked English subtitle")
    prep.add_argument("--words",help="Optional precomputed word timestamp JSON")
    for name in ("finish","play","stats"):
        sub.add_parser(name).add_argument("lesson")
    a=p.parse_args()
    try:
        if a.command=="prepare":
            prepare(a.media,a.lesson,a.srt,a.words)
        elif a.command=="finish":
            finish(a.lesson)
        elif a.command=="play":
            d=lesson_dir(a.lesson)
            tool("shadow_player.py",d/"clips",d/"logs")
        else:
            tool("analyze_shadow_log.py",lesson_dir(a.lesson)/"logs/shadow_log.jsonl")
    except (OSError,ValueError,KeyError,subprocess.CalledProcessError) as exc:
        p.exit(1,f"Loop: {exc}\n")

if __name__=="__main__":
    main()
