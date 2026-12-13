"""Vriksh x Thanjavur Govt Blind School drive: FILM DIARY style, piano score, her real voice."""
import os, sys, json, math, random, subprocess
import multiprocessing as mp
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageEnhance
sys.path.insert(0, "/home/user/i-hate-editing/.claude/skills/handmade-edit/scripts")
from handmade import grain, clamp, prog, ease_out, ease_inout, place

W, H, FPS = 1080, 1920, 30
HERE = os.path.dirname(os.path.abspath(__file__))
F4 = os.path.join(os.path.dirname(HERE), "fonts4")
LOGO = "/home/user/i-hate-editing/.claude/skills/vriksh-reel/assets/vriksh_logo.jpg"
WORK = os.path.join(HERE, "work"); CL = os.path.join(WORK, "clips"); os.makedirs(CL, exist_ok=True)
def F(n, s): return ImageFont.truetype(os.path.join(F4, n + ".ttf"), s)

BG = (30, 23, 19); CREAM = (244, 232, 210); AMBER = (255, 150, 60); SOFT = (210, 196, 172)
WIN_X, WIN_W = 80, 920  # film window
SPEECH = 32.4

# ---------------- grade + film helpers ----------------
def grade(im):
    a = np.asarray(im.convert("RGB")).astype(np.float32) / 255
    a = a * .92 + .05                         # lifted blacks, soft highlights (film fade)
    a[..., 0] = a[..., 0] * 1.05 + .01; a[..., 2] = a[..., 2] * .9   # warm
    lum = a.mean(2, keepdims=True); a = lum + (a - lum) * .92
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))

def round_mask(w, h, r=22):
    m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], r, fill=255); return m

_strip = None
def film_bg(t):
    global _strip
    if _strip is None:
        im = Image.new("RGB", (W, H + 120), BG); d = ImageDraw.Draw(im)
        for y in range(0, H + 120, 60):
            for x0 in (22, W - 52): d.rounded_rectangle([x0, y + 14, x0 + 30, y + 44], 6, fill=(12, 9, 7))
        _strip = im
    off = int((t * 40) % 60)
    return _strip.crop((0, 60 - off, W, 60 - off + H)).convert("RGBA")

def text(txt, f, fill):
    b = f.getbbox(txt); im = Image.new("RGBA", (b[2] - b[0] + 20, b[3] - b[1] + 20), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((10 - b[0], 10 - b[1]), txt, font=f, fill=fill); return im

def fade_text(fr, spr, cx, cy, t, t0, d=.7, t1=None, rise=18):
    p = ease_out(prog(t, t0, d))
    if t1 is not None: p *= 1 - ease_in_out_out(prog(t, t1, .5))
    if p > 0: place(fr, spr, cx, cy + (1 - p) * rise, alpha=p)
def ease_in_out_out(x): return ease_inout(x)

def light_leak(fr, strength):
    if strength <= 0: return
    yy, xx = np.mgrid[0:H // 4, 0:W // 4].astype(np.float32)
    g = np.exp(-(((xx - W / 4 * .85) / 120) ** 2 + ((yy - H / 4 * .2) / 220) ** 2))
    a = np.clip(g * 255 * strength, 0, 255).astype(np.uint8)
    lay = Image.new("RGBA", (W // 4, H // 4), AMBER + (0,)); lay.putalpha(Image.fromarray(a))
    fr.alpha_composite(lay.resize((W, H), Image.BILINEAR))
    if strength > .6: fr.alpha_composite(Image.new("RGBA", (W, H), (255, 235, 200, int(200 * (strength - .6) / .4))))

def window(fr, img, y0, t, seed):
    """paste graded image into the film window with gate weave + flicker."""
    w = WIN_W; h = int(w * img.height / img.width)
    pic = grade(img.resize((w, h), Image.LANCZOS))
    r = random.Random(seed * 1000 + int(t * 24)); dx, dy = r.uniform(-1.5, 1.5), r.uniform(-1.5, 1.5)
    pic = ImageEnhance.Brightness(pic).enhance(1 + r.uniform(-.025, .025))
    pic = pic.convert("RGBA"); pic.putalpha(round_mask(w, h))
    fr.alpha_composite(pic, (int(WIN_X + dx), int(y0 + dy)))
    return h

def stamp(fr, x, y, txt="THANJAVUR  2026"):
    s = text(txt, F("vt323", 46), AMBER); glow = s.filter(ImageFilter.GaussianBlur(4))
    fr.alpha_composite(glow, (x - s.width, y)); fr.alpha_composite(s, (x - s.width, y))

# ---------------- face blur for the speaking girl ----------------
FACES = json.load(open(os.path.join(HERE, "faces.json")))
def face_track():
    n = len(FACES); out = [None] * n; last = None; lastk = -99
    for k in range(n):
        b = max(FACES[k], key=lambda q: q[2], default=None) if FACES[k] else None
        if b: out[k] = b; last, lastk = b, k
        elif last is not None and k - lastk <= 14: out[k] = last
    # fill backward too for short leading gaps
    nxt = None; nk = 10 ** 9
    for k in range(n - 1, -1, -1):
        if out[k] is not None and FACES[k]: nxt, nk = out[k], k
        elif out[k] is None and nxt is not None and nk - k <= 14: out[k] = nxt
    # smooth
    sm = []
    for k in range(n):
        if out[k] is None: sm.append(None); continue
        acc = [out[j] for j in range(max(0, k - 3), min(n, k + 4)) if out[j] is not None]
        sm.append([sum(v[i] for v in acc) / len(acc) for i in range(4)])
    return sm
TRACK = face_track()

def blur_faces(im, k):
    boxes = []
    if 0 <= k < len(TRACK) and TRACK[k]: boxes.append(TRACK[k])
    if 0 <= k < len(FACES): boxes += [b for b in FACES[k] if b[2] >= 100]
    if not boxes: return im
    bl = im.filter(ImageFilter.GaussianBlur(26)); m = Image.new("L", im.size, 0); d = ImageDraw.Draw(m)
    for x, y, w, h in boxes:
        cx, cy = x + w / 2, y + h * .45; rw, rh = w * .82, h * 1.0
        d.ellipse([cx - rw, cy - rh, cx + rw, cy + rh], fill=255)
    return Image.composite(bl, im, m.filter(ImageFilter.GaussianBlur(14)))

# ---------------- scenes ----------------
def still(path, box):
    return Image.open(os.path.join(HERE, path)).convert("RGB").crop(box)

def s_open():
    d = 3.6; ph = still("phB.png", (0, 40, 1000, 1340))
    t1 = text("100 herbal pads.", F("corm_i", 112), CREAM)
    t2 = text("one classroom in Thanjavur.", F("corm_i", 70), SOFT)
    sub = text("for the girls of the Govt Blind School", F("courier", 36), SOFT)
    def draw(t):
        fr = film_bg(t); z = 1.0 + .05 * t / d
        img = ph.resize((int(ph.width * z), int(ph.height * z)), Image.LANCZOS)
        img = img.crop(((img.width - ph.width) // 2, (img.height - ph.height) // 2, (img.width + ph.width) // 2, (img.height + ph.height) // 2))
        h = window(fr, img, 330, t, 1); stamp(fr, WIN_X + WIN_W - 24, 330 + h - 70)
        fade_text(fr, t1, W / 2, 150, t, .25); fade_text(fr, t2, W / 2, 255, t, .8)
        fade_text(fr, sub, W / 2, 330 + h + 70, t, 1.4)
        light_leak(fr, max(0, 1 - t / .5) * .9 + max(0, (t - (d - .4)) / .4) * .5)
        return fr
    return d, draw

def s_wide():
    d = 3.0; ph = still("phA.png", (0, 275, 1000, 1345))
    t1 = text("a small drive.", F("corm_i", 100), CREAM)
    t2 = text("a big moment.", F("corm_i", 100), AMBER)
    def draw(t):
        fr = film_bg(t + 3.6); z = 1.08 - .06 * t / d
        img = ph.resize((int(ph.width * z), int(ph.height * z)), Image.LANCZOS)
        img = img.crop(((img.width - ph.width) // 2, (img.height - ph.height) // 2, (img.width + ph.width) // 2, (img.height + ph.height) // 2))
        h = window(fr, img, 560, t, 2); stamp(fr, WIN_X + WIN_W - 24, 560 + h - 70)
        fade_text(fr, t1, W / 2, 330, t, .2); fade_text(fr, t2, W / 2, 560 + h + 120, t, .7)
        light_leak(fr, max(0, 1 - t / .4) * .5 + max(0, (t - (d - .45)) / .45) * .95)
        return fr
    return d, draw

def s_voice():
    d = SPEECH; n = int(d * FPS)
    lab = text("in her own words", F("courier", 40), SOFT)
    big = text("and then, she spoke.", F("corm_i", 96), CREAM)
    end1 = text("comfort, delivered with care.", F("corm_i", 76), CREAM)
    p = subprocess.Popen(["ffmpeg", "-loglevel", "quiet", "-i", os.path.join(HERE, "clean.mov"), "-t", str(d), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    VW, VH = 1000, 1456
    def gen():
        last = None
        for k in range(n):
            b = p.stdout.read(VW * VH * 3)
            if len(b) < VW * VH * 3: b = last
            last = b
            im = Image.frombytes("RGB", (VW, VH), b); im = blur_faces(im, k)
            t = k / FPS; fr = film_bg(t + 6.6)
            h = window(fr, im, 250, t, 3); stamp(fr, WIN_X + WIN_W - 24, 250 + h - 70)
            if t < 3.2: fade_text(fr, big, W / 2, 140, t, .1, .7)
            fade_text(fr, lab, W / 2, 250 + h + 70, t, 2.6, .8)
            if t > 24: fade_text(fr, end1, W / 2, 140, t, 24.5, 1.0)
            light_leak(fr, max(0, 1 - t / .45) * .9 + max(0, (t - (d - .5)) / .5) * .9)
            yield fr
    return d, gen

def s_hand():
    d = 9.0; VW, VH = 1000, 1456
    segs = [(32.9, 4.3, (0, 275, 1000, 1335)), (39.6, 4.7, (0, 45, 1000, 1335))]
    clips = []
    for ss, dd, box in segs:
        raw = subprocess.run(["ffmpeg", "-loglevel", "quiet", "-ss", str(ss), "-t", str(dd), "-i", os.path.join(HERE, "clean.mov"),
                              "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
        n = len(raw) // (VW * VH * 3)
        clips.append([Image.frombytes("RGB", (VW, VH), raw[k * VW * VH * 3:(k + 1) * VW * VH * 3]).crop(box) for k in range(n)])
    t1 = text("handed over with love.", F("corm_i", 96), CREAM)
    t2 = text("100 herbal napkins for the girls", F("courier", 38), SOFT)
    cut = segs[0][1]
    def draw(t):
        fr = film_bg(t + 38)
        if t < cut: im = clips[0][min(int(t * FPS), len(clips[0]) - 1)]; y0 = 420
        else: im = clips[1][min(int((t - cut) * FPS), len(clips[1]) - 1)]; y0 = 360
        h = window(fr, im, y0, t, 4); stamp(fr, WIN_X + WIN_W - 24, y0 + h - 70)
        fade_text(fr, t1, W / 2, 200, t, .3); fade_text(fr, t2, W / 2, y0 + h + 70, t, 1.0)
        light_leak(fr, max(0, 1 - t / .45) * .9 + max(0, 1 - abs(t - cut) / .25) * .8 + max(0, (t - (d - .5)) / .5) * .9)
        return fr
    return d, draw

def s_end():
    d = 4.4
    lg = Image.open(LOGO).convert("RGB").resize((640, 636), Image.LANCZOS)
    yy, xx = np.mgrid[0:lg.height, 0:lg.width].astype(np.float32); r = np.sqrt((xx - lg.width / 2) ** 2 + (yy - lg.height / 2) ** 2)
    logo = lg.convert("RGBA"); logo.putalpha(Image.fromarray((np.clip((322 - r) / 22, 0, 1) * 255).astype(np.uint8)))
    l1 = text("every girl deserves comfort.", F("corm_i", 84), CREAM)
    hd = text("@vrikshherbalsanitarynapkins", F("courier", 40), SOFT)
    def draw(t):
        fr = film_bg(t + 51); a = ease_out(prog(t, .2, 1.0))
        place(fr, logo, W / 2, 820, scale=.96 + .04 * a, alpha=a)
        fade_text(fr, l1, W / 2, 1260, t, .9); fade_text(fr, hd, W / 2, 1370, t, 1.5)
        light_leak(fr, max(0, 1 - t / .5) * .9)
        return fr
    return d, draw

SCENES = [s_open, s_wide, s_voice, s_hand, s_end]

def render(i):
    d, draw = SCENES[i](); n = int(round(d * FPS)); path = os.path.join(CL, f"{i:02d}.mp4")
    enc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-c:v", "libx264", "-preset", "medium", "-crf", "15", "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
    frames = draw() if i == 2 else (draw(j / FPS) for j in range(n))
    for j, fr in enumerate(frames):
        fr.alpha_composite(grain(int(j / FPS * 24) + i * 1000, 11))
        enc.stdin.write(fr.convert("RGB").tobytes())
    enc.stdin.close(); enc.wait(); return i, d

def assemble():
    durs = [3.6, 3.0, SPEECH, 9.0, 4.4]; starts = np.cumsum([0] + durs[:-1]).tolist(); total = sum(durs)
    json.dump(dict(total=total, bpm=72, duck=[[starts[2] + .2, starts[3] - .3]], swells=[starts[1] + .3, starts[3] + 1.5, starts[4] + .8],
                   chimes=[starts[4] + .3]), open(os.path.join(WORK, "timeline.json"), "w"))
    subprocess.run([sys.executable, "/home/user/i-hate-editing/.claude/skills/handmade-edit/scripts/piano_score.py", WORK], check=True)
    lst = os.path.join(WORK, "list.txt"); open(lst, "w").write("".join(f"file 'clips/{i:02d}.mp4'\n" for i in range(5)))
    out = os.path.join(WORK, "Vriksh_Thanjavur_Drive_9x16.mp4"); ms = int(starts[2] * 1000)
    fc = (f"[2:a]atrim=0:{SPEECH},asetpts=PTS-STARTPTS,highpass=f=100,afftdn=nf=-25,acompressor=threshold=0.1:ratio=3:attack=5:release=120:makeup=2,"
          f"loudnorm=I=-16:TP=-2,afade=t=in:d=0.3,afade=t=out:st={SPEECH - .6}:d=0.6,adelay={ms}|{ms},apad[voice];"
          f"[1:a]volume=0.9[mus];[mus][voice]amix=inputs=2:duration=first:normalize=0,"
          f"acompressor=threshold=0.15:ratio=2.5:attack=3:release=80:makeup=1.3,loudnorm=I=-14:TP=-2:LRA=9,aresample=48000[a]")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-i", os.path.join(WORK, "score.wav"),
                    "-i", os.path.join(HERE, "clean.mov"), "-filter_complex", fc, "-map", "0:v", "-map", "[a]",
                    "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-maxrate", "16M", "-bufsize", "32M", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", out], check=True)
    print("wrote", out, total)

if __name__ == "__main__":
    if sys.argv[1] == "render":
        idx = [int(x) for x in sys.argv[2:]] or [0, 1, 2, 3, 4]
        with mp.get_context("fork").Pool(4) as p:
            for i, d in p.imap_unordered(render, idx): print("scene", i, flush=True)
    else: assemble()
