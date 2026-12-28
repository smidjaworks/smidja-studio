// A character's sounds view (S2 of the TODO canvas 2026-11-06): one row per action, each of the
// animations it requires or has, then the sounds of its own, with the sounds on it and where each
// starts; all, or only the actions with no sound yet. A sound of its own is named when its
// first file or track is added. The animation's drawer (S1) is where a sound is cued on a frame; here it is the
// overview. A sound picked or removed here is kept at once, as the character's whole list, and a
// toast says so: no save of its own (TODO canvas 2026-12-19, ok-a4).

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { IconAudio, IconPlus } from "../../ui/icons.js";
import { DataTable, oneGroup } from "../../ui/data_table.js";
import type { Column } from "../../ui/data_table.js";
import { EmptyState } from "../../ui/empty.js";
import { useAnswer } from "../../lib/hooks.js";
import { usePref } from "../../lib/prefs.js";
import { t, tn } from "../../lib/i18n.js";
import { actionKey, hasSide } from "../../lib/sound_sides.js";
import { createDrafts, useDraft } from "../../lib/unsaved.js";
import { Segmented } from "../../ui/toggles.js";
import { TextField } from "../../ui/fields.js";
import { useLibrary } from "./portrait.js";
import type { LibraryById } from "./portrait.js";
import { SoundAdd, SoundRow, openEffect } from "./sound_parts.js";
import { draftOf, isFor, soundsFor, withActionSounds } from "./sounds_model.js";
import type { SoundAction, SoundDraft } from "./sounds_model.js";
import type { Act, CatalogData, Character, CoverageMatrix, OpenSoundTab } from "./state.js";
import { rowOf } from "./variation_model.js";

type ActionRow = { key: string; name: string; action: SoundAction };

// Its animations (required or made, in the types' order), then the sounds of its own.
function actionsOf(data: CatalogData, matrix: CoverageMatrix, character: Character, sounds: ReadonlyArray<SoundDraft>): ActionRow[] {
  const cells = rowOf(matrix, character.id)?.cells ?? {};
  const typed = data.anim_types.filter((type) => type.id in cells || sounds.some((s) => s.anim_type_id === type.id))
    .map((type) => ({ key: "a" + type.id, name: type.name, action: { anim_type_id: type.id } }));
  const own = [...new Set(sounds.map((s) => s.voice).filter((voice): voice is string => !!voice))]
    .map((voice) => ({ key: "v" + voice, name: voice, action: { voice } }));
  return [...typed, ...own];
}

// The character's whole list, as kept and as just changed.
function useAllSounds(character: Character) {
  const [all, setAll] = useState<SoundDraft[]>(() => character.sounds.map(draftOf));
  return { all, setAll };
}
type AllSounds = ReturnType<typeof useAllSounds>;

// The takes made in the sound place and waiting to be picked, by the action they are of.
function useToPick(character: Character): ReadonlyMap<string, number> {
  const [answer] = useAnswer(() => (hasSide("effects") ? api.soundEffects.list() : Promise.resolve(null)), [character]);
  const waiting = (answer?.sounds ?? []).filter((sound) => sound.character_id === character.id && sound.state === "to_pick");
  return new Map(waiting.map((sound) => [actionKey(character.id, sound.anim_type_id, sound.name), sound.takes.filter((take) => !take.dropped).length]));
}

type SoundsViewProps = { data: CatalogData; matrix: CoverageMatrix; character: Character; act: Act; onSoundTab?: OpenSoundTab };

export function SoundsView({ data, matrix, character, act, onSoundTab }: SoundsViewProps): JSX.Element {
  const { byId } = useLibrary();
  const sounds = useAllSounds(character);
  // Kept across the catalog being read again, which each kept change does.
  const [show, setShow] = usePref<string>("catalog.sounds.show", "all", { valid: (value) => value === "all" || value === "missing", scope: "global" });
  const actions = actionsOf(data, matrix, character, sounds.all);
  const missing = actions.filter((row) => !sounds.all.some(isFor(row.action)));
  const shown = show === "missing" ? missing : actions;
  const rowProps = { character, sounds, byId, act, onSoundTab, toPick: useToPick(character), keep: useKeepSounds(character, sounds, act) };
  return (
    <div class="cat-section snd-view">
      <Segmented label={t("show")} value={show} onChange={setShow} options={[["all", t("all")], ["missing", t("missing {n}", { n: missing.length })]]} />
      <DataTable label={t("sounds")} columns={soundColumns(rowProps)} groups={oneGroup(shown)} keyOf={(row) => row.key} atOf={(row) => shown.indexOf(row)}
        rowClass={(row) => "snd-tr" + (sounds.all.some(isFor(row.action)) ? "" : " empty")}
        empty={<EmptyState inline icon={IconAudio} title={t("every action has a sound")} />} />
      <NewOwnSound {...rowProps} />
    </div>
  );
}

type Keep = (update: (now: SoundDraft[]) => SoundDraft[], said: string) => void;
type RowProps = { character: Character; sounds: AllSounds; byId: LibraryById; act: Act; onSoundTab?: OpenSoundTab; toPick: ReadonlyMap<string, number>; keep: Keep };

// A change kept at once, the toast saying what it was.
function useKeepSounds(character: Character, sounds: AllSounds, act: Act): Keep {
  return (update, said) => {
    const next = update(sounds.all);
    sounds.setAll(next);
    void act(api.catalog.characters.save({ id: character.id, sounds: next }), said);
  };
}

// The one table's columns (ok-k2): the action, its sounds (each where it starts), + sound.
function soundColumns(props: RowProps): Column<ActionRow>[] {
  return [
    { id: "action", label: t("action"), width: "180px", cell: (row) => <b class="snd-action">{row.name}</b> },
    { id: "sounds", label: t("sounds"), cell: (row) => <SoundsCell row={row} {...props} /> },
    { id: "add", label: "", name: t("+ sound"), width: "110px", cell: (row) => <AddCell row={row} {...props} /> },
  ];
}

const putter = (row: ActionRow, keep: Keep) => (next: SoundDraft[], said: string) => keep((now) => withActionSounds(now, row.action, next), said);

// An action's sounds, each where it starts, with its ×.
function SoundsCell({ row, character, sounds, byId, toPick, keep }: RowProps & { row: ActionRow }): JSX.Element {
  const mine = sounds.all.filter(isFor(row.action));
  const put = putter(row, keep);
  const waiting = toPick.get(actionKey(character.id, row.action.anim_type_id, row.name)) ?? 0;
  return (
    <div class="snd-list">
      {waiting > 0 && <div class="row gap-8"><span class="st review grow">{tn(waiting, "{n} take to pick", "{n} takes to pick")}</span>
        <button type="button" class="btn tonal small" onClick={() => openEffect(character.id, row.action)}>{t("pick →")}</button></div>}
      {mine.length === 0 && !waiting && <span class="hint">{t("no sound yet")}</span>}
      {mine.map((sound, at) => (
        <SoundRow key={at + sound.track_ref} sound={sound} at={row.key + at} byId={byId} onRemove={() => put(mine.filter((_, i) => i !== at), t("removed a sound from {action}", { action: row.name }))}>
          <span class="snd-at">{startText(sound)}</span>
        </SoundRow>))}
    </div>
  );
}

// + sound on an action, kept at once.
function AddCell({ row, character, sounds, act, onSoundTab, keep }: RowProps & { row: ActionRow }): JSX.Element {
  const mine = sounds.all.filter(isFor(row.action));
  return <SoundAdd label={<><IconPlus size="sm" /> {t("sound")}</>} action={row.action} characterId={character.id} act={act} onSoundTab={onSoundTab}
    onAdd={(ids) => putter(row, keep)([...mine, ...soundsFor(row.action, ids)], tn(ids.length, "added {n} sound to {action}", "added {n} sounds to {action}", { action: row.name }))} />;
}

const startText = (sound: SoundDraft): string =>
  sound.voice ? t("any time") : sound.frame == null ? t("as it starts") : t("frame {n}", { n: sound.frame + 1 });

// The name of a sound of its own being typed, by character: a sound kept on another action makes this view
// afresh (characters.tsx, the form's key), and what was typed meanwhile stays.
const ownDrafts = createDrafts<{ name: string }>({ asks: () => false });

// + a sound of its own: its name, then its first file or track.
function NewOwnSound({ character, sounds, act, onSoundTab, keep }: RowProps): JSX.Element {
  const { draft: { name }, set } = useDraft(ownDrafts, character.id, { name: "" });
  const setName = (typed: string) => set({ name: typed });
  const voice = name.trim().replace(/\s+/g, " ").slice(0, 48);
  const action: SoundAction = { voice };
  const isTaken = !!voice && sounds.all.some(isFor(action));
  return (
    <div class="cat-row snd-voice">
      <TextField label={t("a sound of its own")} placeholder={t("laugh, growl, spawn…")} value={name} onInput={(event) => setName(event.currentTarget.value)} />
      {voice && !isTaken
        ? <SoundAdd action={action} characterId={character.id} act={act} onSoundTab={onSoundTab}
            onAdd={(ids) => { keep((now) => [...now, ...soundsFor(action, ids)], t("added the sound {name}", { name: voice })); setName(""); }} />
        : <span class="hint">{isTaken ? t("it has a sound called {name} already", { name: voice }) : t("sounds that belong to the character, not to one animation")}</span>}
    </div>
  );
}
