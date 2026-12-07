#!/usr/bin/env python3
"""Print "<I> <TP> <LRA>" for a media file using ffmpeg's EBU R128 meter.

    python3 tools/measure-loudness.py paan-bata.mp4
"""
import re, subprocess, sys, json

def measure(path):
    p = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", path,
         "-af", "loudnorm=print_format=json", "-f", "null", "-"],
        capture_output=True, text=True, errors="replace")
    m = re.search(r'\{[^{}]*"input_i"[^{}]*\}', p.stderr, re.S)
    if not m:
        raise SystemExit(f"could not measure {path}\n{p.stderr[-2000:]}")
    d = json.loads(m.group(0))
    return float(d["input_i"]), float(d["input_tp"]), float(d["input_lra"])

if __name__ == "__main__":
    i, tp, lra = measure(sys.argv[1])
    print(f"{i} {tp} {lra}")
