#!/usr/bin/env python3
"""Render a 9:16 (1080x1920) 30s instructional video about measuring slope
with an optical level, using the pre-generated RGK equipment images and the
Russian voiceover. Output: out.mp4 (H.264 + AAC)."""
import json, math, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1080, 1920
FPS = 30
TRANS = 0.5            # scene crossfade seconds
TOTAL = 30.0           # seconds
FONT_REG  = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

cfg = json.load(open("config.json"))
BG_TOP = tuple(cfg["bg_top"]); BG_BOTTOM = tuple(cfg["bg_bottom"])
scenes = cfg["scenes"]
assets = {}
for s in scenes:
    if s.get("img"):
        assets[s["img"]] = Image.open("assets/" + s["img"]).convert("RGB")

# ----------------------------------------------------------------------------
def font(size, bold=True):
    return ImageFont.truetype(FONT_BOLD if bold else FONT_REG, size)

def make_background():
    ys = np.linspace(0, 1, H).reshape(H, 1, 1)
    top = np.array(BG_TOP, dtype=float).reshape(1, 1, 3)
    bot = np.array(BG_BOTTOM, dtype=float).reshape(1, 1, 3)
    base = top * (1 - ys) + bot * ys
    base = np.repeat(base, W, axis=1)
    cx, cy = W * 0.5, H * 0.26
    Y, X = np.mgrid[0:H, 0:W]
    d2 = ((X - cx) / W) ** 2 + ((Y - cy) / H) ** 2
    glow = np.exp(-d2 / 0.05) * 26.0
    base = np.clip(base + glow[:, :, None], 0, 255).astype("uint8")
    return Image.fromarray(base, "RGB")

def make_vignette():
    Y, X = np.mgrid[0:H, 0:W]
    cx, cy = W / 2, H / 2
    d = np.sqrt(((X - cx) / (W / 2)) ** 2 + ((Y - cy) / (H / 2)) ** 2)
    a = np.clip((d - 0.72) / 0.5, 0, 1) * 120
    arr = np.zeros((H, W, 4), dtype="uint8")
    arr[:, :, 3] = a.astype("uint8")
    return Image.fromarray(arr, "RGBA")

BG = make_background()
VIGN = make_vignette()

def round_mask(size, radius):
    m = Image.new("L", size, 0); ImageDraw.Draw(m).rounded_rectangle(
        [0, 0, size[0] - 1, size[1] - 1], radius=radius, fill=255)
    return m

def fit_cover(im, bw, bh):
    iw, ih = im.size; scale = max(bw / iw, bh / ih)
    im = im.resize((int(iw * scale), int(ih * scale)), Image.LANCZOS)
    l = (im.width - bw) // 2; t = (im.height - bh) // 2
    return im.crop((l, t, l + bw, t + bh))

def build_card(im, bw, bh):
    radius = 42; pad = 24
    Wc, Hc = bw + pad * 2, bh + pad * 2
    base = Image.new("RGBA", (Wc, Hc), (8, 16, 38, 255))
    imc = fit_cover(im, bw, bh).convert("RGBA")
    base.paste(imc, (pad, pad), round_mask((bw, bh), radius))
    d = ImageDraw.Draw(base)
    d.rounded_rectangle([pad, pad, pad + bw - 1, pad + bh - 1], radius=radius,
                        outline=(130, 185, 255, 220), width=4)
    d.rounded_rectangle([pad - 7, pad - 7, pad + bw + 6, pad + bh + 6],
                        radius=radius + 7, outline=(45, 95, 175, 130), width=2)
    return base

def wrap(draw, text, fnt, maxw):
    out = []
    for raw in text.split("\n"):
        if raw.strip() == "":
            out.append(""); continue
        cur = ""
        for wd in raw.split(" "):
            test = (cur + " " + wd).strip()
            if not cur or draw.textlength(test, font=fnt) <= maxw:
                cur = test
            else:
                out.append(cur); cur = wd
        out.append(cur)
    return out

def kicker(draw, text, cx, y):
    if not text: return
    fnt = font(30); text = text.upper(); sp = 8
    widths = [draw.textlength(c, font=fnt) for c in text]
    total = sum(widths) + sp * (len(text) - 1)
    x = cx - total / 2
    for c, w in zip(text, widths):
        draw.text((x, y), c, font=fnt, fill=(95, 208, 255)); x += w + sp

def title(draw, text, cx, y):
    fnt = font(62); lh = 80
    for i, ln in enumerate(text.split("\n")):
        draw.text((cx, y + i * lh), ln, font=fnt, fill=(255, 255, 255), anchor="mm")

def body(draw, text, cx, y):
    if not text: return
    fnt = font(40, bold=False); lh = 56
    for i, ln in enumerate(wrap(draw, text, fnt, W - 180)):
        draw.text((cx, y + i * lh), ln, font=fnt, fill=(219, 230, 255), anchor="mm")

def dashline(draw, p1, p2, color, width=3, dash=16, gap=10):
    x1, y1 = p1; x2, y2 = p2
    d = math.hypot(x2 - x1, y2 - y1); ang = math.atan2(y2 - y1, x2 - x1)
    dist = 0
    while dist < d:
        b = min(dist + dash, d)
        draw.line([(x1 + dist * math.cos(ang), y1 + dist * math.sin(ang)),
                   (x1 + b * math.cos(ang), y1 + b * math.sin(ang))],
                  fill=color, width=width); dist += dash + gap

def arrow(draw, p1, p2, color, width=4, head=15):
    draw.line([p1, p2], fill=color, width=width)
    ang = math.atan2(p2[1] - p1[1], p2[0] - p1[0])
    for off in (0.42, -0.42):
        hx = p2[0] - head * math.cos(ang + off)
        hy = p2[1] - head * math.sin(ang + off)
        draw.line([p2, (hx, hy)], fill=color, width=width)

def dbl_arrow(draw, p1, p2, color, width=4):
    arrow(draw, p1, p2, color, width); arrow(draw, p2, p1, color, width)

def slope_diagram(draw, x0, y0, w, h):
    cyan = (95, 208, 255); light = (228, 238, 255); gray = (175, 190, 215); red = (235, 95, 95)
    f_small = font(30, bold=False)
    ySight = y0 + 150
    yGA = y0 + h - 80; yGB = yGA + 120
    xA = x0 + 175; xB = x0 + w - 175
    rodTop = y0 + 25
    # grounds
    draw.line([(x0 + 40, yGA), (x0 + w - 40, yGA)], fill=gray, width=3)
    draw.line([(x0 + 40, yGB), (x0 + w - 40, yGB)], fill=gray, width=3)
    # rods + ticks
    for x, yg in ((xA, yGA), (xB, yGB)):
        draw.line([(x, rodTop), (x, yg)], fill=gray, width=9)
        for ty in range(rodTop + 22, yg, 28):
            draw.line([(x - 15, ty), (x + 15, ty)], fill=red, width=3)
    # shaded readings h1, h2 (ground -> sight line)
    boxA = [xA - 22, ySight, xA + 22, yGA]
    ImageDraw.Draw(draw._image).rectangle(boxA, fill=(95, 208, 255, 70))
    ImageDraw.Draw(draw._image).rectangle([xB - 22, ySight, xB + 22, yGB], fill=(95, 208, 255, 70))
    # sight line
    dashline(draw, (xA - 35, ySight), (xB + 35, ySight), cyan, width=3)
    for x in (xA, xB):
        draw.line([(x - 17, ySight - 17), (x + 17, ySight + 17)], fill=cyan, width=3)
        draw.line([(x - 17, ySight + 17), (x + 17, ySight - 17)], fill=cyan, width=3)
    # delta h (vertical between grounds, at midpoint)
    xM = (xA + xB) // 2
    dbl_arrow(draw, (xM, yGA), (xM, yGB), cyan, width=4)
    draw.text((xM + 40, (yGA + yGB) // 2), "Δh = h₁ − h₂", font=f_small, fill=light, anchor="mm")
    # readings labels
    draw.text((xA - 55, (ySight + yGA) // 2), "h₁", font=font(34), fill=light, anchor="mm")
    draw.text((xB + 55, (ySight + yGB) // 2), "h₂", font=font(34), fill=light, anchor="mm")
    # distance L
    yL = y0 + h - 20
    dbl_arrow(draw, (xA, yL), (xB, yL), light, width=3)
    draw.text((xM, yL - 28), "L — расстояние", font=f_small, fill=light, anchor="mm")
    # slope arrow A -> B
    arrow(draw, (xA, yGA - 8), (xB, yGB - 8), (120, 230, 160), width=5)
    draw.text(((xA + xB) // 2, (yGA + yGB) // 2 - 55), "уклон  i = Δh / L",
              font=font(34), fill=(150, 240, 185), anchor="mm")

def build_layer(s):
    layer = BG.copy().convert("RGB"); d = ImageDraw.Draw(layer)
    if s.get("formula"):
        kicker(d, s.get("kicker", ""), W // 2, 150)
        title(d, s.get("title", ""), W // 2, 235)
        slope_diagram(d, 90, 470, W - 180, 620)
        body(d, s.get("body", ""), W // 2, 1230)
    else:
        if s.get("img"):
            card = build_card(assets[s["img"]], W - 180, 700)
            layer.paste(card, (66, 500), card)
        kicker(d, s.get("kicker", ""), W // 2, 150)
        title(d, s.get("title", ""), W // 2, 235)
        if s.get("body"):
            body(d, s["body"], W // 2, 1290)
        if s.get("sub"):
            body(d, s["sub"], W // 2, 1340)
    return layer

scene_layers = [build_layer(s) for s in scenes]
total_frames = int(round(TOTAL * FPS))

def overlays(layer, t, idx):
    layer = layer.convert("RGBA")
    layer = Image.alpha_composite(layer, VIGN)
    d = ImageDraw.Draw(layer)
    # step dots
    dy = H - 95; n = len(scenes); gap = 46
    sx = W // 2 - (n - 1) * gap // 2
    for i in range(n):
        col = (95, 208, 255) if i <= idx else (70, 85, 120)
        r = 11 if i == idx else 8
        d.ellipse([sx + i * gap - r, dy - r, sx + i * gap + r, dy + r], fill=col)
    # progress bar
    bx0, bx1, by = 80, W - 80, H - 52
    d.rounded_rectangle([bx0, by - 4, bx1, by + 4], radius=4, fill=(40, 55, 90))
    d.rounded_rectangle([bx0, by - 4, bx0 + (bx1 - bx0) * (t / TOTAL), by + 4],
                        radius=4, fill=(95, 208, 255))
    # watermark
    d.text((W // 2, H - 150), "RGK", font=font(34), fill=(95, 208, 255), anchor="mm")
    d.text((W // 2, H - 112), "оптический нивелир · обучающее видео",
           font=font(24, bold=False), fill=(120, 140, 180), anchor="mm")
    return layer.convert("RGB")

def frame_at(f):
    t = f / FPS
    idx = 0
    for i, s in enumerate(scenes):
        if t >= s["t"]:
            idx = i
    layer = scene_layers[idx]
    if idx > 0 and t < scenes[idx]["t"] + TRANS:
        a = (t - scenes[idx]["t"]) / TRANS
        layer = Image.blend(scene_layers[idx - 1], scene_layers[idx], a)
    # intro fade from black
    if t < 0.4:
        layer = Image.blend(Image.new("RGB", (W, H), (0, 0, 0)), layer, t / 0.4)
    return overlays(layer, t, idx)

if __name__ == "__main__":
    FFMPEG = sys.argv[1] if len(sys.argv) > 1 else \
        subprocess.check_output(["python3", "-c",
        "import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())"]).decode().strip()
    cmd = [FFMPEG, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-an",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
           "-preset", "medium", "-movflags", "+faststart", "silent.mp4"]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    for f in range(total_frames):
        fr = frame_at(f)
        p.stdin.write(fr.tobytes())
        if f % 150 == 0:
            print(f"rendered {f}/{total_frames}", flush=True)
    p.stdin.close(); p.wait()
    print("frames done, muxing audio...")
    mux = [FFMPEG, "-y", "-i", "silent.mp4", "-i", "assets/voiceover.mp3",
           "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-shortest", "out.mp4"]
    subprocess.run(mux, check=True, stderr=subprocess.DEVNULL)
    print("DONE -> out.mp4")
