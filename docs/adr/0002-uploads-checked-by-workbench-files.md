# ADR 0002: files handed in are checked by one library, their content sniffed with puremagic

- **Status:** proposed (2026-11-15)
- **Deciders:** ppincak
- **Touches:** `libs/workbench-files` (new), `apps/asset-workbench` (`uploads.py`, import into the
  assets, `POST /library/sounds`, and the routes that take a dropped picture)
- **Related:** `docs/spec/sections/assets.md` (import), `docs/spec/errors.md`,
  `libs/workbench-files/README.md`

## Context

Several routes take a file from the person's disk, and each checked it its own way: base64
decoded by hand, a size compared, sometimes a suffix looked at, sometimes Pillow asked to open
it. Import into the assets (2026-11-15) added another and a small `Kind` of its own. The
checks disagreed in small ways, and one was weak: a sound was whatever was *named* `.wav`,
`.ogg`, `.mp3` or `.flac`, so a text file called `jump.wav` became a track whose tile could
never draw.

More kinds are coming (clips, perhaps fonts and tile maps), and each would have been another
hand-written check.

## Decision

1. **One library checks what is handed in: `libs/workbench-files`.** A kind of file is declared
   (`Kind`: an id, its media, its suffixes, what its content may be, a size limit, an optional
   probe), a place's kinds are a `Registry`, and one call (`check`, `check_base64`) answers the
   kind a file is or a `Refused` with a reason from a closed set. The library knows nothing of
   the app; it is typed strictly and its one dependency is puremagic.
2. **A file is what its bytes say.** Content is sniffed from magic numbers with
   [puremagic](https://github.com/cdgriffith/puremagic). A renamed file (a jpeg called `.png`)
   is taken as what it is when that kind is allowed, and the answer says so; it is refused only
   when its bytes are no kind the place takes.
3. **Deep checks stay with the caller, as probes.** "Pillow opens it" and "the waveform's reader
   reads it" are callables the app plugs into its kinds. The library never imports Pillow or
   PyAV, so what the library accepts is exactly what the app can then show.
4. **Where magic numbers do not reach, the kind says so.** An mp3 without an ID3 tag starts with
   a bare frame that puremagic 1.x does not know. `MP3` is declared `by_name`: its name vouches
   for it and its probe decides. No good file is refused for the sniff's blind spot.
5. **The app's side is one base module, `asset_workbench/uploads.py`:** its registries, its
   probes, and the refusal said in the route's own codes. Routes keep the codes, limits and
   answers they had.
6. **A place that never asked what a file is still does not.** A registry's `otherwise` is the
   kind of a file that is none of those listed. A source picture is *whatever Pillow opens*
   (the listed pictures, then `otherwise` with the Pillow probe); a picture dropped on the
   board, on describe or on a level is held to the limit only (`otherwise` alone), since the
   board, ComfyUI or the level's reader says what it is next. Moving these routes changed no
   code and no limit.
7. **Clips are declared and taken nowhere yet.** `MP4` and `WEBM` ship with the library (and are
   tested on real files) so the next place that takes a clip only lists them; no route does
   today, and import still answers `assets.import_not_media` for one.

## Why puremagic

- **Not python-magic.** It binds libmagic, a C library. On Windows that is a DLL (and its magic
  database) to find, ship and keep in step; the installer ships python.org's embeddable Python
  and installs wheels from the lockfile (`installer/build.ps1`), with no place for a system
  library. `python-magic-bin` bundles one, and has had no release in years.
- **Not Apache Tika.** It is a Java server: a JVM to bundle and a process to start and watch, to
  answer a question about ten formats.
- **Not Pillow and PyAV alone.** They are the deep checks and stay so (as probes), but they are
  the app's dependencies, heavy for a library, and they answer "can I read it", not "what is
  it": telling a picture from a sound from a clip before choosing a reader is the sniff's job.
- **puremagic** is pure Python with no dependencies, MIT, one wheel, and the same on Windows and
  in the Linux test image.

## What it costs

- **Two puremagic lines.** 2.x needs Python 3.12; the app and the installer are on 3.11, so
  they resolve 1.30, while a project on a newer interpreter resolves 2.x (the lockfiles carry
  both). The library uses only what both have (`magic_string`, `PureError`), and its tests pass
  on both. They differ in words (`audio/wave` against `audio/wav`) and in the tagless mp3; both
  differences are declared in the kinds.
- **A sniff is a guess.** Signatures are short and puremagic answers every one that fits; the
  library keeps only its surest matches, and a kind that matters has a probe behind it.
- **A new dependency in the installer:** one small pure-Python wheel, picked up from the
  lockfile with no change to the build. It joins the third-party notices still owed
  (`docs/next-steps.md`).
- **Behaviour at the edges changes** where the old checks went by the name: see the CHANGELOG
  entries for what a person can notice.
- **Not moved:** sprite-workbench's raw-body pictures (`web/routes/pack.py`, `compose.py`). Its
  stages decode the picture with Pillow at once, because they need its pixels and its size,
  and refuse there (`pack.picture_unusable`, `pack.picture_too_large`); a sniff before that
  would add a dependency to a library that takes only the chain tools and workbench-events,
  and tell it nothing Pillow does not. The agent tool `add_picture` reads a path on this
  computer, not an upload, and keeps its own refusals (`agent.file.*`).
