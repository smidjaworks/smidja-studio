# workbench-files

Files handed in, checked before they are kept. A host declares the **kinds** of file a place
takes (what names one, what its bytes may be, how large it may be) and asks one question of a
name and its bytes: *what is this?* The answer is the kind it is, or a refusal with a reason
from a closed set. What a file is, is read from its bytes with
[puremagic](https://github.com/cdgriffith/puremagic) (pure Python: no libmagic to install or
ship); a closer look ("my picture reader opens it") is a **probe** the host plugs in.

It is a library only: no command, no pages, no storage. puremagic is its one dependency. It
knows nothing of the app, of Pillow or PyAV, or of anyone's error codes
([ADR 0002](../../docs/adr/0002-uploads-checked-by-workbench-files.md)).

asset-workbench is its user (`src/asset_workbench/uploads.py`: its registries, its probes, and
each refusal said in the app's codes).

```python
from workbench_files import PICTURES, SOUNDS, Reason, Refused, Registry, limited

MB = 1024 * 1024
MEDIA = Registry(
    [
        *limited(PICTURES, 12 * MB, probe=pillow_opens_it),
        *limited(SOUNDS, 20 * MB, probe=the_player_reads_it),
    ]
)

try:
    checked = MEDIA.only(media="image").check_base64(upload.name, upload.data)
except Refused as refused:
    print(refused.reason, refused.name, refused.kind, refused.limit)
else:
    checked.kind.id  # "jpeg": what its bytes are
    checked.kind.media  # "image"
    checked.data  # the bytes
    checked.detected  # "image/jpeg", as puremagic said it
    checked.renamed  # True for a jpeg handed in as fox.png
    checked.filename  # "fox.jpg": the name to store it under
```

## What it holds

| Module        | What it gives                                                                                                                                               |
| ------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `kinds.py`    | `Kind`, `Probe`, `limited`, `suffix_of`; the ready-made `PNG` `JPEG` `WEBP` `GIF` (`PICTURES`), `WAV` `OGG` `MP3` `FLAC` (`SOUNDS`), `MP4` `WEBM` (`CLIPS`) |
| `registry.py` | `Registry`: `check`, `check_base64`, `only`, `extended`, `get`, `named`, `allows`, `suffixes`; `Checked`; `base64_length`                                   |
| `sniff.py`    | `sniff(data)`: what puremagic's surest matches say the bytes are                                                                                            |
| `errors.py`   | `Refused` with its `Reason`; `BadRegistry`                                                                                                                  |

## A kind

`Kind(id, media, suffixes, content, max_bytes, probe, by_name)`, a frozen dataclass.

- `media` is the host's word: `image`, `audio`, `video`, `font`, anything. The library reads it
  only to narrow by it, so a new media needs no change here.
- `suffixes` name it, lower case with the dot; the first is the one a file of this kind should
  carry.
- `content` is what a sniff may say of it: MIME types (or suffixes) in puremagic's words.
- `max_bytes` is its limit; None is none. The ready-made kinds have none: `limited(kinds,
  max_bytes, probe)` gives them the host's.
- `probe` is `Callable[[bytes], bool]`, asked last and only of bytes that already passed as this
  kind. It answers whether they really are one. An exception it lets out is the host's own.
- `by_name` says the sniff cannot be trusted to know this kind, so its name vouches for it
  (below). Of the ready-made kinds only `MP3` is.

A new kind is a declaration: `Kind("bmp", "image", (".bmp",), ("image/x-ms-bmp",))`, added with
`registry.extended(bmp)` or listed when the registry is built.

## The check

`registry.check(name, data)` and `registry.check_base64(name, text)` answer a `Checked` or raise
`Refused`. In order:

1. **Too large whatever it is.** Before anything is read (and, for base64, before it is
   decoded): past the limit of the kind its name says, or past every allowed kind's limit when
   its name says none.
2. **Unreadable.** No bytes, or text that is not base64.
3. **What it is.** The kind its **bytes** say (the kind its name says when the sniff agrees with
   it, else the first kind listed that answers what the sniff said). When the bytes say no kind
   held: the kind its name says if that kind is `by_name`; else the registry's `otherwise`; else
   it is refused.
4. **Allowed here**, then **within its kind's limit**, then **the probe**.

| `Reason`       | When                                                                 | `kind`                                          | `limit`   |
| -------------- | -------------------------------------------------------------------- | ----------------------------------------------- | --------- |
| `NOT_ACCEPTED` | neither its bytes nor its name say a kind held                       | None                                            | None      |
| `NOT_ALLOWED`  | it is a kind held, and the registry was narrowed past it             | that kind                                       | None      |
| `TOO_LARGE`    | larger than its kind's limit                                         | that kind, or None when it is too large for all | the limit |
| `UNREADABLE`   | empty, or not base64                                                 | None                                            | None      |
| `MISMATCH`     | its name says a kind, its bytes are not that kind nor any other held | the kind named                                  | None      |
| `PROBE_FAILED` | it passed as a kind, and that kind's probe said no                   | that kind                                       | None      |

Every refusal carries the file's `name`.

### A renamed file

A file is what its bytes are, not what it is called. A jpeg handed in as `fox.png` is taken as a
jpeg when jpegs are allowed: `checked.kind` is `JPEG`, `checked.renamed` is true and
`checked.filename` is `fox.jpg`, the name to store it under so whatever opens it later is not
lied to. A wav called `notes.txt`, or with no suffix at all, is a wav. It is refused only when
its bytes are a kind that is not allowed here (`NOT_ALLOWED`, a sound dropped where only pictures
go, whatever it is called) or no kind held at all (`MISMATCH` when its name claimed one,
`NOT_ACCEPTED` when it did not).

### What the sniff knows, and `by_name`

puremagic matches magic numbers and answers every signature that fits, each with a confidence
that grows with the signature's length. `sniff` keeps only the surest ones: the four bytes
`RIFF` alone fit a dozen formats, so a WebP picture would otherwise also be called a WAV sound.

Measured on real files (`tests/samples/`, `tests/test_sniff.py`), on puremagic 1.30 (what
Python 3.11 gets) and 2.2.1 (3.12 and later):

| File                              | 1.30                         | 2.2.1                        |
| --------------------------------- | ---------------------------- | ---------------------------- |
| png, jpg, webp, gif               | its own type                 | the same                     |
| wav                               | `audio/wave`, `audio/x-wav`  | `audio/wav`, `audio/x-wav`   |
| ogg (Vorbis or Opus)              | `application/ogg`            | the same                     |
| flac                              | `audio/flac`                 | the same                     |
| mp3 with an ID3 tag               | `audio/mpeg`                 | the same                     |
| mp3 without one, 32 kHz and up    | `audio/mpeg`, confidence 0.2 | the same                     |
| mp3 without one, 24 kHz and under | **nothing**                  | `audio/mpeg`, confidence 0.2 |
| mp4 (H.264), webm                 | `video/mp4`, `video/webm`    | the same                     |
| text, zeros, an empty file        | nothing a kind declares      | the same                     |

A tagless mp3 starts with a bare frame, whose first two bytes are all the magic there is
(`ff fb` at 32 kHz and up, `ff f3` under), and puremagic 1.x knows only the first. So `MP3` is
declared `by_name=True`: a file named `.mp3` whose bytes say nothing is taken as an
mp3 and its **probe decides**. With no probe, its name alone does; give a `by_name` kind a probe.
A tagless mp3 that has also lost its `.mp3` name is refused on puremagic 1.x (`MISMATCH` or
`NOT_ACCEPTED`): nothing says what it is.

An Ogg file says only that it is Ogg (Vorbis, Opus or a Theora video alike); `OGG` takes it and
the probe tells a sound from a video.

## Narrowing, extending, `otherwise`

- `registry.only("png", "gif")` and `registry.only(media="image")` (one media or several) answer
  a registry that allows fewer kinds and still knows them all, which is how it can say
  `NOT_ALLOWED` with the kind (a setting switched sounds off) instead of `NOT_ACCEPTED`. It only
  ever narrows. A place that should not know sounds at all builds its registry without them.
- `registry.extended(kind, ...)` answers one with more kinds.
- `Registry(kinds, otherwise=kind)`: `otherwise` is what a file is taken for when it is no kind
  listed, so its limit and its probe decide (a place that takes whatever the host's reader
  opens, beyond the formats it can name). `Registry((), otherwise=Kind("file", "file",
  max_bytes=n))` is a limit and nothing more.
- `registry.suffixes()` are the allowed kinds' suffixes, for a file chooser or a sentence.
- `Registry(...)` refuses an id listed twice, a suffix two kinds claim, a suffix not lower case
  with its dot, and an `allowed` id it does not hold (`BadRegistry`); `get` raises `KeyError`.

## Tests

```powershell
uv run pytest
```

They read real files (`tests/samples/`, with how each was made). `uv run --python 3.11 pytest`
and `--python 3.12` run them against puremagic 1.x and 2.x.
