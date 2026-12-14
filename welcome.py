"""Draw site/welcome.png: a 192x32 'Welcome to Comic Sans Stouffville' sign
and site/open-late.png ('Open late Fridays')
in the style of the shop's own Comic Sans logo (yellow comic letters on a red
burst, purple halftone dots, and the hooded wizard)."""

import math
import os

from PIL import Image, ImageDraw

from render import F5, H, W, text, text_width

PURPLE_BG = (52, 22, 72)
DOT = (104, 92, 210)
RED = (220, 30, 40)
BLACK = (0, 0, 0)
YELLOW = (255, 232, 60)
GOLD = (240, 180, 20)
WHITE = (255, 255, 255)

# Hooded wizard from the shop logo, 16x16 (P hood, p hood shade, S skin,
# e eyes, k beard/moustache, f flame).
WIZARD = """
.......f........
......fff.......
.....ffPf.......
.....PPPP.......
....PPPPPP......
...PPPPPPPP.....
..PPpppppppP....
..PpSSSSSSpP....
..PpSeSSeSpP....
..PpSSSSSSpP....
..PpSkkkkSpP....
..PPpSkkSpPP....
.PPPPpkkpPPPP...
PPPPPPPPPPPPPP..
PPPPpPPPPpPPPPP.
PPPPpPPPPpPPPPP.
"""
WIZ = {"P": (120, 50, 170), "p": (70, 25, 110), "S": (235, 180, 150),
       "e": (20, 10, 20), "k": (30, 15, 20), "f": (190, 90, 255)}


def outlined(img, s, x, y, fill, scale=1, shade=None):
    """Text with a 1-pixel black outline; optional darker lower half."""
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            if dx or dy:
                text(img, s, x + dx, y + dy, BLACK, scale=scale)
    text(img, s, x, y, fill, scale=scale)
    if shade:
        h = 7 * scale
        top = Image.new("RGB", (W, H), BLACK)
        text(top, s, x, y, shade, scale=scale)
        for yy in range(y + h // 2 + 1, y + h):
            for xx in range(W):
                if top.getpixel((xx, yy)) == shade:
                    img.putpixel((xx, yy), shade)


def sign(top, big, bottom, filename):
    img = Image.new("RGB", (W, H), PURPLE_BG)
    d = ImageDraw.Draw(img)
    # Halftone dots.
    for y in range(1, H, 4):
        for x in range((y // 4) % 2 * 2, W, 4):
            d.point((x, y), DOT)

    cx, cy = 86, 16
    # Red comic burst behind the name.
    pts = []
    for i in range(28):
        a = math.pi * 2 * i / 28
        rx, ry = (72, 16) if i % 2 == 0 else (60, 11)
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    d.polygon(pts, fill=RED, outline=BLACK)

    bw = text_width(big, scale=2)
    outlined(img, big, cx - bw // 2, 9, YELLOW, scale=2, shade=GOLD)
    for s, y in ((top, 1), (bottom, 24)):
        outlined(img, s, cx - text_width(s) // 2, y, WHITE)

    for y, row in enumerate(WIZARD.strip("\n").split("\n")):
        for x, ch in enumerate(row):
            if ch in WIZ:
                img.putpixel((165 + x, 8 + y), WIZ[ch])

    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "site")
    os.makedirs(out, exist_ok=True)
    img.save(os.path.join(out, filename))
    print("Wrote", filename)


def main():
    sign("WELCOME TO", "COMIC SANS", "STOUFFVILLE", "welcome.png")
    sign("COMIC SANS", "OPEN LATE", "FRIDAYS", "open-late.png")


if __name__ == "__main__":
    main()
