// A flip of another animation (run_left of run): its name and which way it mirrors; the order,
// timing and loop are its source's. It plays the source's frames mirrored, as the copies the save
// puts on the sheet will (see animate.py).

import type { JSX } from "preact";
import { useState } from "../../../vendor/hooks.module.js";
import { IconFilm } from "../../../ui/icons.js";
import { EmptySlot } from "../../../ui/empty.js";
import { useBanner } from "../../../ui/banner.js";
import { TextField } from "../../../ui/fields.js";
import { Segmented } from "../../../ui/toggles.js";
import { useAction } from "../../../ui/action.js";
import { Transport } from "../../../shared/anim_play.js";
import { useKeymap } from "../../../lib/keymap.js";
import { folderName } from "../../../lib/format.js";
import * as api from "../api.js";
import { usePlayer } from "../../../lib/player.js";
import { FLIPS, flipName, isNameTaken } from "./animate_model.js";
import type { AnimRow, SheetAnimation, SheetState } from "./animate_model.js";
import { askRemove } from "./animate_remove.js";
import { t, tx, tw } from "../../../lib/i18n.js";

type FlipEditorProps = {
  sheet: SheetState;
  item: AnimRow | null;
  of: string | null;
  names: string[];
  onStored: (animations: SheetAnimation[], name: string) => void;
  onRemoved: (animations: SheetAnimation[]) => void;
};

// The flip's name and way, its source, and saving or removing it.
function useFlipEdit({ sheet, item, of, names, onStored, onRemoved }: FlipEditorProps) {
  const showBanner = useBanner();
  const { busy, run } = useAction();
  const source = sheet.animations.find((a) => a.name === (item ? item.flip_of : of));
  const [name, setName] = useState(item ? item.name : flipName(of || "", names));
  const [flip, setFlip] = useState(item ? item.flip : "h");
  // The name offered for a new flip says its way; one typed stays.
  const turn = (way: string) => {
    if (!item && name === flipName(of || "", names, flip)) setName(flipName(of || "", names, way));
    setFlip(way as "h" | "v");
  };
  const store = () => source && run(() => api.animate.save({ name: name.trim(), previous: item ? item.name : null, flip_of: source.name, flip }), {
    onDone: (data) => {
      showBanner(t("\"{name}\" saved on {sheet}, mirrored from \"{source}\"", { name: data.name, sheet: folderName(data.sheet), source: source.name }));
      onStored(data.animations, data.name!); // a save always answers the name (the schema's AnimationsStored is remove's too)
    },
  });
  const remove = async () => {
    if (!item) return;
    const stays = t("Its mirrored frames are taken off the sheet; \"{source}\" stays.", { source: source ? source.name : item.flip_of });
    if (!await askRemove(item.name, sheet.animations, stays)) return;
    run(() => api.animate.remove({ name: item.name }), { onDone: (data) => onRemoved(data.animations) });
  };
  return { source, name, setName, flip, turn, store, remove, busy };
}

export function FlipEditor(props: FlipEditorProps): JSX.Element {
  const { sheet, item, names } = props;
  const { source, name, setName, flip, turn, store, remove, busy } = useFlipEdit(props);
  if (!source) return <EmptySlot className="stage-slot" icon={IconFilm}>{t("the animation it mirrors is gone")}</EmptySlot>;
  const trimmed = name.trim();
  const isTaken = isNameTaken(names, trimmed, item);
  const isSame = !!item && trimmed === item.name && flip === item.flip;
  const ms = source.durations.reduce((total, duration) => total + duration, 0);
  return (
    <div class="anim-edit">
      <div class="anim-head">
        <TextField label={t("name")} title={t("the animation's name, as the game will call it (run_left)")}
          value={name} onInput={(e) => setName(e.currentTarget.value)} />
        <span class="anim-sum">{t("{played} played · {ms} ms · flip of \"{source}\"", { played: source.frames.length, ms, source: source.name })}</span>
        <span class="anim-acts">
          <button type="button" class="btn filled" disabled={!trimmed || isTaken || isSame || busy} aria-busy={busy} onClick={store}
            title={isTaken ? t("another animation on this sheet has that name") : t("keep it in the sheet's atlas; its mirrored frames go on the sheet")}>
            {t("save to sheet")}</button>
        </span>
      </div>
      <div class="knobs">
        <Segmented label={t("mirror")} value={flip} options={FLIPS.map(([id, label]) => [id, tw(label)])} onChange={turn} />
        <span class="anim-hint">{t("timing, holds and loop follow \"{source}\", and change when it does", { source: source.name })}</span>
      </div>
      <FlipPlayer source={source} flip={flip} v={sheet.revision} />
      <p class="anim-hint">{tx("Godot, Aseprite and Unity get it as a plain animation: the mirrored frames are packed onto the sheet. The atlas also says {flipOf} and {flip}, for an engine that would rather flip at play.",
        { flipOf: <code>flip_of</code>, flip: <code>flip</code> })}</p>
      {item && <div class="anim-foot">
        <button type="button" class="btn text danger" disabled={busy} aria-busy={busy} onClick={remove}>{t("remove \"{name}\" from the sheet…", { name: item.name })}</button>
      </div>}
    </div>
  );
}

// The source's frames played mirrored, with their Transport; space plays and pauses.
function FlipPlayer({ source, flip, v }: { source: SheetAnimation; flip: string | undefined; v: string }): JSX.Element {
  const frames = source.frames;
  const player = usePlayer(frames.length, (p) => source.durations[p]);
  const { at: position, playing, setPlaying } = player;
  useKeymap("animate", {
    play: (event: KeyboardEvent) => (frames.length > 1 ? (event.preventDefault(), setPlaying((p) => !p), true) : false),
  });
  const mirror = flip === "h" ? "transform: scaleX(-1);" : "transform: scaleY(-1);";
  return (
    <div class="player">
      <div class="checker frame">
        {frames.length ? <img src={api.animate.frameUrl(frames[Math.min(position, frames.length - 1)], v)} alt={t("frame")}
          style={`max-width: 100%; image-rendering: pixelated; ${mirror}`} /> : null}
      </div>
      <div class="controls">
        <Transport playing={playing} onToggle={() => setPlaying((p) => !p)} onStep={player.step} disabled={frames.length < 2}>
          {frames.length ? position + 1 : 0} / {frames.length}</Transport>
      </div>
    </div>
  );
}
