# workbench-voice

Voices for characters, directed lines in them, and sound effects, asked of **smidja-voice**: a service
of its own project that runs a voice model (Qwen3-TTS) and one for effects (MOSS-SoundEffect) on this
computer. Standard library only: the host keeps
the key and the voices, and says no in its own words.

```python
from workbench_voice import DesignRequest, Line, SmidjaVoice, SpeakRequest, Voice, VoiceFailed

service = SmidjaVoice("http://127.0.0.1:8645")
try:
    job = service.design(DesignRequest("Female, around 25, warm alto with a slight rasp"))
    while not job.over:
        time.sleep(1)
        job = service.job(job.id)
    ember = Voice(sample=service.sound(job.clips[1]))  # the one somebody liked: keep these bytes
    line = Line("l7", "The bridge is out.", "Furious. She wants him to stop arguing.")
    job = service.speak(SpeakRequest(ember, (line,), takes=2))
except VoiceFailed as failed:
    print(failed.code, failed.why)  # "unreachable", "the voice service is not running at ..."
```

- **`SmidjaVoice(address, key)`**: `design`, `speak`, `effects`, `job`, `stop` answer a **`Job`**; `sound(clip)`
  a clip's WAV; `check()` a **`Health`** and never raises. `send` sends the requests (urllib, unless a
  test gives its fake).
- **`Voice`** is a kept sample's bytes or a built-in speaker's name. The same description twice is
  two people, so the sample is the voice: the host keeps it, the service keeps nothing.
- **`EffectsRequest`** is sounds nobody says, each an **`Effect`**: what is heard and how long. Their
  model is optional: `check().effects` says whether it is there, and is None for a service older than
  0.2.0. A voice's `status` never speaks of it. An effect's `Clip` has a `seed` of its own: asked for
  alone with it, the same one is made again.
- **`Processing`** is what is done to an effect once it is made (trimmed, made to loop, faded, brought to
  a level), each `Effect`'s own; what is left out is the service's to choose. `original(clip)` is the
  effect before it, and `process(sound, processing)` does it anew at once, without a model.
- **`Checks`** is what was measured in a clip: the words that were heard and the share that is wrong,
  the likeness to the sample (under `ALIKE` it may be somebody else; within one language only), the
  length and loudness. How it is acted only a person can say.
- **`VoiceFailed.code`** is the service's own (`speaker.unknown`, `gpu.full`, `job.missing`), or
  `unreachable`, `timeout` or `unreadable` when there was no answer to read.

## The contract

The service's API is `api/openapi.yaml` in its repo. `tests/smidja-voice.openapi.yaml` is a copy, and
the tests hold every request sent here and every answer read here to it. When the service's file
changes, copy it over and make the tests pass; nothing here reads the service's code. Another voice
model is taken in there, behind the same contract, so this library has no list of providers.

Tests: `python scripts/docker_tests.py libs/workbench-voice` from the root.
