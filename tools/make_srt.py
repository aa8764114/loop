# -*- coding: utf-8 -*-
"""Build SRT from timing JSON and one text line per caption.
Usage: python tools/make_srt.py POPUPS_JSON LINES_TXT OUT_SRT
"""
import io, json, sys

def fmt_time(t):
    ms = int(round(t * 1000)); h, rem = divmod(ms, 3600000); m, rem = divmod(rem, 60000); s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

if len(sys.argv) != 4 or "--help" in sys.argv:
    print("Usage: python tools/make_srt.py POPUPS_JSON LINES_TXT OUT_SRT")
    sys.exit(0 if "--help" in sys.argv else 2)
popups = json.load(open(sys.argv[1], encoding='utf-8'))
textfile = sys.argv[2]
out = sys.argv[3]

lines = io.open(textfile, encoding="utf-8").read().strip("\n").split("\n")
assert len(lines) == len(popups), f"行數 {len(lines)} != 幕數 {len(popups)}"

with io.open(out, "w", encoding="utf-8") as f:
    for i, (row, txt) in enumerate(zip(popups, lines), 1):
        f.write(f"{i}\n{fmt_time(row['start'])} --> {fmt_time(row['end'])}\n{txt.strip()}\n\n")
print("wrote", out, "blocks:", len(popups))
