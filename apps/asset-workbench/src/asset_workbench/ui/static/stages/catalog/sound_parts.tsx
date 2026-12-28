// The parts a character's sounds are edited with, in an animation's drawer (S1 of the TODO canvas
// 2026-11-06) and on the character's sounds view (S2): "+ sound ▾" (files from disk into
// the library, tracks from the library, a sound effect made in the sound place, or generate…, which opens a generate tab with the
// action's sound prompt), the library's tracks to tick, and one sound as a row.

import type { ComponentChildren, JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { useFileInput } from "../../ui/file_input.js";
import { toggledIn } from "../../lib/collections.js";
import * as api from "../../lib/api.js";
import { t, tn } from "../../lib/i18n.js";
import { actionKey, hasSide, soundHref } from "../../lib/sound_sides.js";
import { MenuButton } from "../../ui/menus.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogFoot } from "../../ui/dialog_foot.js";
import { Check } from "../../ui/toggles.js";
import { EmptyState } from "../../ui/empty.js";
import { IconVolume, IconX } from "../../ui/icons.js";
import { IconButton } from "../../ui/icon_button.js";
import { TrackLine } from "../../shared/track_player.js";
import { loadLibrary, useLibrary } from "./portrait.js";
import type { LibraryById } from "./portrait.js";
import { addSoundFiles, SOUND_FILES } from "./sounds_model.js";
import type { SoundAction, SoundDraft } from "./sounds_model.js";
import type { Act, OpenSoundTab } from "./state.js";

// A track's name as the library labels it, else its id.
const trackName = (byId: LibraryById, id: string): string => byId.get(id)?.label || byId.get(id)?.prompt || id;

// The sound of an action in the sound place, which leads back to the character's sounds.
export const openEffect = (characterId: string, { anim_type_id: typeId, voice }: SoundAction): void => {
  location.hash = soundHref("effects", { sound: actionKey(characterId, typeId, voice ?? ""), back: characterId });
};

type SoundAddProps = {
  action: SoundAction;
  characterId: string;
  act: Act;
  onAdd: (trackIds: string[]) => void;
  onSoundTab?: OpenSoundTab;
  label?: ComponentChildren;
};

// "+ sound ▾": choose files…, choose from assets…, make a sound effect →, generate….
export function SoundAdd(props: SoundAddProps): JSX.Element {
  const add = useSoundAdd(props);
  return (
    <>
      <MenuButton label={props.label ?? t("+ sound")} caret items={add.items} onPick={add.pick} />
      {add.fileInput}
      {add.isPicking && <TrackPickDialog onClose={() => add.setPicking(false)}
        onPick={(ids) => { add.setPicking(false); props.onAdd(ids); }} />}
    </>
  );
}

function useSoundAdd({ action, characterId, act, onAdd, onSoundTab }: SoundAddProps) {
  const [isPicking, setPicking] = useState(false);
  const items: MenuItem[] = [
    { id: "files", label: t("choose files…") },
    { id: "library", label: t("choose from assets…") },
    ...(hasSide("effects") ? [{ id: "effect", label: t("make a sound effect →"), desc: t("from words, in sound › effects") }] : []),
    ...(onSoundTab ? [{ id: "generate", label: t("generate…"), desc: t("from the character's description and the action, on an audio pipeline you pick") }] : []),
  ];
  const generate = () => {
    const body = { character_id: characterId, anim_type_id: action.anim_type_id ?? null, voice: action.voice ?? null };
    act(api.catalog.characters.soundTab(body), null).then((tabs) => { if (tabs && onSoundTab) onSoundTab(tabs); });
  };
  const addFiles = (files: File[]) => {
    act(addSoundFiles(files), tn(files.length, "added {n} sound to assets", "added {n} sounds to assets"))
      .then((ids) => { if (ids) { loadLibrary(); onAdd(ids); } });
  };
  const files = useFileInput(addFiles, { accept: SOUND_FILES, multiple: true, label: t("choose sound files") });
  const pick = (id: string) => {
    if (id === "files") files.choose();
    else if (id === "library") setPicking(true);
    else if (id === "effect") openEffect(characterId, action);
    else generate();
  };
  return { fileInput: files.input, isPicking, setPicking, items, pick };
}

type TrackPickDialogProps = { onPick: (ids: string[]) => void; onClose: () => void };

// The library's tracks, each to play and tick; add puts the ticked ones on the action, in order.
function TrackPickDialog({ onPick, onClose }: TrackPickDialogProps): JSX.Element {
  const { entries } = useLibrary();
  const [ticked, setTicked] = useState<string[]>([]);
  const tracks = (entries || []).filter((entry) => entry.kind === "track" && entry.exists !== false);
  const toggle = (id: string) => setTicked((now) => toggledIn(now, id));
  return (
    <Dialog label={t("choose sounds from assets")} onClose={onClose} size="chooser">
      <DialogHeader title={t("choose sounds from assets")} onClose={onClose} />
      <div class="dialog-body stack gap-2">
        {tracks.length === 0
          ? <EmptyState icon={IconVolume} title={t("no sounds in assets yet")}>{t("Choose files from disk, or keep a track made on an audio pipeline.")}</EmptyState>
          : tracks.map((entry) => (
            <div key={entry.id} class="snd-pick-row">
              <Check checked={ticked.includes(entry.id)} onChange={() => toggle(entry.id)} ariaLabel={t("add {name}", { name: entry.label || entry.id })} />
              <TrackLine id={"pick-" + entry.id} src={api.library.imageUrl(entry.id)} label={entry.label || entry.id} />
              <span class="snd-name">{entry.label || entry.prompt || entry.id}</span>
            </div>))}
      </div>
      <DialogFoot onCancel={onClose} disabled={!ticked.length} onCommit={() => onPick(ticked)}
        commit={ticked.length > 1 ? tn(ticked.length, "add {n} sound", "add {n} sounds") : t("add")} />
    </Dialog>
  );
}

type SoundRowProps = { sound: SoundDraft; at: string; byId: LibraryById; children?: ComponentChildren; onRemove: () => void };

// One sound: play it, where it starts (or the field that sets it), its name, remove.
export function SoundRow({ sound, at, byId, children, onRemove }: SoundRowProps): JSX.Element {
  const name = trackName(byId, sound.track_ref);
  const isGone = byId.size > 0 && !byId.has(sound.track_ref);
  return (
    <div class={"snd-row" + (isGone ? " gone" : "")}>
      <TrackLine id={at + sound.track_ref} src={api.library.imageUrl(sound.track_ref)} label={name} />
      {children}
      <span class="snd-name">{isGone ? t("{name} (gone from assets)", { name }) : name}</span>
      <IconButton icon={IconX} size="sm" label={t("remove {name}", { name })} onClick={onRemove} />
    </div>
  );
}
