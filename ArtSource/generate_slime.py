"""Renders every slime sprite strip from one parametric rig.

Run:  python3 ArtSource/generate_slime.py
All frames share the same cell size and pivot, so they swap in-engine without jitter.
"""
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
STRIPS = ROOT / "Deliverables" / "Sprites"
PREVIEWS = ROOT / "Deliverables" / "Previews"
UNITY_ART = ROOT / "UnityProject" / "Assets" / "Art" / "Slime"

CELL = 256          # final frame size in px
SS = 4              # supersampling factor
BASELINE = 20       # px from cell bottom to the ground contact line (the pivot)
BODY_W = 168.0      # rest width
BODY_H = 118.0      # rest height
PPU = 128           # Unity pixels per unit

# Palette: same near-black family as the reference, lifted toward indigo for readability.
BODY_LOW = (11, 9, 14)
BODY_HIGH = (31, 26, 44)
OUTLINE = (70, 62, 108)
RIM = (128, 142, 214)
BOUNCE = (74, 62, 132)
GLOSS = (196, 206, 255)
EYE = (255, 255, 255)

N = CELL * SS


def to_px(x, y):
    """Body space (x from centre, y up from ground, in final px) -> supersampled canvas."""
    return ((CELL / 2 + x) * SS, (CELL - BASELINE - y) * SS)


class Pose:
    def __init__(self, sx=1.0, sy=1.0, lean=0.0, wobble=0.0, phase=0.0, eyes="normal",
                 lift=0.0, melt=0.0, drops=(), bubble_t=0.0, flash=0.0, dx=0.0):
        self.__dict__.update(locals())
        del self.__dict__["self"]

    @property
    def w(self):
        return BODY_W * self.sx

    @property
    def h(self):
        return BODY_H * self.sy

    def point(self, nx, ny):
        """Normalised body coords (nx: -0.5..0.5, ny: 0..1) -> px, following lean."""
        x = nx * self.w + self.lean * self.w * max(ny, 0) ** 1.6 + self.dx
        return (x, ny * self.h + self.lift)


def outline_points(p, steps=240):
    """Gooey dome: widest low down, soft flat base, crown slightly left of centre."""
    pts = []
    centre = 0.32
    for i in range(steps):
        t = 2 * math.pi * i / steps
        c, s = math.cos(t), math.sin(t)
        top = s >= 0
        n = 2.15 - 0.35 * p.melt if top else 3.0
        nx = 0.5 * math.copysign(abs(c) ** (2 / n), c)
        ry = (1 - centre) if top else centre
        ny = centre + ry * math.copysign(abs(s) ** (2 / n), s)
        if top:
            nx -= 0.055 * s ** 2                       # asymmetric crown, as in the original
            k = 1 + p.wobble * math.sin(3 * t + p.phase) * s
            nx *= k
            ny = centre + (ny - centre) * k
        pts.append(to_px(*p.point(nx, ny)))
    return pts


def layer(colour, alpha):
    img = Image.new("RGBA", (N, N), colour + (0,))
    img.putalpha(alpha)
    return img


def blur(mask, r):
    return mask.filter(ImageFilter.GaussianBlur(r * SS))


def scaled(mask, k):
    return mask.point(lambda v: int(v * k))


def soft_ellipse(cx, cy, rx, ry, angle=0.0, blur_px=0.0, opacity=1.0):
    m = Image.new("L", (N, N), 0)
    ca, sa = math.cos(angle), math.sin(angle)
    pts = []
    for i in range(48):
        t = 2 * math.pi * i / 48
        ex, ey = rx * math.cos(t), ry * math.sin(t)
        pts.append(to_px(cx + ex * ca - ey * sa, cy + ex * sa + ey * ca))
    ImageDraw.Draw(m).polygon(pts, fill=int(255 * opacity))
    return blur(m, blur_px) if blur_px else m


# ---------------------------------------------------------------- eyes
# Traced from the reference (units of body width, origin = bottom centre).
# First two points are the slanted "brow" edge that gives the glare.
LEFT_EYE = [(0.135, 0.268), (0.300, 0.190), (0.268, 0.163), (0.222, 0.158), (0.178, 0.178), (0.147, 0.220)]
RIGHT_EYE = [(0.463, 0.266), (0.386, 0.188), (0.392, 0.170), (0.425, 0.168), (0.450, 0.188), (0.463, 0.225)]
EYE_PIVOT = (0.300, 0.212)     # midpoint of the pair
EYE_SCALE = 1.20               # uniform, so shape and spacing ratio are unchanged
EYE_SHIFT = -0.050             # keeps the enlarged pair inside the silhouette
REF_ASPECT = BODY_H / BODY_W


def smooth(points, sub=8):
    """Catmull-Rom through the points, keeping the two brow ends sharp."""
    out = [points[0]]
    chain = points[1:] + [points[0]]
    ext = [chain[0]] + chain + [chain[-1]]
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        for j in range(sub):
            t = j / sub
            out.append(tuple(
                0.5 * (2 * p1[k] + (p2[k] - p0[k]) * t + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t * t
                       + (3 * p1[k] - p0[k] - 3 * p2[k] + p3[k]) * t ** 3) for k in (0, 1)))
    out.append(points[0])
    return out


def draw_eyes(p):
    mask = Image.new("L", (N, N), 0)
    d = ImageDraw.Draw(mask)
    size = BODY_W * math.sqrt(p.sx * min(p.sy, 1.25)) * EYE_SCALE
    anchor = p.point(EYE_PIVOT[0] + EYE_SHIFT, EYE_PIVOT[1] / REF_ASPECT)

    def place(x, y):
        return to_px(anchor[0] + (x - EYE_PIVOT[0]) * size, anchor[1] + (y - EYE_PIVOT[1]) * size)

    for idx, eye in enumerate((LEFT_EYE, RIGHT_EYE)):
        a, b = eye[0], eye[1]
        cx = sum(q[0] for q in eye) / len(eye)
        cy = sum(q[1] for q in eye) / len(eye)

        def brow_y(x, a=a, b=b):
            return a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0])

        if p.eyes in ("hurt", "dead"):
            hw = 0.055 if idx == 0 else 0.032
            hh = 0.042
            width = int((0.022 if idx == 0 else 0.018) * size * SS)
            if p.eyes == "hurt":      # > <  squeeze
                sgn = 1 if idx == 0 else -1
                line = [(cx - sgn * hw, cy + hh), (cx + sgn * hw * .7, cy), (cx - sgn * hw, cy - hh * .55)]
            else:                     # shut, still slanted
                line = [(a[0], cy + (.016 if idx == 0 else .016)), (b[0], cy - .022)]
            pts = [place(*q) for q in line]
            d.line(pts, fill=255, width=width, joint="curve")
            for q in (pts[0], pts[-1]):
                d.ellipse([q[0] - width / 2, q[1] - width / 2, q[0] + width / 2, q[1] + width / 2], fill=255)
            continue

        openness = {"normal": 1.0, "blink": 0.14, "half": 0.55, "narrow": 0.65, "wide": 1.45,
                    "happy": 1.0}[p.eyes]
        pts = []
        for x, y in smooth(eye):
            by = brow_y(x)
            y = by + (y - by) * openness
            if p.eyes == "wide":
                y += 0.008
            pts.append(place(x, y))
        d.polygon(pts, fill=255)
    return mask


# ---------------------------------------------------------------- frame
def render(p):
    frame = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    mask = Image.new("L", (N, N), 0)
    ImageDraw.Draw(mask).polygon(outline_points(p), fill=255)

    # body gradient
    y_top = to_px(0, p.h + p.lift)[1]
    y_bot = to_px(0, p.lift)[1]
    t = np.clip((y_bot - np.arange(N)) / max(y_bot - y_top, 1), 0, 1) ** 1.3
    grad = np.array(BODY_LOW) + (np.array(BODY_HIGH) - np.array(BODY_LOW)) * t[:, None]
    body = Image.fromarray(np.repeat(grad[:, None, :], N, axis=1).astype(np.uint8)).convert("RGBA")
    body.putalpha(mask)
    frame.alpha_composite(body)

    def inside(colour, m):
        frame.alpha_composite(layer(colour, ImageChops.multiply(m, mask)))

    # key rim (upper left) and violet bounce light (lower right)
    def crescent(dx, dy, soft):
        moved = ImageChops.offset(mask, int(dx * SS), int(dy * SS))
        return blur(ImageChops.subtract(mask, moved), soft)

    inside(RIM, scaled(crescent(5, 8, 2.0), 0.85))
    inside(BOUNCE, scaled(crescent(-7, -6, 3.5), 0.75))

    # gloss + glint
    k = 1 - 0.7 * p.melt
    gx, gy = p.point(-0.225, 0.730)
    inside(GLOSS, soft_ellipse(gx, gy, 0.105 * p.w, 0.062 * p.h, 0.55, 1.1, 0.50 * k))
    gx, gy = p.point(-0.335, 0.555)
    inside(GLOSS, soft_ellipse(gx, gy, 0.022 * p.w, 0.030 * p.h, 0.3, 0.5, 0.62 * k))

    # inner bubbles drift upward and loop
    for base_x, base_y, r, off in ((-0.24, 0.20, 6.0, 0.0), (-0.11, 0.12, 3.8, 0.45), (-0.31, 0.30, 3.0, 0.75)):
        u = (p.bubble_t + off) % 1.0
        bx, by = p.point(base_x + 0.012 * math.sin(u * 6.283), base_y + 0.16 * u)
        a = math.sin(math.pi * u) * (1 - p.melt)
        ring = ImageChops.subtract(soft_ellipse(bx, by, r, r, 0, 0, 0.55 * a),
                                   soft_ellipse(bx + 0.7, by - 0.9, r * .78, r * .78, 0, 0, a))
        inside(RIM, ring)
        inside(GLOSS, soft_ellipse(bx - r * .35, by + r * .35, r * .22, r * .22, 0, 0, 0.6 * a))

    # thin indigo outline so the near-black body survives on black tiles
    eroded = mask.filter(ImageFilter.MinFilter(int(2.4 * SS) * 2 + 1))
    inside(OUTLINE, ImageChops.subtract(mask, eroded))

    eyes = draw_eyes(p)
    eyes = ImageChops.multiply(eyes, mask)
    frame.alpha_composite(layer((150, 160, 255), scaled(blur(eyes, 3.0), 0.45)))
    frame.alpha_composite(layer(EYE, eyes))

    # detached goo droplets: (x, y, radius)
    for x, y, r in p.drops:
        frame.alpha_composite(layer(OUTLINE, soft_ellipse(x, y, r, r)))
        frame.alpha_composite(layer(BODY_HIGH, soft_ellipse(x, y, r - 1.8, r - 1.8)))
        frame.alpha_composite(layer(RIM, soft_ellipse(x - r * .3, y + r * .3, r * .28, r * .28)))

    if p.flash:
        a = frame.getchannel("A")
        frame.alpha_composite(layer((255, 255, 255), scaled(a, p.flash)))
    return finish(frame)


def finish(frame):
    """Premultiplied downsample + colour bleed into empty pixels (no fringes when filtered)."""
    small = frame.convert("RGBa").resize((CELL, CELL), Image.BOX).convert("RGBA")
    arr = np.array(small)
    arr[arr[..., 3] == 0, :3] = OUTLINE
    return Image.fromarray(arr)


# ---------------------------------------------------------------- animations
def squash(s):
    """Volume-preserving pair: s is the vertical scale."""
    return {"sy": s, "sx": s ** -0.65}


def anim_idle():
    frames = []
    for i in range(12):
        u = i / 12
        eyes = {8: "half", 9: "blink", 10: "half"}.get(i, "normal")
        frames.append(Pose(**squash(1 + 0.045 * math.sin(2 * math.pi * u)),
                           wobble=0.008, phase=2 * math.pi * u, bubble_t=u, eyes=eyes))
    return frames


def anim_move():
    keys = [(0.80, -0.02, 0), (0.90, 0.04, 0), (1.14, 0.11, 4), (1.10, 0.09, 12),
            (1.02, 0.05, 14), (1.05, 0.00, 7), (0.84, -0.05, 0), (0.76, -0.03, 0)]
    return [Pose(**squash(s), lean=lean, lift=lift, wobble=0.014, phase=i * 0.8, bubble_t=i / 8)
            for i, (s, lean, lift) in enumerate(keys)]


def anim_jump_start():
    return [Pose(**squash(s), eyes=e, bubble_t=i * .1)
            for i, (s, e) in enumerate([(0.84, "normal"), (0.68, "narrow"), (0.60, "narrow")])]


def anim_rise():
    return [Pose(**squash(s), wobble=0.012, phase=i * 2.1, eyes="wide", bubble_t=i / 3,
                 drops=[(-26 + 3 * i, 6 - 2 * i, 6.5 - i)])
            for i, s in enumerate([1.34, 1.29, 1.32])]


def anim_apex():
    return [Pose(**squash(s), wobble=0.02, phase=i * 1.6, bubble_t=i / 4)
            for i, s in enumerate([1.10, 1.00, 0.96])]


def anim_fall():
    return [Pose(**squash(s), lean=-0.02, wobble=0.026, phase=i * 2.1, eyes="wide", bubble_t=i / 3)
            for i, s in enumerate([1.20, 1.25, 1.22])]


def anim_land():
    seq = [(0.62, "blink"), (0.68, "narrow"), (1.16, "normal"), (0.89, "normal"), (1.05, "normal"), (1.00, "normal")]
    frames = []
    for i, (s, e) in enumerate(seq):
        drops = []
        if i < 3:
            for side in (-1, 1):
                drops.append((side * (108 + 5 * i), 9 + [22, 34, 18][i], [8, 6, 4][i]))
        frames.append(Pose(**squash(s), eyes=e, drops=drops, wobble=0.012, phase=i * 1.9, bubble_t=i / 6))
    return frames


def anim_dash():
    seq = [(1.06, 0.96, -0.06), (1.28, 0.76, 0.10), (1.34, 0.70, 0.13),
           (1.31, 0.72, 0.12), (1.18, 0.82, 0.07), (1.04, 0.97, -0.03)]
    frames = []
    for i, (sx, sy, lean) in enumerate(seq):
        drops = []
        if 1 <= i <= 4:
            tail = -BODY_W * sx / 2
            drops = [(tail - 2 - 3 * i, 24, 7.5 - i), (tail + 12 - 4 * i, 52, 5.5 - i * .7)]
        frames.append(Pose(sx=sx, sy=sy, lean=lean, eyes="narrow", drops=drops, bubble_t=i / 6))
    return frames


def anim_hurt():
    seq = [(0.72, -0.10, 0.85, -6), (0.82, -0.14, 0.0, -9), (1.12, 0.07, 0.35, -5),
           (0.93, -0.04, 0.0, -2), (1.02, 0.0, 0.0, 0)]
    frames = []
    for i, (s, lean, flash, dx) in enumerate(seq):
        drops = [(-70 - 9 * i, 92 - 9 * i * i / 2, 7 - i), (58 + 8 * i, 100 - 8 * i * i / 2, 6 - i)] if i < 4 else []
        frames.append(Pose(**squash(s), lean=lean, flash=flash, dx=dx, drops=drops,
                           eyes="hurt" if i < 4 else "half", wobble=0.035 * (1 - i / 5), phase=i * 2.4))
    return frames


def anim_death():
    seq = [(1.00, 0.86), (0.94, 1.12), (1.06, 0.82), (1.14, 0.66), (1.22, 0.52),
           (1.29, 0.40), (1.35, 0.30), (1.38, 0.24), (1.40, 0.20), (1.41, 0.18)]
    eyes = ["hurt", "hurt", "hurt", "half", "half", "blink", "dead", "dead", "dead", "dead"]
    frames = []
    for i, ((sx, sy), e) in enumerate(zip(seq, eyes)):
        drops = []
        if 1 <= i <= 6:
            for side, reach, height in ((-1, 74, 92), (1, 68, 78), (-1, 40, 112)):
                u = i / 7
                drops.append((side * (reach + 34 * u), max(height * 4 * u * (1 - u), 4) + 6, 7.5 - i * .8))
        frames.append(Pose(sx=sx, sy=sy, eyes=e, drops=drops, melt=i / 9, bubble_t=i / 10,
                           wobble=0.04 * (1 - i / 9), phase=i * 1.5, flash=0.7 if i == 0 else 0.0))
    return frames


# name, builder, fps, loop
ANIMATIONS = [
    ("idle", anim_idle, 10, True),
    ("move", anim_move, 14, True),
    ("jump_start", anim_jump_start, 24, False),
    ("jump_rise", anim_rise, 12, True),
    ("jump_apex", anim_apex, 14, False),
    ("jump_fall", anim_fall, 12, True),
    ("land", anim_land, 18, False),
    ("dash", anim_dash, 20, False),
    ("hurt", anim_hurt, 14, False),
    ("death", anim_death, 12, False),
]


def main():
    for d in (STRIPS, PREVIEWS, UNITY_ART):
        d.mkdir(parents=True, exist_ok=True)
    meta = {"cellWidth": CELL, "cellHeight": CELL, "pixelsPerUnit": PPU,
            "pivotX": 0.5, "pivotY": BASELINE / CELL, "facing": "right", "animations": []}
    for name, build, fps, loop in ANIMATIONS:
        frames = [render(p) for p in build()]
        strip = Image.new("RGBA", (CELL * len(frames), CELL), OUTLINE + (0,))
        for i, f in enumerate(frames):
            assert f.getchannel("A").getbbox(), name
            l, t, r, b = f.getchannel("A").point(lambda v: 255 if v > 24 else 0).getbbox()
            assert l > 0 and t > 0 and r < CELL and b < CELL, f"{name}[{i}] clipped: {(l, t, r, b)}"
            strip.paste(f, (i * CELL, 0))
        fname = f"slime_{name}_{len(frames)}f.png"
        for d in (STRIPS, UNITY_ART):
            for old in d.glob(f"slime_{name}_*f.png"):
                if old.name != fname:
                    old.unlink()
            strip.save(d / fname)
        meta["animations"].append({"name": name, "file": fname, "frames": len(frames), "fps": fps, "loop": loop})

        gif = []
        for f in frames:
            bg = Image.new("RGBA", (CELL, CELL), (57, 76, 119, 255))
            ImageDraw.Draw(bg).rectangle([0, CELL - BASELINE, CELL, CELL], fill=(0, 0, 0, 255))
            bg.alpha_composite(f)
            gif.append(bg.convert("RGB"))
        if not loop:
            gif += [gif[-1]] * 6
        gif[0].save(PREVIEWS / f"{name}.gif", save_all=True, append_images=gif[1:],
                    duration=int(1000 / fps), loop=0)
        print(f"{fname:28s} {len(frames):2d} frames @ {fps} fps")

    for d in (STRIPS, UNITY_ART):
        (d / "slime_strips.json").write_text(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
