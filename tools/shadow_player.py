#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Terminal repeat-after player. Space: play/pause; arrows: sentence/speed; t: text; q: quit. Always pass separate clip and log directories.
Usage: python tools/shadow_player.py SENTENCE_DIR LOG_DIR
"""
import curses
import json
import os
import shutil
import subprocess
import sys
import time
import unicodedata
from datetime import datetime



def load_sentences(d):
    """讀 index.md，回傳依序的句子文字 list。"""
    with open(os.path.join(d, "index.md"), encoding="utf-8") as f:
        lines = f.read().splitlines()
    sents = []
    for ln in lines:
        parts = ln.split("|")
        if len(parts) < 3:
            continue
        head = parts[0].strip()
        if not head.isdigit():
            continue
        text = "|".join(parts[2:]).strip()
        if text:
            sents.append(text)
    return sents


def audio_path(d, idx):
    return os.path.join(d, f"{idx:03d}.mp3")


def char_width(ch):
    if unicodedata.east_asian_width(ch) in ("F", "W"):
        return 2
    return 1


def wrap(text, width):
    """按「顯示寬度」換行（中日韓算 2 格）。"""
    out = []
    for para in text.split("\n"):
        cur, w_used = "", 0
        for ch in para:
            cw = char_width(ch)
            if w_used + cw > width:
                out.append(cur)
                cur, w_used = "", 0
            cur += ch
            w_used += cw
        if cur:
            out.append(cur)
    return out


def disp_width(s):
    return sum(char_width(ch) for ch in s)


def center_x(w, text):
    return max(1, (w - disp_width(text)) // 2)


def main(stdscr, d, log_dir):
    sents = load_sentences(d)
    if not sents:
        return
    n = len(sents)
    label = os.path.basename(os.path.normpath(d))

    os.makedirs(log_dir, exist_ok=True)
    log_path = os.path.join(log_dir, "shadow_log.jsonl")
    logf = open(log_path, "a", encoding="utf-8")

    def log(ev):
        ev.setdefault("show_text", show_text)
        ev["ts"] = datetime.now().isoformat(timespec="seconds")
        logf.write(json.dumps(ev, ensure_ascii=False) + "\n")
        logf.flush()

    curses.curs_set(0)
    stdscr.timeout(100)  # 100ms 輪詢，用來偵測音檔自然播完

    state_path = os.path.join(log_dir, "shadow_state.json")
    idx = 0
    loop = 0
    if os.path.exists(state_path):
        try:
            with open(state_path, encoding="utf-8") as f:
                st = json.load(f)
            idx = max(0, min(int(st.get("idx", 0)), n - 1))
            loop = int(st.get("loop", 0))
        except Exception:
            pass
    def save_state():
        with open(state_path, "w", encoding="utf-8") as f:
            json.dump({"idx": idx, "loop": loop}, f)

    loop_start = time.time()
    plays = {}
    total_plays = 0
    # 從 log 讀出歷史累計：每句播過幾次、總共播過幾次
    if os.path.exists(log_path):
        try:
            with open(log_path, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        ev = json.loads(line)
                    except Exception:
                        continue
                    if ev.get("event") == "play":
                        k = int(ev.get("idx", 0)) - 1
                        plays[k] = plays.get(k, 0) + 1
                        total_plays += 1
        except Exception:
            pass
    proc = None
    playing_idx = None
    play_start = None
    play_offset = 0.0
    resume_pos = 0.0
    show_text = True
    speed = 1.0

    def stop_play(log_event=True, rate=None):
        nonlocal proc, playing_idx, play_start, resume_pos
        if proc and proc.poll() is None:
            r = speed if rate is None else rate
            elapsed = time.time() - play_start if play_start else 0.0
            resume_pos = play_offset + elapsed * r
            proc.terminate()
            if log_event:
                log({"event": "stop", "idx": playing_idx + 1, "dur_s": round(elapsed, 2), "rate": r})
        proc = None
        playing_idx = None
        play_start = None

    def start_play():
        nonlocal proc, playing_idx, play_start, play_offset, total_plays
        p = audio_path(d, idx + 1)
        if os.path.exists(p):
            proc = subprocess.Popen(
                ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet",
                 "-ss", f"{resume_pos:.2f}", "-af", f"atempo={speed:.2f}", p],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            play_start = time.time()
            play_offset = resume_pos
            plays[idx] = plays.get(idx, 0) + 1
            total_plays += 1
            playing_idx = idx
            log({"event": "play", "idx": idx + 1, "count": plays[idx], "rate": speed})

    log({"event": "session_start", "total_sentences": n, "resume_from": idx + 1})

    while True:
        # 音檔自然播完？
        if proc and proc.poll() is not None:
            dur = time.time() - play_start if play_start else 0
            log({"event": "complete", "idx": playing_idx + 1, "dur_s": round(dur, 2), "rate": speed})
            proc = None
            playing_idx = None
            play_start = None
            resume_pos = 0.0

        h, w = stdscr.getmaxyx()
        stdscr.erase()
        rule = "─" * (w - 2)
        y = 0
        try:
            stdscr.addstr(y, 1, rule, curses.A_DIM); y += 2

            title = f"{label} · {idx + 1:03d} / {n}"
            stdscr.addstr(y, center_x(w, title), title, curses.A_BOLD); y += 2

            stats = f"Loops {loop} · This sentence {plays.get(idx, 0)} plays · Total {total_plays}"
            stdscr.addstr(y, center_x(w, stats), stats, curses.A_DIM); y += 2

            if show_text:
                for ln in wrap(sents[idx], max(w - 8, 12)):
                    stdscr.addstr(y, 4, ln); y += 1
            else:
                msg = "(Text hidden; press t)"
                stdscr.addstr(y, center_x(w, msg), msg, curses.A_DIM); y += 1
            y += 2

            stdscr.addstr(y, 1, rule, curses.A_DIM); y += 1

            playing = proc is not None and proc.poll() is None
            status = "[Playing ▶]" if playing else "[Stopped ■]"
            ctrl = f"{status}    Space=play/pause    ←/→=sentence    ↑/↓=speed {speed:.2f}x    t=text    q=quit"
            stdscr.addstr(y, center_x(w, ctrl), ctrl, curses.A_DIM)
        except curses.error:
            pass
        stdscr.refresh()

        key = stdscr.getch()
        if key == -1:
            continue

        if key in (ord("q"), ord("Q")):
            if proc and proc.poll() is None:
                proc.terminate()
            break
        elif key in (ord("t"), ord("T")):
            show_text = not show_text
        elif key == ord(" "):
            if proc and proc.poll() is None:
                stop_play()
            else:
                start_play()
        elif key == curses.KEY_RIGHT:
            stop_play(log_event=False)
            resume_pos = 0.0
            old = idx
            if idx == n - 1:
                dur = time.time() - loop_start
                loop += 1
                log({"event": "loop_end", "loop": loop, "dur_s": round(dur, 2)})
                loop_start = time.time()
                idx = 0
            else:
                idx += 1
            save_state()
            log({"event": "next", "from": old + 1, "to": idx + 1})
        elif key == curses.KEY_LEFT:
            stop_play(log_event=False)
            resume_pos = 0.0
            old = idx
            idx = (idx - 1) % n
            save_state()
            log({"event": "prev", "from": old + 1, "to": idx + 1})
        elif key in (curses.KEY_UP, curses.KEY_DOWN):
            old_speed = speed
            if key == curses.KEY_UP:
                speed = min(1.0, round(speed + 0.05, 2))
            else:
                speed = max(0.5, round(speed - 0.05, 2))
            if speed != old_speed:
                log({"event": "speed", "rate": speed})
                if proc and proc.poll() is None:
                    stop_play(log_event=False, rate=old_speed)
                    start_play()

    total_dur = time.time() - loop_start
    log({
        "event": "session_end",
        "total_plays": total_plays,
        "plays_by_idx": {str(k + 1): v for k, v in sorted(plays.items())},
        "session_dur_s": round(total_dur, 2),
        "last_idx": idx + 1,
    })
    save_state()
    logf.close()


if __name__ == "__main__":
    if len(sys.argv) != 3 or "--help" in sys.argv:
        print("Usage: python tools/shadow_player.py SENTENCE_DIR LOG_DIR")
        sys.exit(0 if "--help" in sys.argv else 2)
    d = sys.argv[1]
    d = os.path.expanduser(d)
    log_dir = sys.argv[2]
    log_dir = os.path.expanduser(log_dir)
    if not shutil.which("ffplay"):
        sys.exit("ffplay not found on PATH; install FFmpeg with ffplay.")
    if not os.path.isfile(os.path.join(d, "index.md")):
        sys.exit("Missing index.md in sentence directory.")
    curses.wrapper(main, d, log_dir)
    print("Log saved →", os.path.join(log_dir, "shadow_log.jsonl"))
