# Slime character: refined art, sprite strips and Unity demo

## Before and after
Original (left) and refined (right). Reasons for each change are in [Design_Notes.pdf](Deliverables/Design_Notes.pdf).

![Original and refined slime](docs/images/before_after.png)

## Animations
<table>
<tr><td align="center"><img src="Deliverables/Previews/idle.gif" width="160" alt="idle"><br><code>idle</code></td><td align="center"><img src="Deliverables/Previews/move.gif" width="160" alt="move"><br><code>move</code></td><td align="center"><img src="Deliverables/Previews/jump_start.gif" width="160" alt="jump_start"><br><code>jump_start</code></td><td align="center"><img src="Deliverables/Previews/jump_rise.gif" width="160" alt="jump_rise"><br><code>jump_rise</code></td><td align="center"><img src="Deliverables/Previews/jump_apex.gif" width="160" alt="jump_apex"><br><code>jump_apex</code></td></tr>
<tr><td align="center"><img src="Deliverables/Previews/jump_fall.gif" width="160" alt="jump_fall"><br><code>jump_fall</code></td><td align="center"><img src="Deliverables/Previews/land.gif" width="160" alt="land"><br><code>land</code></td><td align="center"><img src="Deliverables/Previews/dash.gif" width="160" alt="dash"><br><code>dash</code></td><td align="center"><img src="Deliverables/Previews/hurt.gif" width="160" alt="hurt"><br><code>hurt</code></td><td align="center"><img src="Deliverables/Previews/death.gif" width="160" alt="death"><br><code>death</code></td></tr>
</table>

## In the Unity demo
| Idle | Jump |
|---|---|
| ![idle](docs/images/game_idle.png) | ![jump](docs/images/game_jump.png) |
| **Dash** | **Hurt** |
| ![dash](docs/images/game_dash.png) | ![hurt](docs/images/game_hurt.png) |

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
