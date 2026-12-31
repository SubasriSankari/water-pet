"""
generate_pet_gif.py — builds pirate_walker.gif  (smooth cartoon version)
An original chibi straw-hat pirate walking with a blue water bottle.
Drawn with anti-aliased vector shapes at 4x resolution, downsampled
with Lanczos, 8-frame walk cycle -> fluid, modern-looking animation.

Run:  py generate_pet_gif.py
"""

import math
from pathlib import Path
from PIL import Image, ImageDraw

# ── Render setup ──────────────────────────────────────────────
SS = 4                      # supersampling factor (anti-aliasing)
FW, FH = 230, 270           # final frame size in px
W, H = FW * SS, FH * SS     # drawing canvas

N_FRAMES = 8
DURATION = 70               # ms per frame (~14 fps, fluid)

# ── Palette ───────────────────────────────────────────────────
SKIN    = (255, 214, 170, 255)
SKIN_SH = (235, 185, 140, 255)
HAT     = (244, 210, 102, 255)
HAT_SH  = (214, 178, 70, 255)
BAND    = (198, 44, 44, 255)
VEST    = (222, 55, 55, 255)
VEST_SH = (186, 38, 38, 255)
CHEST   = (255, 228, 190, 255)
SHORTS  = (52, 96, 176, 255)
SHORT_SH= (40, 76, 142, 255)
SANDAL  = (130, 88, 50, 255)
EYE     = (35, 30, 30, 255)
MOUTH   = (150, 55, 48, 255)
BOTTLE  = (86, 170, 240, 255)
BOTT_SH = (56, 130, 200, 255)
SHINE   = (190, 228, 255, 255)
CAP     = (240, 242, 246, 255)
OUT     = (70, 45, 30, 255)          # soft outline color
OW      = 3 * SS                      # outline width


def c(x): return x * SS   # convenience: final px -> canvas px


def capsule(d, x1, y1, x2, y2, r, fill, outline=None):
    """Thick rounded line = limb."""
    if outline:
        d.line([x1, y1, x2, y2], fill=outline, width=2 * r + 2 * OW)
        for px_, py_ in ((x1, y1), (x2, y2)):
            d.ellipse([px_ - r - OW, py_ - r - OW, px_ + r + OW, py_ + r + OW], fill=outline)
    d.line([x1, y1, x2, y2], fill=fill, width=2 * r)
    for px_, py_ in ((x1, y1), (x2, y2)):
        d.ellipse([px_ - r, py_ - r, px_ + r, py_ + r], fill=fill)


def ell(d, box, fill, outline=None):
    if outline:
        d.ellipse([box[0] - OW, box[1] - OW, box[2] + OW, box[3] + OW], fill=outline)
    d.ellipse(box, fill=fill)


def rrect(d, box, rad, fill, outline=None):
    if outline:
        d.rounded_rectangle([box[0] - OW, box[1] - OW, box[2] + OW, box[3] + OW],
                            radius=rad + OW, fill=outline)
    d.rounded_rectangle(box, radius=rad, fill=fill)


def draw_frame(i: int) -> Image.Image:
    t = 2 * math.pi * i / N_FRAMES          # walk phase
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Gait math (facing right)
    leg_sw  = math.sin(t)                    # -1..1 front/back leg swing
    bob     = c(int(3 * abs(math.cos(t))))   # body bounce
    arm_sw  = -leg_sw                        # back arm opposes legs

    cx = c(100)                              # body center x
    hip_y   = c(176) + bob
    ground  = c(252)

    # ── BACK leg (far side, darker) ──
    fx = cx + c(int(26 * -leg_sw))
    capsule(d, cx - c(8), hip_y, fx - c(4), ground - c(10), c(9), SKIN_SH, OUT)
    ell(d, [fx - c(16), ground - c(14), fx + c(12), ground], SANDAL, OUT)

    # ── BACK arm (far side) ──
    sx, sy = cx - c(20), c(126) + bob
    hxx = sx + c(int(20 * arm_sw)) - c(6)
    capsule(d, sx, sy, hxx, sy + c(34), c(8), SKIN_SH, OUT)

    # ── Shorts + torso ──
    rrect(d, [cx - c(34), c(150) + bob, cx + c(34), c(186) + bob], c(14), SHORTS, OUT)
    d.rectangle([cx - c(2), c(156) + bob, cx + c(2), c(184) + bob], fill=SHORT_SH)
    rrect(d, [cx - c(34), c(108) + bob, cx + c(34), c(162) + bob], c(16), VEST, OUT)
    rrect(d, [cx - c(9), c(112) + bob, cx + c(9), c(158) + bob], c(8), CHEST)   # open vest
    d.rectangle([cx - c(34), c(108) + bob, cx - c(24), c(158) + bob], fill=VEST_SH)

    # ── FRONT leg ──
    fx = cx + c(int(26 * leg_sw))
    capsule(d, cx + c(8), hip_y, fx + c(6), ground - c(10), c(10), SKIN, OUT)
    ell(d, [fx - c(6), ground - c(14), fx + c(24), ground], SANDAL, OUT)

    # ── Head ──
    hy = c(62) + bob
    ell(d, [cx - c(36), hy - c(34), cx + c(36), hy + c(34)], SKIN, OUT)
    # ears hidden; cheeks blush
    ell(d, [cx - c(26), hy + c(10), cx - c(14), hy + c(18)], (255, 170, 150, 160))
    # eyes (looking forward/right) + glints
    for ex in (cx + c(2), cx + c(24)):
        ell(d, [ex - c(5), hy - c(2), ex + c(5), hy + c(10)], EYE)
        ell(d, [ex - c(2), hy, ex + c(2), hy + c(4)], (255, 255, 255, 230))
    # happy open smile
    d.arc([cx + c(2), hy + c(8), cx + c(26), hy + c(24)], 20, 160, fill=MOUTH, width=c(3))

    # ── Straw hat ──
    bob_h = bob
    ell(d, [cx - c(56), hy - c(40), cx + c(56), hy - c(18)], HAT, OUT)          # brim
    ell(d, [cx - c(52), hy - c(38), cx + c(52), hy - c(24)], HAT_SH)            # brim shade
    ell(d, [cx - c(34), hy - c(62), cx + c(34), hy - c(22)], HAT, OUT)          # dome
    d.rectangle([cx - c(33), hy - c(36), cx + c(33), hy - c(28)], fill=BAND)    # red band

    # ── FRONT arm holding the bottle (steady, bent) ──
    sx, sy = cx + c(22), c(122) + bob
    ex_, ey_ = cx + c(44), c(146) + bob      # elbow
    hx_, hy_ = cx + c(62), c(128) + bob      # hand raised forward
    capsule(d, sx, sy, ex_, ey_, c(9), SKIN, OUT)
    capsule(d, ex_, ey_, hx_, hy_, c(9), SKIN, OUT)

    # ── Water bottle in hand ──
    bx, by = hx_ + c(2), hy_ - c(34)
    rrect(d, [bx - c(12), by, bx + c(12), by + c(52)], c(9), BOTTLE, OUT)
    d.rounded_rectangle([bx - c(12), by + c(34), bx + c(12), by + c(52)],
                        radius=c(9), fill=BOTT_SH)
    rrect(d, [bx - c(8), by + c(6), bx - c(3), by + c(30)], c(3), SHINE)        # gloss
    rrect(d, [bx - c(7), by - c(12), bx + c(7), by + c(2)], c(4), CAP, OUT)     # cap
    # hand wraps bottle
    ell(d, [hx_ - c(10), hy_ - c(9), hx_ + c(10), hy_ + c(9)], SKIN, OUT)

    # Downsample -> anti-aliased final frame
    return img.resize((FW, FH), Image.LANCZOS)


def main():
    out = Path(__file__).parent
    frames = [draw_frame(i) for i in range(N_FRAMES)]
    frames[0].save(out / "preview_frame.png")

    # GIF transparency is 1-bit: threshold alpha to avoid dark fringing.
    q_frames = []
    for f in frames:
        alpha = f.getchannel("A").point(lambda a: 255 if a >= 128 else 0)
        f.putalpha(alpha)
        q = f.quantize(colors=255, method=Image.FASTOCTREE, dither=Image.Dither.NONE)
        q_frames.append(q)

    q_frames[0].save(
        out / "pirate_walker.gif",
        save_all=True,
        append_images=q_frames[1:],
        duration=DURATION,
        loop=0,
        disposal=2,
        transparency=q_frames[0].info.get("transparency", 0),
    )
    print("wrote", out / "pirate_walker.gif")


if __name__ == "__main__":
    main()
