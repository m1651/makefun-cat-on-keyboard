#!/usr/bin/env python3
"""Deny Everything: The Cat on the Keyboard.

Stdlib-only rasteriser: draws one 1024x1024 PNG of an orange tabby caught
sitting on a keyboard, one paw still planted on the keys, gibberish glowing
on the monitor behind it, wearing its most innocent "wasn't me" face.
Supersampled 2x and box-downsampled for anti-aliasing.
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2                      # supersampling factor
SW, SH = W * SS, H * SS
buf = bytearray(SW * SH * 3)

# ---------------------------------------------------------------- palette
INK      = (58, 36, 21)     # warm dark-brown outline
WALL_TOP = (38, 52, 84)     # deep blue wall
WALL_BOT = (24, 34, 60)
DESK     = (146, 94, 52)
DESK_D   = (116, 72, 38)
BEZEL    = (30, 32, 40)
SCREEN   = (196, 240, 244)  # glowing pale cyan
SCREEN_D = (150, 214, 228)
TYPE     = (34, 64, 92)     # typed gibberish
ALERT    = (214, 48, 49)    # "MESSAGE SENT!"
KBODY    = (52, 56, 68)
KEY      = (232, 234, 238)
KEY_D    = (176, 182, 194)  # depressed key
KEY_TXT  = (70, 76, 90)
ORANGE   = (244, 150, 52)
ORANGE_D = (205, 108, 30)   # tabby stripes / shading
CREAM    = (255, 236, 205)
PINK     = (244, 130, 150)
PINK_D   = (222, 96, 122)
BLUSH    = (250, 170, 120)
GREEN    = (70, 160, 90)
WHITE    = (255, 255, 255)
BLACK    = (26, 20, 18)
BUBBLE   = (255, 252, 244)


def _span(y, x0, x1, rgb):
    """Fill one supersampled scanline span (clipped)."""
    if y < 0 or y >= SH:
        return
    x0 = max(0, x0)
    x1 = min(SW - 1, x1)
    if x1 < x0:
        return
    i = (y * SW + x0) * 3
    buf[i:i + (x1 - x0 + 1) * 3] = bytes(rgb) * (x1 - x0 + 1)


def rect(x, y, w, h, rgb):
    x0, y0 = int(x * SS), int(y * SS)
    x1, y1 = int((x + w) * SS) - 1, int((y + h) * SS) - 1
    for yy in range(y0, y1 + 1):
        _span(yy, x0, x1, rgb)


def ellipse(cx, cy, rx, ry, rgb):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    y0, y1 = int(cy - ry), int(cy + ry)
    for yy in range(y0, y1 + 1):
        t = (yy - cy) / ry
        if -1.0 <= t <= 1.0:
            dx = rx * math.sqrt(1.0 - t * t)
            _span(yy, int(cx - dx), int(cx + dx), rgb)


def ellipse_o(cx, cy, rx, ry, rgb, ow=7):
    """Ellipse with an ink outline."""
    ellipse(cx, cy, rx + ow, ry + ow, INK)
    ellipse(cx, cy, rx, ry, rgb)


def polygon(pts, rgb):
    p = [(x * SS, y * SS) for x, y in pts]
    ys = [q[1] for q in p]
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        for i in range(len(p)):
            x1, y1 = p[i]
            x2, y2 = p[(i + 1) % len(p)]
            if (y1 <= yy < y2) or (y2 <= yy < y1):
                xs.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(yy, int(xs[i]), int(xs[i + 1]), rgb)


def polygon_o(pts, rgb, ow=7):
    polygon(pts, rgb)
    for i in range(len(pts)):
        line(pts[i][0], pts[i][1], pts[(i + 1) % len(pts)][0],
             pts[(i + 1) % len(pts)][1], INK, ow)


def line(x1, y1, x2, y2, rgb, w=6):
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1) * SS))
    for i in range(steps + 1):
        t = i / steps
        ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, w / 2, rgb)


def polyline(pts, rgb, w=6):
    for i in range(len(pts) - 1):
        line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], rgb, w)


def arc(cx, cy, rx, ry, a0, a1, rgb, w=6):
    steps = max(8, int(abs(a1 - a0) * 40))
    prev = None
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        pt = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev:
            line(prev[0], prev[1], pt[0], pt[1], rgb, w)
        prev = pt


# ---------------------------------------------------------------- 5x7 font
FONT = {
    'A': ".###./#...#/#...#/#####/#...#/#...#/#...#",
    'B': "####./#...#/#...#/####./#...#/#...#/####.",
    'C': ".####/#..../#..../#..../#..../#..../.####",
    'D': "###../#..#./#...#/#...#/#...#/#..#./###..",
    'E': "#####/#..../#..../####./#..../#..../#####",
    'F': "#####/#..../#..../####./#..../#..../#....",
    'G': ".####/#..../#..../#.###/#...#/#...#/.###.",
    'H': "#...#/#...#/#...#/#####/#...#/#...#/#...#",
    'I': "#####/..#../..#../..#../..#../..#../#####",
    'J': "..###/...#./...#./...#./...#./#..#./.##..",
    'K': "#...#/#..#./#.#../##.../#.#../#..#./#...#",
    'L': "#..../#..../#..../#..../#..../#..../#####",
    'M': "#...#/##.##/#.#.#/#.#.#/#...#/#...#/#...#",
    'N': "#...#/##..#/#.#.#/#..##/#...#/#...#/#...#",
    'O': ".###./#...#/#...#/#...#/#...#/#...#/.###.",
    'P': "####./#...#/#...#/####./#..../#..../#....",
    'Q': ".###./#...#/#...#/#...#/#.#.#/#..#./.##.#",
    'R': "####./#...#/#...#/####./#.#../#..#./#...#",
    'S': ".####/#..../#..../.###./....#/....#/####.",
    'T': "#####/..#../..#../..#../..#../..#../..#..",
    'U': "#...#/#...#/#...#/#...#/#...#/#...#/.###.",
    'V': "#...#/#...#/#...#/#...#/#...#/.#.#./..#..",
    'W': "#...#/#...#/#...#/#.#.#/#.#.#/##.##/#...#",
    'X': "#...#/.#.#./..#../..#../..#../.#.#./#...#",
    'Y': "#...#/#...#/.#.#./..#../..#../..#../..#..",
    'Z': "#####/....#/...#./..#../.#.../#..../#####",
    '0': ".###./#..##/#.#.#/##..#/#...#/#...#/.###.",
    '1': "..#../.##../..#../..#../..#../..#../#####",
    '2': ".###./#...#/....#/...#./..#../.#.../#####",
    '3': "####./....#/....#/.###./....#/....#/####.",
    '4': "...#./..##./.#.#./#..#./#####/...#./...#.",
    '5': "#####/#..../####./....#/....#/#...#/.###.",
    '6': ".###./#..../#..../####./#...#/#...#/.###.",
    '7': "#####/....#/...#./..#../..#../..#../..#..",
    '8': ".###./#...#/#...#/.###./#...#/#...#/.###.",
    '9': ".###./#...#/#...#/.####/....#/....#/.###.",
    ';': "...../..#../..#../...../..#../..#../.#...",
    ':': "...../..#../..#../...../..#../..#../.....",
    '.': "...../...../...../...../...../.##../.##..",
    ',': "...../...../...../...../.##../.##../.#...",
    '!': "..#../..#../..#../..#../..#../...../..#..",
    '?': ".###./#...#/....#/...#./..#../...../..#..",
    "'": "..#../..#../.#.../...../...../...../.....",
    '-': "...../...../...../#####/...../...../.....",
    '/': "....#/....#/...#./..#../.#.../#..../#....",
    ' ': "...../...../...../...../...../...../.....",
}


def text(x, y, s, rgb, scale=3):
    """Draw text with top-left at (x, y); scale = size of one font pixel."""
    cx = x
    for ch in s.upper():
        glyph = FONT.get(ch, FONT[' ']).split('/')
        for r, row in enumerate(glyph):
            for c, px in enumerate(row):
                if px == '#':
                    rect(cx + c * scale, y + r * scale, scale, scale, rgb)
        cx += 6 * scale
    return cx - x


def text_w(s, scale=3):
    return len(s) * 6 * scale - scale


# ---------------------------------------------------------------- scene
def draw():
    # wall gradient
    for yy in range(H):
        t = yy / H
        rgb = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t)
                    for i in range(3))
        rect(0, yy, W, 1, rgb)
    # soft glow behind monitor
    ellipse(512, 320, 500, 300, (52, 74, 116))
    ellipse(512, 320, 440, 255, (66, 92, 136))

    # ---- monitor ------------------------------------------------------
    rect(64, 64, 896, 512, INK)                 # bezel outline
    rect(74, 74, 876, 492, BEZEL)
    rect(98, 98, 828, 428, SCREEN)              # glowing screen
    rect(98, 470, 828, 56, SCREEN_D)            # screen shading band
    rect(452, 576, 120, 46, BEZEL)              # stand neck
    polygon([(380, 640), (644, 640), (600, 612), (424, 612)], BEZEL)

    # what the cat typed (drawn before the cat, so it peeks around it)
    text(122, 116, "TO: BOSS", TYPE, 4)
    gibberish = [
        "ASDFJKL;;;;ASDFJKL;;;;ASDFJKL;;",
        "QWERTYUIOPQWERTYUIOPQWERTYUIOP",
        "ZXCVBNM,,,,ZXCVBNM,,,,ZXCVBNM,",
        "HJKL;HJKL;HJKL;HJKL;HJKL;HJKL;",
        "ASDFASDFASDFASDFASDFASDFASDFAS",
        ";;;;QQQQWWWWEEEE;;;;QQQQWWWW;;",
    ]
    for i, line_s in enumerate(gibberish):
        text(122, 168 + i * 52, line_s, TYPE, 4)
    # blinking cursor block
    rect(122, 168 + 6 * 52, 26, 34, TYPE)
    # the damage is done: a big red SENT stamp, shifted clear of the
    # cat's cheek so every letter survives at thumbnail size
    rect(764, 444, 162, 62, ALERT)
    rect(771, 451, 148, 48, SCREEN)
    text(845 - text_w("SENT!", 5) / 2, 444 + 14, "SENT!", ALERT, 5)

    # ---- desk ---------------------------------------------------------
    rect(0, 768, W, H - 768, DESK)
    rect(0, 768, W, 10, DESK_D)
    for yy in (836, 916, 986):
        rect(0, yy, W, 5, DESK_D)

    # ---- keyboard (foreground trapezoid) ------------------------------
    kb_top, kb_bot = 716, 1010
    kb_tl, kb_tr, kb_bl, kb_br = 150, 874, 44, 980
    polygon_o([(kb_tl, kb_top), (kb_tr, kb_top), (kb_br, kb_bot),
               (kb_bl, kb_bot)], KBODY, 8)

    def kb_x(y, t):
        """x at height y, t across the keyboard (0..1)."""
        f = (y - kb_top) / (kb_bot - kb_top)
        left = kb_tl + (kb_bl - kb_tl) * f
        right = kb_tr + (kb_br - kb_tr) * f
        return left + (right - left) * t

    rows = ["1234567890", "QWERTYUIOP", "ASDFGHJKL;", "ZXCVBNM,./"]
    depressed = {(2, 3), (2, 4), (2, 5), (3, 4), (3, 5)}   # under the paw
    for r, row_s in enumerate(rows):
        y0 = 730 + r * 58
        y1 = y0 + 44
        for c, ch in enumerate(row_s):
            t0 = 0.03 + c * 0.094
            t1 = t0 + 0.082
            pts = [(kb_x(y0, t0), y0), (kb_x(y0, t1), y0),
                   (kb_x(y1, t1), y1), (kb_x(y1, t0), y1)]
            # keys under the paw glow amber, as if being mashed right now
            fill = (255, 196, 92) if (r, c) in depressed else KEY
            polygon(pts, fill)
            mx = (pts[0][0] + pts[2][0]) / 2
            # bigger legends so the keyboard reads at thumbnail size
            text(mx - text_w(ch, 4) / 2, y0 + 8, ch, KEY_TXT, 4)
    # spacebar
    y0, y1 = 730 + 4 * 58, 730 + 4 * 58 + 36
    polygon([(kb_x(y0, 0.30), y0), (kb_x(y0, 0.70), y0),
             (kb_x(y1, 0.70), y1), (kb_x(y1, 0.30), y1)], KEY)

    # ---- tail curling round the right side ----------------------------
    tail = [(736, 884), (844, 908), (912, 862), (914, 800), (892, 762)]
    polyline(tail, INK, 62)
    polyline(tail, ORANGE, 47)
    for (x1, y1, x2, y2) in [(852, 884, 862, 934), (902, 828, 930, 852),
                             (900, 764, 928, 780)]:
        line(x1, y1, x2, y2, ORANGE_D, 15)        # tail bands
    ellipse(892, 762, 23, 23, CREAM)              # pale tail tip

    # arms first, so the body overlaps their tops and they read as attached
    polyline([(322, 700), (238, 612), (212, 540)], INK, 92)
    polyline([(322, 700), (238, 612), (212, 540)], ORANGE, 76)
    polyline([(656, 716), (684, 806), (706, 868)], INK, 104)
    polyline([(656, 716), (684, 806), (706, 868)], ORANGE, 88)

    # ---- body ---------------------------------------------------------
    ellipse_o(512, 742, 292, 238, ORANGE, 8)
    ellipse(512, 792, 168, 158, CREAM)            # belly
    line(626, 856, 702, 842, ORANGE_D, 16)        # right arm stripe
    for sx in (-1, 1):                            # flank stripes
        for i, yy in enumerate((640, 706, 772)):
            line(512 + sx * 238, yy, 512 + sx * 282, yy + 26, ORANGE_D, 20)

    # ---- raised left paw ("paws up, wasn't me") -----------------------
    ellipse_o(204, 492, 74, 88, ORANGE, 8)        # paw pad facing viewer
    ellipse(204, 522, 34, 28, PINK)               # main pad
    for dx, dy in ((-44, 452), (-15, 436), (15, 436), (44, 452)):
        ellipse(204 + dx, dy, 15, 20, PINK)       # toe beans

    # ---- ears ---------------------------------------------------------
    for sx in (-1, 1):
        ear = [(512 + sx * 96, 268), (512 + sx * 196, 108),
               (512 + sx * 232, 300)]
        polygon_o(ear, ORANGE, 8)
        inner = [(512 + sx * 128, 262), (512 + sx * 188, 152),
                 (512 + sx * 206, 284)]
        polygon(inner, PINK)

    # ---- head ---------------------------------------------------------
    ellipse_o(512, 452, 248, 232, ORANGE, 8)
    for sx in (-1, 1):                            # cheek fluff
        polygon([(512 + sx * 228, 520), (512 + sx * 276, 560),
                 (512 + sx * 222, 600)], ORANGE)
    ellipse(512, 584, 132, 96, CREAM)             # muzzle / chin patch
    for dx in (-64, 0, 64):                       # forehead stripes
        line(512 + dx, 238, 512 + dx * 1.15, 300, ORANGE_D, 22)
    for sx in (-1, 1):                            # cheek stripes
        line(512 + sx * 196, 470, 512 + sx * 240, 486, ORANGE_D, 16)
        line(512 + sx * 190, 522, 512 + sx * 232, 540, ORANGE_D, 16)
    ellipse(348, 548, 44, 26, BLUSH)              # blush
    ellipse(676, 548, 44, 26, BLUSH)

    # huge innocent eyes, pupils slid sideways (looking away, obviously)
    for sx in (-1, 1):
        ex = 512 + sx * 102
        ellipse_o(ex, 448, 64, 82, WHITE, 7)
        ellipse(ex - 26, 428, 34, 46, GREEN)      # iris, glancing left-up
        ellipse(ex - 28, 426, 19, 30, BLACK)      # pupil
        ellipse(ex - 38, 406, 11, 11, WHITE)      # highlights
        ellipse(ex - 16, 442, 6, 6, WHITE)
        # raised worried brows
        arc(ex, 392, 58, 40, math.pi * 1.12, math.pi * 1.88, INK, 11)

    # nose + tiny open "o" mouth of pure innocence
    polygon_o([(488, 538), (536, 538), (512, 566)], PINK_D, 5)
    line(512, 566, 512, 584, INK, 6)
    ellipse_o(512, 616, 21, 27, (120, 44, 44), 5)
    ellipse(512, 630, 13, 10, PINK)               # tongue

    # whiskers
    for sx in (-1, 1):
        for dy, tilt in ((-16, -26), (8, 0), (32, 26)):
            line(512 + sx * 92, 566 + dy, 512 + sx * 268, 566 + dy + tilt,
                 INK, 5)

    # sweat drop of a cat who definitely did nothing (kept clear of the
    # head silhouette so it reads against the pale screen)
    polygon_o([(774, 290), (806, 368), (742, 368)], (110, 195, 245), 6)
    ellipse(774, 352, 32, 28, (110, 195, 245))
    ellipse(762, 342, 7, 10, WHITE)               # droplet highlight

    # ---- right paw planted on the keys --------------------------------
    # warm glow under the paw: this paw is ON the keys, mashing them,
    # not merely resting near the spacebar
    ellipse(712, 910, 110, 46, (255, 196, 92))
    ellipse_o(712, 894, 96, 62, ORANGE, 8)        # paw pressing down
    for dx in (-52, 0, 52):                       # toes squashing keys
        ellipse_o(712 + dx, 934, 30, 26, ORANGE, 6)
        line(712 + dx, 914, 712 + dx, 928, ORANGE_D, 7)

    # a keycap popping off, with motion lines and flying letters
    arc(792, 768, 62, 50, math.pi * 0.9, math.pi * 1.7, WHITE, 7)
    arc(792, 768, 92, 74, math.pi * 0.95, math.pi * 1.6, WHITE, 7)
    cap = [(760, 694), (826, 676), (840, 738), (774, 758)]
    polygon_o(cap, KEY, 7)
    text(784, 700, ";", KEY_TXT, 6)
    text(904, 656, "A", WHITE, 6)
    text(112, 640, ";", WHITE, 6)
    text(88, 700, "S", WHITE, 5)

    # ---- speech bubble --------------------------------------------------
    polygon([(742, 196), (700, 268), (796, 216)], INK)     # tail outline
    polygon([(746, 196), (714, 254), (792, 212)], BUBBLE)
    ellipse_o(824, 128, 164, 94, BUBBLE, 8)
    # slightly smaller type, with real padding inside the bubble
    text(824 - text_w("WASN'T", 7) / 2, 128 - 56, "WASN'T", INK, 7)
    text(824 - text_w("ME!", 7) / 2, 128 + 4, "ME!", INK, 7)


# ---------------------------------------------------------------- output
def downsample():
    """2x2 box average from the supersampled buffer to 1024x1024."""
    out = bytearray(W * H * 3)
    stride = SW * 3
    for y in range(H):
        r0 = (2 * y) * stride
        r1 = r0 + stride
        o = y * W * 3
        for x in range(W):
            i0 = r0 + x * 6
            i1 = r1 + x * 6
            j = o + x * 3
            out[j] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2
            out[j + 1] = (buf[i0 + 1] + buf[i0 + 4] +
                          buf[i1 + 1] + buf[i1 + 4]) >> 2
            out[j + 2] = (buf[i0 + 2] + buf[i0 + 5] +
                          buf[i1 + 2] + buf[i1 + 5]) >> 2
    return bytes(out)


def write_png(path, rgb):
    raw = bytearray()
    row = W * 3
    for y in range(H):
        raw.append(0)                       # filter: none
        raw += rgb[y * row:(y + 1) * row]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    draw()
    rgb = downsample()
    path = os.environ.get("OUTPUT_PATH", "/output/entry.png")
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        size = write_png(path, rgb)
    except OSError:
        path = os.path.join(os.getcwd(), "entry.png")
        size = write_png(path, rgb)
    print(f"wrote {path} ({W}x{H}, {size} bytes)")


if __name__ == "__main__":
    main()
