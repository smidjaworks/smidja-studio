---
name: demo-record
description: >
  Film a demo scenario (docs/demos/<slug>/scenario.yaml, written by demo-scenario): start
  asset-workbench against the real ComfyUI and LLM in an isolated home, drive Chrome through
  the scenes with Playwright, and write a silent mp4 with the captions burned in, plus .vtt
  and .srt subtitles and a manifest. Use when the user says record the demo, film it, make
  the video, render the scenario, or hands over a scenario.yaml.
---

# Demo recorder

The script does all the recording. Your job is to run it, fix the scenario when a step fails,
and look at the result before you call it done.

Paths are relative to the repository root. The scenario format is
`.claude/skills/demo-scenario/references/scenario-format.md`.

## Output contract

- Print the command exactly as run, then the scene table and the `written to` line it printed.
- Then list the four files: `<slug>.mp4`, `<slug>.vtt`, `<slug>.srt` and `manifest.json`,
  all in `docs/demos/<slug>/out/`, and `sounds/` when the page played any.
- Then one line per `note:` the page reported, if there were any.
- If you edited the scenario to get a run through, give one line per edit saying what failed
  and what you changed.
- **Never pass `--force` silently.** If the mp4 exists, ask whether to record over it. That is
  your only question.

## 1. Preflight

The script checks these and exits 2 if any is missing. Check them first so the user hears
about it before a long run:

- ComfyUI answers at the `comfy_host` in `~/.asset-workbench/settings.json` (skip this when
  the scenario says `needs_comfy: false`). If it doesn't, tell the user to start ComfyUI.
  Don't start it yourself.
- `ffmpeg` is on PATH.
- Chrome or Edge is installed, or `CHROME` points at one. Playwright's own browsers aren't
  needed and can't be downloaded through this machine's proxy.

## 2. Run

```powershell
uv run --project apps/asset-workbench --with pyyaml python .claude/skills/demo-record/scripts/record_demo.py docs/demos/<slug>/scenario.yaml
```

| flag          | meaning                                                   |
| ------------- | --------------------------------------------------------- |
| `-o/--output` | output folder (default `out/` beside the scenario)        |
| `--force`     | record over an existing `<slug>.mp4`                      |
| `--headed`    | show the browser while it records (the video is the same) |
| `--keep-webm` | keep Playwright's raw recording beside the mp4            |
| `--window [EXE]` | film the desktop window, not Chrome (below)           |

**The desktop window** (`--window`; the exe defaults to `apps/desktop-shell/Smidja Studio.exe`,
built by `task shell:build`): the window is started with `--attach` on the recorder's server and
`SMIDJA_DEVTOOLS_PORT`, Playwright drives it over that port, and ffmpeg (gdigrab) films the
screen where the window stands, so the screen must be unlocked and the window left uncovered for
the whole take. A Smidja Studio already running refuses the take (quit it from its tray). The
window opens with a page of the scenario's viewport in CSS pixels; the mp4 is scaled to that width.

A run that renders through real ComfyUI can take many minutes. Start it with
`run_in_background` and wait for the notification instead of polling it.

**Sound.** The video is silent. What the page plays meanwhile (an audio or video element with its
sound on) is noted: the file is saved in `out/sounds/` and the manifest's `sounds` say when it is
heard, `at` seconds into the finished video, from `offset` seconds into the file, for `seconds`:

```json
{"file": "sounds/03.wav", "address": "/games/cli/voices/takes/5f2c1a.wav", "at": 21.4, "offset": 0.0, "seconds": 3.12}
```

The guide's `media.py` lays them into its mp4 ([Sound](../../../docs/guide/README.md#sound)). A sound
that starts in a scene with a `speed` is left out with a `note:`; give listening a scene of its own.

What it does: it copies the user's settings into `out/run/home` and points the library at
`out/run/library`, so the user's own projects and library are never touched. API keys still
come from the OS keyring. It starts the app on a free port, records each scene with a
visible cursor and the caption bar drawn into the page, cuts and speeds the webm with
ffmpeg, and writes the subtitles from the same timings. The server's log is `out/run/app.log`.

Exit codes: `0` means done. `2` means a preflight or usage failure (read the `error:` line).
`1` means a scene failed: everything up to it is still encoded, and
`out/failed-scene-<n>.png` shows the page at that moment.

## 3. When a scene fails

Fix the **scenario**, not the script.

1. Read the error and open the screenshot with Read.
2. If a target wasn't found, check the selector against the e2e tests and the page source
   (`references/locators.md` in demo-scenario), then fix it.
3. If a wait timed out on a real render, look at `out/run/app.log` and the screenshot. If
   ComfyUI is just slow, raise `timeout`. If it errored, report that and stop.
4. If the page was in a state the scenario didn't expect (a dialog left open, the wrong step),
   add the missing click or `press: {key: Escape}`.
5. Rerun with `--force` (the output is yours from the failed run). Stop after three failed
   runs and report the last error and screenshot.

Only change the script when the format itself can't express the step. If you do, update
`scenario-format.md` in the same change.

## 4. Look at the result

A green exit doesn't prove the video shows the feature. Pull one frame from the middle of
each scene, using the `start`/`end` times in `manifest.json`:

```powershell
ffmpeg -loglevel error -y -ss <mid-seconds> -i docs/demos/<slug>/out/<slug>.mp4 -frames:v 1 <scratchpad>/scene-<n>.png
```

Read each frame. Check that the caption is readable and matches the scene, that the page
shows what the caption claims, and that no error dialog or blank page appears. If one is
wrong, fix the scenario (a longer `hold`, a missing `wait_for`) and rerun. Put the frames in
the scratchpad, not the repo.
