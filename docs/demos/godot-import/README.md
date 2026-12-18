# godot-import: the exported assets in a Godot level

A video in two halves. The app half is filmed by demo-record from `scenario.yaml`: in the Sii
game, Sii's walk is approved in the catalog, exported as game assets with Godot as the engine
into a sample Godot project, then placed in a new level (*Meadow*) that is exported as a Godot
scene into the same project. The Godot half is recorded by hand, shot by shot from
[godot-shots.md](godot-shots.md): the files in the FileSystem dock, the SpriteFrames on the
player, the level scene, the game running, and a second export keeping the file changed in Godot.
`join.py` puts the two together with one set of subtitles.

| file             | what it is                                                            |
| ---------------- | --------------------------------------------------------------------- |
| `scenario.yaml`  | the app half, for demo-record                                         |
| `godot-shots.md` | the Godot half's shots, a caption each (`join.py` reads its table)    |
| `join.py`        | joins the halves and their subtitles (ffmpeg, standard library only)  |
| `out/`           | the recordings and the joined video, ignored                          |

## What it needs

- `J:/smidja-demo/sii2-game`, the game the guide's runs made, opened in place: its catalog holds
  Sii and her walk, linked to the `sii-walk-nobg` sheet, status *planned*. The scenario approves
  the walk and makes the level, so copy the folder aside before a take and back after.
- `J:/smidja-demo/godot-sample`, a Godot 4.3 project kept outside the repo, its README says
  which node takes the exported `.tres`. Reset it before a take: keep `project.godot`,
  `main.tscn`, `player.gd` and `README.md`, delete the rest (`.workbench.json` and `.godot/` too).
- The levels place on in settings › features (it is experimental, and on unless turned off); the
  recorder copies your settings into its own home.
- ffmpeg and ffprobe on PATH, Chrome or Edge, and Godot 4.3 or newer.

## 1. The app half

```powershell
uv run --project apps/asset-workbench --with pyyaml python .claude/skills/demo-record/scripts/record_demo.py docs/demos/godot-import/scenario.yaml
```

It needs no ComfyUI. It writes `out/godot-import.mp4` (1440x860, 30 fps, captions drawn in),
`out/godot-import.srt`, `.vtt` and `manifest.json`.

## 2. The Godot half

Open the sample in Godot once so the export's pictures import, then record the shots in
[godot-shots.md](godot-shots.md) in one take with any screen recorder (OBS writes `.mkv`). Size,
frame rate and sound do not matter: the join scales and pads it to the app half and drops the
sound. Write down where each shot starts if you want the captions on time.

## 3. Join

```powershell
python docs/demos/godot-import/join.py docs/demos/godot-import/out/godot-import.mp4 C:/path/to/godot.mkv --burn --times 0,9,17,26,33,41,48,60,68,80
```

| flag          | meaning                                                                          |
| ------------- | -------------------------------------------------------------------------------- |
| `-o/--output` | the joined video (default `out/godot-import-full.mp4`)                           |
| `--times`     | each shot's start in the Godot recording, in seconds; without it, an even share  |
| `--burn`      | draws the Godot captions into its picture, as the app half has its own           |
| `--force`     | writes over an existing output                                                   |

It writes `godot-import-full.mp4`, `godot-import-full.srt` (the app's cues, then each shot's
caption offset by the app half's length), `godot.srt` (the Godot half's cues alone, to retime by
hand) and `godot-half.mp4` (the Godot half as joined). It reads the app half's subtitles from the
`.srt` beside its mp4, and the captions from the `caption` column of `godot-shots.md`.

### By hand

What `join.py` runs, for the app half at 1440x860 and 30 fps (`ffprobe` says what yours is):

```powershell
# the Godot half at the app half's size and rate, letterboxed, silent
ffmpeg -i godot.mkv -vf "scale=1440:860:force_original_aspect_ratio=decrease,pad=1440:860:(ow-iw)/2:(oh-ih)/2:color=0x1d1824,setsar=1,fps=30,format=yuv420p" -an -c:v libx264 -crf 18 out/godot-half.mp4

# the two, one after the other
ffmpeg -i out/godot-import.mp4 -i out/godot-half.mp4 -filter_complex "[0:v][1:v]concat=n=2:v=1:a=0[v]" -map "[v]" -c:v libx264 -crf 18 -pix_fmt yuv420p -movflags +faststart out/godot-import-full.mp4
```

Burning the captions adds `,subtitles=godot.srt` before `format=` in the first command, run from
the folder that holds `godot.srt`. The combined `.srt` is the app half's cues, then the Godot
half's with the app half's length (`ffprobe -show_entries format=duration out/godot-import.mp4`)
added to every time.
