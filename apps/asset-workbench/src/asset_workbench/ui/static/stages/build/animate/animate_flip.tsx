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
import { Transport } from "../../../shared/anim_play.js";
import { useKeymap } from "../../../lib/keymap.js";
import { folderName } from "../../../lib/format.js";
import * as api from "../api.js";
import { usePlayer } from "../../../lib/player.js";
import { FLIPS, flipName } from "./animate_model.js";
import type { AnimRow, SheetAnimation, SheetState } from "./animate_model.js";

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
  const source = sheet.animations.find((a) => a.name === (item ? item.flip_of : of));
  const [name, setName] = useState(item ? item.name : flipName(of || "", names));
  const [flip, setFlip] = useState(item ? item.flip : "h");
  const store = async () => {
    if (!source) return;
    try {
      const data = await api.animate.save({ name: name.trim(), previous: item ? item.name : null, flip_of: source.name, flip });
      showBanner(`"${data.name}" saved on ${folderName(data.sheet)}, mirrored from "${source.name}"`);
      onStored(data.animations, data.name!); // a save always answers the name (the schema's AnimationsStored is remove's too)
    } catch (error) {
      showBanner.error(error as Error);
    }
  };
  const remove = async () => {
    if (!item) return;
    const yes = await api.askFirst({ title: `remove “${item.name}” from the sheet?`,
      body: `Its mirrored frames are taken off the sheet; "${source ? source.name : item.flip_of}" stays.`, action: "remove" });
    if (!yes) return;
    try {
      onRemoved((await api.animate.remove({ name: item.name })).animations);
    } catch (error) {
      showBanner.error(error as Error);
    }
  };
  return { source, name, setName, flip, setFlip, store, remove };
}

export function FlipEditor(props: FlipEditorProps): JSX.Element {
  const { sheet, item, names } = props;
  const { source, name, setName, flip, setFlip, store, remove } = useFlipEdit(props);
  if (!source) return <EmptySlot className="stage-slot" icon={IconFilm}>the animation it mirrors is gone</EmptySlot>;
  const trimmed = name.trim();
  const isTaken = !!trimmed && trimmed !== (item && item.name) && names.includes(trimmed);
  const isSame = !!item && trimmed === item.name && flip === item.flip;
  const ms = source.durations.reduce((total, duration) => total + duration, 0);
  return (
    <div class="anim-edit">
      <div class="anim-head">
        <TextField label="name" title="the animation's name, as the game will call it (run_left)"
          value={name} onInput={(e: { currentTarget: { value: string } }) => setName(e.currentTarget.value)} />
        <span class="anim-sum">{source.frames.length} played · {ms} ms · flip of "{source.name}"</span>
        <span class="anim-acts">
          <button class="btn filled" disabled={!trimmed || isTaken || isSame} onClick={store}
            title={isTaken ? "another animation on this sheet has that name" : "keep it in the sheet's atlas; its mirrored frames go on the sheet"}>
            save to sheet</button>
        </span>
      </div>
      <div class="knobs">
        <Segmented label="mirror" value={flip} options={FLIPS} onChange={setFlip} />
        <span class="anim-hint">timing, holds and loop follow "{source.name}", and change when it does</span>
      </div>
      <FlipPlayer source={source} flip={flip} v={sheet.revision} />
      <p class="anim-hint">Godot, Aseprite and Unity get it as a plain animation: the mirrored frames are packed onto the sheet. The atlas also says
        {" "}<code>flip_of</code> and <code>flip</code>, for an engine that would rather flip at play.</p>
      {item && <div class="anim-foot">
        <button class="btn text danger" onClick={remove}>remove "{item.name}" from the sheet…</button>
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
        {frames.length ? <img src={api.animate.frameUrl(frames[Math.min(position, frames.length - 1)], v)} alt="frame"
          style={`max-width: 100%; image-rendering: pixelated; ${mirror}`} /> : null}
      </div>
      <div class="controls">
        <Transport playing={playing} onToggle={() => setPlaying((p) => !p)} onStep={player.step} disabled={frames.length < 2} keys="space">
          {frames.length ? position + 1 : 0} / {frames.length}</Transport>
      </div>
    </div>
  );
}
