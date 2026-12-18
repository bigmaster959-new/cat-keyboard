# Deny Everything: The Cat on the Keyboard.
#
# A one-frame visual gag drawn entirely with the Python standard library:
# a cat caught sitting on a keyboard, one paw still planted on the keys,
# wearing a wide-eyed innocent "who, me?" face while the monitor behind it
# glows with the gibberish it just typed.  The composition is built to read
# at thumbnail size -- huge face, huge paw, bright screen, flying letters.
#
# Rendering is a tiny software rasteriser over an RGB bytearray (ellipses,
# polygons, rounded rectangles, thick strokes, a 5x7 bitmap font) plus a
# hand-rolled PNG encoder (zlib + struct), so no third-party code is used.
# Writes /output/entry.png when /output exists, else ./entry.png.

import math
import os
import struct
import zlib

W = H = 1024
canvas = bytearray(W * H * 3)


def put(x, y, color):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        canvas[i:i + 3] = bytes(color)


def blend(x, y, color, alpha):
    """Alpha-composite color over the canvas at (x, y); alpha in 0..1."""
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        keep = 1.0 - alpha
        canvas[i] = int(canvas[i] * keep + color[0] * alpha)
        canvas[i + 1] = int(canvas[i + 1] * keep + color[1] * alpha)
        canvas[i + 2] = int(canvas[i + 2] * keep + color[2] * alpha)


def rect(x0, y0, x1, y1, color):
    x0, x1 = max(0, x0), min(W, x1)
    row = bytes(color) * max(0, x1 - x0)
    for y in range(max(0, y0), min(H, y1)):
        i = (y * W + x0) * 3
        canvas[i:i + len(row)] = row


def ellipse(cx, cy, rx, ry, color):
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        rect(int(cx - dx), y, int(cx + dx) + 1, y + 1, color)


def ellipse_outline(cx, cy, rx, ry, color, thick=6):
    steps = max(48, int(2 * math.pi * max(rx, ry)))
    for s in range(steps + 1):
        a = 2 * math.pi * s / steps
        disc(cx + rx * math.cos(a), cy + ry * math.sin(a), thick / 2, color)


def disc(cx, cy, r, color):
    ellipse(cx, cy, r, r, color)


def polygon(points, color):
    """Scanline polygon fill."""
    ys = [p[1] for p in points]
    for y in range(max(0, int(min(ys))), min(H, int(max(ys)) + 1)):
        nodes = []
        n = len(points)
        for i in range(n):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            rect(int(nodes[i]), y, int(nodes[i + 1]) + 1, y + 1, color)


def rounded_rect(x0, y0, x1, y1, r, color):
    rect(x0 + r, y0, x1 - r, y1, color)
    rect(x0, y0 + r, x1, y1 - r, color)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        disc(cx, cy, r, color)


def line(x1, y1, x2, y2, color, thick=6):
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1)))
    for s in range(steps + 1):
        disc(x1 + (x2 - x1) * s / steps, y1 + (y2 - y1) * s / steps,
             thick / 2, color)


def arc(cx, cy, rx, ry, a0, a1, color, thick=7):
    steps = max(16, int(abs(a1 - a0) * max(rx, ry)))
    for s in range(steps + 1):
        a = a0 + (a1 - a0) * s / steps
        disc(cx + rx * math.cos(a), cy + ry * math.sin(a), thick / 2, color)


# 5x7 bitmap font for the characters the scene needs (rows top to bottom).
FONT = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "B": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "C": [".####", "#....", "#....", "#....", "#....", "#....", ".####"],
    "D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "F": ["#####", "#....", "#....", "####.", "#....", "#....", "#...."],
    "G": [".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"],
    "J": ["..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "Q": [".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "V": ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    "X": ["#...#", ".#.#.", "..#..", "..#..", "..#..", ".#.#.", "#...#"],
    "Y": ["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."],
    "Z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
    ";": [".....", "..#..", "..#..", ".....", "..#..", "..#..", ".#..."],
    "'": ["..#..", "..#..", ".#...", ".....", ".....", ".....", "....."],
    "!": ["..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."],
    "?": [".###.", "#...#", "....#", "...#.", "..#..", ".....", "..#.."],
    " ": ["....."] * 7,
}


def text(x, y, s, color, scale=4, tracking=2):
    cx = x
    for ch in s.upper():
        glyph = FONT.get(ch, FONT[" "])
        for gy, row in enumerate(glyph):
            for gx, px in enumerate(row):
                if px == "#":
                    rect(cx + gx * scale, y + gy * scale,
                         cx + (gx + 1) * scale, y + (gy + 1) * scale, color)
        cx += (5 + tracking) * scale
    return cx


def text_width(s, scale=4, tracking=2):
    return len(s) * (5 + tracking) * scale - tracking * scale


# Palette: midnight room, glowing screen, ginger tabby.
NAVY_TOP = (24, 28, 64)
NAVY_BOT = (58, 36, 92)
FRAME = (28, 30, 44)
SCREEN_TOP = (10, 74, 84)
SCREEN_BOT = (16, 120, 110)
GIBBER = (140, 255, 190)
GIBBER2 = (120, 230, 255)
DESK = (96, 62, 44)
KEYBOARD = (44, 48, 70)
KEY = (226, 232, 245)
KEY_EDGE = (150, 160, 190)
KEY_HOT = (255, 196, 64)
CAT = (244, 150, 62)
CAT_DARK = (205, 105, 38)
CREAM = (255, 238, 214)
PINK = (255, 140, 160)
INK = (40, 30, 34)
WHITE = (255, 255, 255)


def gradient(y0, y1, top, bot, x0=0, x1=W):
    for y in range(y0, y1):
        t = (y - y0) / max(1, y1 - y0)
        rect(x0, y, x1, y + 1,
             tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)))


def draw_scene():
    # Room and desk.
    gradient(0, H, NAVY_TOP, NAVY_BOT)
    rect(0, 792, W, H, DESK)
    rect(0, 792, W, 806, (120, 80, 54))

    # Monitor with the glowing gibberish the cat just typed.
    rounded_rect(52, 42, 972, 566, 34, FRAME)
    gradient(72, 536, SCREEN_TOP, SCREEN_BOT, 82, 942)
    rounded_rect(82, 72, 942, 104, 8, (8, 52, 62))
    for i, dot in enumerate(((255, 96, 96), (255, 196, 64), (110, 230, 140))):
        disc(112 + i * 42, 88, 11, dot)
    text(120, 128, "ASDFGHJKL;;;;", GIBBER, scale=7)
    text(120, 205, "QWERTYUIOP ASDF", GIBBER2, scale=6)
    text(120, 272, "ZXCVBNM ;;;; ASDF", GIBBER, scale=6)
    text(120, 338, "HJKLHJKL;;;;", GIBBER2, scale=6)
    rect(120, 408, 150, 452, GIBBER)  # blinking cursor block
    # Monitor stand, mostly hidden behind the cat.
    rect(472, 566, 552, 640, FRAME)
    polygon([(392, 648), (632, 648), (672, 692), (352, 692)], FRAME)

    # Keyboard in perspective across the bottom of the frame.
    polygon([(36, 1024), (988, 1024), (896, 786), (128, 786)], KEYBOARD)
    polygon([(128, 786), (896, 786), (884, 812), (140, 812)], (66, 72, 100))
    key_rows = [(824, 58, 150), (884, 66, 118), (948, 76, 82)]
    for row_y, key_h, inset in key_rows:
        x = inset
        while x < W - inset - 70:
            rounded_rect(x, row_y, x + 72, row_y + key_h, 10, KEY_EDGE)
            rounded_rect(x + 3, row_y + 3, x + 69, row_y + key_h - 6, 8, KEY)
            x += 84
    # The keys under the planted paw glow hot and sit pressed down.
    for kx in (706, 790, 874):
        rounded_rect(kx, 890, kx + 72, 950, 10, (214, 140, 30))
        rounded_rect(kx + 3, 893, kx + 69, 944, 8, KEY_HOT)
    text(726, 902, "A", INK, scale=5)
    text(810, 902, "S", INK, scale=5)
    text(894, 902, "D", INK, scale=5)

    # Tail curling up the right side, striped.
    arc(838, 760, 120, 190, -1.5, 1.9, CAT, thick=58)
    arc(838, 760, 120, 190, -1.5, -0.9, CAT_DARK, thick=60)
    arc(838, 760, 120, 190, 0.4, 0.8, CAT_DARK, thick=60)

    # Body sitting squarely on the keyboard, cream belly.  Kept narrower
    # than the keyboard so rows of keys stay visible on both sides.
    ellipse(462, 790, 268, 238, CAT)
    ellipse(462, 842, 162, 168, CREAM)
    for sx in (240, 286, 638, 684):
        arc(sx, 760, 26, 120, -1.2, 1.2, CAT_DARK, thick=16)

    # Raised left paw: the universal "not me" wave.
    line(300, 720, 196, 586, CAT, thick=92)
    ellipse(182, 548, 74, 88, CAT)
    ellipse(182, 562, 52, 62, CREAM)
    for tx, ty in ((140, 478), (182, 462), (224, 478)):
        ellipse(tx, ty, 24, 34, CAT)
        ellipse(tx, ty + 4, 13, 20, PINK)
    ellipse(182, 574, 30, 24, PINK)  # paw pad
    # Motion arcs around the waving paw.
    arc(182, 548, 118, 132, 2.6, 3.7, WHITE, thick=9)
    arc(182, 548, 146, 162, 2.7, 3.6, GIBBER2, thick=9)

    # Right arm reaching down, paw still planted on the hot keys.
    line(640, 730, 768, 884, CAT, thick=104)
    ellipse(790, 916, 112, 66, CAT)
    for tx in (716, 770, 824, 872):
        ellipse(tx, 962, 30, 30, CAT)
        ellipse(tx, 968, 16, 16, CREAM)
    ellipse(790, 918, 62, 36, CREAM)
    # Letters bursting off the keyboard from the crime scene.
    text(902, 800, "A", KEY_HOT, scale=7)
    text(656, 796, ";", GIBBER, scale=8)
    text(936, 872, "S", GIBBER2, scale=7)
    text(84, 862, "F", PINK, scale=6)
    for sx, sy in ((690, 770), (940, 760), (120, 820)):
        line(sx - 22, sy, sx + 22, sy, WHITE, thick=8)
        line(sx, sy - 22, sx, sy + 22, WHITE, thick=8)

    # Ears with pink inners.
    polygon([(292, 392), (316, 196), (452, 300)], CAT)
    polygon([(708, 392), (684, 196), (548, 300)], CAT)
    polygon([(326, 356), (340, 248), (420, 308)], PINK)
    polygon([(674, 356), (660, 248), (580, 308)], PINK)

    # Head: the biggest thing in the frame.
    ellipse(500, 492, 262, 222, CAT)
    ellipse(500, 596, 168, 108, CREAM)  # muzzle
    for sx, sy in ((428, 300), (500, 284), (572, 300)):
        line(sx, sy, sx, sy + 54, CAT_DARK, thick=17)  # forehead stripes
    for sx in (268, 732):
        line(sx, 520, sx + (44 if sx < 500 else -44), 536, CAT_DARK, thick=15)
        line(sx, 576, sx + (44 if sx < 500 else -44), 584, CAT_DARK, thick=15)

    # Huge innocent eyes, pupils slid sideways away from the evidence.
    for ex in (402, 598):
        ellipse(ex, 472, 66, 84, WHITE)
        ellipse_outline(ex, 472, 66, 84, INK, thick=7)
        ellipse(ex - 26, 446, 30, 42, INK)
        disc(ex - 36, 428, 12, WHITE)
        disc(ex - 14, 466, 6, WHITE)
    # Raised guilty brows.
    arc(402, 372, 62, 34, 3.5, 5.9, INK, thick=11)
    arc(598, 372, 62, 34, 3.5, 5.9, INK, thick=11)
    # Blush, nose, tiny denying mouth, whiskers.
    ellipse(320, 576, 44, 24, PINK)
    ellipse(680, 576, 44, 24, PINK)
    polygon([(472, 566), (528, 566), (500, 596)], PINK)
    arc(474, 600, 27, 20, 0.15, 2.9, INK, thick=8)
    arc(526, 600, 27, 20, 0.25, 3.0, INK, thick=8)
    for wy, tilt in ((556, -26), (592, 0), (626, 26)):
        line(356, wy, 196, wy + tilt, WHITE, thick=6)
        line(644, wy, 804, wy + tilt, WHITE, thick=6)
    # Nervous sweat drops.
    for sx, sy in ((238, 330), (770, 306)):
        polygon([(sx, sy - 34), (sx - 20, sy + 18), (sx + 20, sy + 18)],
                GIBBER2)
        disc(sx, sy + 16, 20, GIBBER2)

    # Speech bubble: the denial itself.
    polygon([(700, 238), (612, 330), (764, 272)], WHITE)
    ellipse(796, 156, 168, 104, WHITE)
    ellipse_outline(796, 156, 168, 104, INK, thick=7)
    text(796 - text_width("ME?", scale=10) // 2, 92, "ME?", INK, scale=10)
    text(796 - text_width("NEVER!", scale=6) // 2, 176, "NEVER!",
         (214, 48, 72), scale=6)


def write_png(path):
    """Encode the RGB canvas as a PNG using only zlib and struct."""
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)  # filter type: none
        raw += canvas[y * stride:(y + 1) * stride]

    def chunk(tag, payload):
        return (struct.pack(">I", len(payload)) + tag + payload
                + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    draw_scene()
    if os.path.isdir("/output"):
        write_png("/output/entry.png")
    else:
        write_png("entry.png")


if __name__ == "__main__":
    main()
