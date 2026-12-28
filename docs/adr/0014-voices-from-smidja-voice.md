# ADR 0014: Voices are made by smidja-voice, a repo of its own

- **Status:** accepted (2026-12-27); the client is built, the rest follows with the voices place;
  amended by [ADR 0015](0015-sound-effects-from-smidja-voice.md) (2026-12-28): the service makes sound
  effects too
- **Deciders:** ppincak
- **Touches:** `libs/workbench-voice`, `apps/asset-workbench` (settings, checks, the render line),
  the repo `smidja-voice`
- **Related:** [ADR 0001](0001-agent-loop-on-pydantic-ai.md) (smidja-search, the same arrangement),
  [ADR 0012](0012-open-source-and-free.md) (licences)

## Context

Characters are to have voices and directed, spoken lines, made for now by Qwen3-TTS on the user's
graphics card. Its package pins `transformers` 4.57.3 and needs PyTorch, several GB of libraries that
fit neither the app's environment nor the ComfyUI the app already talks to, which runs a newer
`transformers`. Its parts are separate models: one makes a voice from a description, one takes a
direction but knows nine speakers, one copies a voice but takes no direction. Keeping a designed
voice *and* directing it takes a call below the package's public API.

## Decision

1. **The model runs in a program of its own, `smidja-voice`, in a repo of its own**, as the web
   search does in smidja-search. It is not a tool or a lib here, and not a set of ComfyUI nodes.
2. **Its contract is one file, `api/openapi.yaml` in its repo.** The service's tests hold every answer
   to it. Here `libs/workbench-voice` is the client, and its tests hold every request and every answer
   to a copy of that file. Neither side reads the other's code.
3. **The service keeps nothing.** A designed clip is the voice; the studio stores it, sends it with
   each batch of lines and takes the clips back. Voices, lines and takes are catalog rows.
4. **There is no list of voice providers here.** Another model is another engine inside smidja-voice,
   behind the same contract.
5. **It runs on the machine, not in Docker, and the studio starts it** when a voice is first needed,
   since it needs the graphics card that ComfyUI uses too: ComfyUI is asked to free its memory before
   a job, and the voice model leaves the card when no job waits. One started by hand is used as it is.
6. **Voices come from descriptions or the model's own speakers.** The studio offers no way to copy the
   voice in a recording: a real voice belongs to somebody.

## What it costs

- A second thing to install, about 12 GB with its models. Until it is there, the voices place says so
  and everything else works.
- A change to the contract is made in two repos: the file there, its copy here. Within `v1` it only
  grows; the client reports a service that speaks another version.
- `qwen-tts` stays pinned in smidja-voice, and a newer one is taken only when its test with the real
  model passes.
