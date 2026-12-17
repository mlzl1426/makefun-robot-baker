#!/usr/bin/env python3
"""One image: a tiny, earnest kitchen robot dusted in flour, proudly
holding a hilariously lopsided sourdough loaf overhead like a trophy.

Pure standard library. The scene is painted as flat vector-style shapes
on a 2x supersampled buffer, box-downsampled to 1024x1024, and encoded
as PNG by hand, so the output is deterministic byte for byte.
"""

import math
import os
import struct
import zlib

SS = 2                      # supersample factor
W = H = 1024
SW, SH = W * SS, H * SS

# ---------------------------------------------------------------- palette
CREAM_TOP = (253, 231, 190)
CREAM_BOT = (247, 199, 138)
ARCH = (244, 178, 106)
HALO = (255, 243, 214)
TILE = (238, 166, 96)
WOOD_TOP = (198, 128, 74)
WOOD_FRONT = (146, 84, 46)
WOOD_LINE = (122, 66, 34)
INK = (74, 44, 26)          # warm dark outline
TEAL = (64, 158, 150)
TEAL_DARK = (38, 112, 108)
TEAL_LIGHT = (140, 205, 196)
SHELL = (223, 243, 238)
SCREEN = (23, 58, 54)
GLOW = (255, 236, 180)
CORAL = (228, 87, 46)
CORAL_DARK = (190, 64, 32)
BLUSH = (244, 140, 120)
APRON = (255, 246, 227)
APRON_SHADE = (243, 226, 196)
HAT = (255, 251, 242)
HAT_SHADE = (238, 226, 205)
CRUST = (201, 119, 44)
CRUST_TOP = (232, 164, 79)
CRUST_DARK = (154, 82, 30)
SCORE = (255, 232, 189)
FLOUR = (255, 253, 248)
SACK = (214, 178, 128)
SACK_DARK = (183, 145, 95)
GOLD = (245, 180, 49)
STEAM = (255, 250, 238)


class Canvas:
    """RGBA-free RGB pixel buffer with alpha-blended shape fills."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)

    def _blend_row(self, y, x0, x1, rgb, alpha):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        base = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 255:
            self.px[base:base + n * 3] = bytes(rgb) * n
            return
        inv = 255 - alpha
        r, g, b = rgb
        px = self.px
        i = base
        for _ in range(n):
            px[i] = (r * alpha + px[i] * inv) // 255
            px[i + 1] = (g * alpha + px[i + 1] * inv) // 255
            px[i + 2] = (b * alpha + px[i + 2] * inv) // 255
            i += 3

    def gradient(self, top, bottom):
        for y in range(self.h):
            t = y / (self.h - 1)
            rgb = tuple(int(top[i] + (bottom[i] - top[i]) * t)
                        for i in range(3))
            self._blend_row(y, 0, self.w - 1, rgb, 255)

    def ellipse(self, cx, cy, rx, ry, rgb, alpha=255, rot=0.0):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        ca, sa = math.cos(rot), math.sin(rot)
        reach = math.hypot(rx, ry) + 2
        y0, y1 = int(cy - reach), int(cy + reach)
        # Solve (x')^2/rx^2 + (y')^2/ry^2 = 1 per row: A dx^2 + B dx + C.
        a = (ca / rx) ** 2 + (sa / ry) ** 2
        for y in range(y0, y1 + 1):
            dy = y - cy
            b = 2.0 * dy * ca * sa * (1.0 / rx ** 2 - 1.0 / ry ** 2)
            c = dy * dy * ((sa / rx) ** 2 + (ca / ry) ** 2) - 1.0
            disc = b * b - 4.0 * a * c
            if disc < 0:
                continue
            root = math.sqrt(disc)
            x0 = int(cx + (-b - root) / (2.0 * a))
            x1 = int(cx + (-b + root) / (2.0 * a))
            self._blend_row(y, x0, x1, rgb, alpha)

    def circle(self, cx, cy, r, rgb, alpha=255):
        self.ellipse(cx, cy, r, r, rgb, alpha)

    def rrect(self, x, y, w, h, r, rgb, alpha=255):
        x, y, w, h, r = x * SS, y * SS, w * SS, h * SS, r * SS
        for yy in range(int(y), int(y + h) + 1):
            if yy < y + r:
                d = (y + r) - yy
            elif yy > y + h - r:
                d = yy - (y + h - r)
            else:
                d = 0.0
            inset = r - math.sqrt(max(0.0, r * r - d * d)) if d else 0.0
            self._blend_row(yy, int(x + inset), int(x + w - inset),
                            rgb, alpha)

    def poly(self, pts, rgb, alpha=255):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            n = len(pts)
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._blend_row(y, int(xs[i]), int(xs[i + 1]), rgb, alpha)

    def capsule(self, p1, p2, width, rgb, alpha=255):
        x1, y1 = p1[0] * SS, p1[1] * SS
        x2, y2 = p2[0] * SS, p2[1] * SS
        r = width * SS / 2.0
        dx, dy = x2 - x1, y2 - y1
        length2 = dx * dx + dy * dy or 1.0
        for y in range(int(min(y1, y2) - r), int(max(y1, y2) + r) + 1):
            if y < 0 or y >= self.h:
                continue
            # x span of the capsule on this row, via distance test on the
            # row's candidate interval endpoints refined by bisection-free
            # sampling of the two end circles plus the swept band.
            spans = []
            for cx, cy in ((x1, y1), (x2, y2)):
                ddy = y - cy
                if abs(ddy) <= r:
                    half = math.sqrt(r * r - ddy * ddy)
                    spans.append((cx - half, cx + half))
            # Swept band: points whose projection falls inside the segment.
            # Distance from (x, y) to the line <= r gives an x interval.
            if abs(dy) > 1e-9:
                # line: dy*x - dx*y + (dx*y1 - dy*x1) = 0
                cc = dx * y1 - dy * x1
                norm = math.hypot(dx, dy)
                mid = (dx * y - cc) / dy
                half = r * norm / abs(dy)
                lo, hi = mid - half, mid + half
                # clamp to where the projection parameter is within [0,1]
                # t(x) = ((x-x1)*dx + (y-y1)*dy)/length2, linear in x
                if dx != 0:
                    xa = x1 - (y - y1) * dy / dx
                    xb = xa + length2 / dx
                    lo = max(lo, min(xa, xb))
                    hi = min(hi, max(xa, xb))
                if hi >= lo:
                    spans.append((lo, hi))
            elif abs(y - y1) <= r:
                spans.append((min(x1, x2), max(x1, x2)))
            for lo, hi in spans:
                self._blend_row(y, int(lo), int(hi), rgb, alpha)

    def stroke(self, pts, width, rgb, alpha=255):
        for i in range(len(pts) - 1):
            self.capsule(pts[i], pts[i + 1], width, rgb, alpha)
        for p in pts:
            self.circle(p[0], p[1], width / 2.0, rgb, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, width, rgb, alpha=255):
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 3))
        pts = []
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.stroke(pts, width, rgb, alpha)

    def bezier(self, p0, p1, p2, p3, width, rgb, alpha=255):
        pts = []
        for i in range(33):
            t = i / 32.0
            u = 1.0 - t
            x = (u ** 3 * p0[0] + 3 * u * u * t * p1[0]
                 + 3 * u * t * t * p2[0] + t ** 3 * p3[0])
            y = (u ** 3 * p0[1] + 3 * u * u * t * p1[1]
                 + 3 * u * t * t * p2[1] + t ** 3 * p3[1])
            pts.append((x, y))
        self.stroke(pts, width, rgb, alpha)


def spline_closed(pts, samples=14):
    """Catmull-Rom closed spline through pts -> smooth polygon points."""
    out = []
    n = len(pts)
    for i in range(n):
        p0, p1 = pts[(i - 1) % n], pts[i]
        p2, p3 = pts[(i + 1) % n], pts[(i + 2) % n]
        for j in range(samples):
            t = j / samples
            t2, t3 = t * t, t * t * t
            out.append(tuple(
                0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t
                       + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2
                       + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3)
                for k in (0, 1)))
    return out


def xform(pts, cx, cy, rot, scale=1.0):
    ca, sa = math.cos(rot), math.sin(rot)
    return [(cx + scale * (x * ca - y * sa),
             cy + scale * (x * sa + y * ca)) for x, y in pts]


class Lcg:
    """Tiny deterministic rng for flour speckles."""

    def __init__(self, seed):
        self.state = seed

    def next(self):
        self.state = (self.state * 1103515245 + 12345) & 0x7FFFFFFF
        return self.state / 0x7FFFFFFF


# ------------------------------------------------------------------- scene
def paint(c):
    rng = Lcg(20261217)

    # ---- warm kitchen wall: gradient, arch, halo, faint tiles
    c.gradient(CREAM_TOP, CREAM_BOT)
    c.rrect(150, 70, 724, 800, 360, ARCH, alpha=120)
    c.circle(512, 470, 352, HALO, alpha=200)
    c.circle(512, 470, 352, TILE, alpha=0)  # keeps halo edge soft in order
    for i in range(9):  # tile grout, very faint, only outside the halo feel
        y = 120 + i * 86
        c.capsule((60, y), (964, y), 3, TILE, alpha=46)
    for i in range(11):
        x = 84 + i * 86
        c.capsule((x, 70), (x, 838), 3, TILE, alpha=34)
    # window-light wedges
    c.poly([(120, 0), (430, 0), (240, 840), (0, 840)], HALO, alpha=44)
    c.poly([(560, 0), (760, 0), (560, 840), (400, 840)], HALO, alpha=30)

    # ---- hanging utensils, small silhouettes at the edges
    c.capsule((104, 150), (104, 300), 13, TEAL_DARK, alpha=150)
    c.ellipse(104, 345, 34, 48, TEAL_DARK, alpha=150)
    c.ellipse(104, 345, 22, 36, ARCH, alpha=150)
    c.capsule((922, 150), (922, 280), 13, TEAL_DARK, alpha=150)
    for dx in (-26, 0, 26):  # whisk wires
        c.bezier((922, 280), (922 + dx * 1.6, 330),
                 (922 + dx * 1.6, 385), (922, 420), 7, TEAL_DARK, alpha=150)

    # ---- counter
    c.poly([(0, 838), (1024, 838), (1024, 1024), (0, 1024)], WOOD_FRONT)
    c.poly([(0, 806), (1024, 806), (1024, 850), (0, 850)], WOOD_TOP)
    c.capsule((0, 850), (1024, 850), 6, WOOD_LINE)
    for y in (905, 962):
        c.capsule((0, y), (1024, y), 4, WOOD_LINE, alpha=120)
    c.ellipse(512, 878, 300, 42, INK, alpha=70)      # robot shadow
    c.ellipse(150, 872, 130, 26, INK, alpha=55)      # sack shadow
    c.ellipse(862, 866, 150, 24, INK, alpha=50)      # rolling-pin shadow

    # ---- flour sack (scale cue: nearly as tall as the robot's torso)
    sack = spline_closed([(78, 700), (92, 640), (150, 618), (214, 640),
                          (228, 700), (222, 850), (84, 850)])
    c.poly(xform([(x - 153, y - 735) for x, y in sack], 153, 735, 0, 1.045),
           INK)
    c.poly(sack, SACK)
    c.poly([(92, 648), (214, 648), (208, 692), (98, 692)], SACK_DARK)
    c.ellipse(153, 640, 56, 20, FLOUR)               # flour mound in sack
    c.ellipse(153, 632, 34, 15, FLOUR)
    # wheat emblem on the sack
    c.capsule((153, 800), (153, 722), 7, SACK_DARK)
    for i, dy in enumerate(range(0, 62, 16)):
        c.ellipse(136, 786 - dy, 17, 9, SACK_DARK, rot=-0.7)
        c.ellipse(170, 786 - dy, 17, 9, SACK_DARK, rot=0.7)
    c.ellipse(153, 716, 10, 18, SACK_DARK)
    for _ in range(26):  # flour spill at sack foot
        c.circle(70 + rng.next() * 190, 848 + rng.next() * 26,
                 3 + rng.next() * 7, FLOUR, alpha=200)

    # ---- rolling pin, right of the robot
    c.capsule((742, 852), (972, 820), 44, SACK)
    c.capsule((742, 852), (972, 820), 44, INK, alpha=0)
    c.capsule((700, 858), (748, 851), 20, WOOD_LINE)
    c.capsule((966, 821), (1012, 814), 20, WOOD_LINE)
    c.capsule((760, 838), (950, 808), 10, FLOUR, alpha=170)  # flour dusting

    # ---- arms (behind the loaf), segmented robot arms raised high
    for sx, ex, hx, hy in ((392, 300, 268, 392), (632, 724, 756, 452)):
        c.capsule((sx, 712), (ex, 548), 74, INK)
        c.capsule((sx, 712), (ex, 548), 58, TEAL)
        c.capsule((ex, 548), (hx, hy), 66, INK)
        c.capsule((ex, 548), (hx, hy), 50, TEAL_LIGHT)
        c.circle(ex, 548, 40, INK)
        c.circle(ex, 548, 31, TEAL_DARK)
        c.circle(ex, 548, 12, GOLD)
        # flour smears on the forearms
        mx, my = (ex + hx) / 2, (548 + hy) / 2
        c.ellipse(mx, my, 30, 17, FLOUR, alpha=210, rot=0.6)
        c.ellipse(mx + 18, my - 26, 17, 10, FLOUR, alpha=190, rot=0.6)

    # ---- THE LOAF: huge, tilted, one side drooping (the comic idea)
    loaf_pts = [(-306, 52), (-298, -72), (-206, -156), (-52, -186),
                (96, -162), (214, -104), (326, 6), (306, 92),
                (196, 140), (22, 156), (-176, 140), (-282, 108)]
    rot = 0.21  # right side sags down
    loaf = spline_closed(loaf_pts)
    c.poly(xform(loaf, 516, 268, rot, 1.04), INK)          # outline
    c.poly(xform(loaf, 512, 258, rot), CRUST)
    # darker baked underside
    under = spline_closed([(-278, 96), (-120, 140), (90, 142), (250, 96),
                           (302, 66), (192, 134), (22, 154), (-172, 138)])
    c.poly(xform(under, 512, 258, rot), CRUST_DARK, alpha=150)
    # golden top sheen
    sheen = spline_closed([(-240, -70), (-150, -138), (30, -160),
                           (170, -118), (120, -70), (-60, -52),
                           (-190, -40)])
    c.poly(xform(sheen, 512, 258, rot), CRUST_TOP, alpha=190)
    # flour dusting on the crust
    for lx, ly, lr in ((-210, -96, 44), (-60, -128, 52), (96, -104, 40),
                       (205, -52, 30), (-140, -30, 30)):
        px, py = xform([(lx, ly)], 512, 258, rot)[0]
        c.ellipse(px, py, lr, lr * 0.45, FLOUR, alpha=120, rot=rot)
    # scoring slashes: three separate diagonal cream cuts, dark lip below
    for lx, ly, ln in ((-176, -72, 118), (-24, -104, 128), (128, -82, 110)):
        a = xform([(lx - ln / 2, ly + 34)], 512, 258, rot)[0]
        b = xform([(lx - ln / 6, ly - 6)], 512, 258, rot)[0]
        d = xform([(lx + ln / 4, ly - 26)], 512, 258, rot)[0]
        e = xform([(lx + ln / 2, ly - 38)], 512, 258, rot)[0]
        c.bezier((a[0], a[1] + 10), (b[0], b[1] + 10), (d[0], d[1] + 10),
                 (e[0], e[1] + 10), 26, CRUST_DARK)
        c.bezier(a, b, d, e, 26, SCORE)
    # blisters
    for _ in range(40):
        lx = -260 + rng.next() * 520
        ly = -120 + rng.next() * 220
        px, py = xform([(lx, ly)], 512, 258, rot)[0]
        c.circle(px, py, 3 + rng.next() * 6, CRUST_DARK, alpha=110)

    # steam curls rising off the loaf
    for sx, sway in ((330, -40), (512, 30), (688, -26)):
        c.bezier((sx, 118), (sx + sway, 82), (sx - sway, 58),
                 (sx + sway // 2, 30), 16, STEAM, alpha=185)
    # proud sparkles around the trophy loaf
    for sx, sy, sr in ((150, 210, 30), (884, 300, 34), (820, 120, 24),
                       (196, 420, 22), (902, 500, 20)):
        star = []
        for i in range(8):
            ang = i * math.pi / 4
            rr = sr if i % 2 == 0 else sr * 0.34
            star.append((sx + rr * math.cos(ang), sy + rr * math.sin(ang)))
        c.poly(star, GOLD)

    # ---- legs and shoes
    for lx in (452, 572):
        c.capsule((lx, 806), (lx, 856), 46, INK)
        c.capsule((lx, 806), (lx, 856), 34, TEAL_DARK)
        c.ellipse(lx + (14 if lx > 512 else -14), 868, 52, 24, INK)
        c.ellipse(lx + (14 if lx > 512 else -14), 864, 46, 20, CORAL)
        c.ellipse(lx + (30 if lx > 512 else -30), 856, 18, 8, FLOUR,
                   alpha=200)  # flour on the shoe

    # ---- torso: enamel shell, belly panel, apron
    torso = spline_closed([(392, 668), (632, 668), (656, 760),
                           (636, 834), (388, 834), (368, 760)])
    c.poly(xform([(x - 512, y - 750) for x, y in torso], 512, 750, 0, 1.045),
           INK)
    c.poly(torso, TEAL)
    c.ellipse(452, 712, 62, 96, TEAL_LIGHT, alpha=120, rot=0.25)
    # apron
    apron = spline_closed([(438, 676), (586, 676), (606, 764),
                           (592, 836), (432, 836), (418, 764)])
    c.poly(apron, APRON)
    c.capsule((438, 680), (586, 680), 14, CORAL)
    c.capsule((452, 676), (466, 622), 13, CORAL)   # apron straps
    c.capsule((572, 676), (558, 622), 13, CORAL)
    c.rrect(468, 766, 88, 58, 12, APRON_SHADE)     # pocket
    c.capsule((468, 766), (556, 766), 8, CORAL)
    # little wheat sprig embroidered on the pocket
    c.capsule((512, 816), (512, 782), 6, SACK_DARK)
    for dy in (0, 13, 26):
        c.ellipse(499, 808 - dy, 12, 6, SACK_DARK, rot=-0.7)
        c.ellipse(525, 808 - dy, 12, 6, SACK_DARK, rot=0.7)
    c.circle(512, 706, 11, GOLD)                   # chest light above apron
    # flour handprint on the apron: tan shadow offset so it reads on cream
    for ox, oy, col, al in ((3, 4, APRON_SHADE, 255), (0, 0, FLOUR, 235)):
        c.ellipse(462 + ox, 740 + oy, 21, 24, col, alpha=al, rot=0.3)
        for fx, fy in ((442, 710), (456, 702), (472, 704), (484, 714)):
            c.capsule((462 + ox, 728 + oy), (fx + ox, fy + oy), 11, col,
                      alpha=al)
    c.ellipse(566, 716, 26, 14, FLOUR, alpha=200, rot=-0.4)
    c.ellipse(448, 812, 30, 13, FLOUR, alpha=190, rot=0.2)

    # ---- head: big rounded shell, dark face screen, earnest expression
    c.rrect(356, 486, 312, 196, 92, INK)
    c.rrect(364, 494, 296, 180, 86, SHELL)
    c.ellipse(430, 540, 70, 44, (255, 255, 255), alpha=130, rot=-0.4)
    # ear knobs
    for ex in (348, 676):
        c.circle(ex, 586, 34, INK)
        c.circle(ex, 586, 26, GOLD)
        c.circle(ex, 586, 11, TEAL_DARK)
    # face screen
    c.rrect(398, 522, 228, 128, 58, SCREEN)
    c.ellipse(462, 552, 62, 26, TEAL_LIGHT, alpha=70, rot=-0.35)
    # closed, blissful eyes (upward arcs) + raised earnest brows
    c.arc(462, 596, 30, 24, math.pi * 1.08, math.pi * 1.92, 13, GLOW)
    c.arc(562, 596, 30, 24, math.pi * 1.08, math.pi * 1.92, 13, GLOW)
    c.arc(462, 566, 34, 20, math.pi * 1.15, math.pi * 1.85, 9, GLOW)
    c.arc(562, 566, 34, 20, math.pi * 1.15, math.pi * 1.85, 9, GLOW)
    # open proud smile with tongue
    c.arc(512, 600, 34, 30, math.pi * 0.12, math.pi * 0.88, 13, GLOW)
    c.ellipse(512, 632, 17, 10, BLUSH)
    # blush cheeks
    c.ellipse(424, 618, 24, 14, BLUSH, alpha=210)
    c.ellipse(600, 618, 24, 14, BLUSH, alpha=210)
    # flour smudge on the cheek + head shell
    c.ellipse(612, 560, 26, 15, FLOUR, alpha=220, rot=-0.5)
    c.ellipse(402, 512, 30, 14, FLOUR, alpha=200, rot=0.4)
    # rivets
    for rx, ry in ((386, 516), (638, 516), (386, 652), (638, 652)):
        c.circle(rx, ry, 7, TEAL_DARK)

    # ---- chef hat, squished under the loaf, tilted with effort
    hat = spline_closed([(404, 500), (392, 442), (436, 408), (492, 424),
                         (540, 398), (596, 420), (624, 462), (616, 504),
                         (540, 522), (452, 520)])
    c.poly(xform([(x - 510, y - 460) for x, y in hat], 510, 466, 0, 1.05),
           INK)
    c.poly(hat, HAT)
    c.ellipse(470, 452, 56, 34, HAT_SHADE, alpha=160, rot=-0.3)
    c.ellipse(566, 446, 44, 28, HAT_SHADE, alpha=140, rot=0.3)
    c.rrect(404, 488, 216, 40, 18, INK)
    c.rrect(410, 493, 204, 30, 14, HAT)
    c.capsule((424, 516), (600, 516), 6, HAT_SHADE)
    # flour piled on the hat brim
    c.ellipse(452, 490, 40, 13, FLOUR)
    c.ellipse(566, 492, 30, 11, FLOUR)

    # ---- oven-mitt hands gripping the loaf (front layer)
    for hx, hy, flip in ((262, 384, -1), (762, 458, 1)):
        c.circle(hx, hy, 52, INK)
        c.circle(hx, hy, 44, CORAL)
        c.ellipse(hx + flip * 34, hy - 30, 24, 17, INK, rot=flip * 0.7)
        c.ellipse(hx + flip * 34, hy - 30, 18, 12, CORAL, rot=flip * 0.7)
        c.arc(hx, hy, 30, 30, math.pi * 0.15, math.pi * 0.85, 8, CORAL_DARK)
        c.ellipse(hx - flip * 8, hy - 26, 24, 12, FLOUR, alpha=220,
                  rot=flip * 0.4)  # floury mitt tops

    # ---- flour dust puffs + drifting specks (the messy-baker aura)
    for px, py, pr in ((306, 456, 24), (712, 544, 21), (396, 456, 16),
                       (644, 424, 15), (352, 860, 24), (676, 856, 20)):
        for dx, dy, rr in ((0, 0, 1.0), (-0.7, 0.25, 0.66), (0.7, 0.2, 0.72),
                           (0.1, -0.45, 0.6)):
            c.circle(px + dx * pr, py + dy * pr, pr * rr, FLOUR, alpha=118)
    for _ in range(90):
        x = 180 + rng.next() * 664
        y = 120 + rng.next() * 720
        c.circle(x, y, 2 + rng.next() * 4, FLOUR, alpha=120)


# --------------------------------------------------------------------- png
def downsample(c):
    out = bytearray(W * H * 3)
    src = c.px
    sw3 = SW * 3
    for y in range(H):
        r0 = (2 * y) * sw3
        r1 = r0 + sw3
        base = y * W * 3
        for x in range(W):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            o = base + 3 * x
            out[o] = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3]) >> 2
            out[o + 1] = (src[i0 + 1] + src[i0 + 4] + src[i1 + 1]
                          + src[i1 + 4]) >> 2
            out[o + 2] = (src[i0 + 2] + src[i0 + 5] + src[i1 + 2]
                          + src[i1 + 5]) >> 2
    return out


def encode_png(rgb):
    raw = bytearray()
    stride = W * 3
    prev = bytes(stride)
    for y in range(H):
        row = rgb[y * stride:(y + 1) * stride]
        # Sub filter: flat shapes and gradients compress far better.
        filt = bytearray(stride)
        for i in range(stride):
            left = row[i - 3] if i >= 3 else 0
            filt[i] = (row[i] - left) & 0xFF
        raw.append(1)
        raw += filt
        prev = row
    del prev

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    canvas = Canvas(SW, SH)
    paint(canvas)
    png = encode_png(downsample(canvas))
    out = os.environ.get("ENTRY_OUT", "/output/entry.png")
    parent = os.path.dirname(out)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(out, "wb") as fh:
        fh.write(png)


if __name__ == "__main__":
    main()
