"""Draw scores.json as 192x32 PNGs for Glance Private Apps.

For each machine it writes site/<machine>-champ.png (Grand Champion) and
site/<machine>-scores.png (high scores 1-4), plus site/index.html to check
them in a browser. Cloudflare Pages publishes the site/ folder.
The pixel font and icons are original, drawn here.
"""

import json
import os
import re

from PIL import Image

W, H = 192, 32
LEFT, RIGHT = 10, 181          # SCROLL safe zone: 10 px clear at each side
ICON = 32                      # icons fill the full sign height
TEXT_X = LEFT + ICON + 4
GOLD = (255, 176, 0)
INK = (244, 247, 255)
DIM = (124, 138, 165)
OUT = "site"

# 5x7 font. Each glyph is 7 rows; "#" is a lit pixel.
F5 = {
    "A": ".###.|#...#|#...#|#####|#...#|#...#|#...#",
    "B": "####.|#...#|#...#|####.|#...#|#...#|####.",
    "C": ".###.|#...#|#....|#....|#....|#...#|.###.",
    "D": "####.|#...#|#...#|#...#|#...#|#...#|####.",
    "E": "#####|#....|#....|####.|#....|#....|#####",
    "F": "#####|#....|#....|####.|#....|#....|#....",
    "G": ".###.|#...#|#....|#.###|#...#|#...#|.###.",
    "H": "#...#|#...#|#...#|#####|#...#|#...#|#...#",
    "I": ".###.|..#..|..#..|..#..|..#..|..#..|.###.",
    "J": "..###|...#.|...#.|...#.|...#.|#..#.|.##..",
    "K": "#...#|#..#.|#.#..|##...|#.#..|#..#.|#...#",
    "L": "#....|#....|#....|#....|#....|#....|#####",
    "M": "#...#|##.##|#.#.#|#.#.#|#...#|#...#|#...#",
    "N": "#...#|#...#|##..#|#.#.#|#..##|#...#|#...#",
    "O": ".###.|#...#|#...#|#...#|#...#|#...#|.###.",
    "P": "####.|#...#|#...#|####.|#....|#....|#....",
    "Q": ".###.|#...#|#...#|#...#|#.#.#|#..#.|.##.#",
    "R": "####.|#...#|#...#|####.|#.#..|#..#.|#...#",
    "S": ".###.|#...#|#....|.###.|....#|#...#|.###.",
    "T": "#####|..#..|..#..|..#..|..#..|..#..|..#..",
    "U": "#...#|#...#|#...#|#...#|#...#|#...#|.###.",
    "V": "#...#|#...#|#...#|#...#|#...#|.#.#.|..#..",
    "W": "#...#|#...#|#...#|#.#.#|#.#.#|#.#.#|.#.#.",
    "X": "#...#|#...#|.#.#.|..#..|.#.#.|#...#|#...#",
    "Y": "#...#|#...#|.#.#.|..#..|..#..|..#..|..#..",
    "Z": "#####|....#|...#.|..#..|.#...|#....|#####",
    "0": ".###.|#...#|#..##|#.#.#|##..#|#...#|.###.",
    "1": "..#..|.##..|..#..|..#..|..#..|..#..|.###.",
    "2": ".###.|#...#|....#|...#.|..#..|.#...|#####",
    "3": "#####|...#.|..#..|...#.|....#|#...#|.###.",
    "4": "...#.|..##.|.#.#.|#..#.|#####|...#.|...#.",
    "5": "#####|#....|####.|....#|....#|#...#|.###.",
    "6": "..##.|.#...|#....|####.|#...#|#...#|.###.",
    "7": "#####|....#|...#.|..#..|.#...|.#...|.#...",
    "8": ".###.|#...#|#...#|.###.|#...#|#...#|.###.",
    "9": ".###.|#...#|#...#|.####|....#|...#.|.##..",
    "?": ".###.|#...#|....#|...#.|..#..|.....|..#..",
    "#": ".#.#.|.#.#.|#####|.#.#.|#####|.#.#.|.#.#.",
    "-": "...|...|...|###|...|...|...",
    ",": ".|.|.|.|.|#|#",
    ".": ".|.|.|.|.|.|#",
    "!": "#|#|#|#|#|.|#",
    "'": "#|#|.|.|.|.|.",
    "&": ".##..|#..#.|.##..|.#...|#.#.#|#..#.|.##.#",
    ":": ".|#|.|.|.|#|.",
    " ": "...|...|...|...|...|...|...",
}
# Narrow 4x7 digits for the big Grand Champion score.
F4 = {
    "0": ".##.|#..#|#..#|#..#|#..#|#..#|.##.",
    "1": "..#.|.##.|..#.|..#.|..#.|..#.|.###",
    "2": ".##.|#..#|...#|..#.|.#..|#...|####",
    "3": "###.|...#|...#|.##.|...#|...#|###.",
    "4": "#..#|#..#|#..#|####|...#|...#|...#",
    "5": "####|#...|###.|...#|...#|#..#|.##.",
    "6": ".##.|#...|#...|###.|#..#|#..#|.##.",
    "7": "####|...#|..#.|..#.|.#..|.#..|.#..",
    "8": ".##.|#..#|#..#|.##.|#..#|#..#|.##.",
    "9": ".##.|#..#|#..#|.###|...#|...#|.##.",
    ",": ".|.|.|.|.|#|#",
}

KATANAS = """
WS............SW
.WS..........SW.
..WS........SW..
...WS......SW...
....WS....SW....
.....WS..SW.....
......WSSW......
.......WS.......
......SWWS......
....GSW..WSG....
.....G....G.....
....RKG..GKR....
...KR......RK...
..RK........KR..
.KR..........RK.
RK............KR
"""
PINBALL = """
................
.....LLLLLL.....
...LLLLLLLLSS...
..LLLLLLLLSSSS..
..LLWWWLLSSSSS..
.LLLWWWLSSSSSSD.
.LLLWWWSSSSSSDD.
.LLLLLSSSSSSDDD.
.LLLLSSSSSSDDDD.
.LLLSSSSSSDDDDD.
.LLSSSSSSDDDDDD.
..SSSSSSDDDDDD..
..SSSSSDDDDDDD..
...SSSDDDDDDD...
.....DDDDDD.....
................
"""
LEGEND = {"W": (255, 255, 255), "S": (200, 208, 220), "L": (225, 230, 238),
          "D": (110, 118, 130), "G": (255, 176, 0), "R": (210, 31, 38),
          "K": (70, 70, 70)}
# Name keyword -> icon. Add a line here for each new machine.
ICONS = {"DEADPOOL": KATANAS}


def glyph(font, ch):
    g = font.get(ch) or F5.get(ch) or F5["?"]
    return g.split("|")


def text_width(s, font=F5, scale=1, space=None):
    widths = [len(glyph(font, ch)[0]) for ch in s]
    gap = scale if space is None else space
    return sum(widths) * scale + max(0, len(widths) - 1) * gap


def text(img, s, x, y, color, font=F5, scale=1, align="left", tall=None,
         space=None):
    """Draw text. `scale` stretches width (and height); `tall` overrides
    the vertical stretch so digits can be taller than they are wide."""
    sy = tall or scale
    gap = scale if space is None else space
    if align == "right":
        x -= text_width(s, font, scale, space) - 1
    for ch in s:
        rows = glyph(font, ch)
        for ry, row in enumerate(rows):
            for rx, px in enumerate(row):
                if px == "#":
                    for dy in range(sy):
                        for dx in range(scale):
                            X, Y = x + rx * scale + dx, y + ry * sy + dy
                            if 0 <= X < W and 0 <= Y < H:
                                img.putpixel((X, Y), color)
        x += len(rows[0]) * scale + gap


def fit(s, maxw):
    while s and text_width(s) > maxw:
        s = s[:-1]
    return s


ICON_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons")
AVATAR_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "avatars")


def avatar_file(initials):
    """A teammate's round avatar badge saved by bridge.py, if there is one."""
    path = os.path.join(AVATAR_DIR, f"{initials}.png")
    return Image.open(path).convert("RGBA") if os.path.exists(path) else None


def paste(img, pic, x, y):
    for yy in range(pic.height):
        for xx in range(pic.width):
            r, g, b, a = pic.getpixel((xx, yy))
            if a >= 128:
                img.putpixel((x + xx, y + yy), (r, g, b))


def icon_file(name):
    """Your own picture for a machine: icons/<machine-slug>.png, e.g.
    icons/deadpool.png. 32x32 is used as drawn, 16x16 is doubled; other
    sizes are shrunk to fit 32x32."""
    path = os.path.join(ICON_DIR, slug(name) + ".png")
    if not os.path.exists(path):
        return None
    pic = Image.open(path).convert("RGBA")
    if pic.size not in ((16, 16), (32, 32)):
        pic.thumbnail((32, 32), Image.LANCZOS)
    return pic


def icon(img, name):
    """Draw the machine's 16x16 icon at 2x so it fills the 32-pixel height."""
    pic = icon_file(name)
    if pic:
        k = 2 if pic.size == (16, 16) else 1
        ox = LEFT + (ICON - pic.width * k) // 2
        oy = (ICON - pic.height * k) // 2
        for y in range(pic.height):
            for x in range(pic.width):
                r, g, b, a = pic.getpixel((x, y))
                if a >= 128:  # see-through pixels stay black
                    block(img, ox + x * k, oy + y * k, k, (r, g, b))
        return
    k = ICON // 16
    art = PINBALL
    for key, a in ICONS.items():
        if key in name.upper():
            art = a
    for y, row in enumerate(art.strip("\n").split("\n")):
        for x, ch in enumerate(row):
            if ch in LEGEND:
                block(img, LEFT + x * k, y * k, k, LEGEND[ch])


def block(img, x, y, k, color):
    for dy in range(k):
        for dx in range(k):
            img.putpixel((x + dx, y + dy), color)


def commas(n):
    return f"{int(n):,}"


def short(n):
    n = int(n)
    if n >= 1_000_000_000:
        return f"{n // 1_000_000_000}.{(n % 1_000_000_000) // 10_000_000:02d}B"
    if n >= 1_000_000:
        return f"{n // 1_000_000}.{(n % 1_000_000) // 100_000}M"
    return commas(n)


def strip(img, name, tag):
    tw = text_width(tag)
    text(img, tag, RIGHT, 0, DIM, align="right")
    text(img, fit(name.upper(), RIGHT - TEXT_X - tw - 5), TEXT_X, 0, GOLD)


def champ(m):
    img = Image.new("RGB", (W, H))
    strip(img, m["name"], "GRAND CHAMPION")
    icon(img, m["name"])
    scores = m.get("scores") or []
    if not scores:
        text(img, "NO SCORES YET", TEXT_X, 14, DIM)
        return img
    gc = scores[0]
    initials = str(gc["initials"]).upper()
    s = commas(gc["score"])
    # Hero: initials and score fill y 9-29 (7-row glyphs stretched 3x tall).
    room = RIGHT - TEXT_X + 1
    iw = text_width(initials, scale=2)
    sw = text_width(s, F4, 2)
    av = avatar_file(initials)
    if av:
        # Avatar beside the initials, then the big score. Try roomiest first.
        for ini_scale, space in ((2, None), (1, None), (1, 1)):
            ini_w = text_width(initials, scale=ini_scale)
            sw2 = text_width(s, F4, 2, space)
            if av.width + 2 + ini_w + 4 + sw2 <= room:
                paste(img, av, TEXT_X, 19 - av.height // 2)
                text(img, initials, TEXT_X + av.width + 2, 9, GOLD,
                     scale=ini_scale, tall=3)
                text(img, s, RIGHT, 9, INK, F4, 2, align="right", tall=3,
                     space=space)
                return img
    if iw + 6 + sw <= room:
        text(img, initials, TEXT_X, 9, GOLD, scale=2, tall=3)
        text(img, s, RIGHT, 9, INK, F4, 2, align="right", tall=3)
    elif text_width(initials) + 4 + sw <= room:  # narrower initials
        text(img, initials, TEXT_X, 9, GOLD, tall=3)
        text(img, s, RIGHT, 9, INK, F4, 2, align="right", tall=3)
    else:  # very long score: smaller, still centred
        text(img, initials, TEXT_X, 12, GOLD, scale=2)
        text(img, s, RIGHT, 15, INK, align="right")
    return img


def high_scores(m):
    img = Image.new("RGB", (W, H))
    strip(img, m["name"], "HIGH SCORES")
    icon(img, m["name"])
    rows = (m.get("scores") or [])[1:5]
    if not rows:
        text(img, "NO SCORES YET", TEXT_X, 14, DIM)
        return img
    col_w = (RIGHT - TEXT_X + 1) // 2
    for i, s in enumerate(rows):
        x = TEXT_X + (i % 2) * col_w
        y = 12 + (i // 2) * 11
        text(img, str(i + 1), x, y, GOLD)
        text(img, str(s["initials"]).upper(), x + 7, y, INK)
        text(img, short(s["score"]), x + col_w - 5, y, INK, align="right")
    return img


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "machine"


def main():
    with open("scores.json") as f:
        data = json.load(f)
    os.makedirs(OUT, exist_ok=True)
    links = []
    for m in data.get("machines", []):
        s = slug(m["name"])
        for kind, draw in (("champ", champ), ("scores", high_scores)):
            path = f"{s}-{kind}.png"
            draw(m).save(os.path.join(OUT, path), optimize=True)
            links.append(path)
    for extra in ("open-late.png", "welcome.png"):
        if os.path.exists(os.path.join(OUT, extra)):
            links.insert(0, extra)
    with open(os.path.join(OUT, "index.html"), "w") as f:
        f.write("<!doctype html><title>Pinball scores for Glance</title>"
                "<body style='background:#111;color:#ccc;font-family:sans-serif'>")
        for p in links:
            f.write(f"<p>{p}<br><img src='{p}' width=768 height=128 "
                    "style='image-rendering:pixelated'></p>")
    print("Wrote", ", ".join(links))


if __name__ == "__main__":
    main()
