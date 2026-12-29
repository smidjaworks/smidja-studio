# Sound (the place)

## Purpose
Everything heard in the open game, in two sides. **voices**: who speaks, and every line they say:
characters given a voice, their lines written and directed (an emotion, an intent), recorded in that
voice, heard and picked. **effects**: the sounds nobody says, a character's step or a door: written,
made, heard and picked. Both are made by smidja-voice on this computer
([ADR 0014](../../adr/0014-voices-from-smidja-voice.md), [ADR 0015](../../adr/0015-sound-effects-from-smidja-voice.md)).
Option A of the voices canvas of 2026-12-27 (https://claude.ai/artifact/MkYVotGQZ1cpN9eQn4PGns): a
place of its own, named *sound* since the effects came to it (one sound place canvas, 2026-12-28).

The words: a **voice** is a character's, made from a description or one of the model's built-in
**speakers**; its **sample** is the take every line is spoken from, one per language. A **line** is
something a character says: a row of a dialog's script ([story](story.md)), or a **named line**, said
outside one, which the game calls by its name. How it is said is its **direction**: the emotion and
the intent, in English whatever the line's language, since that is what the model reads best. A
**take** is one recording; one that is **in use** is the game's. A **sound** is an effect: a name, what
is heard, how long; it is a character's, on one of its animations or by a name, or *outside a
character*. An **action** is what a character does that no sound is written for.

## The two sides
*voices n | effects n* (`SideSwitch`) comes first in the head. The address says the side
(`?side=voices|effects`), or what it names does (`?line=`, `?voice=`, `?who=` the voices, `?sound=` the
effects); one that says neither opens the side last seen (`sound.side`). The effects are the feature
`sound-effects`, under the place's own `voices` and off by default: while it is off there is no switch,
no way in from the catalog and nothing of the effects (`lib/sound_sides.ts`, the one who asks the flag).
Once the side has something, its head ends in *export…* (`ExportButton`, canvas 2026-12-29, W1): the
[game export](catalog.md#the-sounds-in-the-export) opened on its sounds. In a Godot game it is *sync…*, a link to
the game's Godot tab.
What both sides do is one part in `panels/sound/`, not two: the groups' heads, the row a new one is typed
in, the takes, the listen bar, the card while it works, the notices, writing in turn.

## The voices: what the person sees
- A place on the rail (*sound*, `#/sound`, under story; `#/voices`, its name until 2026-12-28, still opens it),
  off until settings › features turns it on (the feature is `voices`) and only with the catalog. Its head (`PageHead`): how many lines and characters, a search, whose
  lines (`?who=`), *by character* / *by dialog* (remembered), *+ line* for somebody, and *record n
  lines*: every line shown that is to record or stale, two takes of each. That button is filled while
  nothing waits to be picked, else tonal.
- **Tiles** (`StatTiles`) count the lines by state and narrow the list to one.
- **The table** (`LineTable`, a `DataTable`): a line's state, its words over where they are said, its
  direction, the take in use to be heard; its mic records it, a tick selects it. By character each group
  has a *CastHead* (the voice in words and to hear, what its lines need, *+ line*, ⋯); by dialog a
  *DialogHead* with *play*, which hears its lines in order in the *ListenBar*, passing over a line with
  no take in use. A new named line is typed in place as the script writes one, `hurt (in pain, wants it
  to stop): Not the ribs again.`; while it is, the list is by character. *many lines at once…* takes a
  paste of them; a row that cannot be added (no name, a name taken, too long, a bracket in the
  direction) says so and stays written once the others are added.
- Every character is listed while nothing narrows the list, those with neither a voice nor a line
  last; a variation that speaks as its base only with lines of its own. Ticks are let go of when the
  filter hides their line. What is typed in the pane is written in turn, before a recording asked for
  right after it.
- **The pane** at the right has one of: a line (`?line=`), a character's voice (`?voice=`), or, from
  two lines ticked, one direction for all. A line's: its words (a script line's are changed in the
  story only), the direction, why it is stale or cannot be said, its takes. A take says how it was
  recorded where that differs from the line now, and what the voice server found in it: *checked*,
  the words it heard instead, or *sounds like somebody else*.
- **Casting** (`CastDialog`): describe a voice and hear a few; or a built-in speaker, who says one of
  the character's own lines in the language asked for, the first time it is played; or, for a voice that has a sample, the same
  voice in *another language*. The dialog opens on the language most of the lines are in. The
  foot says what using the one picked comes to: how many recorded lines go stale, how many can be
  recorded then, and how many wait until the voice is heard in their language. Nothing changes until it
  is used; the toast's *take it back* (for another voice, not for one more language) and the voice
  pane's *back to the voice before* give the one before again.
- **While it records**: a card with the takes made and a *stop*; the rows say *recording* and *in line*.
  With the line paused, or the job cut off by a restart, the card says so and has *resume*. Voices being made
  have the same in the casting dialog.
  The job waits its turn on the render line and is on the jobs page as *voices*, with its lines.
- **A job that failed** says why over the lines (`FailedNotice`) until it is dismissed or something is
  asked for again, and in the casting dialog when it was that character's; elsewhere in the app it stays
  among the jobs, which lead here (*its lines in voices →*).
- **The voice server not answering**: a `ServiceNotice` with *start it*, *check again* and *voice
  settings…*; writing, directing and picking go on.
- The catalog's character details have a *voice* row that leads here.

## The effects: what the person sees
- **The head**: how many sounds and characters, a search, whose sounds (*everything*, *outside a
  character*, somebody's), *by character* / *by action* (remembered, `effects.by`), *+ sound* for
  somebody or outside a character, and *make n sounds*: every sound shown that is to make or stale,
  three takes of each. An action with no sound is not among them: its words are only a start.
- **Tiles**: *no sound* (the actions), *to make*, *to pick*, *stale*, *ready*.
- **The table** (`EffectTable`): state, name over how long it was asked to be (and that it *loops*) or its animation plays,
  what is heard, what the game plays (*+1* where it varies between several), and *make*. By character
  each group has a *PersonHead* (who it is, what is owed, *+ sound*, ⋯), the sounds outside a character
  last; by action an *ActionHead* with *play*, everybody's attack one after another in the `ListenBar`.
  A new sound is typed in place, `cart_wheel (2 s): A wooden cart wheel rolls over wet cobbles.`, the
  length left out where the animation's or one second will do. An action whose sounds are files is
  *ready* and says *chosen from files*.
- **The pane** (`EffectPane`, `?sound=`): the name (typed for a named sound, the action's otherwise),
  when it plays, *what is heard*, *how long* (0.5 to 30 s) beside *how loud*, the rest under *more*, why it
  is stale, then the takes and *make*, up to four. Several takes may be in use and the game varies between them; the files chosen on the same
  action are listed with them, their one way *in assets →*. An action starts with words made from it, and nothing is
  written until they are changed or it is made. `?sound=` names it `<character>:<animation>` (or
  `<character>:~<name>`) and goes on naming it once its sound is written; a name the catalog has just been
  given is there too, before anything is.
- **How loud, and the rest** (canvas *how loud, loops, fades* 2026-12-28, A; `settings.tsx`,
  `processing.ts`): what is done to a sound once it is made. *how loud* is -40 to -6 dB, a whole one with
  − and +; empty it is *−32 as made*, about how loud its takes came, and the first step starts from how
  loud they are now. Once set, the line under it says how loud it was made, or where the takes *stop*
  when they cannot be brought that far (more than 1 dB short; each such take says its own), with *as
  made* to take it back. *more* has *silence cut off* (on), *loops* and, while it does not loop, *fades
  in* and *fades out*; its folded line says what is set, blue once it is not as it comes. All of it is
  kept as a field is left, or half a second after the last step; the takes there are done anew at once
  from how they were made, never made again, and nothing goes stale. A take done anew has another
  address on the page (`srcOf`), so its player reads it again; one that loops is played round and round.
  What the server refuses goes back to what it was. Files chosen in the catalog are not touched, so an
  action that has only those has nothing to set.
- **Several ticked** (`EffectsPane`): *how loud* and *more* for all the written ones, changed at once and
  said in a toast with *undo* (the options as each sound had them); how loud each is, the loudest first
  (`SoundLevels`). Then the words of those that have none, and *added to each*, put at the
  end of every one's words once, both written as the bar's *make* is pressed. The bar also takes out
  the written ones.
- **What stands in the way**: the voice server not answering, as for the voices; the effects model not
  downloaded, with its command to copy; a server too old. Writing and picking go on (`GET
  /sound-effects/ready` is asked apart, so the list never waits for it). *how loud* and *more* need the
  server but not the model: without it they are off where there are takes to do anew, and a sound with
  none can still be set.
- **From the catalog and back**: *make a sound effect →* in *+ sound ▾*, and *pick →* beside *n takes to
  pick* in a character's *sounds*, open the action here with `?back=<character>`; the head then has
  *← its name*, back to those sounds. The pane's *in the catalog →* goes there too.
- On the jobs page a job of them is *sound effects*, from *sound*, with *its sounds in effects →*.

A sound's state, its takes and its routes are the catalog's ([sound](../catalog.md#sound)).

## A line's state
Read each time, never kept (`features/catalog/voice_lines.py`):

| state       | when                                                                                        |
| ----------- | ------------------------------------------------------------------------------------------- |
| `none`      | nobody can say it: no voice, no sample in its language, or too long to be said at once       |
| `to_record` | no take that is kept                                                                         |
| `to_pick`   | takes that fit it, none of them in use (an older one that no longer fits may be)             |
| `stale`     | takes, none of which fits: its words, its direction or the voice changed since               |
| `ready`     | a take in use that fits                                                                      |

Using a take that fits lets go of those in use that no longer do. A named line may use several takes
(the game plays one at random), a script line one.

## State
- The catalog: `voices` (a character's voice and the one before), `voice_samples` (a voice's take per
  language), `voice_lines` (the named lines), `voice_takes`; a script line's intent is on `dialog_lines`.
- The wavs: `<game>/voices/<character>-<take id>.wav`, stored relative to the game's folder. A take
  becomes a track among the assets only once it is used; one that is not stays here. A line, a dialog or a
  character taken out leaves its files, which game › disk offers to clear (*recordings of lines taken
  out*, [disk](disk.md)).
- A variation with no voice of its own speaks with its base's; giving it one stops that, taking it
  back starts it again.

## Recording
A job of the render line (`cast` or `record`, `features/catalog/voice_jobs.py`), since both need the
graphics card: ComfyUI on this computer is asked to unload its models first. Every take is kept as it
is made, so a job stopped or cut off by a restart goes on with what is left. A pause has the voice server
stop after the lines it is on (it gives the card back) and asks for the rest afterwards. Each line is
spoken from the voice's sample, never from another line, so a voice does not drift.

## Routes
`features/catalog/routes/voices.py`: `GET /voices.json`, `POST /voices/cast`, `/voices/choose`,
`/voices/take-back`, `/voices/lines`, `/voices/record`, `/voices/mark`, `GET /voices/takes/{id}.wav`.
`POST /voice-server/start` is settings' ([shell](shell.md)). Refusals are `voice.*` ([errors](../errors.md)).
The agents' tools do the same through these routes ([agent-tools](../agent-tools.md)).

## Code map
- `static/panels/sound/place.tsx` (the place: which side), `side_switch.tsx`, and what both sides use:
  `group_head.tsx`, `new_row.tsx`, `typed.ts` (a field while it is typed), `writes.ts` (written in turn;
  what is ticked), `work.ts` and `work_card.tsx` (what the render line is doing), `take_parts.tsx`,
  `listen_bar.tsx`, `notices.tsx`. `static/lib/sound_sides.ts` has the addresses.
- `static/panels/sound/voices/page.tsx` (`VoicesSide`), `page_state.ts` (what is shown and open), `use_voices.ts` (reads
  and changes), `live.ts` (what the render line is doing for it), `model.ts` (states, groups, checks; pure);
  `table.tsx`, `heads.tsx`, `groups.tsx`; `line_pane.tsx`, `direction.tsx`, `takes.tsx`, `voice_pane.tsx`;
  `cast_dialog.tsx`, `cast_side.tsx`, `cast_voices.tsx`, `cast_model.ts`; `many_lines.tsx`,
  `nobody_speaks.tsx`. `static/shared/voice_words.ts` is what the catalog says of a voice too.
- `static/panels/sound/effects/page.tsx` (`EffectsSide`), `page_head.tsx`, `page_state.ts`, `use_effects.ts`,
  `model.ts` (states, groups, addresses, typed sounds; pure), `table.tsx`, `heads.tsx`, `groups.tsx`,
  `pane.tsx`, `fields.tsx`, `settings.tsx`, `processing.ts` (how loud and the rest, in words; pure),
  `use_processing.ts`, `takes.tsx`, `selection.tsx`, `notices.tsx`.
- `features/catalog/voice_service.py` (what a person does), `voice_jobs.py` (the jobs), `voice_speakers.py`,
  `voice_files.py`, `catalog/repository/voices.py`, `services/voice_server.py`; `libs/workbench-voice` (the client).
- Tests: `tests/catalog/test_voices.py`, `test_voice_tools.py`, `tests/e2e/catalog/test_voices_place.py`, `tests/ui/unit/voices_model.test.ts`, with
  `tests/stand_in_voice.py` in the server's place. The effects': `tests/catalog/test_sound_effects.py`,
  `tests/e2e/catalog/test_effects_side.py`, `tests/ui/unit/effects_model.test.ts`, `effects_processing.test.ts`.

## Decisions and open
- Not shown: cloning a voice from a recording. A voice of somebody else is not ours to take, so voices are described
  or built in; the sample a voice speaks from is the workbench's own.
- English first, then Japanese and Chinese; a line's language is read off its letters.
- Hearing a whole dialog is here, by dialog; in the story's own script (canvas, row 6) it is not built, nor is the
  line's pane there.
- The game export writes the sounds in use and the recorded lines ([what goes](../catalog.md#export)), unless
  the game says no. Unbuilt: a *steadier voice* trained from the picked takes
  (canvas, *Steps*; [next steps](../../next-steps.md)).
