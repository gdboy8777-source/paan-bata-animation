"""Procedurally synthesises every ambience / foley / music bed the film asks for.
   Run:  python3 tools/make_sfx.py   (needs numpy)  ->  public/sfx/*.wav  (then encoded to mp3 with ffmpeg)
"""
import numpy as np, wave, os, sys
SR = 22050
rng = np.random.default_rng(7)
out = sys.argv[1] if len(sys.argv) > 1 else "public/sfx"
os.makedirs(out, exist_ok=True)

def t(sec): return np.arange(int(sec * SR)) / SR
def noise(sec): return rng.standard_normal(int(sec * SR))
def band(x, lo, hi):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR)
    m = ((f >= lo) & (f <= hi)).astype(float)
    k = max(1, int(len(f) * 0.002)); m = np.convolve(m, np.ones(k) / k, "same")
    return np.fft.irfft(X * m, len(x))
def env(n, a=0.005, d=0.1):
    e = np.exp(-np.arange(n) / SR / d); at = int(a * SR)
    if at > 0: e[:at] *= np.linspace(0, 1, at)
    return e
def norm(x, peak=0.9): return x / (np.max(np.abs(x)) + 1e-9) * peak
def place(buf, snd, at):
    i = int(at * SR); j = min(len(buf), i + len(snd))
    if i < len(buf): buf[i:j] += snd[:j - i]
def loopfix(x, fade=1.0):
    n = int(fade * SR); y = x[:-n].copy()
    y[:n] = y[:n] * np.linspace(0, 1, n) + x[-n:] * np.linspace(1, 0, n)
    return y
def save(name, x, peak=0.9):
    x = norm(x, peak); d = (x * 32767).astype("<i2")
    with wave.open(f"{out}/{name}.wav", "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(d.tobytes())
def tone(f, sec, a=0.01, d=0.3, harm=(1,), amp=(1,)):
    tt = t(sec); y = sum(A * np.sin(2 * np.pi * f * h * tt) for h, A in zip(harm, amp))
    return y * env(len(tt), a, d)

# ---------- ambiences (loops) ----------
def amb_day():
    L = 14; x = band(noise(L + 1), 80, 700) * 0.5 + band(noise(L + 1), 700, 2500) * 0.12
    x *= 0.6 + 0.4 * np.sin(2 * np.pi * t(L + 1) / 9)
    for k in range(7):
        at = rng.uniform(0.5, L - 1); f0 = rng.uniform(2600, 4200)
        for n in range(rng.integers(2, 5)):
            tt = t(0.12); ch = np.sin(2 * np.pi * (f0 + 600 * np.sin(tt * 40)) * tt) * np.sin(np.pi * tt / 0.12)
            place(x, ch * 0.1, at + n * 0.16)
    return loopfix(x)
def amb_room():
    L = 12; x = band(noise(L + 1), 40, 220) * 0.9 + band(noise(L + 1), 300, 1200) * 0.05
    x += 0.04 * np.sin(2 * np.pi * 50 * t(L + 1))
    return loopfix(x)
def amb_kitchen():
    L = 12; x = band(noise(L + 1), 40, 260) * 0.6
    sz = band(noise(L + 1), 3000, 8000) * (0.5 + 0.5 * np.abs(band(noise(L + 1), 1, 14)) / 0.02 * 0.02)
    x += sz * 0.08
    for k in range(30):
        place(x, band(noise(0.03), 500, 4000) * env(int(0.03 * SR), 0.001, 0.01) * rng.uniform(0.2, 0.6), rng.uniform(0, L))
    return loopfix(x)
def amb_night():
    L = 12; x = band(noise(L + 1), 60, 500) * 0.35
    for ch in range(3):
        f0 = 4300 + ch * 260; rate = 3.2 + ch * 0.35; tt = t(L + 1)
        gate = (np.sin(2 * np.pi * rate * tt) > 0.2).astype(float) * (np.sin(2 * np.pi * (rate / 9) * tt + ch) > -0.3)
        gate = np.convolve(gate, np.ones(60) / 60, "same")
        x += np.sin(2 * np.pi * f0 * tt) * gate * 0.07
    return loopfix(x)
def amb_crowd():
    L = 12; x = np.zeros(int((L + 1) * SR))
    for v in range(6):
        n = band(noise(L + 1), 180 + 40 * v, 900 + 120 * v)
        m = np.abs(np.sin(2 * np.pi * (3.5 + v * 0.7) * t(L + 1) + v)) ** 1.5
        x += n * m * (0.5 + 0.5 * np.sin(2 * np.pi * t(L + 1) / (5 + v)))
    return loopfix(x)
def music(notes_pad, melody, bpm_len=24, tempo=0.9):
    L = bpm_len; x = np.zeros(int((L + 2) * SR)); tt = t(L + 2)
    for i, f in enumerate(notes_pad):
        x += np.sin(2 * np.pi * f * tt + i) * (0.55 + 0.45 * np.sin(2 * np.pi * tt / (8 + i * 1.7))) * 0.25
        x += np.sin(2 * np.pi * f * 2.003 * tt) * 0.05
    for i, (f, dur) in enumerate(melody):
        at = i * tempo * 3
        if at > L: break
        n = t(dur); vib = np.sin(2 * np.pi * 5.2 * n) * 4 * np.minimum(1, n / 0.5)
        y = np.sin(2 * np.pi * (f + vib) * n) + 0.25 * np.sin(2 * np.pi * 2 * f * n)
        y *= np.sin(np.pi * np.minimum(1, n / dur)) ** 0.8 * 0.35
        place(x, y, at)
    return loopfix(x, 2.0)
def music_sad():
    A = 220; pad = [A / 2, A, A * 1.1892 , A * 1.4983]  # A minor
    mel = [(440, 2.8), (392, 2.6), (329.6, 3.2), (349.2, 2.6), (329.6, 2.8), (293.7, 3.4), (261.6, 3.0), (220, 3.8)]
    return music(pad, mel, 24, 1.0)
def music_tender():
    C = 261.6; pad = [C / 2, C, C * 1.25992, C * 1.4983]
    mel = [(392, 2.6), (440, 2.6), (523.3, 3.0), (440, 2.4), (392, 3.0), (329.6, 3.2), (392, 2.8), (293.7, 3.8)]
    return music(pad, mel, 24, 1.05)

# ---------- foley (one-shots) ----------
def step_wood():
    n = int(0.28 * SR); x = tone(110, 0.28, 0.002, 0.06, (1, 2.1), (1, 0.3)) + band(noise(0.28), 300, 2200) * env(n, 0.001, 0.025) * 0.5
    return x
def step_dirt():
    n = int(0.3 * SR); return band(noise(0.3), 120, 1400) * env(n, 0.004, 0.05) + tone(70, 0.3, 0.003, 0.05) * 0.4
def sniff():
    x = np.zeros(int(0.9 * SR))
    for a in (0.0, 0.32):
        n = int(0.22 * SR); e = np.sin(np.pi * np.arange(n) / n) ** 1.5
        place(x, band(noise(0.22), 1500, 6500) * e, a)
    return x
def clap():
    x = np.zeros(int(1.4 * SR))
    for i, a in enumerate(np.arange(0, 1.2, 0.3)):
        n = int(0.12 * SR); place(x, band(noise(0.12), 800, 5000) * env(n, 0.0008, 0.018), a + rng.uniform(-0.01, 0.01))
    return x
def chop():
    x = np.zeros(int(1.2 * SR))
    for a in (0.0, 0.4, 0.8):
        place(x, tone(190, 0.15, 0.001, 0.03, (1, 2.4), (1, 0.4)) + band(noise(0.15), 600, 3500) * env(int(0.15 * SR), 0.0008, 0.015) * 0.7, a)
    return x
def rustle():
    n = int(1.3 * SR); m = np.abs(band(noise(1.3), 2, 30)); m /= m.max()
    return band(noise(1.3), 2000, 9000) * m * np.sin(np.pi * np.arange(n) / n)
def cluck(i):
    x = np.zeros(int(0.9 * SR)); base = [620, 700, 560][i]
    for k in range(3 + i):
        tt = t(0.11); f = base * (1 + 0.5 * np.exp(-tt * 18)) * (1 + 0.04 * k)
        y = (np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.4 * np.sin(4 * np.pi * np.cumsum(f) / SR)) * np.sin(np.pi * tt / 0.11)
        place(x, y * 0.5, 0.05 + k * (0.13 + 0.02 * i))
    return x
def clink():
    return tone(2350, 0.9, 0.001, 0.22, (1, 1.5, 2.76), (1, 0.5, 0.3)) + tone(3100, 0.9, 0.001, 0.1) * 0.4
def pour():
    n = int(2.2 * SR); base = band(noise(2.2), 900, 3600) * 0.6
    bub = np.zeros(n)
    for _ in range(40):
        f = rng.uniform(600, 1800); tt = t(0.05); place(bub, np.sin(2 * np.pi * f * (1 + 2 * tt) * tt) * np.sin(np.pi * tt / 0.05) * 0.3, rng.uniform(0, 2.1))
    return (base + bub) * np.sin(np.pi * np.arange(n) / n) ** 0.5
def bangle():
    x = np.zeros(int(1.6 * SR))
    for a in (0, 0.07, 0.15, 0.24, 0.4, 0.52):
        f = rng.uniform(2600, 3900); place(x, tone(f, 0.5, 0.001, 0.12, (1, 2.7), (1, 0.4)) * rng.uniform(0.3, 0.8), a)
    return x
def baby():
    x = np.zeros(int(3.2 * SR))
    for a in (0.1, 1.5):
        tt = t(1.1); f = 420 + 160 * np.sin(np.pi * tt / 1.1) - 60 * tt; f *= 1 + 0.03 * np.sin(2 * np.pi * 7 * tt)
        ph = 2 * np.pi * np.cumsum(f) / SR
        y = sum(np.sin(h * ph) / h ** 0.7 for h in range(1, 12))
        y = band(y, 300, 3500) * np.sin(np.pi * tt / 1.1) ** 0.6
        place(x, y * 0.5, a)
    return x
def door_close():
    n = int(0.9 * SR); return tone(80, 0.9, 0.002, 0.13, (1, 1.7), (1, 0.5)) + band(noise(0.9), 150, 1800) * env(n, 0.001, 0.05) * 0.7
def drop():
    x = np.zeros(int(1.0 * SR)); place(x, band(noise(0.3), 200, 2500) * env(int(0.3 * SR), 0.001, 0.04) * 0.5 + tone(240, 0.3, 0.001, 0.05) * 0.5, 0)
    place(x, band(noise(0.2), 300, 2500) * env(int(0.2 * SR), 0.001, 0.03) * 0.25, 0.23); return x
def wash():
    n = int(2.6 * SR); m = np.abs(band(noise(2.6), 1, 12)); m /= m.max()
    return (band(noise(2.6), 700, 5000) * (0.4 + 0.6 * m)) * np.sin(np.pi * np.arange(n) / n) ** 0.5

loops = dict(amb_day=amb_day, amb_room=amb_room, amb_kitchen=amb_kitchen, amb_night=amb_night, amb_crowd=amb_crowd, music_sad=music_sad, music_tender=music_tender)
shots = dict(step_wood=step_wood, step_dirt=step_dirt, sniff=sniff, clap=clap, chop=chop, rustle=rustle, cluck0=lambda: cluck(0), cluck1=lambda: cluck(1),
             cluck2=lambda: cluck(2), clink=clink, plate=lambda: tone(1480, 1.0, 0.001, 0.3, (1, 2.32, 4.1), (1, 0.45, 0.2)) + tone(150, 1.0, 0.001, 0.05) * 0.4,
             pour=pour, bangle=bangle, baby=baby, door_close=door_close, drop=drop, wash=wash)
for k, f in loops.items(): save(k, f(), 0.6)
for k, f in shots.items(): save(k, f(), 0.85)
print("ok", len(loops) + len(shots))
