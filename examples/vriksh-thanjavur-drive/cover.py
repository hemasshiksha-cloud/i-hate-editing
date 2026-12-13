import os, sys, subprocess, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build import *
from PIL import ImageFont
A = lambda s: ImageFont.truetype(os.path.join(os.path.dirname(HERE), "fonts2", "anton.ttf"), s)
d = 2.2; n = int(d * FPS)
ph = Image.open(os.path.join(HERE, "phB.png")).convert("RGB").crop((0, 40, 1000, 1340))
top = text("VRIKSH  ·  THANJAVUR GOVT BLIND SCHOOL", F("courier", 34), SOFT)
l1 = text("SHE CAN'T SEE", A(150), CREAM); l2 = text("THE PACK.", A(150), CREAM)
l3 = text("but she felt the difference.", F("corm_i", 92), AMBER)
bot = text("hear her words", F("courier", 40), CREAM)
def draw(t):
    z = 1.12 - .08 * ease_out(t / d)
    s = ph.resize((int(W * z * 1.0), int(W * z * ph.height / ph.width)), Image.LANCZOS)
    s = grade(s); fr = Image.new("RGBA", (W, H), BG + (255,))
    big = s.resize((int(s.width * H / s.height), H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(30))
    fr.paste(big.crop(((big.width - W) // 2, 0, (big.width - W) // 2 + W, H)), (0, 0))
    fr.alpha_composite(Image.new("RGBA", (W, H), (20, 14, 10, 150)))
    fr.paste(s.crop(((s.width - W) // 2, 0, (s.width - W) // 2 + W, s.height)), (0, 700))
    g = Image.new("RGBA", (W, H), (0, 0, 0, 0)); a = np.zeros((H, W), np.uint8); y = np.arange(H)[:, None]
    a[:] = (np.clip((760 - y) / 260, 0, 1) * 210).astype(np.uint8); g.putalpha(Image.fromarray(a)); fr.alpha_composite(g)
    fade_text(fr, top, W / 2, 200, t, 0, .3, rise=0)
    for spr, y0, t0 in [(l1, 330, .05), (l2, 480, .3)]:
        p = ease_out(prog(t, t0, .18))
        if p > 0: place(fr, spr, W / 2, y0, scale=1 + .5 * (1 - p), alpha=p)
    fade_text(fr, l3, W / 2, 630, t, .75, .5)
    fade_text(fr, bot, W / 2, 1780, t, 1.2, .5)
    light_leak(fr, max(0, (t - (d - .35)) / .35) * .9)
    fr.alpha_composite(grain(int(t * 24), 11)); return fr
os.makedirs(WORK, exist_ok=True)
enc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                        "-c:v", "libx264", "-crf", "15", "-pix_fmt", "yuv420p", os.path.join(WORK, "cover_v.mp4")], stdin=subprocess.PIPE)
for j in range(n):
    f = draw(j / FPS); enc.stdin.write(f.convert("RGB").tobytes())
    if j == int(1.9 * FPS): f.convert("RGB").save(os.path.join(WORK, "cover.jpg"), quality=95)
enc.stdin.close(); enc.wait(); print("cover done")
