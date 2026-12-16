"""Builds Deliverables/Design_Notes.pdf (needs Google Chrome). Run after generate_slime.py."""
import json
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "Deliverables"
BG = (57, 76, 119, 255)
meta = json.loads((OUT / "Sprites" / "slime_strips.json").read_text())


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        ref = Image.open(ROOT / "ArtSource" / "reference.png").convert("RGBA")
        ref.crop((55, 335, 351, 459)).resize((888, 372), Image.LANCZOS).save(tmp / "old.png")
        idle = Image.open(OUT / "Sprites" / meta["animations"][0]["file"]).crop((0, 0, 256, 256))
        new = Image.new("RGBA", (320, 134), BG)
        new.paste((0, 0, 0, 255), (0, 126, 320, 134))
        new.alpha_composite(idle.crop((0, 110, 256, 236)), (32, 0))
        new.resize((888, 372), Image.LANCZOS).save(tmp / "new.png")

        # small-size test: old vs new on blue and on black, body about 64 px and 32 px wide
        small = Image.new("RGBA", (460, 140), BG)
        small.paste((0, 0, 0, 255), (230, 0, 460, 140))
        for x0 in (0, 230):
            for width, x, y in ((64, 30, 40), (32, 140, 55)):
                k = width / 168
                s = idle.resize((round(256 * k), round(256 * k)), Image.LANCZOS)
                small.alpha_composite(s, (x0 + x + width // 2 - s.width // 2, y + 45 - round(236 * k)))
        small.resize((920, 280), Image.NEAREST).save(tmp / "small.png")

        rows = ""
        for a in meta["animations"]:
            strip = Image.open(OUT / "Sprites" / a["file"])
            sheet = Image.new("RGBA", (256 * 12, 180), BG)
            sheet.alpha_composite(strip.crop((0, 70, strip.width, 250)))
            sheet.resize((1200, 70), Image.LANCZOS).save(tmp / f"{a['name']}.png")
            rows += (f"<h3>{a['name']} <small>{a['frames']} frames · {a['fps']} fps · "
                     f"{'loop' if a['loop'] else 'once'} · {INTENT[a['name']]}</small></h3><img src='{a['name']}.png'>")

        changes = "".join(f"<tr><td><b>{c}</b></td><td>{r}</td></tr>" for c, r in CHANGES)
        html = f"""<!doctype html><meta charset="utf-8"><style>
@page{{size:A4;margin:14mm}} body{{font:11pt/1.45 -apple-system,Helvetica,Arial;color:#171522;margin:0}}
h1{{font-size:20pt;margin:0 0 4px}} h2{{font-size:14pt;margin:18px 0 8px;break-after:avoid}}
h3{{font-size:11pt;margin:9px 0 3px;break-after:avoid}} small{{font-weight:400;color:#555}}
img{{width:100%;display:block;break-inside:avoid}} .two{{display:flex;gap:10px}} .two div{{flex:1}}
table{{border-collapse:collapse;width:100%}} td{{border-bottom:1px solid #ddd;padding:5px 8px 5px 0;vertical-align:top}}
</style>
<h1>Slime: refinement and animation notes</h1>
<p>Goal: keep the same character (dark gooey dome, slanted white glare) while making it readable at small size and easy to squash and stretch.</p>
<h2>Original and refined</h2>
<div class=two><div><img src=old.png><p>Original</p></div><div><img src=new.png><p>Refined</p></div></div>
<h2>Changes, one line each</h2><table>{changes}</table>
<h2>Kept on purpose</h2>
<p>Rounded blob silhouette with its off-centre crown · near-black body colour family · eye shape, spacing ratio, right-facing placement and angry expression.</p>
<h2 style="break-before:page">Small-size check</h2><p>Body 64 px and 32 px wide, on the game's blue and on black (shown at 2×).</p><img src=small.png style="width:55%">
<h2>Animation strips</h2>{rows}
<h2>Engine notes</h2>
<p>Horizontal PNG strips, straight alpha, {meta['cellWidth']}×{meta['cellHeight']} cells, {meta['pixelsPerUnit']} pixels per unit.
Pivot is the ground contact point ({meta['pivotX']}, {meta['pivotY']}) on every frame, so clips swap without jitter.
Art faces right; flip X for left. The game engine moves the slime through the air; jump frames only change shape.
Empty pixels carry the outline colour to avoid edge fringes under filtering. Frame counts and speeds are in slime_strips.json.</p>"""
        (tmp / "notes.html").write_text(html)
        subprocess.run(["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "--headless", "--disable-gpu",
                        "--no-pdf-header-footer", f"--print-to-pdf={OUT / 'Design_Notes.pdf'}",
                        (tmp / "notes.html").as_uri()], check=True, capture_output=True, timeout=60)


CHANGES = [
    ("Taller proportion (about 1.68:1 → 1.42:1)", "Leaves room to squash and stretch without losing the dome."),
    ("Eyes 20% larger, same shape", "The glare still reads when the slime is only 32 px wide."),
    ("Thin indigo outline", "A near-black body vanishes against the black level geometry."),
    ("Cool rim light and violet bounce light", "Shows volume and direction while staying in the dark colour family."),
    ("Gloss spot and glint", "Reads as wet and soft; they deform with the body."),
    ("Small inner bubbles", "Gives slow movement inside even when standing still."),
    ("Detached droplets on jump, land, dash, hurt, death", "Makes impact and speed visible."),
    ("Expression range: blink, narrow, wide, > <, shut", "Personality and state feedback without changing the face style."),
]
INTENT = {
    "idle": "breathing and a blink", "move": "gather, launch, stretch, splat", "jump_start": "anticipation squash",
    "jump_rise": "stretched, wide-eyed", "jump_apex": "settles round", "jump_fall": "stretched and wobbling",
    "land": "flat impact, rebound, settle", "dash": "low stretched streak", "hurt": "flash and recoil",
    "death": "melts into a puddle",
}

if __name__ == "__main__":
    main()
