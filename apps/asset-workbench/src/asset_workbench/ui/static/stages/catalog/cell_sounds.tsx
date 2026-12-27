// A character's sounds on one of its animations, in the animation's drawer (S1 of the TODO canvas
// 2026-11-06): the frames as a strip, a tick where a sound starts, and the sounds, each with the
// frame it starts on (none: as the animation starts). Several on one frame are takes the game
// picks between. Kept with the drawer's save, in the character's whole list as it is by then; until
// then only this animation's are held, so two cells' unsaved sounds never undo each other, and what
// is saved is the sounds put in and taken out here, over the ones it has by then (lib/unsaved.ts):
// one added to it in the *sounds* view meanwhile stays.

import type { JSX } from "preact";
import * as api from "../../lib/api.js";
import { createDrafts, useDraft } from "../../lib/unsaved.js";
import { t, tn } from "../../lib/i18n.js";
import { NumberField } from "../../ui/fields.js";
import { useLibrary } from "./portrait.js";
import { SoundAdd, SoundRow } from "./sound_parts.js";
import { draftOf, isFor, soundsFor, withActionSounds } from "./sounds_model.js";
import type { SoundAction, SoundDraft } from "./sounds_model.js";
import { cellKeyOf } from "./state.js";
import type { Act, AnimType, Character, OpenSoundTab } from "./state.js";

// An animation's sounds changed and not saved, by character and animation.
export const cellSoundDrafts = createDrafts<{ sounds: SoundDraft[] }>();

// The character's sounds on one animation, as kept and as edited, and their save (nothing to save: resolved).
export function useCellSounds(character: Character | undefined, typeId: string, act: Act) {
  const kept = (character?.sounds ?? []).map(draftOf);
  const action: SoundAction = { anim_type_id: typeId };
  const { draft, set, isUnsaved, forget } = useDraft(cellSoundDrafts, cellKeyOf(character?.id ?? "", typeId), { sounds: kept.filter(isFor(action)) });
  const save = async (): Promise<unknown> => {
    if (!character || !isUnsaved) return true;
    const saved = await act(api.catalog.characters.save({ id: character.id, sounds: withActionSounds(kept, action, draft.sounds) }), null);
    if (saved) forget();
    return saved;
  };
  return { mine: draft.sounds, put: (sounds: SoundDraft[]) => set({ sounds }), isUnsaved, forget, save };
}
export type CellSoundsState = ReturnType<typeof useCellSounds>;

type CellSoundsProps = { character: Character; type: AnimType; frames: number | null; sounds: CellSoundsState; act: Act; onSoundTab?: OpenSoundTab };

export function CellSounds({ character, type, frames, sounds, act, onSoundTab }: CellSoundsProps): JSX.Element {
  const { byId } = useLibrary();
  const action: SoundAction = { anim_type_id: type.id };
  const { mine, put } = sounds;
  const cued = new Set(mine.map((sound) => sound.frame).filter((frame): frame is number => frame !== null));
  return (
    <div class="cat-section">
      {!!frames && <FrameTicks frames={frames} cued={cued} />}
      <div class="cat-row"><h3>{t("sounds")}</h3>
        <span class="hint grow">{mine.length ? t("the game picks one of a frame's sounds at random") : t("no sound yet")}</span>
        <SoundAdd action={action} characterId={character.id} act={act} onSoundTab={onSoundTab}
          onAdd={(ids) => put([...mine, ...soundsFor(action, ids, null)])} /></div>
      {mine.length > 0 && <div class="snd-list">
        {mine.map((sound, at) => (
          <SoundRow key={at + sound.track_ref} sound={sound} at={"cell-" + at} byId={byId} onRemove={() => put(mine.filter((_, i) => i !== at))}>
            <StartField frame={sound.frame} frames={frames} onChange={(frame) => put(mine.map((s, i) => (i === at ? { ...s, frame } : s)))} />
          </SoundRow>))}
      </div>}
    </div>
  );
}

type FrameTicksProps = { frames: number; cued: ReadonlySet<number> };

// The animation's frames in a row, numbered from 1; a tick on each one a sound starts on.
function FrameTicks({ frames, cued }: FrameTicksProps): JSX.Element {
  const shown = Math.min(frames, 64);
  return (
    <div class="snd-frames" style={`grid-template-columns: repeat(${shown}, minmax(0, 1fr))`}
      aria-label={tn(cued.size, "{n} frame a sound starts on", "{n} frames a sound starts on")}>
      {Array.from({ length: shown }, (_, frame) => (
        <span key={frame} class={"snd-frame" + (cued.has(frame) ? " cued" : "")}>{frame + 1}</span>))}
    </div>
  );
}

type StartFieldProps = { frame: number | null | undefined; frames: number | null; onChange: (frame: number | null) => void };

// Where a sound starts: a frame from 1 (kept from 0), or empty for as the animation starts.
function StartField({ frame, frames, onChange }: StartFieldProps): JSX.Element {
  return (
    <span class="snd-start">
      <NumberField label={t("frame")} title={t("the frame it starts on; empty: as the animation starts")} value={frame == null ? "" : frame + 1}
        min={1} max={frames || undefined} placeholder={t("start")} stepper={false}
        onInput={(event) => { const typed = event.currentTarget.value.trim(); onChange(typed === "" ? null : Math.max(0, Number(typed) - 1)); }} />
    </span>
  );
}
