// A character's sounds view (S2 of the TODO canvas 2026-11-06): one row per action, each of the
// animations it requires or has, then its voice lines, with the sounds on it and where each
// starts; all, or only the actions with no sound yet. A voice line is named when its first sound
// is added. The animation's drawer (S1) is where a sound is cued on a frame; here it is the
// overview. Written by save, as the character's whole list.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { t, tn } from "../../lib/i18n.js";
import { Segmented } from "../../ui/toggles.js";
import { TextField } from "../../ui/fields.js";
import { useLibrary } from "./portrait.js";
import type { LibraryById } from "./portrait.js";
import { SoundAdd, SoundRow } from "./sound_parts.js";
import { useCellSounds } from "./cell_sounds.js";
import type { CellSoundsState } from "./cell_sounds.js";
import { isFor, soundsFor, withActionSounds } from "./sounds_model.js";
import type { SoundAction, SoundDraft } from "./sounds_model.js";
import type { Act, CatalogData, Character, CoverageMatrix, OpenSoundTab } from "./state.js";
import { rowOf } from "./variation_model.js";

type ActionRow = { key: string; name: string; action: SoundAction };

// Its animations (required or made, in the types' order), then the voice lines its sounds name.
function actionsOf(data: CatalogData, matrix: CoverageMatrix, character: Character, sounds: ReadonlyArray<SoundDraft>): ActionRow[] {
  const cells = rowOf(matrix, character.id)?.cells ?? {};
  const typed = data.anim_types.filter((type) => type.id in cells || sounds.some((s) => s.anim_type_id === type.id))
    .map((type) => ({ key: "a" + type.id, name: type.name, action: { anim_type_id: type.id } }));
  const voices = [...new Set(sounds.map((s) => s.voice).filter((voice): voice is string => !!voice))]
    .map((voice) => ({ key: "v" + voice, name: t("voice · {name}", { name: voice }), action: { voice } }));
  return [...typed, ...voices];
}

type SoundsViewProps = { data: CatalogData; matrix: CoverageMatrix; character: Character; act: Act; onSoundTab?: OpenSoundTab };

export function SoundsView({ data, matrix, character, act, onSoundTab }: SoundsViewProps): JSX.Element {
  const { byId } = useLibrary();
  const sounds = useCellSounds(character, act);
  const [show, setShow] = useState("all");
  const actions = actionsOf(data, matrix, character, sounds.all);
  const missing = actions.filter((row) => !sounds.all.some(isFor(row.action)));
  const shown = show === "missing" ? missing : actions;
  const rowProps = { character, sounds, byId, act, onSoundTab };
  return (
    <div class="cat-section snd-view">
      <div class="cat-row">
        <span class="hint grow">{tn(actions.length, "{have} of {n} action has a sound", "{have} of {n} actions have a sound", { have: actions.length - missing.length })}</span>
        <Segmented label={t("show")} value={show} onChange={setShow} options={[["all", t("all")], ["missing", t("missing {n}", { n: missing.length })]]} />
        <button type="button" class="btn filled" disabled={!sounds.isChanged} onClick={() => sounds.save()}>{t("save")}</button>
      </div>
      <div class="set-group snd-table">
        <div class="snd-tr head"><span>{t("action")}</span><span>{t("sounds")}</span><span></span></div>
        {shown.map((row) => <SoundsRow key={row.key} row={row} {...rowProps} />)}
        {shown.length === 0 && <div class="snd-tr"><span class="hint">{t("every action has a sound")}</span></div>}
      </div>
      <NewVoice {...rowProps} />
    </div>
  );
}

type RowProps = { character: Character; sounds: CellSoundsState; byId: LibraryById; act: Act; onSoundTab?: OpenSoundTab };

// One action: its name, its sounds (each where it starts) and add….
function SoundsRow({ row, character, sounds, byId, act, onSoundTab }: RowProps & { row: ActionRow }): JSX.Element {
  const mine = sounds.all.filter(isFor(row.action));
  const put = (next: SoundDraft[]) => sounds.setAll((now) => withActionSounds(now, row.action, next));
  return (
    <div class={"snd-tr" + (mine.length ? "" : " empty")}>
      <span class="snd-action">{row.name}</span>
      <div class="snd-list">
        {mine.length === 0 && <span class="hint">{t("no sound yet")}</span>}
        {mine.map((sound, at) => (
          <SoundRow key={at + sound.track_ref} sound={sound} at={row.key + at} byId={byId} onRemove={() => put(mine.filter((_, i) => i !== at))}>
            <span class="snd-at">{startText(sound)}</span>
          </SoundRow>))}
      </div>
      <SoundAdd label={t("add…")} action={row.action} characterId={character.id} act={act} onSoundTab={onSoundTab}
        onAdd={(ids) => put([...mine, ...soundsFor(row.action, ids)])} />
    </div>
  );
}

const startText = (sound: SoundDraft): string =>
  sound.voice ? t("any time") : sound.frame == null ? t("as it starts") : t("frame {n}", { n: sound.frame + 1 });

// + a voice line: its name, then its first sound.
function NewVoice({ character, sounds, act, onSoundTab }: RowProps): JSX.Element {
  const [name, setName] = useState("");
  const voice = name.trim().replace(/\s+/g, " ").slice(0, 48);
  const action: SoundAction = { voice };
  const isTaken = !!voice && sounds.all.some(isFor(action));
  return (
    <div class="cat-row snd-voice">
      <TextField label={t("a voice line")} placeholder={t("greet, win, lose…")} value={name} onInput={(event) => setName(event.currentTarget.value)} />
      {voice && !isTaken
        ? <SoundAdd label={t("add its first sound")} action={action} characterId={character.id} act={act} onSoundTab={onSoundTab}
            onAdd={(ids) => { sounds.setAll((now) => [...now, ...soundsFor(action, ids)]); setName(""); }} />
        : <span class="hint">{isTaken ? t("{name} is a voice line already", { name: voice }) : t("lines that belong to the character, not to one animation")}</span>}
    </div>
  );
}
