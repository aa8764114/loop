# -*- coding: utf-8 -*-
"""Draft English sentence boundaries using SRT text and word timestamps. --no-cut writes only index.md for AI review.
Usage: python tools/auto_split_sentences.py VIDEO SRT DRAFT_DIR WORDS_JSON [--no-cut]
"""
import io, json, os, re, subprocess, sys, tempfile, unicodedata
from difflib import SequenceMatcher

if len(sys.argv) not in (5, 6) or "--help" in sys.argv:
    print("Usage: python tools/auto_split_sentences.py VIDEO SRT DRAFT_DIR WORDS_JSON [--no-cut]")
    sys.exit(0 if "--help" in sys.argv else 2)
VIDEO = sys.argv[1]
SRT = sys.argv[2]
OUT = sys.argv[3]
WORDS = sys.argv[4]
NO_CUT = "--no-cut" in sys.argv

LEAD, TAIL, BLEED = 0.15, 0.45, 0.20
PAUSE_MIN = 0.35      # 停頓 >= 此秒才算「可能句尾」（旋鈕：調大→句子更長、更少碎句）
MAX_DUR = 9.0         # 單句軟上限：超過就在最好斷點（句尾標點＋停頓）遞迴切
TERM = re.compile(r"[.!?…]+\"?$")
COMMA = re.compile(r",\"?$")

def norm(t):
    t = t.lower()
    t = "".join(ch for ch in unicodedata.normalize("NFKD", t) if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9']", "", t)

def t2s(ts):
    h, m, s = ts.split(":"); s, ms = s.split(",")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0

# --- 1. 讀創作者 SRT（權威文字 + cue 時間） ---
cues = []
for chunk in io.open(SRT, encoding="utf-8").read().strip("\n").split("\n\n"):
    ls = chunk.split("\n")
    if len(ls) < 3: continue
    m = re.match(r"(\d{2}:\d{2}:\d{2},\d{3}) --> (\d{2}:\d{2}:\d{2},\d{3})", ls[1])
    if not m: continue
    text = " ".join(ls[2:]).strip()
    if text.startswith("♪"): continue
    cues.append((t2s(m.group(1)), t2s(m.group(2)), text))

# 攤平成創作者 token 串（保留標點），記每個 token 屬哪個 cue
ctoks, ctok_cue = [], []
for ci, (s, e, t) in enumerate(cues):
    for w in t.split():
        ctoks.append(w); ctok_cue.append(ci)

# --- 2. Whisper 逐字（轉錄或讀快取） ---
if os.path.exists(WORDS):
    words = [w for w in json.load(open(WORDS)) if (w.get("text") or "").strip()]
else:
    from faster_whisper import WhisperModel
    model = WhisperModel("small", device="cpu", compute_type="int8")
    segs, _ = model.transcribe(VIDEO, language="en", beam_size=5, vad_filter=False, word_timestamps=True)
    words = []
    for seg in segs:
        for w in (seg.words or []):
            if (w.word or "").strip():
                words.append({"start": round(w.start, 3), "end": round(w.end, 3), "text": w.word})
    json.dump(words, open(WORDS, "w"), ensure_ascii=False)

# --- 3. 對齊創作者 token -> Whisper 逐字 ---
sm = SequenceMatcher(None, [norm(t) for t in ctoks], [norm(w["text"]) for w in words], autojunk=False)
c2w = {}
for tag, i1, i2, j1, j2 in sm.get_opcodes():
    if tag == "equal":
        for off in range(i2 - i1): c2w[i1 + off] = j1 + off
    elif tag == "replace":
        for off in range(i2 - i1):
            c2w[i1 + off] = (j1 + min(off, max(0, j2 - j1) - 1)) if j2 > j1 else None
w2c = {}
for c, j in c2w.items():
    if j is not None:
        w2c.setdefault(j, []).append(c)

# --- 4. 斷句：句尾邊界落在 whisper 詞 j 之後 ---
bounds = []
for j in range(len(words)):
    cs = w2c.get(j, [])
    c_term = any(TERM.search(ctoks[c]) for c in cs)
    c_comma = any(COMMA.search(ctoks[c]) for c in cs)
    w_term = bool(TERM.search(words[j]["text"]))
    pause = words[j + 1]["start"] - words[j]["end"] if j + 1 < len(words) else 999.0
    if c_term:
        bounds.append(j)
    elif w_term and pause >= PAUSE_MIN and not c_comma:
        bounds.append(j)

# 把 bounds 轉成句組（whisper 詞區間）
groups = []
prev = -1
for j in bounds:
    groups.append((prev + 1, j)); prev = j
if prev < len(words) - 1:
    groups.append((prev + 1, len(words) - 1))

# --- 5. 每句：回填創作者文字 + 時間 + clamp + 長句遞迴切分 ---
def build_sentences(ws, we):
    """把 whisper 詞區間 [ws, we] 轉成 (text, start, end) 清單；太長就遞迴切。
    斷點偏好「句尾標點 + 停頓」，其次「最大停頓」，避免一句拖太長。"""
    cidxs = sorted(set().union(*(w2c.get(j, []) for j in range(ws, we + 1))))
    if not cidxs:
        return []  # 幻聽句（無創作者文字）→ 丟
    text = " ".join(ctoks[c] for c in cidxs)
    if not TERM.search(text):
        text = text.rstrip(" ,") + "."
    s = words[ws]["start"]; e = words[we]["end"]
    ca, cb = ctok_cue[cidxs[0]], ctok_cue[cidxs[-1]]
    lo, hi = cues[ca][0], cues[cb][1]
    if s < lo or s > hi: s = lo
    if e < lo or e > hi: e = hi
    if e <= s: e = min(hi, s + 0.5)
    if e - s <= MAX_DUR:
        return [(text, s, e)]
    # 太長：找最好斷點（句尾標點加分，其次停頓）
    best_j, best_score = None, -1
    for j in range(ws, we):
        gap = words[j + 1]["start"] - words[j]["end"]
        score = gap + (0.6 if TERM.search(words[j]["text"]) else 0.0)
        if score > best_score:
            best_score, best_j = score, j
    if best_j is None or best_j == ws or best_j == we:
        return [(text, s, e)]  # 找不到斷點，原樣保留（極端）
    left = sorted(set().union(*(w2c.get(j, []) for j in range(ws, best_j + 1))))
    right = sorted(set().union(*(w2c.get(j, []) for j in range(best_j + 1, we + 1))))
    if not left or not right:
        return [(text, s, e)]
    return build_sentences(ws, best_j) + build_sentences(best_j + 1, we)

sents = []  # (text, start, end)
for ws, we in groups:
    sents.extend(build_sentences(ws, we))

# 單調化（防重疊）
for i in range(1, len(sents)):
    if sents[i][1] < sents[i - 1][2]:
        sents[i] = (sents[i][0], sents[i - 1][2], max(sents[i][2], sents[i - 1][2] + 0.3))
    if sents[i][2] <= sents[i][1]:
        sents[i] = (sents[i][0], sents[i][1], sents[i][1] + 0.3)

r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                    "-of", "csv=p=0", VIDEO], capture_output=True, text=True, check=True)
video_dur = float(r.stdout.strip())

# --- 6. 切 mp3 + index.md ---
os.makedirs(OUT, exist_ok=True)
if any(name.endswith(".mp3") for name in os.listdir(OUT)):
    sys.exit("Output directory already contains MP3 files. Use a new directory for another segmentation version.")
clips = []
for i in range(len(sents)):
    cs = max(0.0, sents[i][1] - LEAD)
    ce = sents[i][2] + TAIL
    if i < len(sents) - 1:
        ce = min(ce, sents[i + 1][1] + BLEED)
    ce = min(ce, video_dur)
    clips.append((cs, ce))

with open(os.path.join(OUT, "index.md"), "w", encoding="utf-8") as f:
    f.write("# Repeat-after 音檔索引（自動切句草稿）\n\n")
    f.write(f"共 {len(sents)} 句。檔名 = 句號（001.mp3 … {len(sents):03d}.mp3）。\n")
    f.write(f"創作者文字 + Whisper 時間 + 停頓斷句（PAUSE_MIN={PAUSE_MIN}s）+ cue clamp。切點 = [句首-{LEAD:.2f}s, 句尾+{TAIL:.2f}s]。\n\n")
    for i, (text, s, e) in enumerate(sents, 1):
        mm = int(s // 60)
        f.write(f"{i:03d} | {mm:02d}:{s - mm * 60:05.2f} | {text}\n")

if NO_CUT:
    print("draft sentences:", len(sents), "（--no-cut：只產 index.md，未切 mp3）")
    sys.exit(0)

fd, tmp_wav = tempfile.mkstemp(prefix="loop-", suffix=".wav")
os.close(fd)
subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", VIDEO, "-vn", "-ac", "1", "-ar", "44100", tmp_wav], check=True)
for i, (cs, ce) in enumerate(clips, 1):
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-ss", f"{cs:.3f}", "-i", tmp_wav, "-t", f"{ce - cs:.3f}",
                    "-c:a", "libmp3lame", "-b:a", "96k",
                    os.path.join(OUT, f"{i:03d}.mp3")], check=True)
os.remove(tmp_wav)

print("auto sentences:", len(sents))
print("mp3 files made:", len([x for x in os.listdir(OUT) if x.endswith(".mp3")]))
