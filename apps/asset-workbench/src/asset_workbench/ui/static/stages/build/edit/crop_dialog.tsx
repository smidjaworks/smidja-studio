// "crop…" (frame sets TODO canvas, C2): the open set's frames cut to one box, as the set's next
// version. Laid out as "edit with a pipeline" is (frame_edit.tsx): the frame large on the left with
// the box over it (CropVeil, held: the scrim, the eight handles, the size chip, the other frames'
// boxes dashed) and the strip of frames under it; on the right how the box is found, which frames
// are cropped, the room and the box in pixels, and what the frames become. The box is found by the
// server (crop_model.ts); the crop is the host's derive (op "crop"), which moves the anchors with it.
// From the filmstrip's frame menu and edit's size tab.

import type { JSX } from "preact";
import { useState } from "../../../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../../../ui/dialog.js";
import { DialogError } from "../../../ui/dialog_error.js";
import { useAction } from "../../../ui/action.js";
import { ChipGroup } from "../../../ui/chip.js";
import { Segmented } from "../../../ui/toggles.js";
import { Captioned, NumberField, TextField } from "../../../ui/fields.js";
import { MenuButton } from "../../../ui/menus.js";
import { FrameStrip } from "../../../shared/viewer_shell.js";
import { CropVeil } from "../../../shared/turn_strip.js";
import { boxStyle } from "../../../shared/crop_drag.js";
import * as api from "../../../lib/api.js";
import { t, tn } from "../../../lib/i18n.js";
import { sizeText } from "../../../lib/format.js";
import { boxText, cropBody, readBox, toFraction, toPixels, useCrop } from "./crop_model.js";
import type { CropAsk, CropAfter, CropFind, CropScope, Cropping } from "./crop_model.js";
import { SaveSplitButton } from "./new_set_menu.js";
import { replacesNow, useSaveChoiceHere } from "./save_choice.js";
import type { SaveChoice } from "./save_choice.js";
import type { DeriveAsk } from "./actions.js";

export type CropDialogProps = {
  ask: CropAsk; set: string | null; resample: Schema<"CropKnobs">["resample"]; count: number; checked: number[]; revision: string; hands: () => unknown; busy: boolean;
  onClose: () => void; onCrop: (body: DeriveAsk) => Promise<unknown>; onNewSet: ((body: DeriveAsk) => void) | null;
};

const dims = (pair: ReadonlyArray<number> | null | undefined): string => (pair ? sizeText(pair[0], pair[1]) : "…");

export function CropDialog(props: CropDialogProps): JSX.Element {
  const { ask, count, checked, revision, hands, onClose } = props;
  const crop = useCrop({ first: ask.frame, checked, count, revision, hands });
  const action = useAction({ inline: true });
  const busy = props.busy || action.busy;
  return (
    <Dialog label={t("crop")} size="large" className="fedit" locked={busy} onClose={onClose}>
      <DialogHeader title={t("crop")} step={props.set || undefined} onClose={onClose} />
      <div class="dialog-body fedit-body">
        <CropIn crop={crop} count={count} revision={revision} />
        <div class="fedit-form">
          <CropForm crop={crop} count={count} checked={checked.length} />
          <DialogError error={action.problem} />
        </div>
      </div>
      <CropFoot crop={crop} busy={busy} onClose={onClose}
        onCrop={() => action.run(() => props.onCrop(cropBody(crop, count, props.resample)))}
        onNewSet={props.onNewSet ? () => props.onNewSet!(cropBody(crop, count, props.resample)) : null} />
    </Dialog>
  );
}

type InProps = { crop: Cropping; count: number; revision: string };

// The frame shown large with the box over it, what to do with it, and the strip to choose the frame.
function CropIn({ crop, count, revision }: InProps): JSX.Element {
  const cell = crop.found ? crop.found.cell : null;
  return (
    <div class="fedit-in">
      <span class="field-cap">{t("frame {n} of {count} · the box every frame takes", { n: crop.shown + 1, count })}</span>
      <CropPicture crop={crop} revision={revision} />
      <span class="hint">{t("it starts on the character; drag the box or a handle to change it. Dashed: where the character stands on the other frames.")}</span>
      <FrameStrip className="fedit-frames" label={t("the frame shown")} count={count} index={crop.shown} onPick={crop.setShown}
        cell={(at) => <CropCell at={at} crop={crop} cell={cell} revision={revision} />} />
    </div>
  );
}

const sourceOf = (at: number, revision: string, width: number): string => api.build.editSourceUrl(at, width, revision);

// The frame at its own aspect, the held box over it.
function CropPicture({ crop, revision }: { crop: Cropping; revision: string }): JSX.Element {
  const cell = crop.found ? crop.found.cell : null;
  const { box, found, frames, shown } = crop;
  const ghosts = found && cell ? frames.filter((at) => at !== shown && found.boxes[at]).map((at) => toFraction(found.boxes[at]!, cell)) : [];
  return (
    <div class="crop-pic" style={cell ? { aspectRatio: `${cell[0]} / ${cell[1]}` } : undefined}>
      <img src={sourceOf(shown, revision, 640)} alt={t("frame {n}", { n: shown + 1 })} draggable={false} />
      {cell && <CropVeil box={box ? toFraction(box, cell) : null} ghosts={ghosts} chip={box ? dims([box[2], box[3]]) : undefined}
        onBox={(next) => crop.drawn(toPixels(next, cell))} />}
    </div>
  );
}

type CellProps = { at: number; crop: Cropping; cell: number[] | null; revision: string };

// A frame of the strip, the box drawn on it when the crop takes it.
function CropCell({ at, crop, cell, revision }: CellProps): JSX.Element {
  const isCropped = !!(crop.box && cell && crop.frames.includes(at));
  return (
    <span class="crop-cell" style={cell ? { aspectRatio: `${cell[0]} / ${cell[1]}` } : undefined}>
      <img src={sourceOf(at, revision, 96)} alt="" loading="lazy" />
      {isCropped && <span class="crop-mark" style={boxStyle(toFraction(crop.box!, cell!))} aria-hidden="true"></span>}
    </span>
  );
}

// How the box is found: chips, the chosen one's hint saying how (desktop look canvas 2026-12-04, G).
const findOptions = () => [
  { id: "character", title: t("find the character"), body: t("measured on each frame, as edit's character size is, even before the background is removed; one box holds them all") },
  { id: "everything", title: t("everything that shows"), body: t("the box of every pixel that is not see-through, stray specks too") },
  { id: "own", title: t("your own box"), body: t("drag it on the frame; the fields below show it in pixels") },
];

type FormProps = { crop: Cropping; count: number; checked: number };

// How the box is found, which frames, the room and the box, and what the frames become.
function CropForm({ crop, count, checked }: FormProps): JSX.Element {
  const scopes: Segment[] = [["one", t("this frame")], ...(checked ? [["checked", t("{n} checked", { n: checked })] as Segment] : []),
    ["every", t("every frame ({n})", { n: count })]];
  return (
    <>
      <Captioned label={t("find the box")}>
        <ChipGroup className="handoff-choices" label={t("find the box")} options={findOptions().map((one): [CropFind, string] => [one.id as CropFind, one.title])}
          value={crop.find} onChange={(id) => crop.setFind(id as CropFind)} />
        <span class="hint">{findOptions().find((one) => one.id === crop.find)?.body}</span>
      </Captioned>
      <Captioned label={t("crop")}>
        <Segmented label={t("frames")} value={crop.scope} options={scopes} onChange={(scope: CropScope) => crop.setScope(scope)} />
        <span class="hint">{t("one frame: its own box · several: one box that holds each")}</span>
      </Captioned>
      <div class="fields render-knobs">
        <NumberField label={t("room around it")} unit="px" min="0" max="512" value={crop.room} disabled={crop.find === "own"}
          onInput={(e) => crop.setRoom(e.currentTarget.value)} />
        <BoxField crop={crop} />
      </div>
      <AfterField crop={crop} />
    </>
  );
}

// The box in pixels, typed as "W×H at X, Y"; a box typed is one's own.
function BoxField({ crop }: { crop: Cropping }): JSX.Element {
  const [typed, setTyped] = useState<string | null>(null);
  const take = () => {
    const box = typed === null ? null : readBox(typed);
    if (box) crop.drawn(box);
    setTyped(null);
  };
  return <TextField label={t("box")} ariaLabel={t("box in pixels")} value={typed ?? boxText(crop.box)} placeholder={t("W×H at X, Y")}
    title={t("width × height at x, y, in the frame's pixels")}
    onInput={(e) => setTyped(e.currentTarget.value)} onBlur={take} onEnter={take} />;
}

// What the frames become: the box's size (every frame only, a set keeping one size), or the set's.
function AfterField({ crop }: { crop: Cropping }): JSX.Element {
  const size = dims(crop.found ? crop.found.cell : null);
  const options: Segment[] = [
    { value: "keep", label: t("the set takes the box size"), disabled: !crop.keepsSize,
      title: crop.keepsSize ? "" : t("a set keeps one size: only when every frame is cropped") },
    ["fit", t("scale back to {size}", { size })],
    ["centre", t("centre in {size}", { size })],
  ];
  return (
    <Captioned label={t("after the crop")}>
      <Segmented label={t("after the crop")} value={crop.after} options={options} onChange={(after: CropAfter) => crop.setAfter(after)} />
      <span class="hint">{crop.box ? t("{size} · anchors and hand work move with the crop", { size: dims([crop.box[2], crop.box[3]]) }) : t("finding the box…")}</span>
    </Captioned>
  );
}

type FootProps = { crop: Cropping; busy: boolean; onClose: () => void; onCrop: () => void; onNewSet: (() => void) | null };

// The crop's words given the save choice: *crop 3 frames · save v4*, *crop 3 frames · replace v3*.
function cropLabel(n: number, choice: SaveChoice | null): string {
  if (!choice) return tn(n, "crop {n} frame", "crop {n} frames");
  return replacesNow(choice) ? tn(n, "crop {n} frame · replace v{v}", "crop {n} frames · replace v{v}", { v: choice.current })
    : tn(n, "crop {n} frame · save v{v}", "crop {n} frames · save v{v}", { v: choice.next });
}

// What the crop makes, cancel, and the crop as edit's other saves are: a SaveSplitButton.
function CropFoot({ crop, busy, onClose, onCrop, onNewSet }: FootProps): JSX.Element {
  const choice = useSaveChoiceHere();
  const n = crop.frames.length;
  const replacing = replacesNow(choice);
  return (
    <div class="dialog-footer">
      <span class="hint grow">{!choice ? tn(n, "{n} frame", "{n} frames")
        : replacing ? tn(n, "{n} frame · v{v} goes, its number is not used again", "{n} frames · v{v} goes, its number is not used again", { v: choice.current })
        : tn(n, "{n} frame · a new version, v{v} stays as it is", "{n} frames · a new version, v{v} stays as it is", { v: choice.current })}</span>
      <button type="button" class="btn text" onClick={onClose}>{t("cancel")}</button>
      <SaveSplitButton stacked={replacing} disabled={busy || !crop.box} onClick={onCrop} label={(here) => cropLabel(n, here)}
        MenuButton={MenuButton} onNewSet={onNewSet} />
    </div>
  );
}
