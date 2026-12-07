#!/usr/bin/env python3
"""loudnorm target -> gain in dB, clamped.  usage: loudness-gain.py -21.3 [-14]"""
import sys
target = float(sys.argv[2]) if len(sys.argv) > 2 else -14.0
print(round(max(-10.0, min(10.0, target - float(sys.argv[1]))), 2))
