#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Summarize playback logs. Playback counts and durations are activity metrics, not proficiency measurements.
Usage: python tools/analyze_shadow_log.py LOG_JSONL
"""
import json
import os
import sys
from collections import Counter, defaultdict



def fmt_sec(s):
    m, s = divmod(int(s), 60)
    h, m = divmod(m, 60)
    if h:
        return f"{h}h{m:02d}m{s:02d}s"
    return f"{m}m{s:02d}s"


def analyze(path):
    events = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                events.append(json.loads(line))

    plays = [e for e in events if e["event"] == "play"]
    listens = [e for e in events if e["event"] in ("complete", "stop")]
    loops = [e for e in events if e["event"] == "loop_end"]
    sessions = [e for e in events if e["event"] == "session_start"]

    play_count = Counter(e["idx"] for e in plays)
    time_by_idx = defaultdict(float)
    for e in listens:
        time_by_idx[e["idx"]] += e.get("dur_s", 0)

    rate_count = Counter(round(e.get("rate", 1.0), 2) for e in plays)
    avg_rate = sum(e.get("rate", 1.0) for e in plays) / len(plays) if plays else 0.0
    slow_by_idx = Counter(e["idx"] for e in plays if e.get("rate", 1.0) < 1.0)

    stop_count = Counter(e["idx"] for e in events if e["event"] == "stop")
    comp_count = Counter(e["idx"] for e in events if e["event"] == "complete")
    interrupt = []
    for idx in set(stop_count) | set(comp_count):
        s = stop_count[idx]
        c = comp_count[idx]
        tot = s + c
        if tot >= 8:
            interrupt.append((idx, s, c, s / tot))
    interrupt.sort(key=lambda x: -x[3])

    total_time = sum(time_by_idx.values())

    print("=" * 46)
    print("  跟讀訓練分析")
    print("=" * 46)
    print(f"session 數    : {len(sessions)}")
    print(f"總播放次數    : {len(plays)}")
    print(f"總聽時長      : {fmt_sec(total_time)}")
    print(f"完成圈數      : {len(loops)}")
    if loops:
        # 每圈「實際聽時長」= 該圈內 complete/stop 的 dur_s 加總。
        # 不直接用 loop_end.dur_s（那是牆上時鐘，程式跨天開著會灌進 idle 時間，不可信）。
        bounds = [i for i, e in enumerate(events) if e["event"] == "loop_end"]
        loop_listen = []
        prev = 0
        for b in bounds:
            d = sum(e.get("dur_s", 0) for e in events[prev:b] if e["event"] in ("complete", "stop"))
            loop_listen.append(d)
            prev = b + 1
        d = sum(e.get("dur_s", 0) for e in events[prev:] if e["event"] in ("complete", "stop"))
        if d > 0:
            loop_listen.append(d)
        print(f"每圈聽時長    : {', '.join(fmt_sec(x) for x in loop_listen)}")
        if len(loop_listen) >= 2:
            first, last = loop_listen[0], loop_listen[-1]
            diff = first - last
            arrow = "變快" if diff > 0 else ("變慢" if diff < 0 else "持平")
            print(f"第一圈→最後一圈: {fmt_sec(first)} → {fmt_sec(last)}（{arrow}）")

    print()
    print("── 重播最多的句子（供回顧）──")
    for idx, cnt in play_count.most_common(10):
        print(f"  #{idx:03d}  播了 {cnt} 次  累計 {fmt_sec(time_by_idx[idx])}")

    print()
    print("── 中斷指標（中斷率＝stop/(stop+complete)）──")
    print("  重播及中斷率僅為行為指標，可能有多種原因。")
    for idx, s, c, r in interrupt[:10]:
        print(f"  #{idx:03d}  中斷率 {r:.0%}  (停 {s} 次 / 完成 {c} 次)")

    print()
    print("── 花最多時間的句子 ──")
    for idx, t in sorted(time_by_idx.items(), key=lambda x: -x[1])[:10]:
        print(f"  #{idx:03d}  {fmt_sec(t)}  (播 {play_count.get(idx, 0)} 次)")

    print()
    print("── 語速分析 ──")
    print(f"平均語速      : {avg_rate:.2f}x")
    print("各語速播放次數:")
    for r, c in sorted(rate_count.items()):
        print(f"  {r:.2f}x  {c} 次")
    if slow_by_idx:
        print("慢速(＜1x)播最多的句子（＝放慢才跟得上）:")
        for idx, cnt in slow_by_idx.most_common(10):
            print(f"  #{idx:03d}  慢速播 {cnt} 次")
    else:
        print("（尚無慢速播放紀錄）")


if __name__ == "__main__":
    if len(sys.argv) != 2 or "--help" in sys.argv:
        print("Usage: python tools/analyze_shadow_log.py LOG_JSONL")
        sys.exit(0 if "--help" in sys.argv else 2)
    path = sys.argv[1]
    if not os.path.exists(path):
        print(f"找不到 log：{path}")
        print("先跑 shadow_player.py 產生 log。")
        sys.exit(1)
    analyze(path)
