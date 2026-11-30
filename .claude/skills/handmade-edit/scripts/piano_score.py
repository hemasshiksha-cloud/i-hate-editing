"""Sound E: original soft piano + string pad + film projector ambience, with voice ducking.

timeline.json keys: total, duck [[start, end]] (music lowered under speech),
chimes [t], swells [t] (string swell peaks), bpm (default 72)
Usage: python3 piano_score.py <work_dir> -> score.wav (music only; mix voice separately)
"""
import json, os, sys, wave
import numpy as np

WD = sys.argv[1]; tl = json.load(open(os.path.join(WD, "timeline.json")))
SR = 48000; DUR = tl["total"]; N = int(SR * DUR); t = np.arange(N) / SR
rng = np.random.default_rng(5)
def hz(m): return 440 * 2 ** ((m - 69) / 12)
def lp(x, a):
    y = np.empty_like(x); acc = 0.0; a = np.broadcast_to(a, x.shape)
    for i in range(len(x)): acc += a[i] * (x[i] - acc); y[i] = acc
    return y
def add(dst, sig, start, g):
    s = int(start * SR)
    if 0 <= s < N: L = min(len(sig), N - s); dst[s:s + L] += g * sig[:L]

def piano(m, dur=2.6, vel=1.0):
    f = hz(m); L = int(dur * SR); tt = np.arange(L) / SR
    sig = np.zeros(L)
    for k, (h, g) in enumerate([(1, 1), (2, .45), (3, .22), (4, .12), (5, .06)]):
        inh = 1 + .0004 * h * h
        sig += g * np.sin(2 * np.pi * f * h * inh * tt) * np.exp(-tt * (1.6 + .9 * k))
    hammer = rng.standard_normal(min(L, 400)) * np.exp(-np.arange(min(L, 400)) / 60) * .05
    sig[:len(hammer)] += hammer
    return sig * vel * np.minimum(1, tt / .004)

BPM = tl.get("bpm", 72); beat = 60 / BPM; bar = 4 * beat
prog = [[48, 52, 55, 59, 64], [45, 52, 55, 60, 64], [41, 48, 53, 57, 64], [43, 50, 55, 59, 62]]  # Cmaj7 Am7 Fmaj7 G6
pno = np.zeros(N); strings = np.zeros(N); amb = np.zeros(N)

arp = [0, 2, 3, 4, 3, 2, 1, 2]
for b in range(int(DUR / bar) + 1):
    ch = prog[b % 4]; s0 = b * bar
    add(pno, piano(ch[0] - 12, 4.0, .9), s0, .16)
    for k in range(8):
        st = s0 + k * beat / 2
        if st < DUR - .3: add(pno, piano(ch[arp[k]] + 12, 2.2, .75 if k % 2 else .9), st + rng.uniform(0, .012), .10)
    # warm string pad (detuned saws, filtered, slow attack)
    e = min(N, int((s0 + bar + .6) * SR)); s = int(s0 * SR)
    if s < N:
        tt = np.arange(e - s) / SR; env = np.minimum(1, tt / 1.2) * np.clip((bar + .6 - tt) / .8, 0, 1)
        sig = np.zeros(e - s)
        for m in ch[1:]:
            for det in (-.1, 0, .1):
                ph = (hz(m) * 2 ** (det / 12) * tt) % 1; sig += (2 * ph - 1)
        strings[s:e] += lp(sig, .04) * env * .02

# string swells
for c in tl.get("swells", []):
    s = int((c - 2) * SR); L = int(3 * SR)
    if s < 0: continue
    L = min(L, N - s); tt = np.arange(L) / SR; env = np.sin(np.pi * np.clip(tt / 3, 0, 1)) ** 2
    strings[s:s + L] *= (1 + 1.2 * env)

# projector ambience: soft whirr + sprocket ticks at 24 fps
whirr = lp(rng.standard_normal(N), .015) * .02 * (1 + .2 * np.sin(2 * np.pi * 24 * t))
ticks = np.zeros(N); idx = (np.arange(0, DUR, 1 / 24) * SR).astype(int); ticks[idx[idx < N]] = rng.uniform(.3, .6, (idx < N).sum())
amb = whirr + lp(ticks, .3) * .03

chime = np.zeros(N)
for c in tl.get("chimes", []):
    s = int(c * SR); L = min(N - s, int(3 * SR)); tt = np.arange(L) / SR
    if L > 0:
        for m, g in [(84, 1), (91, .5), (96, .35)]: chime[s:s + L] += .05 * g * np.sin(2 * np.pi * hz(m) * tt) * np.exp(-tt * 1.6)

music = pno + strings
gain = np.ones(N)
for a, b in tl.get("duck", []):
    ramp = .6
    g = np.clip(np.minimum((t - a) / ramp, (b - t) / ramp), 0, 1)
    gain = np.minimum(gain, 1 - .82 * g)
out = music * gain + amb * .8 + chime
out *= np.minimum(1, t / .8) * np.minimum(1, (DUR - t) / 2.0)
out = np.tanh(out * 1.1) / 1.1
st = np.stack([out, np.roll(out, 300) * .97], 1)
pcm = (st / np.max(np.abs(st)) * .85 * 32767).astype(np.int16)
with wave.open(os.path.join(WD, "score.wav"), "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
print("piano score", round(DUR, 2), "s")
