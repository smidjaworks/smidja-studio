# Changelog

What has changed in the repository, newest first. The tools carry their own
version numbers in their `pyproject.toml`; this file records the collection.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## Unreleased

### Added

- `animation-builder`, the fifth tool. It reads a folder of frames and writes
  one GIF, APNG or animated WebP plus a `.json` manifest recording how long
  every frame lasts and which file it came from. Timing comes from `--fps`,
  `--duration` or a `--durations` sequence, with `--hold` for individual frames,
  `--boomerang` for a ping-pong loop and `--lossy` for smaller WebP. It is the
  other ending of the chain that `sprite-packer` also ends: a sheet to slice, or
  a file to look at.
- An `examples/` folder for `animation-builder`: seven sample cutouts, a
  `run.ps1` covering every documented command, and the animation it builds.

## 2026-09-11

### Added

- The first four tools of the chain, each its own uv project with its own
  lockfile, tests and README: `frame-extractor` decodes an mp4 to PNGs,
  `frame-picker` thins them down, `background-remover` keys the background out,
  and `sprite-packer` lays the results onto one sheet with an atlas beside it.
- `samples/fox-girl.mp4`, the 5.2 second clip every example is cut from.
- `README.md` describing the chain and `CONTRIBUTING.md` describing the shape
  every tool shares.
