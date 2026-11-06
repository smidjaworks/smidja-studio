// The parts a character's sounds are edited with, in an animation's drawer (S1 of the TODO canvas
// 2026-11-06) and on the character's sounds view (S2): "add a sound ▾" (files from disk into
// the library, tracks from the library, or generate…, which opens a generate tab with the
// action's sound prompt), the library's tracks to tick, and one sound as a row.

import type { ComponentChildren, JSX } from "preact";
import { useRef, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { t, tn } from "../../lib/i18n.js";
import { MenuButton } from "../../ui/menus.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { Check } from "../../ui/toggles.js";
import { EmptyState } from "../../ui/empty.js";
import { IconVolume, IconX } from "../../ui/icons.js";
import { TrackLine } from "../../shared/track_player.js";
import { loadLibrary, useLibrary } from "./portrait.js";
import type { LibraryById } from "./portrait.js";
import { addSoundFiles, SOUND_FILES } from "./sounds_model.js";
import type { SoundAction, SoundDraft } from "./sounds_model.js";
import type { Act, OpenSoundTab } from "./state.js";

// A track's name as the library labels it, else its id.
export const trackName = (byId: LibraryById, id: string): string => byId.get(id)?.label || byId.get(id)?.prompt || id;

type SoundAddProps = {
  action: SoundAction;
  characterId: string;
  act: Act;
  onAdd: (trackIds: string[]) => void;
  onSoundTab?: OpenSoundTab;
  label?: string;
};

// "add a sound ▾": choose files…, choose from the library…, generate….
export function SoundAdd(props: SoundAddProps): JSX.Element {
  const add = useSoundAdd(props);
  return (
    <>
      <MenuButton label={props.label ?? t("add a sound")} caret items={add.items} onPick={add.pick} />
      <input ref={add.fileRef} type="file" accept={SOUND_FILES} multiple hidden aria-label={t("choose sound files")} onChange={add.handleFiles} />
      {add.isPicking && <TrackPickDialog onClose={() => add.setPicking(false)}
        onPick={(ids) => { add.setPicking(false); props.onAdd(ids); }} />}
    </>
  );
}

function useSoundAdd({ action, characterId, act, onAdd, onSoundTab }: SoundAddProps) {
  const fileRef = useRef<HTMLInputElement | null>(null);
  const [isPicking, setPicking] = useState(false);
  const items: MenuItem[] = [
    { id: "files", label: t("choose files…") },
    { id: "library", label: t("choose from the library…") },
    ...(onSoundTab ? [{ id: "generate", label: t("generate…"), desc: t("from the character's description and the action, on an audio pipeline you pick") }] : []),
  ];
  const generate = () => {
    const body = { character_id: characterId, anim_type_id: action.anim_type_id ?? null, voice: action.voice ?? null };
    act(api.catalog.characters.soundTab(body), null).then((tabs) => { if (tabs && onSoundTab) onSoundTab(tabs); });
  };
  const pick = (id: string) => {
    if (id === "files") fileRef.current?.click();
    else if (id === "library") setPicking(true);
    else generate();
  };
  const handleFiles = (event: Event) => {
    const input = event.currentTarget as HTMLInputElement;
    const files = [...(input.files || [])];
    input.value = "";
    if (!files.length) return;
    act(addSoundFiles(files), tn(files.length, "added {n} sound to the library", "added {n} sounds to the library"))
      .then((ids) => { if (ids) { loadLibrary(); onAdd(ids); } });
  };
  return { fileRef, isPicking, setPicking, items, pick, handleFiles };
}

type TrackPickDialogProps = { onPick: (ids: string[]) => void; onClose: () => void };

// The library's tracks, each to play and tick; add puts the ticked ones on the action, in order.
function TrackPickDialog({ onPick, onClose }: TrackPickDialogProps): JSX.Element {
  const { entries } = useLibrary();
  const [ticked, setTicked] = useState<string[]>([]);
  const tracks = (entries || []).filter((entry) => entry.kind === "track" && entry.exists !== false);
  const toggle = (id: string) => setTicked((now) => (now.includes(id) ? now.filter((x) => x !== id) : [...now, id]));
  return (
    <Dialog label={t("choose sounds from the library")} onClose={onClose} size="medium">
      <DialogHeader title={t("choose sounds from the library")} onClose={onClose} />
      <div class="dialog-body snd-pick">
        {tracks.length === 0
          ? <EmptyState icon={IconVolume} title={t("no sounds in the library yet")}>{t("Choose files from disk, or keep a track made on an audio pipeline.")}</EmptyState>
          : tracks.map((entry) => (
            <div key={entry.id} class="snd-pick-row">
              <Check checked={ticked.includes(entry.id)} onChange={() => toggle(entry.id)} ariaLabel={t("add {name}", { name: entry.label || entry.id })} />
              <TrackLine id={"pick-" + entry.id} src={api.library.imageUrl(entry.id)} label={entry.label || entry.id} />
              <span class="snd-name">{entry.label || entry.prompt || entry.id}</span>
            </div>))}
      </div>
      <div class="dialog-footer">
        <button type="button" class="btn text" onClick={onClose}>{t("cancel")}</button>
        <button type="button" class="btn filled" disabled={!ticked.length} onClick={() => onPick(ticked)}>
          {ticked.length > 1 ? tn(ticked.length, "add {n} sound", "add {n} sounds") : t("add")}</button>
      </div>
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
      <span class="snd-name">{isGone ? t("{name} (gone from the library)", { name }) : name}</span>
      <button type="button" class="icon-btn" aria-label={t("remove {name}", { name })} onClick={onRemove}><IconX size="sm" /></button>
    </div>
  );
}
