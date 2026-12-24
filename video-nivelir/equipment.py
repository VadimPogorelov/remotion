"""Composite the user's transparent equipment photographs into the animation.

The three PNGs in assets/ are the photographs supplied in the conversation.
They already have transparent backgrounds, so they can be pasted directly onto
the dark-blue frames without a white rectangle or a vector replacement.
"""
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ASSETS = Path(__file__).resolve().parent / "assets"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

CYAN = (95, 208, 255)
LIGHT = (228, 238, 255)
MUTED = (150, 170, 210)

# Cropped reference geometry.  The optical axis in the level photograph is
# approximately y=375 in the original 1200x1200 image.
LEVEL_SOURCE = "level_photo.png"
TRIPOD_SOURCE = "tripod_photo.png"
ROD_SOURCE = "rod_photo.png"
LEVEL_CROP = (32, 166, 1168, 1034)
TRIPOD_CROP = (311, 30, 895, 1166)
ROD_CROP = (381, 13, 419, 787)
LEVEL_AXIS_RATIO = (375 - LEVEL_CROP[1]) / (LEVEL_CROP[3] - LEVEL_CROP[1])


@lru_cache(maxsize=None)
def font(size, bold=True):
    return ImageFont.truetype(FONT_BOLD if bold else FONT_REG, max(8, int(size)))


def rgba(color, alpha=255):
    return (color[0], color[1], color[2], max(0, min(255, int(alpha))))


def txt(d, xy, value, size=20, color=LIGHT, bold=False, anchor="mm", alpha=255):
    d.text(xy, value, font=font(size, bold), fill=rgba(color, alpha), anchor=anchor)


@lru_cache(maxsize=None)
def source_sprite(name):
    crops = {
        LEVEL_SOURCE: LEVEL_CROP,
        TRIPOD_SOURCE: TRIPOD_CROP,
        ROD_SOURCE: ROD_CROP,
    }
    image = Image.open(ASSETS / name).convert("RGBA")
    # Use the explicit crop rather than relying on a possibly empty alpha edge.
    return image.crop(crops[name])


@lru_cache(maxsize=128)
def resized_sprite(name, width):
    sprite = source_sprite(name)
    width = max(1, int(width))
    height = max(1, round(sprite.height * width / sprite.width))
    return sprite.resize((width, height), Image.Resampling.LANCZOS)


def paste_sprite(image, name, center_x, top_y, width, alpha=255):
    sprite = resized_sprite(name, width)
    if alpha < 255:
        sprite = sprite.copy()
        sprite.putalpha(sprite.getchannel("A").point(lambda a: int(a * max(0, alpha) / 255)))
    left = round(center_x - sprite.width / 2)
    top = round(top_y)
    image.paste(sprite, (left, top), sprite)
    return sprite.width, sprite.height, left, top


def draw_level(image, x, sight_y, ground_y, alpha=255, bubble_offset=0, show_labels=True):
    """Place the level photo on its tripod photo, aligned to the sight axis."""
    # The two source photographs have the same original pixel scale.  Keeping
    # their relative scale makes the assembly look natural in every scene.
    level_width = max(310, min(420, round((ground_y - sight_y) * 0.68)))
    level = resized_sprite(LEVEL_SOURCE, level_width)
    level_height = level.height
    axis_offset = level_height * LEVEL_AXIS_RATIO
    level_top = sight_y - axis_offset

    # Same scale for the tripod as for the level, with its feet on the ground.
    tripod_width = max(1, round(level_width * (TRIPOD_CROP[2] - TRIPOD_CROP[0]) /
                                (LEVEL_CROP[2] - LEVEL_CROP[0])))
    tripod = resized_sprite(TRIPOD_SOURCE, tripod_width)
    tripod_top = ground_y - tripod.height
    paste_sprite(image, TRIPOD_SOURCE, x, tripod_top, tripod_width, alpha)
    paste_sprite(image, LEVEL_SOURCE, x, level_top, level_width, alpha)

    if show_labels:
        d = ImageDraw.Draw(image, "RGBA")
        txt(d, (x, level_top - 42), "Нивелир RGK", 28, LIGHT, True, alpha=alpha)
        txt(d, (x, ground_y + 65), "Штатив RGK", 28, LIGHT, True, alpha=alpha)
    # bubble_offset is intentionally unused: the actual circular-level inset is
    # drawn separately in the setup scene, while the equipment itself stays a
    # photograph exactly as supplied.


def draw_rod(image, x, top_y, ground_y, sight_y, alpha=255, name=True, crosshair=False):
    """Place the transparent photograph of the numbered leveling staff."""
    height = max(1, round(ground_y - top_y))
    source = source_sprite(ROD_SOURCE)
    width = max(12, round(height * source.width / source.height))
    paste_sprite(image, ROD_SOURCE, x, top_y, width, alpha)

    d = ImageDraw.Draw(image, "RGBA")
    if name:
        txt(d, (x, top_y - 39), "Рейка RGK", 22, MUTED, True, alpha=alpha)

    # A subtle measurement tint and crosshair are overlays, not replacement
    # artwork; the staff markings remain the actual photograph.
    d.rectangle([x - width / 2 - 5, sight_y, x + width / 2 + 5, ground_y],
                fill=rgba(CYAN, int(24 * alpha / 255)))
    if crosshair:
        d.ellipse([x - 15, sight_y - 15, x + 15, sight_y + 15],
                  outline=rgba(CYAN, alpha), width=3)
        d.line([(x - 31, sight_y), (x + 31, sight_y)], fill=rgba(CYAN, alpha), width=3)
        d.line([(x, sight_y - 31), (x, sight_y + 31)], fill=rgba(CYAN, alpha), width=3)
