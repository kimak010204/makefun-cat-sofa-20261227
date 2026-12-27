#!/usr/bin/env python3
"""One image: the cat who definitely didn't touch the sofa.

Pure-stdlib flat illustration. Draws at 2x and downsamples for clean edges,
then encodes a PNG with zlib. Writes only to $MAKEFUN_OUTPUT_DIR/entry.png
(fallback /output/entry.png) -- never into the repository.
"""
import math
import os
import struct
import zlib

W = H = 1024
S = 2                      # supersample factor
IW, IH = W * S, H * S
buf = bytearray(IW * IH * 3)

# palette
INK    = (38, 32, 40)
WALL   = (247, 231, 199)
WALL2  = (240, 216, 176)
FLOOR  = (176, 122, 79)
FLOOR2 = (158, 106, 66)
RUG    = (201, 76, 76)
RUG2   = (172, 55, 60)
SOFA   = (31, 122, 140)
SOFA_D = (22, 92, 108)
CUSH   = (43, 157, 181)
CUSH2  = (35, 138, 163)
DENT   = (18, 74, 88)
PILLOW = (242, 183, 64)
PILLOW2= (224, 158, 44)
CAT    = (245, 155, 60)
CAT_D  = (217, 119, 42)
CREAM  = (255, 243, 222)
PINK   = (244, 143, 160)
WHITE  = (255, 252, 244)
GOLD   = (250, 204, 66)
GREEN  = (96, 160, 92)


def _span(y, x0, x1, c):
    if y < 0 or y >= IH:
        return
    x0 = max(0, int(x0)); x1 = min(IW - 1, int(x1))
    if x1 < x0:
        return
    i = (y * IW + x0) * 3
    n = x1 - x0 + 1
    buf[i:i + n * 3] = bytes(c) * n


def rect(x0, y0, x1, y1, c):
    for y in range(int(y0 * S), int(y1 * S) + 1):
        _span(y, x0 * S, x1 * S, c)


def ellipse(cx, cy, rx, ry, c):
    for yy in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
        t = ((yy / S) - cy) / ry
        if abs(t) >= 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _span(yy, (cx - dx) * S, (cx + dx) * S, c)


def rrect(x0, y0, x1, y1, r, c):
    for yy in range(int(y0 * S), int(y1 * S) + 1):
        y = yy / S
        if y < y0 + r:
            dy = (y0 + r) - y
        elif y > y1 - r:
            dy = y - (y1 - r)
        else:
            dy = 0
        inset = r - math.sqrt(max(0.0, r * r - dy * dy)) if dy else 0
        _span(yy, (x0 + inset) * S, (x1 - inset) * S, c)


def poly(pts, c):
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys) * S), int(max(ys) * S) + 1):
        y = yy / S
        xs = []
        for i in range(len(pts)):
            x1, y1 = pts[i]; x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(yy, xs[i] * S, xs[i + 1] * S, c)


def line(x1, y1, x2, y2, w, c):
    d = math.hypot(x2 - x1, y2 - y1)
    steps = max(2, int(d * S / 2))
    for i in range(steps + 1):
        t = i / steps
        ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, w / 2, c)


def arc(cx, cy, rx, ry, a0, a1, w, c):
    steps = max(8, int(abs(a1 - a0) * max(rx, ry) * S / 3))
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        ellipse(cx + rx * math.cos(a), cy + ry * math.sin(a), w / 2, w / 2, c)


def o_ellipse(cx, cy, rx, ry, c, w=7):
    ellipse(cx, cy, rx, ry, INK)
    ellipse(cx, cy, rx - w, ry - w, c)


def o_rrect(x0, y0, x1, y1, r, c, w=7):
    rrect(x0, y0, x1, y1, r, INK)
    rrect(x0 + w, y0 + w, x1 - w, y1 - w, max(2, r - w), c)


def o_poly(pts, c, w=7):
    poly(pts, c)
    for i in range(len(pts)):
        x1, y1 = pts[i]; x2, y2 = pts[(i + 1) % len(pts)]
        line(x1, y1, x2, y2, w, INK)


def fur(x, y, s=1.0, c=CAT):
    """A little tuft of shed fur: three separate wispy wavy strands."""
    for base, lean in ((-13, -5), (0, 2), (13, 6)):
        pts = [(x + (base + lean * t + 3 * math.sin(t * 5 + base)) * s,
                y - 18 * t * s)
               for t in (0, .35, .7, 1.0)]
        for i in range(3):
            line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                 4.5 * s, c)


def stuffing(x, y, r=16):
    for dx, dy, rr in ((0, 0, r), (-r * .8, r * .3, r * .7),
                       (r * .8, r * .3, r * .7), (0, -r * .6, r * .65)):
        ellipse(x + dx, y + dy, rr, rr * .8, WHITE)


def claw_tears(x, y, ang=-0.7, n=4, length=95):
    """Parallel white claw slashes with stuffing poking out."""
    dx, dy = math.cos(ang), math.sin(ang)
    px, py = -dy, dx
    for i in range(n):
        ox, oy = px * (i - (n - 1) / 2) * 26, py * (i - (n - 1) / 2) * 26
        ln = length * (1 - 0.13 * abs(i - (n - 1) / 2))
        line(x + ox - dx * ln / 2, y + oy - dy * ln / 2,
             x + ox + dx * ln / 2, y + oy + dy * ln / 2, 13, INK)
        line(x + ox - dx * ln / 2, y + oy - dy * ln / 2,
             x + ox + dx * ln / 2, y + oy + dy * ln / 2, 7, WHITE)
    stuffing(x, y, 15)


def paw_print(x, y, ang, c=(140, 84, 48)):
    ca, sa = math.cos(ang), math.sin(ang)
    def rot(dx, dy):
        return x + dx * ca - dy * sa, y + dx * sa + dy * ca
    px, py = rot(0, 10)
    ellipse(px, py, 15, 12, c)
    for dx, dy in ((-26, -6), (-10, -18), (10, -18), (26, -6)):
        px, py = rot(dx, dy)
        ellipse(px, py, 6.5, 8.5, c)


def draw():
    # ---- room ----------------------------------------------------------
    rect(0, 0, W, 706, WALL)
    for x in range(60, W, 120):                    # faint wallpaper stripes
        rect(x, 0, x + 34, 706, WALL2)
    rect(0, 690, W, 716, CREAM)                    # baseboard
    rect(0, 716, W, H, FLOOR)
    for y in (770, 838, 912, 978):                 # floorboards
        rect(0, y, W, y + 5, FLOOR2)
    for x, y in ((180, 770), (620, 838), (300, 912), (820, 978)):
        rect(x, y - 68, x + 5, y, FLOOR2)
    o_ellipse(545, 905, 470, 108, RUG, 8)          # rug
    ellipse(545, 905, 408, 84, RUG2)
    ellipse(545, 905, 352, 64, RUG)

    # crooked picture frame above the sofa (someone bumped it)
    frame = [(470, 92), (742, 58), (768, 252), (496, 288)]
    o_poly(frame, (146, 96, 58), 8)
    inner = [(498, 114), (724, 84), (744, 234), (518, 264)]
    poly(inner, (168, 216, 232))
    ellipse(668, 132, 30, 30, GOLD)                # sun in the picture
    poly([(506, 258), (588, 162), (648, 226), (692, 182), (742, 230)], GREEN)

    # ---- sofa ----------------------------------------------------------
    for x in (408, 918):                           # legs
        rect(x, 786, x + 26, 838, (90, 58, 36))
    o_rrect(372, 322, 982, 640, 56, SOFA_D, 8)     # back
    o_rrect(398, 348, 656, 606, 44, SOFA, 7)       # back cushions
    o_rrect(670, 348, 956, 606, 44, CUSH2, 7)
    # seat cushions
    o_rrect(448, 584, 668, 726, 34, CUSH, 7)
    o_rrect(678, 584, 902, 726, 34, CUSH2, 7)
    o_rrect(372, 700, 982, 800, 30, SOFA_D, 8)     # base
    o_rrect(348, 452, 470, 786, 52, SOFA, 8)       # left arm
    o_rrect(884, 452, 1000, 786, 52, SOFA, 8)      # right arm
    ellipse(409, 478, 52, 30, CUSH)                # arm tops catch light
    ellipse(942, 478, 50, 30, CUSH)

    # evidence 1: cat-shaped dent in the left seat cushion
    ellipse(558, 672, 86, 40, DENT)                # body hollow
    ellipse(492, 640, 40, 36, DENT)                # head hollow
    poly([(462, 622), (470, 590), (492, 614)], DENT)   # ear hollows
    poly([(500, 612), (524, 592), (528, 624)], DENT)
    arc(632, 664, 34, 22, -1.2, 1.4, 15, DENT)     # tail hollow
    for x, y in ((520, 668), (566, 682), (600, 656), (494, 646)):
        fur(x, y, 1.1)

    # evidence 2: claw tears + stuffing, right cushion / arm / back
    claw_tears(792, 652, ang=-0.62, n=4, length=118)
    claw_tears(942, 596, ang=1.15, n=3, length=86)
    claw_tears(812, 452, ang=-0.5, n=3, length=80)
    claw_tears(520, 440, ang=0.55, n=3, length=70)
    stuffing(700, 600, 14)
    stuffing(884, 700, 13)

    # evidence 3: fur absolutely everywhere
    for x, y, s in ((452, 540, 1.2), (640, 392, 1.1), (726, 540, 1.3),
                    (918, 400, 1.0), (409, 700, 1.2), (942, 720, 1.1),
                    (560, 756, 1.0), (800, 756, 1.2), (660, 862, 1.2),
                    (880, 880, 1.0), (470, 900, 1.1), (990, 852, 1.0),
                    (612, 300, 0.9), (760, 268, 0.8), (880, 318, 0.9)):
        fur(x, y, s)

    # evidence 4: toppled cushion on the floor, clawed (with thick edge)
    edge = [(688, 848), (900, 812), (952, 940), (736, 982)]
    o_poly(edge, PILLOW2, 8)
    cush = [(688, 824), (900, 788), (952, 916), (736, 958)]
    o_poly(cush, PILLOW, 8)
    inner = [(716, 838), (888, 808), (928, 902), (752, 932)]
    poly(inner, PILLOW2)
    o_ellipse(822, 870, 15, 12, PILLOW, 5)         # cushion button
    claw_tears(822, 868, ang=-0.45, n=3, length=92)
    fur(742, 884, 1.2); fur(902, 850, 1.1)

    # evidence 5: paw prints from sofa base straight to the cat
    paw_print(640, 852, -1.35)
    paw_print(540, 896, -1.75)
    paw_print(438, 862, -1.3)
    paw_print(356, 906, -1.8)

    # ---- the cat: sitting beside the sofa, innocence itself ------------
    o_ellipse(238, 716, 152, 196, CAT, 8)          # body
    ellipse(238, 756, 88, 128, CREAM)              # belly
    # tail curled primly around the front, tip pointing at the sofa
    arc(238, 812, 176, 92, 0.1, 2.95, 46, INK)
    arc(238, 812, 176, 92, 0.1, 2.95, 34, CAT)
    for a in (0.5, 0.95, 1.4, 1.85, 2.3):          # tail stripes
        x = 238 + 176 * math.cos(a); y = 812 + 92 * math.sin(a)
        line(x - 13, y - 13, x + 13, y + 13, 11, CAT_D)
    o_ellipse(412, 824, 27, 22, CREAM, 6)          # tail tip
    for x, y, a in ((128, 640, .5), (118, 716, .2), (348, 640, -.5),
                    (358, 716, -.2)):              # flank stripes
        line(x - 26 * math.cos(a), y - 26 * math.sin(a),
             x + 26 * math.cos(a), y + 26 * math.sin(a), 13, CAT_D)
    # front legs, paws pressed neatly together
    o_rrect(178, 742, 232, 884, 26, CAT, 7)
    o_rrect(244, 742, 298, 884, 26, CAT, 7)
    o_ellipse(205, 892, 40, 24, CREAM, 6)
    o_ellipse(271, 892, 40, 24, CREAM, 6)
    for x in (192, 218, 258, 284):                 # toe lines
        line(x, 878, x, 900, 5, INK)

    # ears
    o_poly([(128, 420), (142, 268), (248, 356)], CAT, 8)
    o_poly([(348, 420), (334, 268), (228, 356)], CAT, 8)
    poly([(152, 392), (160, 306), (220, 362)], PINK)
    poly([(324, 392), (316, 306), (256, 362)], PINK)
    # head
    o_ellipse(238, 468, 146, 132, CAT, 8)
    for dx in (-44, 0, 44):                        # forehead stripes
        line(238 + dx, 356, 238 + dx, 392, 12, CAT_D)
    ellipse(238, 536, 74, 48, CREAM)               # muzzle
    # huge innocent eyes, glancing up and away from the sofa
    for cx in (178, 298):
        o_ellipse(cx, 468, 40, 46, WHITE, 6)
        ellipse(cx - 13, 450, 19, 23, INK)         # pupils up-left
        ellipse(cx - 20, 440, 7, 9, WHITE)         # sparkle
        ellipse(cx - 4, 462, 4, 5, WHITE)
    arc(178, 410, 44, 26, math.pi * 1.12, math.pi * 1.88, 9, INK)  # brows up
    arc(298, 410, 44, 26, math.pi * 1.12, math.pi * 1.88, 9, INK)
    poly([(222, 516), (254, 516), (238, 534)], PINK)   # nose
    arc(222, 534, 17, 13, 0.15, math.pi * 0.95, 6, INK)  # tiny "w" mouth
    arc(254, 534, 17, 13, 0.05, math.pi * 0.85, 6, INK)
    ellipse(140, 528, 30, 17, PINK)                # blush
    ellipse(336, 528, 30, 17, PINK)
    for sgn in (-1, 1):                            # whiskers
        for dy, tilt in ((-16, -14), (0, 0), (16, 14)):
            line(238 + sgn * 52, 528 + dy, 238 + sgn * 158, 528 + dy + tilt,
                 5, INK)
    # tilted halo, naturally
    arc(238, 230, 84, 25, 0, math.tau, 15, INK)
    arc(238, 230, 84, 25, 0, math.tau, 8, GOLD)

    # smoking gun: stuffing stuck to paw + thread trailing to the sofa arm
    stuffing(300, 884, 15)
    pts = [(314 + 90 * t + 15 * math.sin(t * 9.0), 876 - 224 * t)
           for t in (i / 24 for i in range(25))]
    for i in range(len(pts) - 1):
        line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], 5, CREAM)
    stuffing(408, 646, 13)
    fur(330, 620, 1.0); fur(150, 884, 1.1)


def encode_png():
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            r = g = b = 0
            for dy in range(S):
                base = ((y * S + dy) * IW + x * S) * 3
                for dx in range(S):
                    i = base + dx * 3
                    r += buf[i]; g += buf[i + 1]; b += buf[i + 2]
            n = S * S
            raw += bytes((r // n, g // n, b // n))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    draw()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "entry.png"), "wb") as f:
        f.write(encode_png())


if __name__ == "__main__":
    main()
