#!/usr/bin/env python3
"""Render the RGK slope-measurement explainer as a vector animation.

The included narration is 29.43 s. The video is padded to exactly 30 s.
Subtitles are deliberately ONE word at a time; the timings below are aligned
to the pauses in the included voiceover.mp3. No photographic assets are used
in the picture: the level, tripod, rods and measurements are drawn as vectors.
"""
import json
import math
import re
import subprocess
import sys
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
FPS = 30
TOTAL = 30.0
AUDIO_DUR = 29.43
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

with open("config.json", encoding="utf-8") as f:
    CFG = json.load(f)
BG_TOP = tuple(CFG["bg_top"])
BG_BOTTOM = tuple(CFG["bg_bottom"])
VOICE = CFG["voiceover"]

# Palette
CYAN = (95, 208, 255)
LIGHT = (228, 238, 255)
MUTED = (150, 170, 210)
GRAY = (175, 190, 215)
RED = (235, 95, 95)
YELLOW = (245, 205, 70)
GREEN = (150, 240, 185)
DARK = (5, 14, 34)


def clamp(value, lo=0.0, hi=1.0):
    return max(lo, min(hi, value))


def rgba(color, alpha=255):
    return (color[0], color[1], color[2], int(clamp(alpha, 0, 255)))


def smooth(value):
    value = clamp(value)
    return value * value * (3 - 2 * value)


def lerp(a, b, t):
    return a + (b - a) * t


@lru_cache(maxsize=None)
def font(size, bold=True):
    return ImageFont.truetype(FONT_BOLD if bold else FONT_REG, int(size))


def make_background():
    # Explicit shapes: (H,1,1) * (1,1,3) -> (H,1,3), then repeat over W.
    ys = np.linspace(0, 1, H).reshape(H, 1, 1)
    top = np.array(BG_TOP, dtype=float).reshape(1, 1, 3)
    bottom = np.array(BG_BOTTOM, dtype=float).reshape(1, 1, 3)
    base = top * (1 - ys) + bottom * ys
    base = np.repeat(base, W, axis=1)
    y, x = np.mgrid[0:H, 0:W]
    distance = ((x - W * 0.5) / W) ** 2 + ((y - H * 0.25) / H) ** 2
    glow = np.exp(-distance / 0.055) * 24.0
    return Image.fromarray(np.clip(base + glow[:, :, None], 0, 255).astype("uint8"), "RGB")


BG = make_background()


# ---------------------------------------------------------------------------
# Drawing primitives
# ---------------------------------------------------------------------------
def text(d, xy, value, size=30, color=LIGHT, bold=False, anchor="mm", alpha=255):
    d.text(xy, value, font=font(size, bold), fill=rgba(color, alpha), anchor=anchor)


def fitted_font(d, value, max_width, max_size=60, min_size=20, bold=True):
    size = max_size
    while size > min_size and d.textlength(value, font=font(size, bold)) > max_width:
        size -= 1
    return font(size, bold), size


def fitted_text(d, xy, value, max_width, size=30, color=LIGHT, bold=True,
                anchor="mm", alpha=255):
    f, _ = fitted_font(d, value, max_width, size, 20, bold)
    d.text(xy, value, font=f, fill=rgba(color, alpha), anchor=anchor)


def panel(d, box, fill=DARK, alpha=225, outline=(50, 80, 130), radius=24, width=2):
    d.rounded_rectangle(box, radius=radius, fill=rgba(fill, alpha),
                        outline=rgba(outline, min(255, alpha + 20)), width=width)


def label_box(d, center, value, size=28, accent=CYAN, alpha=255, max_width=250):
    f, actual_size = fitted_font(d, value, max_width - 28, size, 20, True)
    tw = d.textlength(value, font=f)
    w = min(max_width, tw + 30)
    h = actual_size + 28
    x, y = center
    box = (x - w / 2, y - h / 2, x + w / 2, y + h / 2)
    d.rounded_rectangle(box, radius=13, fill=rgba((4, 12, 30), min(245, alpha)),
                        outline=rgba(accent, alpha), width=2)
    d.text((x, y), value, font=f, fill=rgba(LIGHT, alpha), anchor="mm")
    return box


def arrow(d, p1, p2, color, width=4, head=17, alpha=255):
    d.line([p1, p2], fill=rgba(color, alpha), width=width)
    angle = math.atan2(p2[1] - p1[1], p2[0] - p1[0])
    left = (p2[0] - head * math.cos(angle + 0.45),
            p2[1] - head * math.sin(angle + 0.45))
    right = (p2[0] - head * math.cos(angle - 0.45),
             p2[1] - head * math.sin(angle - 0.45))
    d.polygon([p2, left, right], fill=rgba(color, alpha))


def double_arrow(d, p1, p2, color, width=4, alpha=255):
    d.line([p1, p2], fill=rgba(color, alpha), width=width)
    arrow(d, ((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2), p1,
          color, width=width, head=15, alpha=alpha)
    arrow(d, ((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2), p2,
          color, width=width, head=15, alpha=alpha)


def dashed(d, p1, p2, color, width=3, dash=16, gap=10, alpha=255):
    x1, y1 = p1
    x2, y2 = p2
    length = math.hypot(x2 - x1, y2 - y1)
    if length < 1:
        return
    angle = math.atan2(y2 - y1, x2 - x1)
    distance = 0.0
    while distance < length:
        end = min(distance + dash, length)
        d.line([(x1 + distance * math.cos(angle), y1 + distance * math.sin(angle)),
                (x1 + end * math.cos(angle), y1 + end * math.sin(angle))],
               fill=rgba(color, alpha), width=width)
        distance += dash + gap


def card_grid(d, box):
    x0, y0, x1, y1 = box
    for x in range(int(x0) + 45, int(x1), 80):
        d.line([(x, y0 + 12), (x, y1 - 12)], fill=rgba((60, 90, 140), 24), width=1)
    for y in range(int(y0) + 45, int(y1), 80):
        d.line([(x0 + 12, y), (x1 - 12, y)], fill=rgba((60, 90, 140), 24), width=1)


# ---------------------------------------------------------------------------
# Word timeline, aligned to the included Russian narration
# ---------------------------------------------------------------------------
# Each tuple is (speech start, speech end, exact text spoken in that interval).
# Long pauses between these intervals are intentional narration pauses.
SEGMENTS = [
    (0.05, 2.34, "Как измерить уклон оптическим нивелиром."),
    (3.04, 3.71, "Шаг первый:"),
    (4.19, 7.36, "установите штатив RGK и закрепите на нём нивелир,"),
    (7.81, 9.89, "выровняйте прибор по круглому уровню."),
    (10.40, 11.11, "Шаг второй:"),
    (11.56, 16.92, "наведите зрительную трубу на нивелирную рейку RGK и снимите отсчёт по горизонтальной нити."),
    (17.47, 18.16, "Шаг третий:"),
    (18.66, 21.82, "переставьте рейку во вторую точку и снимите второй отсчёт."),
    (22.24, 24.24, "Разница отсчётов — это превышение."),
    (24.68, 28.25, "Уклон равен превышению, делённому на расстояние между точками."),
    (28.68, 29.16, "Готово!"),
]

T_SETUP = 3.04
T_FIRST = 10.40
T_SECOND = 17.47
T_FINAL = 22.24
T_FORMULA = 24.68
T_DONE = 28.68


def normalize(value):
    return re.sub(r"\s+", " ", value).strip()


def clean_word(token):
    return token.strip(".,:;!?()[]{}«»\"“”'—–")


def estimated_words(value):
    tokens = [t for t in value.split() if t != "—"]
    weights = [max(2, len(re.sub(r"[^\w]", "", t, flags=re.UNICODE))) for t in tokens]
    total = sum(weights) or 1
    result = []
    cursor = 0.0
    for token, weight in zip(tokens, weights):
        duration = AUDIO_DUR * weight / total
        result.append({"text": clean_word(token), "start": cursor, "end": cursor + duration})
        cursor += duration
    return result


def build_words():
    if normalize(VOICE) != normalize(" ".join(s[2] for s in SEGMENTS)):
        return estimated_words(VOICE)
    result = []
    for start, end, segment_text in SEGMENTS:
        tokens = [t for t in segment_text.split() if t != "—"]
        weights = [max(2, len(re.sub(r"[^\w]", "", t, flags=re.UNICODE))) for t in tokens]
        total = sum(weights) or 1
        cursor = start
        for token, weight in zip(tokens, weights):
            duration = (end - start) * weight / total
            result.append({"text": clean_word(token), "start": cursor, "end": cursor + duration})
            cursor += duration
    return result


WORDS = build_words()


def active_word(t):
    active = None
    for word in WORDS:
        if t >= word["start"]:
            active = word
        else:
            break
    return active


# ---------------------------------------------------------------------------
# Equipment and measurement drawings
# ---------------------------------------------------------------------------
def draw_level(d, x, sight_y, ground_y, alpha=255, bubble_offset=0, show_labels=True):
    # Tripod behind the instrument.
    hub = (x, sight_y + 110)
    feet = [(x - 92, ground_y - 8), (x + 92, ground_y - 8), (x, ground_y + 24)]
    for index, foot in enumerate(feet):
        d.line([hub, foot], fill=rgba((120, 135, 160) if index != 1 else (85, 100, 130), alpha), width=12)
        d.line([(foot[0] - 18, foot[1]), (foot[0] + 18, foot[1])],
               fill=rgba(GRAY, alpha), width=7)
    d.ellipse([hub[0] - 27, hub[1] - 27, hub[0] + 27, hub[1] + 27],
              fill=rgba((35, 45, 65), alpha), outline=rgba(GRAY, alpha), width=3)

    # Yellow RGK body, black telescope and objective lens.
    d.rounded_rectangle([x - 112, sight_y - 43, x + 102, sight_y + 43], radius=20,
                        fill=rgba(YELLOW, alpha), outline=rgba((25, 30, 38), alpha), width=3)
    d.rectangle([x - 18, sight_y - 18, x + 145, sight_y + 18], fill=rgba((28, 32, 40), alpha))
    d.rectangle([x + 125, sight_y - 29, x + 157, sight_y + 29], fill=rgba((15, 20, 28), alpha))
    d.ellipse([x + 137, sight_y - 20, x + 163, sight_y + 20],
              fill=rgba((30, 100, 140), alpha), outline=rgba(CYAN, alpha), width=2)
    d.rounded_rectangle([x - 148, sight_y - 25, x - 105, sight_y + 25], radius=8,
                        fill=rgba((18, 22, 30), alpha))
    text(d, (x - 65, sight_y), "RGK", 24, (25, 30, 38), True, alpha=alpha)

    # Circular bubble level; the bubble moves to the centre during step 1.
    bx, by = x - 82, sight_y - 79
    d.ellipse([bx - 27, by - 27, bx + 27, by + 27], fill=rgba((12, 25, 50), alpha),
              outline=rgba(CYAN, alpha), width=3)
    d.line([(bx - 27, by), (bx + 27, by)], fill=rgba((80, 110, 160), alpha), width=1)
    d.line([(bx, by - 27), (bx, by + 27)], fill=rgba((80, 110, 160), alpha), width=1)
    d.ellipse([bx - 9 + bubble_offset, by - 9, bx + 9 + bubble_offset, by + 9],
              fill=rgba(GREEN, alpha))

    if show_labels:
        text(d, (x, sight_y - 128), "Нивелир RGK", 28, LIGHT, True, alpha=alpha)
        text(d, (x, ground_y + 73), "Штатив RGK", 28, LIGHT, True, alpha=alpha)


def draw_rod(d, x, top_y, ground_y, sight_y, alpha=255, name=True, crosshair=False):
    # Staff body and alternating RGK graduations.
    d.rectangle([x - 10, top_y, x + 10, ground_y], fill=rgba((210, 220, 230), alpha),
                outline=rgba((70, 85, 110), alpha), width=2)
    for index, y in enumerate(range(int(top_y) + 28, int(ground_y), 25)):
        color = RED if index % 2 == 0 else (35, 45, 65)
        d.line([(x - 19, y), (x + 19, y)], fill=rgba(color, alpha), width=5)
    # A small RGK cap makes the equipment identification explicit.
    d.rounded_rectangle([x - 36, top_y + 8, x + 36, top_y + 38], radius=7,
                        fill=rgba((15, 25, 45), alpha), outline=rgba(CYAN, alpha), width=1)
    text(d, (x, top_y + 23), "RGK", 18, LIGHT, True, alpha=alpha)
    if name:
        text(d, (x, top_y - 39), "Рейка RGK", 22, MUTED, True, alpha=alpha)

    # Translucent reading interval: horizontal sight line -> ground.
    d.rectangle([x - 25, sight_y, x + 25, ground_y], fill=rgba(CYAN, int(35 * alpha / 255)))
    if crosshair:
        d.ellipse([x - 15, sight_y - 15, x + 15, sight_y + 15],
                  outline=rgba(CYAN, alpha), width=3)
        d.line([(x - 31, sight_y), (x + 31, sight_y)], fill=rgba(CYAN, alpha), width=3)
        d.line([(x, sight_y - 31), (x, sight_y + 31)], fill=rgba(CYAN, alpha), width=3)


def draw_ground(d, points, bottom, alpha=255):
    left = points[0][0]
    right = points[-1][0]
    d.polygon(points + [(right, bottom), (left, bottom)], fill=rgba((4, 12, 30), alpha))
    d.line(points, fill=rgba((82, 108, 155), alpha), width=5, joint="curve")


def draw_point(d, x, y, name, alpha=255, color=CYAN):
    d.ellipse([x - 10, y - 10, x + 10, y + 10], fill=rgba(DARK, alpha),
              outline=rgba(color, alpha), width=4)
    text(d, (x, y + 42), name, 26, LIGHT, True, alpha=alpha)


def draw_sight(d, instrument_x, rod_x, sight_y, progress=1.0, alpha=255, full=False, xa=290, xb=790):
    if full:
        start, end = (xa, sight_y), (xb, sight_y)
    elif rod_x < instrument_x:
        start, end = (instrument_x - 148, sight_y), (rod_x, sight_y)
    else:
        start, end = (instrument_x + 157, sight_y), (rod_x, sight_y)
    progress = smooth(progress)
    current = (lerp(start[0], end[0], progress), lerp(start[1], end[1], progress))
    dashed(d, start, current, CYAN, width=4, dash=20, gap=10, alpha=alpha)
    if progress > 0.92:
        arrow(d, (lerp(start[0], end[0], 0.90), sight_y), end, CYAN, width=4, head=15, alpha=alpha)


def draw_reading(d, which, sight_y, ground_y, rod_x, alpha=255):
    if alpha <= 0:
        return
    if which == 1:
        bracket_x = 160
        label_x = 160
        value = "h₁ = 1,205 м"
    else:
        bracket_x = 920
        label_x = 920
        value = "h₂ = 1,452 м"
    dashed(d, (bracket_x, sight_y), (rod_x, sight_y), CYAN, width=2, dash=12, gap=9, alpha=int(alpha * 0.55))
    dashed(d, (bracket_x, ground_y), (rod_x, ground_y), CYAN, width=2, dash=12, gap=9, alpha=int(alpha * 0.55))
    double_arrow(d, (bracket_x, sight_y + 12), (bracket_x, ground_y - 12), CYAN, width=4, alpha=alpha)
    label_box(d, (label_x, (sight_y + ground_y) / 2), value, 28, CYAN, alpha, max_width=200)


def draw_distance(d, xa, xb, y, alpha=255):
    if alpha <= 0:
        return
    dashed(d, (xa, y - 45), (xa, y + 12), GRAY, width=2, dash=10, gap=8, alpha=int(alpha * 0.6))
    dashed(d, (xb, y - 45), (xb, y + 12), GRAY, width=2, dash=10, gap=8, alpha=int(alpha * 0.6))
    double_arrow(d, (xa, y), (xb, y), LIGHT, width=4, alpha=alpha)
    label_box(d, ((xa + xb) / 2, y - 38), "L = 20,0 м", 28, LIGHT, alpha, max_width=230)


def draw_tip(d, title, lines, accent=CYAN):
    panel(d, (64, 1360, 1016, 1530), fill=(7, 17, 40), alpha=235, outline=(45, 75, 120), radius=22)
    text(d, (92, 1400), title, 24, accent, True, "lm")
    for index, line in enumerate(lines):
        text(d, (92, 1450 + index * 43), line, 28, LIGHT, False, "lm")


# ---------------------------------------------------------------------------
# Scenes
# ---------------------------------------------------------------------------
def draw_header(d, t):
    text(d, (64, 48), "RGK  /  ПРАКТИЧЕСКАЯ ИНСТРУКЦИЯ", 25, MUTED, True, "lm")
    text(d, (1016, 48), "9×16  ·  30 С", 23, MUTED, False, "rm")
    if t < T_SETUP:
        phase = "ВВЕДЕНИЕ"
    elif t < T_FIRST:
        phase = "ШАГ 1 · УСТАНОВКА"
    elif t < T_SECOND:
        phase = "ШАГ 2 · ПЕРВЫЙ ОТСЧЁТ"
    elif t < T_FINAL:
        phase = "ШАГ 3 · ВТОРОЙ ОТСЧЁТ"
    else:
        phase = "РЕЗУЛЬТАТ · УКЛОН"
    text(d, (64, 112), phase, 32, CYAN, True, "lm")
    d.line([(64, 148), (1016, 148)], fill=rgba((55, 85, 135), 180), width=2)


def draw_subtitles(d, t):
    word = active_word(t)
    if word is None:
        return
    value = word["text"]
    panel(d, (48, 1620, 1032, 1775), fill=(3, 10, 26), alpha=242,
          outline=(55, 90, 145), radius=28, width=2)
    f, size = fitted_font(d, value, 880, 70, 42, True)
    # A tiny pop at each word boundary makes the one-word caption feel alive.
    age = clamp((t - word["start"]) / 0.12)
    scale = 0.94 + 0.06 * smooth(age)
    if scale < 0.999:
        f, size = fitted_font(d, value, 880 / scale, int(size * scale), 38, True)
    d.text((540, 1688), value, font=f, fill=rgba((255, 255, 255), 255), anchor="mm")
    # Word progress underline, kept inside the caption panel.
    next_start = AUDIO_DUR
    for candidate in WORDS:
        if candidate["start"] > word["start"]:
            next_start = candidate["start"]
            break
    progress = clamp((t - word["start"]) / max(0.01, next_start - word["start"]))
    d.rounded_rectangle([340, 1740, 740, 1747], radius=4, fill=rgba((45, 65, 105), 220))
    d.rounded_rectangle([340, 1740, 340 + 400 * progress, 1747], radius=4, fill=rgba(CYAN, 255))


def draw_footer(d, t):
    text(d, (64, 1810), "RGK · оптический нивелир", 22, MUTED, False, "lm")
    text(d, (1016, 1810), f"{min(t, TOTAL):04.1f} / 30,0 с".replace(".", ","), 22, MUTED, False, "rm")
    d.rounded_rectangle([64, 1842, 1016, 1850], radius=4, fill=rgba((40, 55, 90), 255))
    d.rounded_rectangle([64, 1842, 64 + 952 * clamp(t / TOTAL), 1850], radius=4, fill=rgba(CYAN, 255))


def draw_intro(d, t):
    box = (48, 170, 1032, 1320)
    panel(d, box, fill=(7, 17, 40), alpha=210)
    card_grid(d, box)
    panel(d, (90, 210, 990, 420), fill=(8, 22, 52), alpha=245, outline=CYAN, radius=24)
    text(d, (540, 270), "КАК ИЗМЕРИТЬ УКЛОН", 52, (255, 255, 255), True)
    text(d, (540, 338), "ОПТИЧЕСКИМ НИВЕЛИРОМ", 52, (255, 255, 255), True)
    text(d, (540, 392), "Визуальная инструкция · RGK", 25, CYAN, False)

    sight_y, top_y, ground_y = 650, 500, 1200
    draw_ground(d, [(100, 1170), (250, ground_y), (540, ground_y), (830, ground_y), (980, ground_y)], 1320)
    # A faint horizontal reference line, without measurements yet.
    dashed(d, (250, sight_y), (830, sight_y), CYAN, width=3, dash=18, gap=12, alpha=75)
    draw_rod(d, 250, top_y, ground_y, sight_y, name=True, crosshair=False)
    draw_rod(d, 830, top_y, ground_y, sight_y, name=True, crosshair=False)
    draw_level(d, 540, sight_y, ground_y, bubble_offset=0, show_labels=True)
    draw_tip(d, "ОБОРУДОВАНИЕ RGK",
             ["Нивелир + штатив + нивелирная рейка", "Два отсчёта → превышение → уклон"])


def draw_setup(d, t):
    box = (48, 170, 1032, 1320)
    panel(d, box, fill=(7, 17, 40), alpha=210)
    card_grid(d, box)
    text(d, (540, 220), "Прибор и круглый уровень", 32, LIGHT, True)
    draw_ground(d, [(100, 1110), (380, 1120), (620, 1120)], 1320)
    # Bubble starts off-centre and centres during the last part of step 1.
    level_progress = smooth(clamp((t - 7.81) / 1.45))
    bubble_offset = 34 * (1 - level_progress)
    draw_level(d, 380, 500, 1120, bubble_offset=bubble_offset, show_labels=True)

    # Enlarged bubble-level inset, separated from the tripod drawing.
    panel(d, (650, 570, 1000, 1080), fill=(6, 16, 38), alpha=245, outline=(55, 95, 145), radius=24)
    text(d, (825, 620), "КРУГЛЫЙ УРОВЕНЬ", 25, CYAN, True)
    cx, cy, radius = 825, 780, 125
    d.ellipse([cx - radius, cy - radius, cx + radius, cy + radius],
              fill=rgba((10, 25, 52), 255), outline=rgba(CYAN, 255), width=5)
    d.line([(cx - radius, cy), (cx + radius, cy)], fill=rgba((80, 120, 170), 220), width=3)
    d.line([(cx, cy - radius), (cx, cy + radius)], fill=rgba((80, 120, 170), 220), width=3)
    d.ellipse([cx - 30, cy - 30, cx + 30, cy + 30], outline=rgba(GREEN, 180), width=3)
    bubble_x = cx + bubble_offset * 2.2
    d.ellipse([bubble_x - 22, cy - 22, bubble_x + 22, cy + 22], fill=rgba(GREEN, 255))
    if level_progress > 0.92:
        fitted_text(d, (825, 955), "Пузырёк в центре", 300, 29, GREEN, True)
    else:
        fitted_text(d, (825, 955), "Выровняйте пузырёк", 300, 29, YELLOW, True)
    text(d, (825, 1010), "по винтам штатива", 24, MUTED, False)
    dashed(d, (505, 435), (665, 640), CYAN, width=3, dash=12, gap=10, alpha=130)
    draw_tip(d, "ПОДГОТОВКА",
             ["Поставьте штатив и закрепите нивелир", "Пузырёк круглого уровня — в центре"])


def common_geometry():
    return {
        "box": (48, 170, 1032, 1320),
        "sight": 480,
        "top": 330,
        "xa": 290,
        "xb": 790,
        "ga": 850,
        "gi": 960,
        "gb": 1100,
        "xi": 540,
    }


def draw_common_ground(d, g, alpha=255):
    points = [(80, 800), (g["xa"], g["ga"]), (g["xi"], g["gi"]),
              (g["xb"], g["gb"]), (1000, 1160)]
    draw_ground(d, points, g["box"][3], alpha)


def draw_first(d, t):
    g = common_geometry()
    box = g["box"]
    panel(d, box, fill=(7, 17, 40), alpha=210)
    card_grid(d, box)
    draw_common_ground(d, g)
    text(d, (540, 225), "Горизонтальная линия визирования", 23, MUTED, True)
    sight_progress = clamp((t - 11.56) / 1.35)
    draw_sight(d, g["xi"], g["xa"], g["sight"], sight_progress, alpha=255)
    draw_rod(d, g["xa"], g["top"], g["ga"], g["sight"], crosshair=sight_progress > 0.85)
    draw_level(d, g["xi"], g["sight"], g["gi"], bubble_offset=0, show_labels=True)
    draw_point(d, g["xa"], g["ga"], "A")
    draw_point(d, g["xb"], g["gb"], "B", alpha=100, color=GRAY)
    reading_alpha = 255 * clamp((t - 13.0) / 0.55)
    draw_reading(d, 1, g["sight"], g["ga"], g["xa"], reading_alpha)
    draw_tip(d, "ОТСЧЁТ № 1",
             ["Наведите трубу на рейку в точке A", "h₁ читаем по горизонтальной нити"])


def draw_second(d, t):
    g = common_geometry()
    box = g["box"]
    panel(d, box, fill=(7, 17, 40), alpha=210)
    card_grid(d, box)
    draw_common_ground(d, g)
    text(d, (540, 225), "Вторая точка · тот же горизонт", 23, MUTED, True)

    move = smooth(clamp((t - 18.66) / 1.5))
    # Do not drag a vertical staff through the instrument. The first rod fades
    # out, a separate ground arrow shows the relocation, and the second rod
    # fades in at B. This keeps every equipment label readable during the move.
    draw_rod(d, g["xa"], g["top"], g["ga"], g["sight"], alpha=75, name=False, crosshair=False)
    first_alpha = 255 * (1 - smooth(clamp(move / 0.35)))
    second_rod_alpha = 255 * smooth(clamp((move - 0.65) / 0.35))
    if first_alpha > 0:
        draw_rod(d, g["xa"], g["top"], g["ga"], g["sight"], alpha=first_alpha,
                 name=True, crosshair=move < 0.08)
    if second_rod_alpha > 0:
        draw_rod(d, g["xb"], g["top"], g["gb"], g["sight"], alpha=second_rod_alpha,
                 name=True, crosshair=move > 0.92)

    first_sight_alpha = 220 * (1 - smooth(clamp(move / 0.55)))
    second_sight_alpha = 220 * smooth(clamp((move - 0.45) / 0.55))
    if first_sight_alpha > 0:
        draw_sight(d, g["xi"], g["xa"], g["sight"], 1.0, alpha=first_sight_alpha)
    if second_sight_alpha > 0:
        draw_sight(d, g["xi"], g["xb"], g["sight"], 1.0, alpha=second_sight_alpha)

    # Relocation arrow lives below the tripod and disappears when h₂ appears.
    if 0.01 < move < 0.999:
        arrow_alpha = 180 * (1 - clamp((t - 20.55) / 0.5))
        current_x = lerp(g["xa"], g["xb"], move)
        dashed(d, (g["xa"], 1190), (current_x, 1190), CYAN,
               width=4, dash=16, gap=10, alpha=arrow_alpha)
        if current_x > g["xa"] + 5:
            arrow(d, (g["xa"], 1190), (current_x, 1190), CYAN,
                  width=4, head=16, alpha=arrow_alpha)
        d.ellipse([current_x - 9, 1181, current_x + 9, 1199],
                  fill=rgba(CYAN, arrow_alpha))

    draw_level(d, g["xi"], g["sight"], g["gi"], bubble_offset=0, show_labels=True)
    draw_point(d, g["xa"], g["ga"], "A", alpha=130, color=GRAY)
    draw_point(d, g["xb"], g["gb"], "B")
    draw_reading(d, 1, g["sight"], g["ga"], g["xa"], alpha=115)
    second_alpha = 255 * clamp((t - 20.55) / 0.5)
    draw_reading(d, 2, g["sight"], g["gb"], g["xb"], second_alpha)
    draw_distance(d, g["xa"], g["xb"], 1240, alpha=second_alpha)
    draw_tip(d, "ОТСЧЁТ № 2",
             ["Переставьте рейку в точку B", "h₂ читаем так же, как h₁"])


def draw_final(d, t):
    # A separate, simplified schema: all dimensions and all calculation text
    # have their own reserved areas, so no labels are allowed to collide.
    box = (48, 170, 1032, 1060)
    panel(d, box, fill=(7, 17, 40), alpha=215)
    card_grid(d, box)
    sight_y, top_y = 420, 270
    xa, xb, xi = 290, 790, 540
    ga, gi, gb = 730, 820, 920
    draw_ground(d, [(80, 690), (xa, ga), (xi, gi), (xb, gb), (1000, 960)], box[3])

    # Equipment names occupy a single, separated top row.
    text(d, (xa, 215), "Рейка RGK", 23, MUTED, True)
    text(d, (xi, 215), "Нивелир RGK", 23, MUTED, True)
    text(d, (xb, 215), "Рейка RGK", 23, MUTED, True)
    text(d, (540, 255), "Горизонтальная нить", 22, CYAN, True)
    draw_sight(d, xi, xb, sight_y, 1.0, alpha=230, full=True, xa=xa, xb=xb)
    draw_rod(d, xa, top_y, ga, sight_y, name=False, crosshair=True)
    draw_rod(d, xb, top_y, gb, sight_y, name=False, crosshair=True)
    draw_level(d, xi, sight_y, gi, bubble_offset=0, show_labels=False)
    text(d, (xi, 875), "Штатив RGK", 23, MUTED, True)
    draw_point(d, xa, ga, "A")
    draw_point(d, xb, gb, "B")
    draw_reading(d, 1, sight_y, ga, xa, alpha=255)
    draw_reading(d, 2, sight_y, gb, xb, alpha=255)
    draw_distance(d, xa, xb, 1000, alpha=255)

    # Calculation panel is outside the schema, with fixed line positions.
    formula_box = (48, 1100, 1032, 1570)
    panel(d, formula_box, fill=(7, 17, 40), alpha=245, outline=(55, 95, 145), radius=24)
    text(d, (80, 1140), "РАСЧЁТ УКЛОНА", 25, CYAN, True, "lm")
    if t >= T_DONE:
        text(d, (1000, 1140), "✓ ГОТОВО", 25, GREEN, True, "rm")

    delta_alpha = 255 * clamp((t - T_FINAL) / 0.55)
    # Keep the complete calculation visible throughout the final schema;
    # the narration only changes the highlight, never leaves a blank panel.
    formula_alpha = 255
    if delta_alpha > 0:
        text(d, (80, 1200), "Δh = |h₂ − h₁| = |1,452 − 1,205|", 31, LIGHT, True, "lm", delta_alpha)
        text(d, (80, 1255), "Δh = 0,247 м     L = 20,0 м", 31, LIGHT, False, "lm", delta_alpha)
        text(d, (80, 1305), "B ниже A на 0,247 м", 25, GREEN, False, "lm", delta_alpha)
    d.line([(80, 1340), (1000, 1340)], fill=rgba((55, 85, 135), 180), width=2)
    if formula_alpha > 0:
        text(d, (80, 1395), "i = Δh / L = 0,247 / 20,0", 36, CYAN, True, "lm", formula_alpha)
        text(d, (80, 1450), "= 0,01235", 31, LIGHT, False, "lm", formula_alpha)
        text(d, (80, 1515), "≈ 1,24 %  =  12,4 ‰", 44, GREEN, True, "lm", formula_alpha)


def frame_at(frame):
    t = frame / FPS
    image = BG.copy()
    # ImageDraw's RGBA mode blends translucent vector shapes onto the RGB BG.
    d = ImageDraw.Draw(image, "RGBA")
    draw_header(d, t)
    if t < T_SETUP:
        draw_intro(d, t)
    elif t < T_FIRST:
        draw_setup(d, t)
    elif t < T_SECOND:
        draw_first(d, t)
    elif t < T_FINAL:
        draw_second(d, t)
    else:
        draw_final(d, t)
    draw_subtitles(d, t)
    draw_footer(d, t)
    return image


def render():
    ffmpeg = sys.argv[1] if len(sys.argv) > 1 else subprocess.check_output(
        ["python3", "-c", "import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())"]
    ).decode().strip()
    total_frames = int(round(TOTAL * FPS))
    command = [
        ffmpeg, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
        "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-crf", "20", "-preset", "medium", "-movflags", "+faststart", "silent.mp4",
    ]
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    for frame in range(total_frames):
        process.stdin.write(frame_at(frame).tobytes())
        if frame % 150 == 0:
            print(f"rendered {frame}/{total_frames}", flush=True)
    process.stdin.close()
    if process.wait() != 0:
        raise RuntimeError("ffmpeg video encode failed")
    print("frames done, muxing narration and padding to 30 s...")
    subprocess.run([
        ffmpeg, "-y", "-i", "silent.mp4", "-i", "assets/voiceover.mp3",
        "-af", "apad=pad_dur=1", "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
        "-t", str(TOTAL), "out.mp4",
    ], check=True, stderr=subprocess.DEVNULL)
    print("DONE -> out.mp4 (1080x1920, 30 fps, 30 s)")


if __name__ == "__main__":
    render()
