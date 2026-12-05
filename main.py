"""One Egg, One Legendary Breakfast.

Writes a single 1024x1024 PNG of a shakshuka for one: one egg poached
in last night's tomato sauce, in a small cast-iron pan, bread heel on
the side, steam rising. Pure stdlib, no network, no files read.
"""
import math
import os
import struct
import sys
import zlib

W = 1024
H = 1024


def clamp(v, lo=0, hi=255):
    return lo if v < lo else hi if v > hi else v


def lerp(a, b, t):
    return a + (b - a) * t


def rnd(x, y, s=0):
    """Deterministic hash noise in [0, 1)."""
    n = (x * 374761393 + y * 668265263 + s * 974634211) & 0xFFFFFFFF
    n = (n ^ (n >> 13)) * 1274126177 & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFFFFFF) / 4294967295.0


class Canvas:
    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    def set(self, x, y, r, g, b, a=1.0):
        if x < 0 or y < 0 or x >= self.w or y >= self.h:
            return
        i = (y * self.w + x) * 3
        if a >= 1.0:
            self.px[i] = clamp(int(r))
            self.px[i + 1] = clamp(int(g))
            self.px[i + 2] = clamp(int(b))
        else:
            self.px[i] = clamp(int(self.px[i] * (1 - a) + r * a))
            self.px[i + 1] = clamp(int(self.px[i + 1] * (1 - a) + g * a))
            self.px[i + 2] = clamp(int(self.px[i + 2] * (1 - a) + b * a))

    def fill_rect(self, x0, y0, x1, y1, col):
        r, g, b = col
        for y in range(max(0, y0), min(self.h, y1)):
            for x in range(max(0, x0), min(self.w, x1)):
                self.set(x, y, r, g, b)

    def ellipse(self, cx, cy, rx, ry, col, a=1.0, soft=0):
        """Filled ellipse; soft>0 feathered edge in px."""
        r, g, b = col
        y0 = max(0, int(cy - ry - soft))
        y1 = min(self.h, int(cy + ry + soft) + 1)
        for y in range(y0, y1):
            dy = (y - cy) / ry
            if abs(dy) > 1.15:
                continue
            dx = math.sqrt(max(0.0, 1.0 - dy * dy))
            xa = int(cx - rx * dx)
            xb = int(cx + rx * dx)
            for x in range(max(0, xa), min(self.w, xb + 1)):
                if soft:
                    d = math.sqrt(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2)
                    aa = a * max(0.0, min(1.0, (1.0 + soft / max(rx, ry) - d) / (soft / max(rx, ry))))
                    self.set(x, y, r, g, b, aa)
                else:
                    self.set(x, y, r, g, b, a)

    def radial(self, cx, cy, rx, ry, inner, outer):
        """Filled ellipse shaded inner->outer by distance from centre."""
        y0 = max(0, int(cy - ry))
        y1 = min(self.h, int(cy + ry) + 1)
        for y in range(y0, y1):
            dy = (y - cy) / ry
            if abs(dy) > 1.0:
                continue
            dx = math.sqrt(max(0.0, 1.0 - dy * dy))
            xa = int(cx - rx * dx)
            xb = int(cx + rx * dx)
            for x in range(max(0, xa), min(self.w, xb + 1)):
                d = math.sqrt(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2)
                t = min(1.0, d)
                self.set(x, y, lerp(inner[0], outer[0], t),
                         lerp(inner[1], outer[1], t),
                         lerp(inner[2], outer[2], t))

    def blob(self, cx, cy, base_rx, base_ry, wobble, col, edge_col=None):
        """Egg-white style blob: radius modulated by angle."""
        y0 = max(0, int(cy - base_ry - wobble - 4))
        y1 = min(self.h, int(cy + base_ry + wobble) + 5)
        for y in range(y0, y1):
            for x in range(max(0, int(cx - base_rx - wobble - 4)),
                           min(self.w, int(cx + base_rx + wobble) + 5)):
                dx = (x - cx) / base_rx
                dy = (y - cy) / base_ry
                ang = math.atan2(dy, dx)
                w = 1.0 + (wobble / base_rx) * math.sin(ang * 3 + 1.2) \
                    + (wobble / base_rx) * 0.6 * math.sin(ang * 7 + 0.4)
                d = math.sqrt(dx * dx + dy * dy) / w
                if d <= 1.0:
                    if edge_col is not None and d > 0.86:
                        t = (d - 0.86) / 0.14
                        self.set(x, y, lerp(col[0], edge_col[0], t),
                                 lerp(col[1], edge_col[1], t),
                                 lerp(col[2], edge_col[2], t))
                    else:
                        self.set(x, y, *col)

    def save_png(self, path):
        raw = bytearray()
        stride = self.w * 3
        for y in range(self.h):
            raw.append(0)
            raw += self.px[y * stride:(y + 1) * stride]
        comp = zlib.compress(bytes(raw), 9)

        def chunk(typ, data):
            c = struct.pack(">I", len(data)) + typ + data
            c += struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
            return c

        ihdr = struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0)
        data = b"\x89PNG\r\n\x1a\n"
        data += chunk(b"IHDR", ihdr)
        data += chunk(b"IDAT", comp)
        data += chunk(b"IEND", b"")
        with open(path, "wb") as f:
            f.write(data)


FONT = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    ",": ["00000", "00000", "00000", "00000", "00100", "00100", "01000"],
    "'": ["00100", "00100", "01000", "00000", "00000", "00000", "00000"],
    "-": ["00000", "00000", "00000", "01110", "00000", "00000", "00000"],
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
}


def draw_text(cv, text, cx, y, scale, col, shadow=True):
    cw = 6 * scale
    total = len(text) * cw - scale
    x = int(cx - total / 2)
    if shadow:
        draw_text_raw(cv, text, x + 2, y + 2, scale, (40, 20, 8))
    draw_text_raw(cv, text, x, y, scale, col)


def draw_text_raw(cv, text, x0, y0, scale, col):
    for ci, ch in enumerate(text):
        glyph = FONT.get(ch, FONT[" "])
        for row in range(7):
            for c in range(5):
                if glyph[row][c] == "1":
                    cv.fill_rect(x0 + ci * 6 * scale + c * scale,
                                 y0 + row * scale,
                                 x0 + ci * 6 * scale + (c + 1) * scale,
                                 y0 + (row + 1) * scale, col)


def draw_scene(cv):
    # --- wooden table, warm light from top-left ---
    for y in range(H):
        t = y / H
        r = lerp(150, 104, t)
        g = lerp(102, 66, t)
        b = lerp(58, 36, t)
        for x in range(W):
            d = math.sqrt((x - 180) ** 2 + (y - 120) ** 2) / 1400.0
            glow = max(0.0, 1.0 - d) * 26
            n = (rnd(x, y, 1) - 0.5) * 5
            cv.set(x, y, r + glow + n, g + glow * 0.8 + n, b + glow * 0.5 + n)
    # plank seams + grain
    for py in (268, 640):
        for x in range(W):
            cv.set(x, py, 70, 44, 24, 0.55)
            cv.set(x, py + 1, 70, 44, 24, 0.35)
    for k in range(26):
        gy = int(rnd(k, 7, 3) * H)
        for x in range(0, W, 3):
            if rnd(x, gy, k) > 0.93:
                cv.set(x, gy, 96, 60, 34, 0.25)

    # --- linen napkin under the pan ---
    cx, cy = 512, 560
    ang = math.radians(7)
    ca, sa = math.cos(ang), math.sin(ang)
    half = 400
    for y in range(cy - half, cy + half):
        for x in range(cx - half, cx + half):
            lx = (x - cx) * ca + (y - cy) * sa
            ly = -(x - cx) * sa + (y - cy) * ca
            if abs(lx) < half - 6 and abs(ly) < half - 6:
                n = (rnd(x, y, 5) - 0.5) * 10
                weave = 4 if (int(x / 4) + int(y / 4)) % 2 == 0 else 0
                cv.set(x, y, 232 + n + weave, 220 + n + weave, 196 + n + weave, 0.96)

    # --- pan shadow on the napkin ---
    cv.ellipse(512, 585, 372, 340, (60, 38, 20), a=0.28, soft=26)

    # --- cast-iron pan + handle ---
    cv.ellipse(512, 545, 348, 336, (43, 35, 32))
    cv.ellipse(512, 545, 348, 336, (70, 58, 48), a=0.25, soft=8)
    # handle to the right, thick, with a highlight along its top
    for i in range(150):
        t = i / 150.0
        hx = int(812 + t * 148)
        hy = int(545 - t * 26)
        cv.ellipse(hx, hy, 34, 20, (43, 35, 32))
        cv.ellipse(hx, hy, 29, 15, (60, 50, 42))
    for i in range(140):
        t = i / 140.0
        hx = int(822 + t * 132)
        hy = int(532 - t * 26)
        cv.set(hx, hy, 110, 96, 80, 0.55)
        cv.set(hx, hy + 1, 110, 96, 80, 0.35)
    # rim highlight, top-left arc
    for deg in range(150, 285):
        a = math.radians(deg)
        for rr in range(328, 345):
            x = int(512 + rr * math.cos(a))
            y = int(545 + rr * math.sin(a) * 0.965)
            cv.set(x, y, 140, 124, 106, 0.75)
    # inner rim shadow where pan meets sauce
    for deg in range(360):
        a = math.radians(deg)
        for rr in range(300, 308):
            x = int(512 + rr * math.cos(a))
            y = int(545 + rr * math.sin(a) * 0.965)
            cv.set(x, y, 90, 26, 12, 0.5)

    # --- tomato sauce ---
    cv.radial(512, 545, 306, 296, (196, 74, 34), (138, 40, 16))
    # slow swirl: soft lighter arcs stirred through the sauce
    for k, (sx, sy, sr) in enumerate(((420, 480, 120), (600, 600, 130), (470, 640, 100))):
        cv.ellipse(sx, sy, sr, int(sr * 0.55), (206, 88, 44), a=0.20, soft=26)
    # glossy sheen top-left
    cv.ellipse(430, 452, 150, 74, (226, 110, 58), a=0.30, soft=30)
    cv.ellipse(610, 640, 120, 60, (226, 110, 58), a=0.16, soft=26)
    # sauce bubbles
    for k in range(62):
        bx = int(300 + rnd(k, 11, 9) * 420)
        by = int(330 + rnd(k, 23, 9) * 420)
        if ((bx - 512) / 300) ** 2 + ((by - 545) / 290) ** 2 > 0.82:
            continue
        br = 3 + int(rnd(k, 31, 9) * 9)
        cv.ellipse(bx, by, br, int(br * 0.8), (214, 96, 46), a=0.85, soft=2)
        cv.ellipse(bx - 1, by - 1, max(1, br // 3), max(1, br // 4), (240, 140, 84), a=0.8)
    # tomato chunks
    for k in range(9):
        bx = int(330 + rnd(k, 41, 4) * 360)
        by = int(360 + rnd(k, 53, 4) * 360)
        if ((bx - 512) / 290) ** 2 + ((by - 545) / 280) ** 2 > 0.8:
            continue
        cv.ellipse(bx, by, 14 + int(rnd(k, 61, 4) * 12), 9 + int(rnd(k, 67, 4) * 8),
                   (168, 52, 22), a=0.9, soft=3)

    # --- egg white, with a soft shadow grounding it on the sauce ---
    cv.ellipse(522, 542, 158, 122, (120, 34, 14), a=0.30, soft=18)
    cv.blob(512, 528, 152, 120, 14, (253, 246, 233), edge_col=(226, 200, 170))
    # white gloss
    cv.ellipse(452, 470, 62, 30, (255, 255, 250), a=0.35, soft=14)

    # --- yolk: the sunrise ---
    cv.radial(512, 516, 66, 62, (255, 201, 60), (224, 122, 0))
    cv.ellipse(512, 516, 66, 62, (255, 214, 80), a=0.22, soft=10)
    # specular highlight
    cv.ellipse(488, 490, 20, 12, (255, 244, 200), a=0.85, soft=6)
    cv.ellipse(492, 494, 8, 5, (255, 255, 240), a=0.9, soft=3)

    # --- feta crumbles ---
    for k in range(20):
        bx = int(320 + rnd(k, 71, 6) * 380)
        by = int(350 + rnd(k, 83, 6) * 380)
        if ((bx - 512) / 295) ** 2 + ((by - 545) / 285) ** 2 > 0.85:
            continue
        if ((bx - 512) / 165) ** 2 + ((by - 528) / 130) ** 2 < 1.0:
            continue
        s = 4 + int(rnd(k, 89, 6) * 5)
        cv.fill_rect(bx, by, bx + s, by + s, (250, 244, 228))
        cv.set(bx, by, 214, 204, 186, 0.8)

    # --- parsley flecks ---
    for k in range(46):
        bx = int(300 + rnd(k, 97, 8) * 420)
        by = int(330 + rnd(k, 101, 8) * 420)
        if ((bx - 512) / 300) ** 2 + ((by - 545) / 290) ** 2 > 0.9:
            continue
        g = (58, 122, 46) if rnd(k, 103, 8) > 0.5 else (86, 160, 72)
        cv.ellipse(bx, by, 3, 2, g, a=0.95)
        cv.ellipse(bx + 3, by + 1, 2, 1, g, a=0.9)

    # --- chili flakes ---
    for k in range(14):
        bx = int(330 + rnd(k, 107, 2) * 360)
        by = int(360 + rnd(k, 109, 2) * 360)
        if ((bx - 512) / 295) ** 2 + ((by - 545) / 285) ** 2 > 0.85:
            continue
        cv.ellipse(bx, by, 2, 2, (150, 20, 8), a=0.95)

    # --- bread heel leaning on the pan rim, left side ---
    # a thick slice: dark outer crust, golden inner crust, warm crumb
    bx0, by0 = 172, 618
    for y in range(by0, by0 + 230):
        for x in range(bx0, bx0 + 210):
            lx = (x - bx0) - 0.30 * (y - by0)
            ly = y - by0
            if 0 <= lx < 160 and 0 <= ly < 215:
                # rounded corners
                cxr = min(lx, 160 - lx, ly, 215 - ly)
                if cxr < 0:
                    continue
                corner = 20
                if lx < corner and ly < corner and (lx - corner) ** 2 + (ly - corner) ** 2 > corner ** 2:
                    continue
                if lx > 160 - corner and ly < corner and (lx - (160 - corner)) ** 2 + (ly - corner) ** 2 > corner ** 2:
                    continue
                if cxr < 10:
                    n = (rnd(x, y, 12) - 0.5) * 24
                    cv.set(x, y, 122 + n, 74 + n * 0.7, 30 + n * 0.5)
                elif cxr < 22:
                    n = (rnd(x, y, 12) - 0.5) * 20
                    cv.set(x, y, 178 + n, 116 + n * 0.7, 52 + n * 0.5)
                else:
                    n = (rnd(x, y, 13) - 0.5) * 14
                    cv.set(x, y, 244 + n, 226 + n, 184 + n)
    # crumb pores, a few big holes
    for k in range(70):
        px = int(bx0 + 28 + rnd(k, 113, 14) * 115)
        py = int(by0 + 28 + rnd(k, 127, 14) * 160)
        cv.ellipse(px, py, 2, 2, (214, 188, 138), a=0.7)
    for k in range(7):
        px = int(bx0 + 34 + rnd(k, 131, 15) * 100)
        py = int(by0 + 34 + rnd(k, 137, 15) * 140)
        cv.ellipse(px, py, 4 + int(rnd(k, 139, 15) * 3), 3, (198, 168, 118), a=0.8)
    # bread shadow cast toward bottom-left
    cv.ellipse(252, 884, 130, 18, (60, 38, 20), a=0.30, soft=12)

    # --- steam wisps above the pan, stronger and softer ---
    for sx, phase in ((428, 0.0), (512, 2.1), (598, 4.2)):
        for y in range(150, 330):
            t = (330 - y) / 180.0
            wob = 26 * math.sin(y / 42.0 + phase) * t
            cx = sx + wob
            width = 22 + 34 * t
            alpha = 0.30 * t
            for x in range(int(cx - width), int(cx + width) + 1):
                d = abs(x - cx) / width
                cv.set(x, y, 255, 250, 240, alpha * (1 - d * d))
        # second, offset pass for softness
        for y in range(160, 330):
            t = (330 - y) / 180.0
            wob = 26 * math.sin(y / 42.0 + phase + 0.5) * t
            cx = sx + wob + 10
            width = 18 + 28 * t
            alpha = 0.18 * t
            for x in range(int(cx - width), int(cx + width) + 1):
                d = abs(x - cx) / width
                cv.set(x, y, 255, 250, 240, alpha * (1 - d * d))

    # --- vignette ---
    for y in range(H):
        for x in range(W):
            d = math.sqrt(((x - 512) / 512) ** 2 + ((y - 512) / 512) ** 2)
            if d > 0.92:
                cv.set(x, y, 30, 18, 10, min(0.35, (d - 0.92) * 1.6))

    # --- caption, small, bottom centre ---
    draw_text(cv, "SHAKSHUKA FOR ONE", 512, 918, 3, (245, 233, 208))
    draw_text(cv, "ONE EGG, LAST NIGHT'S SAUCE", 512, 962, 2, (214, 196, 168))


def main():
    outdir = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("MAKEFUN_OUTPUT_DIR", "out")
    os.makedirs(outdir, exist_ok=True)
    cv = Canvas(W, H)
    draw_scene(cv)
    path = os.path.join(outdir, "entry.png")
    cv.save_png(path)
    print("wrote", path, os.path.getsize(path), "bytes")


if __name__ == "__main__":
    main()
