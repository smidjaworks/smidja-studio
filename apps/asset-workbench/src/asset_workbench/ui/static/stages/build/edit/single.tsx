// The edit stage on one picture of the assets (TODO canvas 2026-11-16 (2), EA; the host is
// stages/assets/picture_editor.tsx): no size strip and no filmstrip, a turn row over the frame
// (the shared `TurnRow`: a turn or flip is the editor's own step, undone with the rest; a crop is a
// box drawn on the frame, laid on when the picture is kept), and the panel's foot keeps the
// picture, as a new asset or in its place, instead of saving the set.

import type { JSX } from "preact";
import { useEffect, useState } from "../../../vendor/hooks.module.js";
import { t } from "../../../lib/i18n.js";
import { ConfirmDialog } from "../../../shared/confirm.js";
import { CropVeil, TurnRow } from "../../../shared/turn_strip.js";
import { cropStep } from "../../../shared/turn_model.js";
import type { TurnOp, TurnStep } from "../../../shared/turn_model.js";
import { SPECS } from "./model/transform.js";
import type { Editor } from "./editor.js";

// What the host says of the picture: its name, why it cannot be replaced (null when it can), and
// what keeps it (the editor has saved its frame by then).
export type SinglePicture = {
  label: string;
  replaceWhy: string | null;
  onKeep: (how: "new" | "replace", crop: TurnStep | null) => Promise<boolean>;
};

const SPEC_OF: Record<TurnOp, keyof typeof SPECS> = { left: "left", right: "right", flip_x: "flipX", flip_y: "flipY" };

type Rect = { left: number; top: number; width: number; height: number };

// The frame's box on the screen, measured once as a crop starts (the view does not move under it).
function frameRect(): Rect | null {
  const wrap = document.querySelector(".edit-page .frame-wrap");
  if (!wrap) return null;
  const { left, top, width, height } = wrap.getBoundingClientRect();
  return { left, top, width, height };
}

type CropProps = { editor: Editor; onCrop: (step: TurnStep | null) => void; onCancel: () => void };

function CropOver({ editor: e, onCrop, onCancel }: CropProps): JSX.Element | null {
  const [rect] = useState(frameRect);
  if (!rect || !e.frame) return null;
  const size = { width: e.frame.width, height: e.frame.height };
  return (
    <div class="crop-over" style={{ left: `${rect.left}px`, top: `${rect.top}px`, width: `${rect.width}px`, height: `${rect.height}px` }}>
      <CropVeil onCrop={(box) => onCrop(cropStep(box, size))} onCancel={onCancel} />
    </div>
  );
}

export type SingleCrop = { crop: TurnStep | null; setCrop: (crop: TurnStep | null) => void };

export function useSingleCrop(e: Editor): SingleCrop {
  const [crop, setCrop] = useState<TurnStep | null>(null);
  // A crop is drawn on the frame as it is; whatever changes the frame's size after it drops it.
  const size = e.frame ? `${e.frame.width}x${e.frame.height}` : "";
  useEffect(() => { setCrop(null); }, [size]);
  return { crop, setCrop };
}

type BarProps = { editor: Editor; crop: SingleCrop };

// The turn row over the frame, and what the crop drawn keeps.
export function SingleBar({ editor: e, crop }: BarProps): JSX.Element {
  const [cropping, setCropping] = useState(false);
  const turn = (op: TurnOp) => { setCropping(false); void e.work.transforming.apply(SPECS[SPEC_OF[op]], "frame"); };
  return (
    <div class="single-bar">
      <TurnRow onTurn={turn} onCrop={() => setCropping(!cropping)} cropOn={cropping} disabled={e.busy} />
      {crop.crop && <span class="turn-said">{t("cropped to {size} as it is kept", { size: `${crop.crop.w || 0}×${crop.crop.h || 0}` })}
        <button type="button" class="btn text small" onClick={() => crop.setCrop(null)}>{t("no crop")}</button></span>}
      {cropping && <CropOver editor={e} onCrop={(step) => { crop.setCrop(step); setCropping(false); }} onCancel={() => setCropping(false)} />}
    </div>
  );
}

type FootProps = { editor: Editor; single: SinglePicture; crop: SingleCrop };

// The panel's foot: the frame saved first, then kept; a replace asks first.
export function SingleFoot({ editor: e, single, crop }: FootProps): JSX.Element {
  const [asking, setAsking] = useState(false);
  const keep = async (how: "new" | "replace"): Promise<boolean> => (await e.work.menus.save()) && single.onKeep(how, crop.crop);
  return (
    <div class="panel-foot">
      <button type="button" class="btn tonal small" disabled={e.busy || !!single.replaceWhy} title={single.replaceWhy || ""}
        onClick={() => setAsking(true)}>{t("replace this one…")}</button>
      <button type="button" class="btn filled" disabled={e.busy} onClick={() => { void keep("new"); }}>{t("save as a new asset")}</button>
      {asking && <ConfirmDialog title={t("replace {name}?", { name: single.label })} action={t("replace")} onConfirm={() => keep("replace")}
        onClose={() => setAsking(false)}
        body={t("The changed picture takes its place: its tags, its star and whatever uses it (the catalog, a board, a level) show it from now on. The picture it shows now is not lost: it is kept as “{name} · before”, dropped, to restore from dropped.", { name: single.label })} />}
    </div>
  );
}
