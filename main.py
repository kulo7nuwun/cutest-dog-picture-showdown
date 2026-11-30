#!/usr/bin/env python3
"""Cutest Dog Picture Showdown — a cute golden-retriever puppy portrait,
drawn from scratch with Pillow (shapes, gradients, shading only).

Writes /output/entry.png (1024x1024, PNG, <= 1 MiB).
Drawn at 2x and downscaled for smooth edges.
"""

import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter

S = 2                      # supersample factor
W = H = 1024 * S           # working canvas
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


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def vgrad(size, top, bottom):
    """Vertical gradient image."""
    w, h = size
    img = Image.new("RGB", (1, h))
    px = img.load()
    for y in range(h):
        px[0, y] = lerp(top, bottom, y / max(1, h - 1))
    return img.resize((w, h))


def radial_glow(size, center, radius, color, alpha=110):
    """Soft radial glow on its own layer."""
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    steps = 48
    for i in range(steps, 0, -1):
        r = radius * i / steps
        a = int(alpha * (1 - i / steps) ** 1.6)
        d.ellipse([center[0] - r, center[1] - r,
                   center[0] + r, center[1] + r],
                  fill=color + (a,))
    return layer.filter(ImageFilter.GaussianBlur(radius * 0.12))


def soft_ellipse(img, box, color, blur):
    """Draw an ellipse on a temp layer, blur it, paste back."""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse(box, fill=color + (255,))
    layer = layer.filter(ImageFilter.GaussianBlur(blur))
    img.alpha_composite(layer)


def bokeh(img, rng):
    """Soft out-of-focus circles in the background."""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    palette = [(255, 255, 255), (255, 214, 140),
               (255, 170, 170), (255, 240, 200)]
    for _ in range(26):
        x = rng.randint(60, W - 60)
        y = rng.randint(60, H - 60)
        r = rng.randint(28, 110)
        c = rng.choice(palette)
        a = rng.randint(14, 42)
        d.ellipse([x - r, y - r, x + r, y + r], fill=c + (a,))
    layer = layer.filter(ImageFilter.GaussianBlur(18))
    img.alpha_composite(layer)


def fur_strand(d, x0, y0, x1, y1, color, width):
    """One slightly curved fur stroke (quadratic bezier, sampled)."""
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2 - 14
    pts = []
    for t_i in range(13):
        t = t_i / 12
        x = (1 - t) ** 2 * x0 + 2 * (1 - t) * t * mx + t ** 2 * x1
        y = (1 - t) ** 2 * y0 + 2 * (1 - t) * t * my + t ** 2 * y1
        pts.append((x, y))
    d.line(pts, fill=color, width=width, joint="curve")


def main():
    rng = random.Random(7)
    img = vgrad((W, H), CREAM_BG_TOP, CREAM_BG_BOT).convert("RGBA")
    img.alpha_composite(radial_glow((W, H), (W // 2, H // 2 - 120),
                                    900, GLOW, alpha=130))
    bokeh(img, rng)
    d = ImageDraw.Draw(img)

    cx = W // 2

    # ---- soft ground shadow -------------------------------------------
    soft_ellipse(img, [cx - 620, H - 330, cx + 620, H - 60],
                 (120, 70, 30), 60)

    # ---- chest / shoulders ---------------------------------------------
    d.rounded_rectangle([cx - 560, H - 700, cx + 560, H + 200],
                        radius=420, fill=FUR)
    # chest lighter patch
    d.ellipse([cx - 330, H - 640, cx + 330, H + 120], fill=FUR_LIGHT)

    # ---- floppy ears (behind head, sticking out clearly) ---------------
    # left ear
    d.ellipse([cx - 830, 640, cx - 180, 1560], fill=FUR_DEEP)
    d.ellipse([cx - 770, 720, cx - 300, 1480], fill=FUR_DARK)
    d.ellipse([cx - 700, 800, cx - 380, 1400], fill=(214, 152, 72))
    # right ear
    d.ellipse([cx + 180, 640, cx + 830, 1560], fill=FUR_DEEP)
    d.ellipse([cx + 300, 720, cx + 770, 1480], fill=FUR_DARK)
    d.ellipse([cx + 380, 800, cx + 700, 1400], fill=(214, 152, 72))

    # ---- head ------------------------------------------------------------
    d.ellipse([cx - 560, 480, cx + 560, 1560], fill=FUR)
    # forehead highlight
    soft_ellipse(img, [cx - 330, 540, cx + 330, 900], FUR_LIGHT, 90)
    d = ImageDraw.Draw(img)

    # ---- forehead tuft: a small three-spike crown of fur -----------------
    d.polygon([(cx - 95, 585), (cx - 55, 455), (cx - 18, 560),
               (cx + 18, 445), (cx + 55, 560), (cx + 95, 470),
               (cx + 60, 600), (cx - 60, 600)], fill=FUR_LIGHT)
    d.line([(cx - 55, 455), (cx - 18, 560), (cx + 18, 445),
            (cx + 55, 560)], fill=FUR_DEEP, width=8, joint="curve")

    # ---- muzzle -----------------------------------------------------------
    d.ellipse([cx - 300, 1080, cx + 300, 1520], fill=FUR_LIGHT)
    d.ellipse([cx - 240, 1120, cx + 240, 1460], fill=(252, 222, 168))

    # ---- eyes --------------------------------------------------------------
    eye_y = 980
    for ex in (cx - 260, cx + 260):
        # eye white glow / socket shading
        soft_ellipse(img, [ex - 150, eye_y - 150, ex + 150, eye_y + 150],
                     (250, 215, 150), 40)
        d = ImageDraw.Draw(img)
        # big round eye
        d.ellipse([ex - 105, eye_y - 105, ex + 105, eye_y + 105],
                  fill=EYE)
        # upper lid arc (makes the eye look soft, not flat)
        d.arc([ex - 105, eye_y - 105, ex + 105, eye_y + 105],
              start=200, end=340, fill=(30, 18, 10), width=14)
        # catchlights: one big, one small
        d.ellipse([ex - 62, eye_y - 68, ex + 6, eye_y + 0], fill=(255, 255, 255))
        d.ellipse([ex + 28, eye_y + 30, ex + 62, eye_y + 64],
                  fill=(255, 255, 255, 220))
        # tiny eyelashes
        for k, a in enumerate((-38, -18, 2)):
            rad = math.radians(a)
            x0 = ex + 95 * math.cos(rad)
            y0 = eye_y - 40 + 95 * math.sin(rad) * 0.4
            d.line([x0, y0, x0 + 26 * math.cos(rad),
                    y0 - 26], fill=(60, 38, 20), width=10)

    # ---- eyebrows (happy raised tufts) ------------------------------------
    for ex in (cx - 260, cx + 260):
        fur_strand(d, ex - 70, eye_y - 190, ex + 60, eye_y - 225,
                   FUR_LIGHT, 22)

    # ---- blush -------------------------------------------------------------
    soft_ellipse(img, [cx - 470, 1180, cx - 280, 1300], BLUSH, 46)
    soft_ellipse(img, [cx + 280, 1180, cx + 470, 1300], BLUSH, 46)
    d = ImageDraw.Draw(img)

    # ---- nose ---------------------------------------------------------------
    nose_y = 1150
    d.polygon([(cx - 95, nose_y - 30), (cx + 95, nose_y - 30),
               (cx + 70, nose_y + 55), (cx, nose_y + 95),
               (cx - 70, nose_y + 55)], fill=NOSE)
    soft_ellipse(img, [cx - 48, nose_y - 18, cx + 2, nose_y + 14],
                 (255, 255, 255), 12)
    d = ImageDraw.Draw(img)

    # ---- mouth: one wide gentle smile, then tongue ------------------------
    d.arc([cx - 220, nose_y + 30, cx, nose_y + 220],
          start=0, end=180, fill=(90, 50, 25), width=16)
    d.arc([cx, nose_y + 30, cx + 220, nose_y + 220],
          start=0, end=180, fill=(90, 50, 25), width=16)
    # open happy mouth + tongue sticking out (ends above the bandana)
    d.rounded_rectangle([cx - 110, nose_y + 130, cx + 110, nose_y + 290],
                        radius=90, fill=(122, 52, 44))
    d.rounded_rectangle([cx - 78, nose_y + 150, cx + 78, nose_y + 300],
                        radius=70, fill=TONGUE)
    d.line([cx, nose_y + 190, cx, nose_y + 285], fill=TONGUE_DARK, width=10)

    # ---- whisker dots ---------------------------------------------------------
    for wx, wy in [(cx - 330, 1290), (cx - 360, 1360),
                   (cx + 330, 1290), (cx + 360, 1360)]:
        d.ellipse([wx - 7, wy - 7, wx + 7, wy + 7], fill=(120, 80, 40))

    # ---- red bandana (sits below the tongue) -------------------------------
    d.polygon([(cx - 330, H - 470), (cx + 330, H - 470),
               (cx, H - 220)], fill=BANDANA)
    d.polygon([(cx - 330, H - 470), (cx + 330, H - 470),
               (cx, H - 220)], outline=BANDANA_DARK, width=10)
    # knot
    d.ellipse([cx - 48, H - 505, cx + 48, H - 415], fill=BANDANA_DARK)
    # polka dots
    for px, py in [(cx - 180, H - 400), (cx + 60, H - 350),
                   (cx - 40, H - 300), (cx + 190, H - 420)]:
        d.ellipse([px - 16, py - 16, px + 16, py + 16],
                  fill=(255, 255, 255, 235))

    # ---- little pink bow on the right ear ------------------------------------
    bx, by = cx + 560, 760
    d.polygon([(bx - 110, by - 70), (bx - 110, by + 70), (bx - 18, by)],
              fill=(244, 130, 150))
    d.polygon([(bx + 110, by - 70), (bx + 110, by + 70), (bx + 18, by)],
              fill=(244, 130, 150))
    d.ellipse([bx - 34, by - 34, bx + 34, by + 34], fill=(226, 96, 120))

    # ---- gentle vignette ----------------------------------------------------------
    vig = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vig)
    vd.ellipse([-W * 0.25, -H * 0.25, W * 1.25, H * 1.25],
               outline=(120, 70, 30, 60), width=260)
    vig = vig.filter(ImageFilter.GaussianBlur(120))
    img.alpha_composite(vig)

    # ---- finish --------------------------------------------------------------------
    out = img.convert("RGB").resize((1024, 1024), Image.LANCZOS)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    out.save(OUT, format="PNG", optimize=True)
    print("wrote", OUT, out.size,
          os.path.getsize(OUT), "bytes")


if __name__ == "__main__":
    main()
