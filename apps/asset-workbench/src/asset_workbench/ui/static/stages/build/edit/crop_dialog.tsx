// "crop…" (frame sets TODO canvas, C2): the open set's frames cut to one box, as the set's next
// version. A tool (approved 2026-12-19, D19): the frame on a stage on the left, as large as the
// dialog allows, with the box over it (CropVeil, held: the scrim, the eight handles, the size chip,
// the other frames' boxes dashed) and the strip of frames under it, scrolling sideways; the 320
// column on the right in the order it is decided: how the box is found, which frames are cropped,
// the room and the box in pixels, and what the frames become (three short words, the chosen one
// said in full under them). The box is found by the
// server (crop_model.ts); the crop is the host's derive (op "crop"), which moves the anchors with it.
// From the filmstrip's frame menu and edit's size tab.

import type { JSX } from "preact";
import { useState } from "../../../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../../../ui/dialog.js";
import { DialogFoot } from "../../../ui/dialog_foot.js";
import { DialogStage, PaneBar, TwoPane } from "../../../ui/two_pane.js";
import { DialogError } from "../../../ui/dialog_error.js";
import { useAction } from "../../../ui/action.js";
import { ChipGroup } from "../../../ui/chip.js";
import { Segmented } from "../../../ui/toggles.js";
import { Captioned, NumberField, TextField } from "../../../ui/fields.js";
import { MenuButton } from "../../../ui/menus.js";
import { FrameStrip } from "../../../shared/viewer_shell.js";
import { CropVeil } from "../../../shared/turn_strip.js";
import { boxStyle } from "../../../shared/crop_drag.js";
import { t, tn } from "../../../lib/i18n.js";
import { sizeText } from "../../../lib/format.js";
import { boxText, cropBody, readBox, toFraction, toPixels, useCrop, MAX_ROOM } from "./crop_model.js";
import type { CropAsk, CropAfter, CropFind, CropScope, Cropping } from "./crop_model.js";
import { SaveSplitButton } from "./new_set_menu.js";
import { replacesNow, useSaveChoiceHere } from "./save_choice.js";
import type { SaveChoice } from "./save_choice.js";
import type { DeriveAsk } from "./actions.js";

// A frame's picture as a save would write it, at most `width` wide (edit's `shownUrl`).
type PictureOf = (index: number, width: number) => string;

type CropDialogProps = {
  ask: CropAsk; set: string | null; resample: Schema<"CropKnobs">["resample"]; count: number; checked: number[]; revision: string; pictureOf: PictureOf; hands: () => unknown; busy: boolean;
  onClose: () => void; onCrop: (body: DeriveAsk) => Promise<unknown>; onNewSet: ((body: DeriveAsk) => void) | null;
};

const dims = (pair: ReadonlyArray<number> | null | undefined): string => (pair ? sizeText(pair[0], pair[1]) : "…");

export function CropDialog(props: CropDialogProps): JSX.Element {
  const { ask, count, checked, revision, hands, onClose } = props;
  const crop = useCrop({ first: ask.frame, checked, count, revision, hands });
  const action = useAction({ inline: true });
  const busy = props.busy || action.busy;
  return (
    <Dialog label={t("crop")} size="tool" className="crop-tool" locked={busy} onClose={onClose}>
      <DialogHeader title={props.set ? t("crop {name}", { name: props.set }) : t("crop")} onClose={onClose} />
      <TwoPane main={<CropIn crop={crop} count={count} pictureOf={props.pictureOf} />}
        side={<><CropForm crop={crop} count={count} checked={checked.length} /><DialogError error={action.problem} /></>} />
      <CropFoot crop={crop} busy={busy} onClose={onClose}
        onCrop={() => action.run(() => props.onCrop(cropBody(crop, count, props.resample)))}
        onNewSet={props.onNewSet ? () => props.onNewSet!(cropBody(crop, count, props.resample)) : null} />
    </Dialog>
  );
}

type InProps = { crop: Cropping; count: number; pictureOf: PictureOf };

// The left pane: what it shows, the frame on its stage with the box over it, how to change the box,
// and the strip to choose the frame shown.
function CropIn({ crop, count, pictureOf }: InProps): JSX.Element {
  const cell = crop.found ? crop.found.cell : null;
  return (
    <>
      <PaneBar><span class="field-cap">{t("frame {n} of {count} · the box every frame takes", { n: crop.shown + 1, count })}</span></PaneBar>
      <DialogStage><CropPicture crop={crop} pictureOf={pictureOf} /></DialogStage>
      <span class="hint">{t("it starts on the character; drag the box or a handle to change it. Dashed: where the character stands on the other frames.")}</span>
      <FrameStrip className="fedit-frames" label={t("the frame shown")} count={count} index={crop.shown} onPick={crop.setShown}
        cell={(at) => <CropCell at={at} crop={crop} cell={cell} pictureOf={pictureOf} />} />
    </>
  );
}

// The frame at its own aspect, the held box over it.
function CropPicture({ crop, pictureOf }: { crop: Cropping; pictureOf: PictureOf }): JSX.Element {
  const cell = crop.found ? crop.found.cell : null;
  const { box, found, frames, shown } = crop;
  const ghosts = found && cell ? frames.filter((at) => at !== shown && found.boxes[at]).map((at) => toFraction(found.boxes[at]!, cell)) : [];
  return (
    <div class="crop-pic" style={cell ? { aspectRatio: `${cell[0]} / ${cell[1]}` } : undefined}>
      <img src={pictureOf(shown, 640)} alt={t("frame {n}", { n: shown + 1 })} draggable={false} />
      {cell && <CropVeil box={box ? toFraction(box, cell) : null} ghosts={ghosts} chip={box ? dims([box[2], box[3]]) : undefined}
        onBox={(next) => crop.drawn(toPixels(next, cell))} />}
    </div>
  );
}

type CellProps = { at: number; crop: Cropping; cell: number[] | null; pictureOf: PictureOf };

// A frame of the strip, the box drawn on it when the crop takes it.
function CropCell({ at, crop, cell, pictureOf }: CellProps): JSX.Element {
  const isCropped = !!(crop.box && cell && crop.frames.includes(at));
  return (
    <span class="crop-cell" style={cell ? { aspectRatio: `${cell[0]} / ${cell[1]}` } : undefined}>
      <img src={pictureOf(at, 96)} alt="" loading="lazy" />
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
        <Segmented label={t("frames")} wide={scopes.length < 3} value={crop.scope} options={scopes} onChange={(scope: CropScope) => crop.setScope(scope)} />
        <span class="hint">{t("one frame: its own box · several: one box that holds each")}</span>
      </Captioned>
      <div class="fields render-knobs">
        <NumberField label={t("room around it")} unit="px" min="0" max={MAX_ROOM} value={crop.room} disabled={crop.find === "own"}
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

// What the chosen "after the crop" does, said in full under its three short words.
function afterText(after: CropAfter, size: string, box: string): string {
  if (after === "keep") return t("the set takes the box size, {box} · anchors and hand work move with it", { box });
  if (after === "centre") return t("the crop is centred in {size} · anchors and hand work move with it", { size });
  return t("the crop is scaled back to {size} · anchors and hand work move with it", { size });
}

// What the frames become: the box's size (every frame only, a set keeping one size), or the set's.
function AfterField({ crop }: { crop: Cropping }): JSX.Element {
  const size = dims(crop.found ? crop.found.cell : null);
  const options: Segment[] = [
    { value: "keep", label: t("box size"), disabled: !crop.keepsSize,
      title: crop.keepsSize ? "" : t("a set keeps one size: only when every frame is cropped") },
    ["fit", t("scale back")],
    ["centre", t("centre")],
  ];
  return (
    <Captioned label={t("after the crop")}>
      <Segmented label={t("after the crop")} wide value={crop.after} options={options} onChange={(after: CropAfter) => crop.setAfter(after)} />
      <span class="hint">{crop.box ? afterText(crop.after, size, dims([crop.box[2], crop.box[3]])) : t("finding the box…")}</span>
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
  const outcome = !choice ? tn(n, "{n} frame", "{n} frames")
    : replacing ? tn(n, "{n} frame · v{v} goes, its number is not used again", "{n} frames · v{v} goes, its number is not used again", { v: choice.current })
    : tn(n, "{n} frame · a new version, v{v} stays as it is", "{n} frames · a new version, v{v} stays as it is", { v: choice.current });
  return (
    <DialogFoot outcome={outcome} onCancel={onClose} busy={busy}
      commitSlot={<SaveSplitButton stacked={replacing} disabled={busy || !crop.box} onClick={onCrop} label={(here) => cropLabel(n, here)}
        MenuButton={MenuButton} onNewSet={onNewSet} />} />
  );
}
