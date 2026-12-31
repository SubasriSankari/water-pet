"""
generate_splash_gif.py — builds splash.gif: a transparent water-splash
scatter effect (expanding ripple ring + droplets flying outward) played
once where the pet is clicked.

Run:  py generate_splash_gif.py
"""

import math
import random
from pathlib import Path
from PIL import Image, ImageDraw

SS = 3                    # supersampling for smooth edges
FW, FH = 180, 140         # final frame size
W, H = FW * SS, FH * SS
N_FRAMES = 9
DURATION = 45             # ms per frame -> ~0.4 s total

BLUE = (86, 170, 240)
DEEP = (40, 120, 200)
LIGHT = (170, 220, 255)

# Pre-computed droplet trajectories (angle, speed, size) — deterministic.
rng = random.Random(42)
DROPS = [(rng.uniform(math.radians(200), math.radians(340)),   # fly upward
          rng.uniform(0.55, 1.0),
          rng.uniform(3.5, 7.0)) for _ in range(14)]


def frame(i: int) -> Image.Image:
    t = i / (N_FRAMES - 1)                  # 0..1
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx, cy = W / 2, H * 0.82                # splash origin near the bottom
    fade = int(255 * (1 - t) ** 1.2)        # global fade-out

    # Expanding ripple rings (ellipses, squashed like water surface)
    for k, lag in enumerate((0.0, 0.25)):
        p = max(0.0, t - lag)
        if p <= 0:
            continue
        rx = (18 + 70 * p) * SS
        ry = rx * 0.32
        alpha = int(fade * (0.8 - 0.4 * k))
        if alpha > 0:
            d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry],
                      outline=(*BLUE, alpha), width=max(1, int((3 - 2 * p) * SS)))

    # Droplets scattering outward with gravity
    for ang, speed, size in DROPS:
        dist = speed * 85 * t * SS
        x = cx + math.cos(ang) * dist
        y = cy + math.sin(ang) * dist * 0.9 + 70 * SS * (t ** 2) * 0.9  # gravity
        r = size * SS * (1 - 0.45 * t)
        a = int(fade * 0.95)
        if a > 0 and r > 0:
            d.ellipse([x - r, y - r, x + r, y + r], fill=(*BLUE, a))
            hr = r * 0.4                     # highlight
            d.ellipse([x - hr - r * 0.25, y - hr - r * 0.25,
                       x + hr - r * 0.25, y + hr - r * 0.25],
                      fill=(*LIGHT, a))

    # Central crown burst in the first frames
    if t < 0.45:
        p = t / 0.45
        for j in range(6):
            ang = math.radians(220 + j * 20)
            x2 = cx + math.cos(ang) * 26 * SS * p
            y2 = cy + math.sin(ang) * 30 * SS * p
            wdt = max(1, int((4 - 3 * p) * SS))
            d.line([cx, cy, x2, y2], fill=(*DEEP, int(fade * 0.9)), width=wdt)

    return img.resize((FW, FH), Image.LANCZOS)


def main():
    out = Path(__file__).parent
    frames = [frame(i) for i in range(N_FRAMES)]
    q = []
    for f in frames:
        a = f.getchannel("A").point(lambda v: 255 if v >= 110 else 0)
        f.putalpha(a)
        q.append(f.quantize(colors=255, method=Image.FASTOCTREE,
                            dither=Image.Dither.NONE))
    q[0].save(out / "splash.gif", save_all=True, append_images=q[1:],
              duration=DURATION, loop=1,          # play once
              disposal=2, transparency=q[0].info.get("transparency", 0))
    frames[2].save(out / "splash_preview.png")
    print("wrote", out / "splash.gif")


if __name__ == "__main__":
    main()
