# ADR 0012: Smidja Studio stays open source and free

- **Status:** accepted (2026-12-25)
- **Deciders:** ppincak
- **Touches:** `LICENSE`, `THIRD_PARTY_NOTICES.md`, `apps/asset-workbench/installer`
- **Related:** [ADR 0008](0008-desktop-window-wails-shell.md) (what the setup installs),
  [third-party notices](../../THIRD_PARTY_NOTICES.md)

## Context

The first Windows setup is about to be released, and unlike the repository it hands out other
people's programs. One of them is PyAV, whose wheel brings FFmpeg with the x264 and x265 encoders.
Those two are under the GPL: whoever gives them away gives the licence and the source with them, and
may not put what they are part of under closed terms. That is a problem for a closed or paid
product, so it had to be settled which kind this is.

## Decision

1. **Smidja Studio is, and will always be, open source and free.** Its own code stays under the MIT
   licence of [LICENSE](../../LICENSE).
2. **The setup may therefore carry GPL parts.** It keeps PyAV as it comes from PyPI, x264 and x265
   included; there is no build of our own without them.
3. **The setup meets their terms:** it carries the licence texts, names each part and says where its
   source is, in [THIRD_PARTY_NOTICES.md](../../THIRD_PARTY_NOTICES.md), which it installs too.
4. **The source goes out beside the setup**, on the same release, not as links: `scripts/release.py`
   packs it (`scripts/release-sources.py`) and makes no release without it.

## What it costs

- A part that forbids open or free distribution cannot be used, and a closed edition is not an option
  while the setup carries GPL parts.
- The notices are part of a release. Raising PyAV changes which FFmpeg, x264 and x265 the setup
  carries, so the notices and the source they point to are checked with it.
- The sources have to stay available for as long as a setup is offered, wherever upstream moves them, so
  a release keeps its sources archive (about 240 MB) for as long as it keeps its setup.
- An upstream that takes a source down stops the next release until the pinned address is changed.
