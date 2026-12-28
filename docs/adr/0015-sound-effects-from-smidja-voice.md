# ADR 0015: Sound effects are made by smidja-voice too

- **Status:** accepted (2026-12-28)
- **Deciders:** ppincak
- **Touches:** `libs/workbench-voice`, `apps/asset-workbench` (the catalog, the render line, the
  clean-up), the repo `smidja-voice`
- **Related:** [ADR 0014](0014-voices-from-smidja-voice.md), which this widens from voices to sounds
  nobody says; [ADR 0012](0012-open-source-and-free.md) (licences)

## Context

A character makes sounds on its animations: a jump, a hit, a step. The catalog has a place for them,
but they had to come from a file or from a ComfyUI pipeline the user finds alone.
MOSS-SoundEffect v2.0 (Apache-2.0, 48 kHz, up to 30 seconds) makes one from a sentence that says what
is heard. ComfyUI has no node of its own for it. Like the voices' model it is a Python package that
pins its libraries and wants the graphics card.

## Decision

1. **smidja-voice makes them, behind the same contract**, as `POST /v1/effects`: a batch of sounds,
   each described and so long, answered by the same kind of job with the same clips. What ADR 0014
   says of the service holds: it keeps nothing, it runs on the machine, the studio starts it, and
   another model is another engine inside it. Its name stays, though it makes more than voices.
2. **The model is an extra there.** `smidja-voice fetch --effects` downloads it, and the health answer
   has a part of its own for effects. A service without it is not degraded: its voices work. One from
   before effects does not have that part, which the client reads as *cannot*, not as a fault.
3. **An effect takes the voices' way through the studio**: a job of the render line (`effect`, beside
   `cast` and `record`, which share how a job is followed, held, stopped and gone on with), its
   takes catalog rows (`sound_takes`), their files in the game's folder (`sound-takes/`).
4. **A take is not one of the character's sounds until it is used.** Only then does it become a track
   among the assets and a `character_sounds` row, the same as a sound from a file, so the sounds
   view and whatever reads a character's sounds know nothing of where one came from. Whether a take
   is in use is read off those rows and never kept beside them.
5. **It is a feature of its own, off at first**, that requires the voices, where the server is set up.

## What it costs

- About 11 GB more to download. A sound takes about 11 seconds, four at a time, after 12 to load the
  model, and at most 3.6 GB of the card.
- The graphics card is given to one model at a time: effects,
  voices and ComfyUI's pictures wait for each other on the one line.
- An older smidja-voice has to be updated before it makes effects. The studio says so.
- An effect cannot be checked by listening for its words, as a line is. Somebody has to hear it.
