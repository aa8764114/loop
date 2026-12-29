"""Synthetic data only. Requires Python and FFmpeg; no AI or network."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]

def run(tool, *args, expected=0):
    p = subprocess.run([sys.executable, str(ROOT / "tools" / tool), *map(str,args)],
                       capture_output=True, text=True)
    if p.returncode != expected:
        raise AssertionError(f"{tool}: {p.returncode}\n{p.stdout}\n{p.stderr}")
    return p.stdout

with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp)
    srt = d / "speech.srt"
    srt.write_text("1\n00:00:00,200 --> 00:00:01,800\nI like quiet mornings.\n\n2\n00:00:02,200 --> 00:00:04,000\nLet's practice again today.\n", encoding="utf-8")
    words = d / "words.json"
    words.write_text(json.dumps([{"text": w, "start": t, "end": t + .28}
         for w,t in zip("I like quiet mornings. Let's practice again today.".split(),
                        [.2,.55,.9,1.25,2.2,2.6,3.0,3.4])]))
    media = d / "audio.wav"
    subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","anullsrc=r=44100:cl=mono","-t","5",str(media)],check=True)
    popups = d / "popups.json"
    run("seg6.py",srt,words,popups)
    rows = json.loads(popups.read_text())
    lines = d / "lines.txt"
    lines.write_text("\n".join(x["text"] for x in rows), encoding="utf-8")
    run("make_srt.py",popups,lines,d/"aligned.srt")
    run("auto_split_sentences.py",media,srt,d/"draft",words,"--no-cut")
    assert (d/"draft/index.md").exists()
    assert not list((d/"draft").glob("*.mp3"))
    reviewed = d/"reviewed.md"
    reviewed.write_text("001 | 00:00.20 | I like quiet mornings.\n002 | 00:02.20 | Let's practice again today.\n", encoding="utf-8")
    run("validate_sentences.py",srt,reviewed)
    invalid = d/"invalid.md"
    invalid.write_text(reviewed.read_text().replace("quiet","sunny"))
    run("validate_sentences.py",srt,invalid,expected=1)
    run("resegment.py",invalid,words,media,srt,d/"invalid-clips",expected=1)
    clips = d/"clips"
    run("resegment.py",reviewed,words,media,srt,clips)
    mp3s = sorted(clips.glob("*.mp3"))
    assert len(mp3s) == 2
    for clip in mp3s:
        duration = float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",str(clip)],text=True))
        assert .5 < duration < 5, duration
    run("resegment.py",reviewed,words,media,srt,clips,expected=1)
    spec = importlib.util.spec_from_file_location("player",ROOT/"tools/shadow_player.py")
    player = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(player)
    assert player.load_sentences(clips) == ["I like quiet mornings.", "Let's practice again today."]
    log = d/"log.jsonl"
    log.write_text("\n".join(json.dumps(e) for e in [
        {"event":"session_start"},{"event":"play","idx":1,"rate":1.0},
        {"event":"complete","idx":1,"dur_s":1.5},{"event":"loop_end","dur_s":2}]))
    run("analyze_shadow_log.py",log)
print("PASS: synthetic segmentation, subtitle generation, validation, cutting, player index and log analysis")

# Test the single-media entry point without requiring a real Whisper download.
with tempfile.TemporaryDirectory() as tmp:
    import shutil
    import uuid
    d = Path(tmp)
    media = d/"speech.wav"
    subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","anullsrc=r=44100:cl=mono","-t","5",str(media)],check=True)
    words = d/"words.json"
    words.write_text(json.dumps([{"text": w, "start": t, "end": t+.28}
        for w,t in zip("I like quiet mornings. Let's practice again today.".split(),
                        [.2,.55,.9,1.25,2.2,2.6,3.0,3.4])]))
    lesson = ROOT/"work"/("test-"+uuid.uuid4().hex)
    def loop(*args):
        subprocess.run([sys.executable,str(ROOT/"loop.py"),*map(str,args)],check=True)
    try:
        loop("prepare",media,lesson,"--words",words)
        assert (lesson/"source.en.srt").exists()
        assert (lesson/"draft/index.md").exists()
        (lesson/"sentences.md").write_text("001 | | I like quiet mornings.\n002 | | Let's practice again today.\n",encoding="utf-8")
        loop("finish",lesson)
        assert len(list((lesson/"clips").glob("*.mp3")))==2
        assert (lesson/"transcript.md").exists()
        assert (lesson/"study.en.srt").exists()
        print("PASS: media-only preparation and lesson finish with synthetic word timestamps")
    finally:
        if lesson.exists():
            shutil.rmtree(lesson)
