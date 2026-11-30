#!/usr/bin/env python3
"""Cutest Dog Picture Showdown — a cute golden-retriever puppy portrait,
drawn from scratch with PYTHON STDLIB ONLY (no Pillow, no third-party,
no network): a scanline rasterizer over a bytearray RGB canvas plus a
struct/zlib PNG encoder.

Writes /output/entry.png (1024x1024, PNG, <= 1 MiB).
Runs as `python3 -P -s /bot/main.py` from `/` with a read-only repo.
"""

import math
import os
import random
import struct
import time
import zlib

W = H = 1024
OUT = "/output/entry.png"

random.seed(20261201)

# ---------------------------------------------------------------- palette
CREAM_BG_TOP = (255, 232, 196)
CREAM_BG_BOT = (255, 205, 150)
GLOW = (255, 246, 224)
FUR = (238, 178, 92)          # golden fur
FUR_DARK = (201, 138, 61)      # ear / shading
FUR_LIGHT = (250, 205, 130)    # muzzle / forehead highlight
FUR_DEEP = (176, 116, 44)
NOSE = (58, 35, 23)
EYE = (46, 28, 18)
TONGUE = (244, 130, 150)
TONGUE_DARK = (226, 96, 120)
BANDANA = (214, 69, 65)
BANDANA_DARK = (178, 48, 48)
BLUSH = (244, 150, 140)

buf = bytearray(W * H * 3)


def _ov(i, x0, x1):
    """Overlap of pixel i ([i, i+1)) with the span [x0, x1)."""
    lo = x0 if x0 > i else float(i)
    hi = x1 if x1 < i + 1 else float(i + 1)
    return hi - lo if hi > lo else 0.0


def _blend_px(o, r, g, b, a):
    """Blend one pixel at byte offset o with coverage alpha a (0..1)."""
    if a >= 1.0:
        buf[o] = r
        buf[o + 1] = g
        buf[o + 2] = b
    elif a > 0.0:
        ia = 1.0 - a
        buf[o] = int(r * a + buf[o] * ia + 0.5)
        buf[o + 1] = int(g * a + buf[o + 1] * ia + 0.5)
        buf[o + 2] = int(b * a + buf[o + 2] * ia + 0.5)


def span(y, x0, x1, color, alpha=255):
    """Fill row y over [x0, x1) with color; fractional edge coverage."""
    if y < 0 or y >= H or x1 <= x0:
        return
    if x0 < 0.0:
        x0 = 0.0
    if x1 > W:
        x1 = float(W)
    if x1 <= x0:
        return
    row = y * W * 3
    r, g, b = color
    ix0 = int(math.ceil(x0))
    ix1 = int(math.floor(x1))
    if alpha >= 255:
        if ix1 > ix0:
            buf[row + ix0 * 3: row + ix1 * 3] = bytes((r, g, b)) * (ix1 - ix0)
        edges = []
        for i in (int(math.floor(x0)), int(math.floor(x1 - 1e-9))):
            if 0 <= i < W and i not in edges and not (ix0 <= i < ix1):
                edges.append(i)
        for i in edges:
            cov = _ov(i, x0, x1)
            if cov > 0.0:
                _blend_px(row + i * 3, r, g, b, cov)
    else:
        a = alpha / 255.0
        for i in range(int(math.floor(x0)), int(math.ceil(x1))):
            if 0 <= i < W:
                cov = _ov(i, x0, x1)
                if cov > 0.0:
                    _blend_px(row + i * 3, r, g, b, a * cov)


def span2(y, a0, a1, b0, b1, color, alpha=255):
    """Fill row y from two sub-row spans (2x vertical supersampling).

    Pixels covered by both sub-spans are solid; pixels covered by one
    get half coverage. Gives smooth top/bottom edges on shapes.
    """
    if y < 0 or y >= H:
        return
    a0 = max(a0, 0.0)
    b0 = max(b0, 0.0)
    a1 = min(a1, float(W))
    b1 = min(b1, float(W))
    if a1 <= a0 and b1 <= b0:
        return
    x0 = min(a0, b0)
    x1 = max(a1, b1)
    row = y * W * 3
    r, g, b = color
    lo = int(math.ceil(max(a0, b0)))
    hi = int(math.floor(min(a1, b1)))
    if alpha >= 255:
        if hi > lo:
            buf[row + lo * 3: row + hi * 3] = bytes((r, g, b)) * (hi - lo)
        seen = set()
        for i in range(int(math.floor(x0)), int(math.ceil(x1))):
            if lo <= i < hi or i in seen or not (0 <= i < W):
                continue
            seen.add(i)
            cov = 0.5 * (_ov(i, a0, a1) + _ov(i, b0, b1))
            if cov > 0.0:
                _blend_px(row + i * 3, r, g, b, cov)
    else:
        a = alpha / 255.0
        for i in range(int(math.floor(x0)), int(math.ceil(x1))):
            if 0 <= i < W:
                cov = 0.5 * (_ov(i, a0, a1) + _ov(i, b0, b1))
                if cov > 0.0:
                    _blend_px(row + i * 3, r, g, b, a * cov)


def ellipse(cx, cy, rx, ry, color, alpha=255, ss=True):
    """Filled ellipse; ss=True uses 2x vertical supersampling."""
    y0 = max(0, int(cy - ry))
    y1 = min(H - 1, int(cy + ry))
    for y in range(y0, y1 + 1):
        if ss and alpha >= 255:
            sps = []
            for sy in (0.25, 0.75):
                dy = (y + sy - cy) / ry
                if abs(dy) >= 1.0:
                    sps.append(None)
                else:
                    dx = rx * math.sqrt(1.0 - dy * dy)
                    sps.append((cx - dx, cx + dx))
            if sps[0] is None and sps[1] is None:
                continue
            if sps[0] is None:
                sps[0] = sps[1]
            if sps[1] is None:
                sps[1] = sps[0]
            span2(y, sps[0][0], sps[0][1], sps[1][0], sps[1][1],
                  color, alpha)
        else:
            dy = (y + 0.5 - cy) / ry
            if abs(dy) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - dy * dy)
            span(y, cx - dx, cx + dx, color, alpha)


def disc(cx, cy, r, color, alpha=255):
    ellipse(cx, cy, r, r, color, alpha, ss=False)


def rounded_rect(x0, y0, x1, y1, rad, color, alpha=255):
    y_lo = max(0, int(math.floor(y0)))
    y_hi = min(H - 1, int(math.ceil(y1)) - 1)
    for y in range(y_lo, y_hi + 1):
        sps = []
        for sy in (0.25, 0.75):
            yc = y + sy
            if yc < y0 or yc >= y1:
                sps.append(None)
                continue
            if yc < y0 + rad:
                t = (y0 + rad) - yc
                off = rad - math.sqrt(max(0.0, rad * rad - t * t))
                sps.append((x0 + off, x1 - off))
            elif yc > y1 - rad:
                t = yc - (y1 - rad)
                off = rad - math.sqrt(max(0.0, rad * rad - t * t))
                sps.append((x0 + off, x1 - off))
            else:
                sps.append((x0, x1))
        if sps[0] is None and sps[1] is None:
            continue
        if sps[0] is None:
            sps[0] = sps[1]
        if sps[1] is None:
            sps[1] = sps[0]
        span2(y, sps[0][0], sps[0][1], sps[1][0], sps[1][1], color, alpha)


def polygon(pts, color, alpha=255):
    """Scanline-filled polygon with 2x vertical supersampling."""
    ys = [p[1] for p in pts]
    y_lo = max(0, int(math.floor(min(ys))))
    y_hi = min(H - 1, int(math.ceil(max(ys))) - 1)
    n = len(pts)
    for y in range(y_lo, y_hi + 1):
        xss = []
        for sy in (0.25, 0.75):
            yc = y + sy
            xs = []
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= yc < y1) or (y1 <= yc < y0):
                    t = (yc - y0) / (y1 - y0)
                    xs.append(x0 + t * (x1 - x0))
            xs.sort()
            xss.append(xs)
        if not xss[0] and not xss[1]:
            continue
        if not xss[0]:
            xss[0] = xss[1]
        if not xss[1]:
            xss[1] = xss[0]
        if len(xss[0]) != len(xss[1]):
            xs = xss[0] if len(xss[0]) >= len(xss[1]) else xss[1]
            for k in range(0, len(xs) - 1, 2):
                span(y, xs[k], xs[k + 1], color, alpha)
            continue
        for k in range(0, len(xss[0]) - 1, 2):
            span2(y, xss[0][k], xss[0][k + 1],
                  xss[1][k], xss[1][k + 1], color, alpha)


def thick_line(x0, y0, x1, y1, color, width, alpha=255):
    """Thick line drawn as a chain of small discs."""
    dist = math.hypot(x1 - x0, y1 - y0)
    n = max(2, int(dist / max(1.0, width * 0.4)) + 1)
    for i in range(n + 1):
        t = i / n
        disc(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
             width / 2.0, color, alpha)


def arc(cx, cy, rx, ry, a0, a1, color, width, alpha=255):
    """Arc outline (angles in degrees, 0 = 3 o'clock, clockwise in
    image coords where +y is down) drawn as a chain of discs."""
    steps = max(4, int(abs(a1 - a0) / 3.0))
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        disc(cx + rx * math.cos(a), cy + ry * math.sin(a),
             width / 2.0, color, alpha)


def soft_ellipse(cx, cy, rx, ry, color, alpha_max, steps=16):
    """Soft radial-falloff ellipse: concentric fills, faintest first.

    Per-ring alpha is scaled so the accumulated center alpha is
    approximately alpha_max (sum of (1-s)^2 over the rings ~= steps/3).
    """
    for i in range(steps, 0, -1):
        s = i / steps
        a = int(alpha_max * 3.0 * (1.0 - s) ** 2 / steps)
        if a <= 0:
            continue
        ellipse(cx, cy, rx * s, ry * s, color, a, ss=False)


def vignette(color, alpha_max):
    """Gentle corner darkening. Factor depends on squared radius, so
    each row only darkens the side intervals that pass the threshold."""
    cx = cy = 512.0
    R = 780.0
    amax = alpha_max / 255.0
    # factor lookup: u in [0, 1] -> 1 - amax * u**1.5
    ftab = [1.0 - amax * (k / 127.0) ** 1.5 for k in range(128)]
    xt = [((x + 0.5 - cx) / R) ** 2 for x in range(W)]
    r, g, b = color
    for y in range(H):
        yt = ((y + 0.5 - cy) / R) ** 2
        if yt >= 0.36:
            intervals = ((0, W),)
        else:
            w = int(R * math.sqrt(0.36 - yt))
            intervals = ((0, 512 - w), (512 + w, W))
        row = y * W * 3
        for xa, xb in intervals:
            for x in range(xa, xb):
                d2 = xt[x] + yt
                u = (d2 - 0.36) / 0.5
                if u <= 0.0:
                    continue
                f = ftab[127 if u >= 1.0 else int(u * 127.0)]
                o = row + x * 3
                buf[o] = int(buf[o] * f)
                buf[o + 1] = int(buf[o + 1] * f)
                buf[o + 2] = int(buf[o + 2] * f)


def write_png(path):
    """Encode the RGB canvas as PNG (filter 0 per row, zlib level 6)."""
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += buf[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), 6)

    def chunk(typ, data):
        c = struct.pack(">I", len(data)) + typ + data
        c += struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
        return c

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    t0 = time.time()
    rng = random.Random(7)
    cx = W // 2

    # ---- background: warm vertical gradient ---------------------------
    for y in range(H):
        t = y / (H - 1)
        c = tuple(int(CREAM_BG_TOP[i] + (CREAM_BG_BOT[i] - CREAM_BG_TOP[i]) * t)
                  for i in range(3))
        buf[y * W * 3:(y + 1) * W * 3] = bytes(c) * W

    # ---- soft glow + bokeh background ----------------------------------
    soft_ellipse(cx, 452, 450, 450, GLOW, 130, steps=12)
    palette = [(255, 255, 255), (255, 214, 140),
               (255, 170, 170), (255, 240, 200)]
    for _ in range(26):
        x = rng.randint(30, W - 30)
        y = rng.randint(30, H - 30)
        r = rng.randint(14, 55)
        c = rng.choice(palette)
        a = rng.randint(14, 42)
        soft_ellipse(x, y, r, r, c, a, steps=8)

    # ---- soft ground shadow --------------------------------------------
    soft_ellipse(cx, 926, 310, 67, (120, 70, 30), 100, steps=14)

    # ---- chest / shoulders ---------------------------------------------
    rounded_rect(cx - 280, 674, cx + 280, 1124, 210, FUR)
    ellipse(cx, 894, 165, 190, FUR_LIGHT)

    # ---- floppy ears (behind head, sticking out clearly) ---------------
    ellipse(264, 550, 167, 230, FUR_DEEP)
    ellipse(244, 550, 117, 190, FUR_DARK)
    ellipse(242, 550, 80, 150, (214, 152, 72))
    ellipse(760, 550, 167, 230, FUR_DEEP)
    ellipse(780, 550, 117, 190, FUR_DARK)
    ellipse(782, 550, 80, 150, (214, 152, 72))

    # ---- head ------------------------------------------------------------
    ellipse(cx, 510, 280, 270, FUR)
    soft_ellipse(cx, 360, 165, 90, FUR_LIGHT, 110, steps=12)

    # ---- forehead tuft: a small three-spike crown of fur -----------------
    polygon([(cx - 48, 292), (cx - 28, 227), (cx - 9, 280),
             (cx + 9, 222), (cx + 28, 280), (cx + 48, 235),
             (cx + 30, 300), (cx - 30, 300)], FUR_LIGHT)
    thick_line(cx - 28, 227, cx - 9, 280, FUR_DEEP, 4)
    thick_line(cx - 9, 280, cx + 9, 222, FUR_DEEP, 4)
    thick_line(cx + 9, 222, cx + 28, 280, FUR_DEEP, 4)

    # ---- muzzle -----------------------------------------------------------
    ellipse(cx, 650, 150, 110, FUR_LIGHT)
    ellipse(cx, 645, 120, 85, (252, 222, 168))

    # ---- eyes --------------------------------------------------------------
    eye_y = 490
    for ex in (cx - 130, cx + 130):
        soft_ellipse(ex, eye_y, 75, 75, (250, 215, 150), 90, steps=10)
        disc(ex, eye_y, 52, EYE)
        # upper lid arc (makes the eye look soft, not flat)
        arc(ex, eye_y, 52, 52, 200, 340, (30, 18, 10), 7)
        # catchlights: one big, one small
        ellipse(ex - 14, 473, 17, 17, (255, 255, 255))
        ellipse(ex + 22, 513, 8, 8, (255, 255, 255), 220)
        # tiny eyelashes
        for a in (-38, -18, 2):
            rad = math.radians(a)
            x0 = ex + 47.5 * math.cos(rad)
            y0 = eye_y - 20 + 47.5 * math.sin(rad) * 0.4
            thick_line(x0, y0, x0 + 13 * math.cos(rad), y0 - 13,
                       (60, 38, 20), 5)

    # ---- eyebrows (happy raised tufts) ------------------------------------
    for ex in (cx - 130, cx + 130):
        x0, y0 = ex - 35, eye_y - 95
        x1, y1 = ex + 30, eye_y - 112
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2 - 7
        pts = []
        for k in range(13):
            t = k / 12
            pts.append(((1 - t) ** 2 * x0 + 2 * (1 - t) * t * mx + t ** 2 * x1,
                        (1 - t) ** 2 * y0 + 2 * (1 - t) * t * my + t ** 2 * y1))
        for k in range(len(pts) - 1):
            thick_line(pts[k][0], pts[k][1], pts[k + 1][0], pts[k + 1][1],
                       FUR_LIGHT, 11)

    # ---- blush -------------------------------------------------------------
    soft_ellipse(cx - 188, 620, 47, 30, BLUSH, 100, steps=10)
    soft_ellipse(cx + 188, 620, 47, 30, BLUSH, 100, steps=10)

    # ---- nose ---------------------------------------------------------------
    nose_y = 575
    polygon([(cx - 48, nose_y - 15), (cx + 48, nose_y - 15),
             (cx + 35, nose_y + 27), (cx, nose_y + 47),
             (cx - 35, nose_y + 27)], NOSE)
    soft_ellipse(cx - 12, nose_y - 1, 12, 8, (255, 255, 255), 120, steps=6)

    # ---- mouth: one wide gentle smile, then tongue ------------------------
    arc(cx - 55, nose_y + 62, 55, 47, 0, 180, (90, 50, 25), 8)
    arc(cx + 55, nose_y + 62, 55, 47, 0, 180, (90, 50, 25), 8)
    # open happy mouth + tongue sticking out (ends above the bandana)
    rounded_rect(cx - 55, nose_y + 65, cx + 55, nose_y + 145, 45,
                 (122, 52, 44))
    rounded_rect(cx - 39, nose_y + 75, cx + 39, nose_y + 150, 35, TONGUE)
    thick_line(cx, nose_y + 95, cx, nose_y + 142, TONGUE_DARK, 5)

    # ---- whisker dots ---------------------------------------------------------
    for wx, wy in [(cx - 165, 645), (cx - 180, 680),
                   (cx + 165, 645), (cx + 180, 680)]:
        disc(wx, wy, 3.5, (120, 80, 40))

    # ---- red bandana (sits below the tongue) -------------------------------
    polygon([(cx - 165, 789), (cx + 165, 789), (cx, 914)], BANDANA)
    thick_line(cx - 165, 789, cx + 165, 789, BANDANA_DARK, 5)
    thick_line(cx + 165, 789, cx, 914, BANDANA_DARK, 5)
    thick_line(cx, 914, cx - 165, 789, BANDANA_DARK, 5)
    ellipse(cx, 793, 24, 22, BANDANA_DARK)
    for px, py in [(cx - 90, 824), (cx + 30, 849),
                   (cx - 20, 874), (cx + 95, 814)]:
        disc(px, py, 8, (255, 255, 255), 235)

    # ---- little pink bow on the right ear ------------------------------------
    bx, by = cx + 280, 380
    polygon([(bx - 55, by - 35), (bx - 55, by + 35), (bx - 9, by)],
            (244, 130, 150))
    polygon([(bx + 55, by - 35), (bx + 55, by + 35), (bx + 9, by)],
            (244, 130, 150))
    disc(bx, by, 17, (226, 96, 120))

    # ---- gentle vignette ----------------------------------------------------------
    vignette((120, 70, 30), 60)

    # ---- finish --------------------------------------------------------------------
    n = write_png(OUT)
    print("wrote", OUT, (W, H), n, "bytes in %.1fs" % (time.time() - t0))


if __name__ == "__main__":
    main()
