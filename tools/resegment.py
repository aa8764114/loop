# -*- coding: utf-8 -*-
"""Cut vetted sentence list into clips with word alignment and original SRT cue anchors.
Usage: python tools/resegment.py SENTENCES_MD WORDS_JSON VIDEO SRT OUT_DIR
"""
import io, json, os, re, subprocess, sys, tempfile, unicodedata
from difflib import SequenceMatcher

if len(sys.argv) != 6 or "--help" in sys.argv:
    print("Usage: python tools/resegment.py SENTENCES_MD WORDS_JSON VIDEO SRT OUT_DIR")
    sys.exit(0 if "--help" in sys.argv else 2)
MD = sys.argv[1]
WORDS = sys.argv[2]
VIDEO = sys.argv[3]
SRT = sys.argv[4]
OUT = sys.argv[5]

from validate_sentences import validate
try:
    validate(SRT, MD)
except (ValueError, OSError) as exc:
    sys.exit(f"Validation failed: {exc}")

LEAD = 0.15
TAIL = 0.45
BLEED = 0.20

def norm(t):
    t = t.lower()
    t = "".join(ch for ch in unicodedata.normalize("NFKD", t) if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9']", "", t)

# --- 讀句子清單 ---
sents = []
for line in io.open(MD, encoding="utf-8"):
    line = line.strip()
    if not line or line.startswith("#") or line.startswith(">"):
        continue
    parts = line.split("|")
    if len(parts) < 3 or not parts[0].strip().isdigit():
        continue
    txt = "|".join(parts[2:]).strip()
    if txt:
        sents.append(txt)
if not sents:
    sys.exit("No numbered sentences in reviewed list.")
print("sentences:", len(sents))

# 攤平成 token 串,並記錄每個 token 屬於哪一句
toks = []
tok_sent = []
for si, s in enumerate(sents):
    for w in s.split():
        toks.append(w)
        tok_sent.append(si)
N = len(toks)

# --- 對齊 Whisper 逐字 ---
words = [w for w in json.load(open(WORDS)) if (w.get("text") or "").strip()]
sm = SequenceMatcher(None, [norm(t) for t in toks], [norm(w["text"]) for w in words], autojunk=False)
pairs = {}
for tag, i1, i2, j1, j2 in sm.get_opcodes():
    if tag == "equal":
        for off in range(i2 - i1):
            pairs[i1 + off] = j1 + off
    elif tag == "replace":
        for off in range(i2 - i1):
            pairs[i1 + off] = (j1 + min(off, max(0, j2 - j1) - 1)) if j2 > j1 else None

matched = sum(1 for i in range(N) if pairs.get(i) is not None)
print(f"token alignment: {matched}/{N} ({100*matched/N:.1f}%)")

def tj(i):
    j = pairs.get(i)
    return (words[j]["start"], words[j]["end"]) if j is not None else None

def tm(i):
    prev = nxt = None
    for k in range(i - 1, -1, -1):
        v = tj(k)
        if v: prev = (k, v); break
    for k in range(i + 1, N):
        v = tj(k)
        if v: nxt = (k, v); break
    if prev and nxt:
        fr = (i - prev[0]) / (nxt[0] - prev[0] + 1e-9)
        return (prev[1][0] + (nxt[1][0] - prev[1][0]) * fr, prev[1][1] + (nxt[1][1] - prev[1][1]) * fr)
    if prev: return prev[1]
    if nxt: return nxt[1]
    return (0.0, 0.0)

def t_start(i):
    v = tj(i); return v[0] if v else tm(i)[0]
def t_end(i):
    v = tj(i); return v[1] if v else tm(i)[1]

# --- 對齊句子 token -> SRT cue token,得每句落在哪幾個 cue(用來 clamp 掉 Whisper 跨靜音漂移) ---
def parse_srt(path):
    cues = []
    for chunk in io.open(path, encoding="utf-8").read().strip("\n").split("\n\n"):
        ls = chunk.split("\n")
        if len(ls) < 3: continue
        m = re.match(r"(\d{2}:\d{2}:\d{2},\d{3}) --> (\d{2}:\d{2}:\d{2},\d{3})", ls[1])
        if not m: continue
        text = " ".join(ls[2:]).strip()
        if text.startswith("♪"): continue
        def t2s(ts):
            h, m2, s = ts.split(":"); s, ms = s.split(",")
            return int(h)*3600 + int(m2)*60 + int(s) + int(ms)/1000.0
        cues.append((t2s(m.group(1)), t2s(m.group(2)), text))
    return cues

cues = parse_srt(SRT)
cue_toks, cue_idx = [], []
for ci, (s, e, t) in enumerate(cues):
    for w in t.split():
        cue_toks.append(w); cue_idx.append(ci)

sm2 = SequenceMatcher(None, [norm(t) for t in toks], [norm(t) for t in cue_toks], autojunk=False)
s2c = {}
for tag, i1, i2, j1, j2 in sm2.get_opcodes():
    if tag == "equal":
        for off in range(i2 - i1): s2c[i1 + off] = j1 + off
    elif tag == "replace":
        for off in range(i2 - i1):
            s2c[i1 + off] = (j1 + min(off, max(0, j2 - j1) - 1)) if j2 > j1 else None

sent_cues = {}
for i in range(N):
    si = tok_sent[i]
    j = s2c.get(i)
    if j is None: continue
    ci = cue_idx[j]
    if si not in sent_cues: sent_cues[si] = (ci, ci)
    a, b = sent_cues[si]
    sent_cues[si] = (min(a, ci), max(b, ci))

# 每句首末 token 索引 + 在 cue 空間的 token 範圍
sent_first, sent_last = {}, {}
for i in range(N):
    si = tok_sent[i]
    if si not in sent_first: sent_first[si] = i
    sent_last[si] = i
sent_j = {}
for i in range(N):
    si = tok_sent[i]; j = s2c.get(i)
    if j is None: continue
    if si not in sent_j: sent_j[si] = (j, j)
    a, b = sent_j[si]; sent_j[si] = (min(a, j), max(b, j))

cue_token_count = [len(t.split()) for (_, _, t) in cues]
cue_token_start = []
gi = 0
for n in cue_token_count:
    cue_token_start.append(gi); gi += n

def prop_time(j):  # 依 token 在 cue 內的比例給時間（Whisper 失靈時的備援）
    ci = cue_idx[j]
    lo, hi, _ = cues[ci]
    n = cue_token_count[ci]
    local = j - cue_token_start[ci]
    return lo + (local + 0.5) / n * (hi - lo)

r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                    "-of", "csv=p=0", VIDEO], capture_output=True, text=True, check=True)
video_dur = float(r.stdout.strip())

# 每句時間：Whisper 若在 cue 範圍內就信它,否則用比例備援
sent_start, sent_end = [], []
for si in range(len(sents)):
    fi = sent_first[si]; li = sent_last[si]
    ws = t_start(fi); we = t_end(li)
    lo, hi = 0.0, video_dur
    if si in sent_cues:
        ca, cb = sent_cues[si]; lo, hi = cues[ca][0], cues[cb][1]
    ps = pe = None
    if si in sent_j:
        jf, jl = sent_j[si]; ps = prop_time(jf); pe = prop_time(jl)
    start = ws if (ws is not None and lo <= ws <= hi) else (ps if ps is not None else lo)
    end   = we if (we is not None and lo <= we <= hi) else (pe if pe is not None else hi)
    sent_start.append(start); sent_end.append(end)

# 單調化：起點非遞減、前句不侵後句、時長為正
for i in range(1, len(sents)):
    if sent_start[i] < sent_start[i - 1]:
        sent_start[i] = sent_start[i - 1]
    if sent_end[i - 1] > sent_start[i]:
        sent_end[i - 1] = sent_start[i]
    if sent_end[i] <= sent_start[i]:
        sent_end[i] = sent_start[i] + 0.3
for i in range(len(sents)):
    sent_start[i] = max(0.0, sent_start[i]); sent_end[i] = min(sent_end[i], video_dur)

os.makedirs(OUT, exist_ok=True)
if any(name.endswith(".mp3") for name in os.listdir(OUT)):
    sys.exit("Output directory already contains MP3 files. Use a new directory for another segmentation version.")
clips = []
for i in range(len(sents)):
    cs = max(0.0, sent_start[i] - LEAD)
    ce = sent_end[i] + TAIL
    if i < len(sents) - 1:
        ce = min(ce, sent_start[i + 1] + BLEED)
    ce = min(ce, video_dur)
    clips.append((cs, ce))

with open(os.path.join(OUT, "index.md"), "w", encoding="utf-8") as f:
    f.write("# Repeat-after 音檔索引\n\n")
    f.write(f"共 {len(sents)} 句。檔名 = 句號（001.mp3 … {len(sents):03d}.mp3）。\n")
    f.write(f"語意斷句版（重切）。切點 = [句首-{LEAD:.2f}s, 句尾+{TAIL:.2f}s]。\n\n")
    for i, s in enumerate(sents, 1):
        ss = sent_start[i - 1]
        mm, ss2 = divmod(int(ss), 60)
        f.write(f"{i:03d} | {mm:02d}:{ss - mm*60:05.2f} | {s}\n")

fd, tmp_wav = tempfile.mkstemp(prefix="loop-", suffix=".wav")
os.close(fd)
print("decoding audio ->", tmp_wav)
subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", VIDEO, "-vn", "-ac", "1", "-ar", "44100", tmp_wav], check=True)

print("cutting", len(sents), "clips...")
for i, (cs, ce) in enumerate(clips, 1):
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-ss", f"{cs:.3f}", "-i", tmp_wav, "-t", f"{ce - cs:.3f}",
                    "-c:a", "libmp3lame", "-b:a", "96k",
                    os.path.join(OUT, f"{i:03d}.mp3")], check=True)

os.remove(tmp_wav)
made = sorted(x for x in os.listdir(OUT) if x.endswith(".mp3"))
print("mp3 files made:", len(made))
