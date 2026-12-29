#!/usr/bin/env python3
"""Check that the reviewed sentence list preserves source words and order."""
import argparse
import re
from pathlib import Path

def tokens(text):
    return re.findall(r"[^\W_]+(?:'[^\W_]+)*", text.replace("’", "'").casefold())

def validate(srt, reviewed):
    source = []
    for block in re.split(r"\n\s*\n", Path(srt).read_text(encoding="utf-8-sig").strip()):
        lines = block.splitlines()
        if len(lines) < 3 or not lines[0].strip().isdigit() or "-->" not in lines[1]:
            raise ValueError("Malformed SRT cue")
        text = " ".join(lines[2:]).strip()
        if not text.startswith("♪"):
            source.extend(tokens(text))
    result = []
    count = 0
    for line in Path(reviewed).read_text(encoding="utf-8-sig").splitlines():
        fields = line.split("|", 2)
        if not fields[0].strip().isdigit():
            continue
        count += 1
        if len(fields) != 3 or int(fields[0]) != count or not tokens(fields[2]):
            raise ValueError(f"Invalid reviewed row {count}")
        result.extend(tokens(fields[2]))
    if not source or not result:
        raise ValueError("Source or reviewed list is empty")
    if source != result:
        position = next((i for i, (x, y) in enumerate(zip(source, result), 1) if x != y),
                        min(len(source), len(result)) + 1)
        raise ValueError(f"Word sequence mismatch at token {position}; source={len(source)}, review={len(result)}")
    return count, len(source)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("srt")
    parser.add_argument("reviewed")
    args = parser.parse_args()
    try:
        count, words = validate(args.srt, args.reviewed)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"Validation failed: {exc}\n")
    print(f"Validated {count} sentences, {words} words. Timing and semantic boundaries still need review.")
