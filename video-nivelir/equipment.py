"""Vector equipment drawings based on the user's RGK reference photographs.

This module intentionally does not load or composite the photographs.  It draws
an orange/white optical level, an orange/silver tripod and a white numbered
leveling staff with Pillow primitives so the result remains a clean animation.
"""
import math
from functools import lru_cache

from PIL import ImageFont

FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

# The orange is sampled from the supplied level photograph; the tripod uses
# the slightly darker shade visible in its reference image.
ORANGE = (245, 94, 32)
ORANGE_LIGHT = (255, 126, 70)
ORANGE_DARK = (184, 58, 18)
ORANGE_SHADOW = (145, 43, 15)
WHITE = (242, 242, 238)
WHITE_SHADE = (211, 214, 214)
BLACK = (27, 29, 31)
BLACK_LIGHT = (55, 57, 58)
STEEL = (190, 195, 199)
STEEL_LIGHT = (235, 238, 239)
STEEL_DARK = (105, 111, 118)
RED = (220, 35, 35)
GREEN = (150, 240, 185)
CYAN = (95, 208, 255)
LIGHT = (228, 238, 255)
MUTED = (150, 170, 210)


@lru_cache(maxsize=None)
def font(size, bold=True):
    return ImageFont.truetype(FONT_BOLD if bold else FONT_REG, max(8, int(size)))


def rgba(color, alpha=255):
    return (color[0], color[1], color[2], max(0, min(255, int(alpha))))


def txt(d, xy, value, size=20, color=LIGHT, bold=False, anchor="mm", alpha=255):
    d.text(xy, value, font=font(size, bold), fill=rgba(color, alpha), anchor=anchor)


def tapered_polygon(d, p1, p2, width1, width2, fill, outline=None, alpha=255, width=2):
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    length = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / length, dx / length
    points = [
        (p1[0] + nx * width1 / 2, p1[1] + ny * width1 / 2),
        (p2[0] + nx * width2 / 2, p2[1] + ny * width2 / 2),
        (p2[0] - nx * width2 / 2, p2[1] - ny * width2 / 2),
        (p1[0] - nx * width1 / 2, p1[1] - ny * width1 / 2),
    ]
    d.polygon(points, fill=rgba(fill, alpha))
    if outline is not None:
        d.line(points + [points[0]], fill=rgba(outline, alpha), width=max(1, int(width)), joint="curve")
    return nx, ny, length


def oriented_box(d, center, length, width, angle, fill, outline, alpha=255, outline_width=2):
    ux, uy = math.cos(angle), math.sin(angle)
    vx, vy = -uy, ux
    points = []
    for a, b in ((-length / 2, -width / 2), (length / 2, -width / 2),
                 (length / 2, width / 2), (-length / 2, width / 2)):
        points.append((center[0] + ux * a + vx * b, center[1] + uy * a + vy * b))
    d.polygon(points, fill=rgba(fill, alpha))
    d.line(points + [points[0]], fill=rgba(outline, alpha), width=outline_width, joint="curve")


def knob(d, cx, cy, radius, alpha=255, scale=1.0):
    """A dark, ribbed adjustment knob like the large knob on the photograph."""
    radius *= scale
    points = []
    for i in range(48):
        angle = 2 * math.pi * i / 48
        r = radius * (1.0 if i % 2 == 0 else 0.91)
        points.append((cx + math.cos(angle) * r, cy + math.sin(angle) * r))
    d.polygon(points, fill=rgba(BLACK_LIGHT, alpha))
    d.line(points + [points[0]], fill=rgba(BLACK, alpha), width=max(1, int(2 * scale)), joint="curve")
    d.ellipse([cx - radius * 0.78, cy - radius * 0.78,
               cx + radius * 0.78, cy + radius * 0.78],
              fill=rgba((48, 49, 48), alpha), outline=rgba((18, 19, 20), alpha),
              width=max(1, int(2 * scale)))
    d.arc([cx - radius * 0.62, cy - radius * 0.62,
           cx + radius * 0.62, cy + radius * 0.62],
          195, 330, fill=rgba((88, 88, 82), alpha), width=max(1, int(2 * scale)))


def draw_tripod(d, x, top_y, ground_y, alpha=255, scale=1.0):
    """Orange head/locks/feet with three silver, tapered tripod legs."""
    s = scale
    # Center leg is behind the two side legs, matching the reference's 3D view.
    hips = [(x - 34 * s, top_y + 35 * s),
            (x + 34 * s, top_y + 35 * s),
            (x, top_y + 35 * s)]
    feet = [(x - 105 * s, ground_y - 10 * s),
            (x + 105 * s, ground_y - 10 * s),
            (x, ground_y + 5 * s)]
    order = [2, 0, 1]
    for index in order:
        start, end = hips[index], feet[index]
        dx, dy = end[0] - start[0], end[1] - start[1]
        length = math.hypot(dx, dy) or 1.0
        angle = math.atan2(dy, dx)
        lock_t = 0.61
        lock = (start[0] + dx * lock_t, start[1] + dy * lock_t)
        # Silver upper and lower leg sections.
        tapered_polygon(d, start, lock, 23 * s, 19 * s, STEEL, STEEL_DARK, alpha, 2)
        tapered_polygon(d, lock, end, 18 * s, 12 * s, (157, 163, 169), STEEL_DARK, alpha, 2)
        # A bright edge makes the aluminum legs readable on the dark background.
        nx, ny = -dy / length, dx / length
        d.line([(start[0] + nx * 7 * s, start[1] + ny * 7 * s),
                (lock[0] + nx * 6 * s, lock[1] + ny * 6 * s)],
               fill=rgba(STEEL_LIGHT, alpha), width=max(1, int(3 * s)))
        d.line([(lock[0] + nx * 5 * s, lock[1] + ny * 5 * s),
                (end[0] + nx * 3 * s, end[1] + ny * 3 * s)],
               fill=rgba((211, 215, 218), alpha), width=max(1, int(2 * s)))
        # Orange locking collar and its small metal screw.
        oriented_box(d, lock, 39 * s, 35 * s, angle, ORANGE, ORANGE_DARK, alpha, 2)
        d.line([(lock[0] - 12 * s, lock[1]), (lock[0] + 12 * s, lock[1])],
               fill=rgba(ORANGE_LIGHT, alpha), width=max(1, int(2 * s)))
        d.ellipse([lock[0] - 4 * s, lock[1] - 4 * s,
                   lock[0] + 4 * s, lock[1] + 4 * s], fill=rgba(STEEL_LIGHT, alpha))
        if index == 0:
            # The black lever is a distinctive detail on the left leg.
            lever = (lock[0] - 27 * s, lock[1] - 8 * s)
            d.line([lock, lever], fill=rgba(BLACK, alpha), width=max(2, int(7 * s)))
            d.ellipse([lever[0] - 9 * s, lever[1] - 9 * s,
                       lever[0] + 9 * s, lever[1] + 9 * s], fill=rgba(BLACK, alpha))
        # Orange pointed foot/spike.
        spike = (end[0] + dx / length * 18 * s, end[1] + dy / length * 18 * s)
        d.polygon([(end[0] - 10 * s, end[1] - 3 * s),
                   (end[0] + 10 * s, end[1] - 3 * s), spike],
                  fill=rgba(ORANGE, alpha), outline=rgba(ORANGE_DARK, alpha))
        d.line([(end[0] + 3 * s, end[1]), spike], fill=rgba(ORANGE_SHADOW, alpha), width=max(1, int(3 * s)))

    # Orange tripod head and mounting plate.
    d.rounded_rectangle([x - 59 * s, top_y, x + 59 * s, top_y + 45 * s],
                        radius=9 * s, fill=rgba(ORANGE, alpha),
                        outline=rgba(ORANGE_DARK, alpha), width=max(1, int(3 * s)))
    d.polygon([(x - 59 * s, top_y + 12 * s), (x - 82 * s, top_y + 37 * s),
               (x - 52 * s, top_y + 54 * s)], fill=rgba(ORANGE_DARK, alpha))
    d.polygon([(x + 59 * s, top_y + 12 * s), (x + 82 * s, top_y + 37 * s),
               (x + 52 * s, top_y + 54 * s)], fill=rgba(ORANGE_DARK, alpha))
    d.rounded_rectangle([x - 43 * s, top_y - 9 * s, x + 43 * s, top_y + 9 * s],
                        radius=5 * s, fill=rgba(ORANGE_LIGHT, alpha),
                        outline=rgba(ORANGE_DARK, alpha), width=max(1, int(2 * s)))
    d.ellipse([x - 7 * s, top_y - 22 * s, x + 7 * s, top_y - 8 * s],
              fill=rgba(STEEL, alpha), outline=rgba(STEEL_DARK, alpha), width=1)
    d.ellipse([x - 74 * s, top_y + 18 * s, x - 57 * s, top_y + 40 * s],
              fill=rgba(BLACK, alpha))


def draw_level(d, x, sight_y, ground_y, alpha=255, bubble_offset=0, show_labels=True):
    """Draw the orange/white level and its orange/silver tripod.

    ``sight_y`` is the optical axis, so the cyan line of sight remains aligned
    with the telescope in every scene.
    """
    s = max(0.85, min(1.10, (ground_y - sight_y) / 500.0))
    y = sight_y
    # Tripod sits behind the instrument and its mounting plate.
    draw_tripod(d, x, y + 215 * s, ground_y, alpha, s)

    # Orange mounting/base plate, with a curved lower edge like the photo.
    base_y = y + 190 * s
    d.polygon([(x - 125 * s, base_y), (x - 112 * s, base_y + 28 * s),
               (x - 70 * s, base_y + 45 * s), (x + 70 * s, base_y + 45 * s),
               (x + 112 * s, base_y + 28 * s), (x + 125 * s, base_y)],
              fill=rgba(ORANGE, alpha), outline=rgba(ORANGE_DARK, alpha))
    d.rounded_rectangle([x - 128 * s, base_y - 13 * s, x + 128 * s, base_y + 18 * s],
                        radius=10 * s, fill=rgba(ORANGE_LIGHT, alpha),
                        outline=rgba(ORANGE_DARK, alpha), width=max(1, int(2 * s)))
    d.arc([x - 105 * s, base_y + 5 * s, x + 105 * s, base_y + 52 * s],
          5, 175, fill=rgba(ORANGE_SHADOW, alpha), width=max(1, int(4 * s)))

    # Three leveling screws and knurled knobs under the horizontal circle.
    for sx in (x - 80 * s, x, x + 80 * s):
        d.rectangle([sx - 12 * s, y + 148 * s, sx + 12 * s, y + 194 * s],
                    fill=rgba(BLACK_LIGHT, alpha), outline=rgba(BLACK, alpha), width=1)
        knob(d, sx, y + 176 * s, 25 * s, alpha, s)
        d.line([(sx - 20 * s, y + 176 * s), (sx + 20 * s, y + 176 * s)],
               fill=rgba((85, 85, 80), alpha), width=max(1, int(2 * s)))

    # Horizontal graduated circle: dark band, fine ticks and degree numerals.
    d.rounded_rectangle([x - 137 * s, y + 119 * s, x + 137 * s, y + 153 * s],
                        radius=7 * s, fill=rgba((35, 37, 38), alpha),
                        outline=rgba((12, 13, 14), alpha), width=max(1, int(2 * s)))
    for i in range(37):
        tx = x - 128 * s + i * (256 * s / 36)
        tick_h = 10 * s if i % 3 == 0 else 6 * s
        d.line([(tx, y + 122 * s), (tx, y + 122 * s + tick_h)],
               fill=rgba((225, 225, 215), alpha), width=max(1, int(s)))
    for value, tx in (("270", x - 105 * s), ("240", x - 55 * s),
                      ("210", x - 5 * s), ("180", x + 48 * s), ("150", x + 100 * s)):
        txt(d, (tx, y + 143 * s), value, max(9, 12 * s), (235, 235, 225), False, alpha=alpha)

    # White lower housing and the larger central body.
    d.rounded_rectangle([x - 145 * s, y - 5 * s, x + 145 * s, y + 67 * s],
                        radius=10 * s, fill=rgba(WHITE, alpha),
                        outline=rgba((174, 178, 178), alpha), width=max(1, int(2 * s)))
    d.rounded_rectangle([x - 101 * s, y + 43 * s, x + 105 * s, y + 126 * s],
                        radius=22 * s, fill=rgba(WHITE, alpha),
                        outline=rgba((180, 184, 184), alpha), width=max(1, int(2 * s)))
    d.polygon([(x - 126 * s, y + 48 * s), (x - 151 * s, y + 57 * s),
               (x - 151 * s, y + 78 * s), (x - 112 * s, y + 78 * s)],
              fill=rgba(WHITE_SHADE, alpha), outline=rgba((174, 178, 178), alpha))

    # Orange upper telescope housing.
    d.rounded_rectangle([x - 145 * s, y - 66 * s, x + 145 * s, y - 4 * s],
                        radius=13 * s, fill=rgba(ORANGE, alpha),
                        outline=rgba(ORANGE_DARK, alpha), width=max(1, int(3 * s)))
    d.line([(x - 133 * s, y - 56 * s), (x + 133 * s, y - 56 * s)],
           fill=rgba(ORANGE_LIGHT, alpha), width=max(1, int(3 * s)))
    # Two recessed orange slots with small metal screws.
    for sx in (x - 91 * s, x - 24 * s):
        d.rounded_rectangle([sx - 9 * s, y - 55 * s, sx + 9 * s, y - 15 * s],
                            radius=7 * s, fill=rgba(ORANGE_DARK, alpha),
                            outline=rgba(ORANGE_LIGHT, alpha), width=1)
        d.ellipse([sx - 3 * s, y - 21 * s, sx + 3 * s, y - 15 * s],
                  fill=rgba(STEEL_LIGHT, alpha))

    # Black top handle and telescope caps/objective.
    d.rounded_rectangle([x - 18 * s, y - 108 * s, x + 103 * s, y - 66 * s],
                        radius=7 * s, fill=rgba(BLACK_LIGHT, alpha),
                        outline=rgba(BLACK, alpha), width=max(1, int(2 * s)))
    d.rectangle([x - 169 * s, y - 45 * s, x - 137 * s, y + 45 * s],
                fill=rgba(BLACK_LIGHT, alpha), outline=rgba(BLACK, alpha), width=2)
    d.rounded_rectangle([x - 194 * s, y - 28 * s, x - 166 * s, y + 28 * s],
                        radius=7 * s, fill=rgba(BLACK, alpha), outline=rgba((10, 10, 10), alpha), width=2)
    for i in range(7):
        ty = y - 22 * s + i * 7 * s
        d.line([(x - 192 * s, ty), (x - 168 * s, ty)], fill=rgba((75, 75, 72), alpha), width=1)
    d.rectangle([x + 137 * s, y - 48 * s, x + 181 * s, y + 48 * s],
                fill=rgba(BLACK_LIGHT, alpha), outline=rgba(BLACK, alpha), width=2)
    d.ellipse([x + 169 * s, y - 45 * s, x + 195 * s, y + 45 * s],
              fill=rgba((20, 22, 24), alpha), outline=rgba((75, 78, 80), alpha), width=2)
    d.ellipse([x + 178 * s, y - 25 * s, x + 191 * s, y + 25 * s],
              fill=rgba((28, 83, 110), alpha), outline=rgba(CYAN, alpha), width=1)

    # Large focus knob and smaller tangent screw on the white body.
    knob(d, x + 47 * s, y - 31 * s, 40 * s, alpha, s)
    knob(d, x + 96 * s, y + 77 * s, 31 * s, alpha, s)
    txt(d, (x - 55 * s, y + 31 * s), "RGK", max(12, 18 * s), (85, 88, 88), True, alpha=alpha)

    # Circular bubble level is retained as an instructional detail; the bubble
    # is animated during step 1 without changing the telescope axis.
    bx, by = x - 83 * s, y - 91 * s
    br = 23 * s
    d.ellipse([bx - br, by - br, bx + br, by + br], fill=rgba((15, 25, 45), alpha),
              outline=rgba((115, 145, 175), alpha), width=max(1, int(2 * s)))
    d.line([(bx - br, by), (bx + br, by)], fill=rgba((80, 110, 150), alpha), width=1)
    d.line([(bx, by - br), (bx, by + br)], fill=rgba((80, 110, 150), alpha), width=1)
    bubble_x = bx + max(-10 * s, min(10 * s, bubble_offset * 0.28 * s))
    d.ellipse([bubble_x - 8 * s, by - 8 * s, bubble_x + 8 * s, by + 8 * s],
              fill=rgba(GREEN, alpha))

    if show_labels:
        txt(d, (x, y - 145 * s), "Нивелир RGK", 28, LIGHT, True, alpha=alpha)
        txt(d, (x, ground_y + 65 * s), "Штатив RGK", 28, LIGHT, True, alpha=alpha)


def draw_rod(d, x, top_y, ground_y, sight_y, alpha=255, name=True, crosshair=False):
    """Draw a white staff with numbered E graduations and red upper marks."""
    height = max(1.0, ground_y - top_y)
    width = max(30.0, min(44.0, height * 0.065))
    half = width / 2
    # Soft shadow and white staff body.
    d.rectangle([x - half + 4, top_y + 3, x + half + 4, ground_y + 3],
                fill=rgba((2, 8, 20), int(alpha * 0.35)))
    d.rectangle([x - half, top_y, x + half, ground_y], fill=rgba(WHITE, alpha),
                outline=rgba(STEEL_DARK, alpha), width=2)
    d.rectangle([x - half + 2, top_y + 2, x - half + 6, ground_y - 2],
                fill=rgba((218, 222, 222), alpha))

    segments = 12
    seg = height / segments
    number_size = max(10, min(14, int(width * 0.34)))
    for i in range(segments):
        # i=00 at the bottom, i=11 at the top, as on the supplied staff.
        yb = ground_y - i * seg
        yt = yb - seg
        if i % 2 == 0:
            d.rectangle([x - half + 1, yt + 1, x + half - 1, yb - 1],
                        fill=rgba((247, 247, 243), alpha))
        color = RED if i >= 10 else (25, 27, 28)
        side = 1 if i % 2 == 0 else -1
        # Fine subdivision ticks are underneath the large marks and numerals.
        for k in range(1, 10):
            yy = yt + seg * k / 10
            d.line([(x - half + 1, yy), (x - half + width * 0.10, yy)],
                   fill=rgba(color, int(alpha * 0.60)), width=1)
        ex = x + side * width * 0.27
        bar_length = width * 0.36
        bar_width = max(3, int(width * 0.10))
        # E-shaped large graduation, alternately facing left and right.
        d.line([(ex, yt + seg * 0.12), (ex, yb - seg * 0.12)],
               fill=rgba(color, alpha), width=bar_width)
        for yy in (yt + seg * 0.14, (yt + yb) / 2, yb - seg * 0.14):
            d.line([(ex, yy), (ex - side * bar_length, yy)],
                   fill=rgba(color, alpha), width=bar_width)
        # Two-digit decimeter number on the opposite side, with a narrow
        # white outline so it stays legible without touching the E marks.
        nx = x - side * width * 0.28
        d.text((nx, (yt + yb) / 2), f"{i:02d}", font=font(number_size, True),
               fill=rgba(color, alpha), anchor="mm", stroke_width=1,
               stroke_fill=rgba(WHITE, alpha))
        d.line([(x - half, yb), (x + half, yb)], fill=rgba((170, 176, 178), alpha), width=1)

    d.line([(x - half, top_y), (x + half, top_y)], fill=rgba(STEEL_DARK, alpha), width=3)
    d.line([(x - half, ground_y), (x + half, ground_y)], fill=rgba(STEEL_DARK, alpha), width=3)
    if name:
        txt(d, (x, top_y - 39), "Рейка RGK", 22, MUTED, True, alpha=alpha)

    # Tint only the measured interval; the staff markings remain visible.
    d.rectangle([x - half - 5, sight_y, x + half + 5, ground_y],
                fill=rgba(CYAN, int(28 * alpha / 255)))
    if crosshair:
        d.ellipse([x - 15, sight_y - 15, x + 15, sight_y + 15],
                  outline=rgba(CYAN, alpha), width=3)
        d.line([(x - 31, sight_y), (x + 31, sight_y)], fill=rgba(CYAN, alpha), width=3)
        d.line([(x, sight_y - 31), (x, sight_y + 31)], fill=rgba(CYAN, alpha), width=3)
