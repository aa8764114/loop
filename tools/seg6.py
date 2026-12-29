# -*- coding: utf-8 -*-
"""Align corrected English SRT text with word timestamps and write caption timing JSON.
Usage: python tools/seg6.py EN_SRT WORDS_JSON POPUPS_JSON
"""
import io, json, re, sys, unicodedata
from difflib import SequenceMatcher

if len(sys.argv) != 4 or "--help" in sys.argv:
    print("Usage: python tools/seg6.py EN_SRT WORDS_JSON POPUPS_JSON")
    sys.exit(0 if "--help" in sys.argv else 2)
EN = sys.argv[1]
WORDS = sys.argv[2]
OUT = sys.argv[3]

def norm(t):
    t = t.lower()
    t = "".join(ch for ch in unicodedata.normalize("NFKD", t) if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9']", "", t)

# --- 讀英文 token 串(把 srt 每幕文字依序攤平成一串字) ---
raw = io.open(EN, encoding="utf-8").read()
toks = []
for chunk in raw.strip("\n").split("\n\n"):
    ls = chunk.strip().split("\n")
    if len(ls) >= 3:
        txt = " ".join(ls[2:]).strip()
        if txt.startswith("♪"):
            continue
        for w in txt.split():
            toks.append(w)
N = len(toks)

# --- 對齊到 Whisper 逐字時間 ---
words = json.load(open(WORDS))
sm = SequenceMatcher(None, [norm(t) for t in toks], [norm(w["text"]) for w in words], autojunk=False)
pairs = {}
for tag, i1, i2, j1, j2 in sm.get_opcodes():
    if tag == "equal":
        for off in range(i2 - i1): pairs[i1 + off] = j1 + off
    elif tag == "replace":
        for off in range(i2 - i1): pairs[i1 + off] = (j1 + min(off, max(0, j2 - j1) - 1)) if j2 > j1 else None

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

# --- 邊界分數 ---
TERM = re.compile(r"[.!?…]\"?$")
CONN = {"and", "but", "so", "because", "when", "where", "which", "who", "before", "after",
        "although", "though", "while", "until", "if", "then", "or", "yet", "however"}
DANGLING = {"to", "the", "a", "an", "and", "of", "my", "your", "in", "on", "at", "for", "with",
            "that", "from", "by", "as", "this", "is", "are", "was", "were", "be", "been", "it",
            "it's", "i", "i'm", "i've", "i'll", "we", "we're", "we've", "you", "you're", "you've",
            "they", "their", "so", "but", "because", "when", "which", "where", "who", "if", "though",
            "although", "while", "until", "then", "just", "really", "have", "has", "had", "would",
            "should", "could", "what", "how", "why", "get", "got", "now", "also", "must"}

score = [-1] * N
for i in range(N):
    if TERM.search(toks[i]) or (pairs.get(i) is not None and TERM.search(words[pairs[i]]["text"])):
        score[i] = 4
for i in range(N - 1):
    if score[i] < 0 and toks[i].endswith(","):
        score[i] = 3
    if score[i] < 0 and norm(toks[i + 1]) in CONN:
        score[i] = 2
    if score[i] < 0 and tj(i) and tj(i + 1) and (t_start(i + 1) - t_end(i)) >= 0.5:
        score[i] = 1

# --- 貪婪切幕: 從每幕起點挑「最接近 TARGET 的可斷點」 ---
TARGET = 4.3
def pick_end(st):
    stt = t_start(st)
    best = None; bestkey = None
    for e in range(st, N - 1):
        dur = t_start(e + 1) - stt
        if dur > 6.2:
            break
        if score[e] <= 0:
            continue
        if score[e] == 4 and dur < 1.2:
            continue
        if score[e] < 4 and dur < 2.4:
            continue
        if e - st + 1 > 26:
            continue
        key = (abs(dur - TARGET), -score[e])
        if bestkey is None or key < bestkey:
            bestkey = key; best = e
    return best

bounds = [0]
while bounds[-1] < N:
    e = pick_end(bounds[-1])
    if e is None:
        s = bounds[-1]
        e = s
        while e < N - 1 and (e - s + 1) < 28 and t_end(e + 1) - t_start(s) <= 6.4:
            e += 1
    bounds.append(e + 1)
ranges = [(bounds[k], bounds[k + 1] - 1) for k in range(len(bounds) - 1)]
assert ranges[-1][1] == N - 1
assert all(ranges[k][1] + 1 == ranges[k + 1][0] for k in range(len(ranges) - 1))

# --- 修幕尾: 結尾若是功能字,向下一幕借 token(直到整個分割不再有爛尾) ---
changed = True
while changed:
    changed = False
    k = 0
    while k < len(ranges) - 1:
        s, e = ranges[k]
        if norm(toks[e]) in DANGLING:
            ns, ne = ranges[k + 1]
            if ne - ns >= 1:
                ranges[k] = (s, e + 1)        # 借走下一幕第一個 token
                ranges[k + 1] = (ns + 1, ne)
            else:
                ranges[k] = (s, ne)           # 下一幕只有一個 token:直接併入
                del ranges[k + 1]
            changed = True
            continue                            # 同一幕可能借完還是爛尾,不跳過
        k += 1

# --- 合併 <1s 的碎幕到上一幕 ---
k = 1
while k < len(ranges):
    s, e = ranges[k]
    if t_end(e) - t_start(s) < 1.0:
        ps, pe = ranges[k - 1]
        ranges[k - 1] = (ps, e)
        del ranges[k]
    else:
        k += 1

# --- 組 rows + 截短過長幕、避免重疊 ---
def fmt_time(t):
    ms = int(round(t * 1000)); h, rem = divmod(ms, 3600000); m, rem = divmod(rem, 60000); s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

rows = []
for s, e in ranges:
    txt = " ".join(toks[i] for i in range(s, e + 1)).strip()
    txt = re.sub(r"\s+([,.;:!?…])", r"\1", txt).strip()
    rows.append({"start": t_start(s), "end": t_end(e), "text": txt, "s": s, "e": e})
for k in range(len(rows)):
    if rows[k]["end"] - rows[k]["start"] > 6.5:
        rows[k]["end"] = rows[k]["start"] + 6.5
    if k + 1 < len(rows):
        rows[k]["end"] = min(rows[k]["end"], rows[k + 1]["start"] - 0.05)

# --- 檢查: 覆蓋完整、無重疊、無爛尾 ---
used = set()
for r in rows:
    for i in range(r["s"], r["e"] + 1): used.add(i)
assert used == set(range(N)), (len(used), N)

durs = sorted([r["end"] - r["start"] for r in rows], reverse=True)
print("popups:", len(rows), " cover:", len(used) == N)
print("dur top:", [round(d, 1) for d in durs[:8]])
print(">6.5:", sum(1 for d in durs if d > 6.5), " <1s:", sum(1 for d in durs if d < 1))
json.dump(rows, open(OUT, "w"), ensure_ascii=False, indent=1)
# dup 檢查(僅提示,真實重複如 "Let's go!"×2 會被誤報 → 需人工看)
for k in range(len(rows) - 1):
    a = rows[k]["text"]; b = rows[k + 1]["text"]
    if a and b:
        tail = set(a.split()[-4:])
        head = b.split()[:4]
        inter = [w for w in head if w in tail]
        if len(inter) >= 2:
            print("POSSIBLE DUP:", repr(a[-50:]), "||", repr(b[:50]))
# 爛尾 audit
bad = [r for r in rows if r["text"].split() and norm(r["text"].split()[-1]) in DANGLING]
print("dangling tails:", len(bad))
for r in bad: print("   !!", r["text"][:90])
