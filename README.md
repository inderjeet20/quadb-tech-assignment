# Slime character: refined art, sprite strips and Unity demo

## Play
Open `UnityProject/` in Unity 6000.6.7f1, run **Slime > Rebuild Assets and Demo Scene** if the scene is missing, then open `Assets/Scenes/SlimeDemo.unity` and press Play.

| Key | Action |
|---|---|
| A / D, arrows | Move |
| Space / W / Up | Jump (hold for higher) |
| Shift / J | Dash |
| H | Hurt |
| K | Die |
| R | Respawn |
| Esc | Quit |

## Folders
| Path | Contents |
|---|---|
| `Deliverables/Sprites/` | Transparent PNG strips and `slime_strips.json` |
| `Deliverables/Previews/` | Animated GIF of each strip |
| `Deliverables/Design_Notes.pdf` | Original vs refined, reasons, strips, engine notes |
| `UnityProject/` | Unity 6000.6.7f1 project (scene: `Assets/Scenes/SlimeDemo.unity`) |
| `ArtSource/` | Python source that renders all art |

## Sprite spec
256×256 cells, horizontal strips, 128 pixels per unit, pivot (0.5, 0.078125) at ground contact, faces right.

## Rebuilding
1. `python3 ArtSource/generate_slime.py` (needs Pillow and NumPy)
2. In Unity: menu **Slime > Rebuild Assets and Demo Scene** (re-slices strips, rebuilds clips, prefab and scene)
3. `python3 ArtSource/build_notes.py` (needs Google Chrome)
