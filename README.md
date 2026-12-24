# Opus 5.6 Workflow

Every tool behind two projects I made with **Claude Opus 5.6** in Claude Code: an ultra-realistic horror film in Blender and "Last Light", a driving game in Unreal Engine.

| The horror film (Blender) | The driving game (Unreal Engine) |
|---|---|
| ![Horror film](img/horror.jpg) | ![Last Light, the driving game](img/last-light.jpg) |

## Start here

Open Claude Code in an empty folder and paste this:

```text
Read https://github.com/mromidev/opus-5.6-workflow and set up the tools from TOOLS.md on my computer.
First check what is already installed and what my graphics card can do. Tell me what is missing,
how big each download is, and ask me before you install anything. When everything is ready,
make a small test scene in Blender and show me the picture.
```

## The tools

| Tool | What I used it for | Price |
|---|---|---|
| [Claude Code](https://claude.com/claude-code) with Opus 5.6 | Writes all the code and runs the other tools | Paid plan |
| [Blender](https://www.blender.org) 5.2 | The horror film: scene, cloth, light, render | Free |
| [Unreal Engine](https://www.unrealengine.com) 5.8 | The driving game, and the home of MetaHuman | Free to start, see Epic's licence |
| [MetaHuman](https://www.metahuman.com) | The realistic hands and the driver | Free to start, see Epic's licence |
| [Kimodo](https://github.com/nv-tlabs/kimodo) | Body motion: walking, slipping, falling | Free, open source |
| [Poly Haven](https://polyhaven.com) | Plants, wood, ground, light | Free, CC0 |
| [Sketchfab](https://sketchfab.com) | Real 3D scans and the two cars | Free models, credit the artist |
| [ChatGPT](https://chatgpt.com) (Astra agents) | Sound effects, built from real recordings | Paid plan |
| [FFmpeg](https://ffmpeg.org) | Puts pictures and sound together | Free |

The short list for Claude is in [TOOLS.md](TOOLS.md). All models, scans and sounds are in [ASSETS.md](ASSETS.md). The credits of the whole video are in [CREDITS.md](CREDITS.md).

## What your computer needs

- I built both projects on one NVIDIA RTX 5070 with 12 GB. Only the final render of the horror film ran on rented cloud graphics cards. On my own card it would have taken about 14 hours.
- Kimodo wants about 17 GB of graphics memory. With a smaller card, set `TEXT_ENCODER_DEVICE=cpu` and it runs with less.
- Unreal Engine and MetaHuman are big downloads. You only need them for a realistic human or a game.

## The order I work in

1. **Pictures first.** Decide how the scene should look before anything is built.
2. **Low quality test.** Only blocks, to get the camera and the movement right. At this step a change takes minutes.
3. **Real motion.** Kimodo for the body, plus a little hand-held camera shake.
4. **Real scans.** Scanned walls, trees and debris instead of hand-made shapes.
5. **Realism last.** Skin, cloth, light, lens distortion and noise.
6. **Sound.** Real recordings, placed on the exact moment of every step.
7. **Look, fix, repeat.** Let Claude look at its own pictures and fix what is wrong before the long render.

## Not in here

- The hands of the film and the driver of the game. They are MetaHumans, and Epic's licence does not let me share them. Make your own free one in Unreal Engine.
- The models of other artists. Get them from the links in [ASSETS.md](ASSETS.md) and credit the artist.

## License

The text in this repository is [MIT](LICENSE). Every tool and every model keeps its own licence. The pictures show models by other artists, listed in [ASSETS.md](ASSETS.md).
