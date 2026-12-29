# -*- coding: utf-8 -*-
"""Quick segmentation by subtitle cues (less reliable than semantic review).
Usage: python tools/split_sentences.py SRT VIDEO OUT_DIR
"""
import re, os, subprocess, sys, tempfile

if len(sys.argv) != 4 or "--help" in sys.argv:
    print("Usage: python tools/split_sentences.py SRT VIDEO OUT_DIR")
    sys.exit(0 if "--help" in sys.argv else 2)
SRT = sys.argv[1]
VIDEO = sys.argv[2]
OUT = sys.argv[3]

LEAD = 0.15   # 句首往前多抓（秒）
TAIL = 0.45   # 句尾往後多抓（秒）
BLEED = 0.20  # 最多偷跑進下一句（秒）
MERGE_TAIL_MAX = 4.0  # 「補尾」那塊 ≤ 此秒數才算碎片併入

TERM = (".", "!", "?", "…", "...")


def parse_ts(ts):
    h, m, sms = ts.split(":")
    s, ms = sms.split(",")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0


def is_terminal(t):
    return t.rstrip().endswith(TERM)


def starts_lower(t):
    return bool(t) and t[0].islower()


raw = open(SRT, encoding="utf-8").read()
blocks = []
for chunk in raw.strip().split("\n\n"):
    lines = chunk.split("\n")
    if len(lines) < 3:
        continue
    m = re.match(r"(\d{2}:\d{2}:\d{2},\d{3}) --> (\d{2}:\d{2}:\d{2},\d{3})", lines[1])
    if not m:
        continue
    text = " ".join(lines[2:]).strip()
    if text.startswith("♪") or text.startswith("♬"):
        continue
    blocks.append((parse_ts(m.group(1)), parse_ts(m.group(2)), text))

# 合併碎片：上一句無句尾標點 + 這句小寫開頭 + 這句有句尾標點 + 這句 ≤ MERGE_TAIL_MAX 秒
groups = []
i = 0
while i < len(blocks):
    if i + 1 < len(blocks):
        a, b = blocks[i], blocks[i + 1]
        if (not is_terminal(a[2])) and starts_lower(b[2]) and is_terminal(b[2]) and (b[1] - b[0]) <= MERGE_TAIL_MAX:
            groups.append((a[0], b[1], a[2] + " " + b[2]))
            i += 2
            continue
    groups.append(blocks[i])
    i += 1

n = len(groups)
print("sentence blocks:", len(blocks), "-> merged:", n)

r = subprocess.run(
    ["ffprobe", "-v", "error", "-show_entries", "format=duration",
     "-of", "csv=p=0", VIDEO],
    capture_output=True, text=True, check=True,
)
video_dur = float(r.stdout.strip())

os.makedirs(OUT, exist_ok=True)
if any(name.endswith(".mp3") for name in os.listdir(OUT)):
    sys.exit("Output directory already contains MP3 files. Use a new directory for another segmentation version.")

clips = []
for i, (s, e, _) in enumerate(groups):
    cs = max(0.0, s - LEAD)
    ce = e + TAIL
    if i < n - 1:
        ce = min(ce, groups[i + 1][0] + BLEED)
    ce = min(ce, video_dur)
    clips.append((cs, ce))

with open(os.path.join(OUT, "index.md"), "w", encoding="utf-8") as f:
    f.write("# Repeat-after 音檔索引\n\n")
    f.write(f"共 {n} 句。檔名 = 句號（001.mp3 … {n:03d}.mp3）。\n")
    f.write(f"已合併明顯碎片（補尾 ≤{MERGE_TAIL_MAX:.0f}s）。切點 = [句首-{LEAD:.2f}s, 句尾+{TAIL:.2f}s]。\n\n")
    for i, ((cs, ce), (s, e, t)) in enumerate(zip(clips, groups), 1):
        mm, ss = divmod(s, 60)
        f.write(f"{i:03d} | {int(mm):02d}:{ss:05.2f} | {t}\n")

fd, tmp_wav = tempfile.mkstemp(prefix="loop-", suffix=".wav")
os.close(fd)
print("decoding audio ->", tmp_wav)
subprocess.run(
    ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
     "-i", VIDEO, "-vn", "-ac", "1", "-ar", "44100", tmp_wav],
    check=True,
)

print("cutting", n, "clips...")
for i, (cs, ce) in enumerate(clips, 1):
    out_mp3 = os.path.join(OUT, f"{i:03d}.mp3")
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
         "-ss", f"{cs:.3f}", "-i", tmp_wav, "-t", f"{ce - cs:.3f}",
         "-c:a", "libmp3lame", "-b:a", "96k", out_mp3],
        check=True,
    )

os.remove(tmp_wav)
made = sorted(x for x in os.listdir(OUT) if x.endswith(".mp3"))
print("mp3 files made:", len(made))
