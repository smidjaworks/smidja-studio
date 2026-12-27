# animation-builder

animation-builder turns frames into an animation you can look at: a GIF, an APNG or an animated WebP. You give it a folder of frames, or a sheet packed by [`pack-sprites`](tool-sprite-packer.md), and it writes the animation with a `.json` file beside it that records how long each frame lasts and which file it came from.

It sits at the end of the sprite chain, next to sprite-packer. The packer makes the sheet a game engine cuts up; this tool makes the file you can open, check and share. It usually reads the cutouts from [`background-remover`](tool-background-remover.md), or those [`frame-sizer`](tool-frame-sizer.md) brought to one height, but any folder of pictures of one size works.

## Setting it up

The tools run from the project's repository. You need it cloned to your disk (the [overview](index.md#install) shows how) and [uv](https://docs.astral.sh/uv/), which runs them. Each tool is a project of its own, so install it once from its folder:

```
cd tools/animation-builder
uv sync
```

Then run the commands below from that folder.

## A first run

Give it a folder. The tool comes with seven small frames to try it on, in `examples/input`:

```
uv run build-animation examples/input -o examples/out/fox.gif
```

```
7 frames, 560ms, gif 128x128, loops forever
written to examples\out\fox.gif and examples\out\fox.json

note: gif stores delays in hundredths of a second, so 7 of 7 frames moved and the
      animation runs 560ms rather than 581ms. For exact timing:
        build-animation <folder> --format webp
```

`-o` says where the animation goes. Without it, the animation is written to `anims/`, named after the folder: `uv run build-animation cutouts/run` writes `anims/run.gif`. Unless you say otherwise it plays at twelve frames a second, looping forever. The summary says how many frames it has, how long it runs, its format and its size. The note is about a limit of GIF, explained under Formats below.

`--dry-run` prints the same summary and notes and writes nothing, so the advice comes before the file does.

## Timing

Three flags set how long frames last, and you use only one of them.

- `--fps` sets frames per second. The default is 12, which is about 83 milliseconds a frame.
- `--duration` sets the same thing directly, in milliseconds per frame.
- `--durations` spells out the whole sequence. `100x3,500,100x2` means three frames of 100 ms, one of 500 and two of 100. The list must have as many entries as there are frames, or repeat evenly across them: `80,200` alternates over eight frames and is refused for seven.

After that, `--hold` changes single frames. It is the usual way to rest on a pose:

```
uv run build-animation cutouts/run --fps 8 --hold last=400
```

Every frame lasts 125 ms and the last one 400, which reads as a beat at the end of the loop. A hold names a frame by its number (counting from zero), a range, or the words `first` and `last`: `--hold 3=200`, `--hold 4-7=500`, `--hold last=1000`. You can give several, and a later one wins over an earlier one.

`--repeat` plays a frame more than once: `--repeat 3=2` puts frame 3 in the sequence twice. A hold stretches one frame's time; a repeat shows the frame again.

No frame can be shorter than 10 ms. In a GIF the shortest is 20 ms, because most viewers play anything quicker far slower than you asked for.

## Playing backwards, and there and back

`--reverse` plays the frames backwards. `--boomerang` plays them forward and then back, leaving out both ends on the way back, so four frames play as 0 1 2 3 2 1. That makes a smooth loop out of a movement that only goes one way. To pause at each end as well, hold both: `--hold first=300 --hold last=300`.

A looping animation plays its last frame and then its first again. When those two look much further apart than neighbouring frames do elsewhere, the loop visibly jumps. The tool measures this, and when it finds a jump a note names the two frames and suggests a fix: drop the last frame if it is one step too many, or use `--boomerang`.

`--loop` sets how many times the animation plays; 0, the default, is forever.

## Formats

| Format | Transparency | Timing                 | File ending       |
| ------ | ------------ | ---------------------- | ----------------- |
| `gif`  | on or off    | hundredths of a second | `.gif`            |
| `apng` | full         | exact milliseconds     | `.png` or `.apng` |
| `webp` | full         | exact milliseconds     | `.webp`           |

The file ending you give `-o` picks the format. `--format` is for when there is no ending to read. Giving both and having them disagree is an error.

GIF plays everywhere, but it has limits. It stores times in hundredths of a second, so 83 ms becomes 80 ms; the summary's note says how much the timing moved. It holds at most 256 colours, and a pixel is either fully transparent or not at all, so a soft edge turns hard. To keep colours from shimmering between frames, the tool works out one palette for the whole animation. `--colors` sets how many colours it has, and `--no-dither` gives flat bands of colour where gradients would otherwise be dotted.

APNG and WebP keep full transparency and exact timing. WebP is lossless unless you add `--lossy`, which makes a much smaller file at a quality you set with `--quality`:

```
uv run build-animation cutouts/run --format webp --boomerang --lossy
```

As a rule: GIF when it has to play anywhere, lossless WebP when the soft edge matters, lossy WebP when the file must be small. One more difference: GIF and WebP merge a repeated frame into one longer frame, and the summary says so. APNG keeps every copy.

## Size

`--scale` resizes by a factor and `--resize` to an exact `WxH`. Frames are enlarged with `nearest` resampling by default, which keeps pixel edges hard. When you scale down anything that is not pixel art, pick a smoother `--resample`, such as `lanczos`; the tool suggests it when it sees that case. `--background` puts a colour behind the frames in place of transparency.

## From a packed sheet

The input can be a sprite sheet with its atlas beside it, as `pack-sprites` writes them (`fox.png` and `fox.json`). The atlas is the file that says where each frame is on the sheet. Every frame is cut out and put back where it sat on its original canvas, so a sheet packed with trimming plays without jumping. Unless you say more, all frames play in the sheet's order, timed by the flags above.

An atlas can also carry named animations, each with its own frames and timing. `--animation NAME` plays one of them as it is timed there:

```
uv run build-animation sheets/fox.png --animation run --format webp
```

By default this writes `anims/<sheet>.<name>.gif`. The timing flags (`--fps`, `--duration`, `--durations`, `--hold`, `--repeat`) are refused beside `--animation`, because the timing lives in the atlas. `--reverse`, `--boomerang` and the size and format flags still work.

## Options

| Option           | Default              | Meaning                                                      |
| ---------------- | -------------------- | ------------------------------------------------------------ |
| `input`          |                      | a folder of frames, or a packed sheet                        |
| `--animation`    |                      | play one of the sheet's named animations                     |
| `-o, --output`   | `anims/<folder>.gif` | the animation to write                                       |
| `--format`       | from the file ending | `gif`, `apng`, `webp`                                        |
| `--fps`          | 12                   | frames per second                                            |
| `-d, --duration` |                      | milliseconds per frame                                       |
| `--durations`    |                      | milliseconds per frame, as `100x3,500,100x2`                 |
| `--hold`         |                      | one frame's time: `3=200`, `4-7=200`, `last=200`; repeatable |
| `--repeat`       |                      | play a frame several times: `3=2`, `4-7=2`; repeatable       |
| `--loop`         | 0                    | times to play, 0 for forever                                 |
| `--reverse`      | off                  | play backwards                                               |
| `--boomerang`    | off                  | play there and back                                          |
| `--scale`        |                      | resize by a factor                                           |
| `--resize`       |                      | resize to an exact `WxH`                                     |
| `--resample`     | `nearest`            | `nearest`, `bilinear`, `bicubic`, `lanczos`                  |
| `--background`   | transparent          | background colour: `none`, a hex code, a name or `r,g,b`     |
| `--colors`       | 256                  | gif: palette size, 2 to 256                                  |
| `--no-dither`    | off                  | gif: flat bands, no dithering                                |
| `--lossy`        | off                  | webp: lossy compression                                      |
| `--quality`      | 80                   | webp: quality with `--lossy`                                 |
| `--sort`         | `natural`            | frame order: `natural`, `name`, `mtime`, `none`              |
| `--recursive`    | off                  | include subfolders                                           |
| `--dry-run`      | off                  | report the animation, write nothing                          |
| `--force`        | off                  | overwrite an existing animation                              |
| `-q, --quiet`    | off                  | no progress or summary; errors still print                   |

Frames play in `natural` order by default, which reads numbers in names as numbers: `frame_2` comes before `frame_10`. `--sort name` is plain alphabetical order, `mtime` is by the time the file was last changed, and `none` takes the folder as it comes. Frame numbers in `--hold` and `--repeat` are positions in that order.

## What it writes

Keep the animation out of the folder your frames are in. The next time you build it, the old one would be one of the frames, so the command refuses to write over it, even with `--force`.

```
anims/
  run.gif
  run.json
```

The `.json` file describes the animation (format, size, number of frames, total length, loop count) and lists every frame as it plays: its file, how long it was asked to last, how long it lasts in the file (the two differ only where GIF rounded), and when it starts. It also records the measurement of the loop's seam, the step from the last frame back to the first.

The examples page builds eight animations from seven sample cutouts and compares the size of each format.
