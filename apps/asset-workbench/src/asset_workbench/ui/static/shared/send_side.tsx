// "longest side sent" (feature canvas 2026-11-30, R2): an edit's pictures made smaller before
// ComfyUI gets them, since a Qwen-Image edit keeps the character best with about 1024 px going
// in. A Select of the sides, each row saying the size it gives the picture that goes in; kept
// per pipeline (`send_side`, a side by pipeline ref), 1024 to start with for a Qwen-Image pipeline (its loader names
// the model) and as it is for any other. Sent as the edit's `max_side`: the server makes the
// smaller copy (features/make/sent_size.py), rounding as `fitSide` does, so the row is what is
// sent. Folded, the render options say "sent at 1024 px"; on the picture, `SentChip` says what it
// shrinks to. The edit dialog, change view (both through edit_knobs.tsx) and a frame set's edit
// with a pipeline (stages/build/frame_edit.tsx) ask it.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { Select } from "../ui/select.js";
import { HelpTip } from "../ui/help_tip.js";
import { globalPref, isFolds, ownPref, pref, setPref } from "../lib/prefs.js";
import { sizeText } from "../lib/format.js";
import * as api from "../lib/api.js";
import { t } from "../lib/i18n.js";
import { useLoadedImage } from "../lib/load_image.js";
import type { Workflow } from "./pipelines_model.js";
import { isKeptId } from "./sources.js";

type PictureSize = { w: number; h: number };

// The longest sides offered, after "as it is" (0).
const SIDES = [768, 1024, 1536];
const AS_IT_IS = 0;
const QWEN_SIDE = 1024;
const isSide = (value: unknown): boolean => value === AS_IT_IS || SIDES.includes(value as number);

// `size` with its longest side at most `side`, the other in proportion; itself when it fits.
function fitSide(size: PictureSize, side: number): PictureSize {
  const longest = Math.max(size.w, size.h);
  if (!side || longest <= side) return size;
  const scaled = (length: number): number => Math.max(1, Math.round((length * side) / longest));
  return { w: scaled(size.w), h: scaled(size.h) };
}

const isQwen = (pipeline: Workflow | undefined): boolean => /^qwen image\b/.test(pipeline?.model || "");

// A render's or a library entry's picture at its own size; null for one with no file to read.
export const fullPictureUrl = (picture: { render?: string | null; library?: string | null }): string | null =>
  picture.render && !isKeptId(picture.render) ? api.generate.imageUrl(picture.render)
    : picture.library ? api.library.imageUrl(picture.library) : null;

// The sides chosen, by pipeline: one preference, since a ref (`starter:qwen.json`) is no preference's name.
const KEY = "send_side";
type Sides = Record<string, number>;
const sidesIn = (value: unknown): Sides => (isFolds(value) ? value as Sides : {}); // written by keepSide alone
const sideFor = (ref: string, fallback: number): number => {
  const sides: Sides = pref(KEY, { [ref]: fallback }, (value) => isSide(sidesIn(value)[ref]));
  return sides[ref];
};
// Every pipeline's side stays beside the one chosen, this game's and those of the others.
const keepSide = (ref: string, side: number): void =>
  setPref(KEY, { ...sidesIn(globalPref<unknown>(KEY, {})), ...sidesIn(ownPref(KEY)), [ref]: side });

// The side chosen (0: as it is), the picture's own size and the one it is sent at when smaller.
export type SendSide = { side: number; setSide: (side: number) => void; source: PictureSize | null; sent: PictureSize | null };

// `src`: the picture that goes in, at its own size (fullPictureUrl), to say what each side gives.
export function useSendSide(workflow: string | null | undefined, pipelines: ReadonlyArray<Workflow> | null | undefined, src: string | null): SendSide {
  const ref = workflow || "";
  const fallback = isQwen((pipelines || []).find((one) => one.ref === workflow)) ? QWEN_SIDE : AS_IT_IS;
  const [, redraw] = useState(0);
  const side = sideFor(ref, fallback);
  const setSide = (next: number): void => { keepSide(ref, next); redraw((count) => count + 1); };
  const image = useLoadedImage(src);
  const source = image ? { w: image.naturalWidth, h: image.naturalHeight } : null;
  const fitted = source && side ? fitSide(source, side) : null;
  return { side, setSide, source, sent: fitted && fitted !== source ? fitted : null };
}

// What the edit's body takes of it, and what the folded bar says.
export const sendBody = ({ side }: SendSide): { max_side?: number } => (side ? { max_side: side } : {});
export const sendSummary = ({ side }: SendSide): string => (side ? t("sent at {n} px", { n: side }) : "");

const fittedText = (source: PictureSize | null, side: number): string => {
  if (!source) return "";
  const size = fitSide(source, side);
  return sizeText(size.w, size.h);
};

const sideChoices = (source: PictureSize | null) => [
  { value: String(AS_IT_IS), label: t("as it is"), detail: fittedText(source, AS_IT_IS) },
  ...SIDES.map((side) => ({ value: String(side), label: t("{n} px", { n: side }), detail: fittedText(source, side) })),
];

// Its ?: its section of the guide's assets page, which says what it does.
const SendHelp = (): JSX.Element => <HelpTip title={t("longest side sent")} guide={{ page: "app-assets", anchor: "longest-side-sent" }} />;

export function SendSideField({ send }: { send: SendSide }): JSX.Element {
  return (
    <Select label={t("longest side sent")} value={String(send.side)} options={sideChoices(send.source)} help={<SendHelp />}
      title={t("kept for this pipeline")} onChange={(event) => send.setSide(Number(event.currentTarget.value))} />
  );
}

// The hint under the fields: whose choice it is, why a smaller picture is sent, and (`sizeBack`,
// beside edit_knobs' size field) how the two sizes read together.
export const SendSideHint = ({ sizeBack = false }: { sizeBack?: boolean }): JSX.Element => (
  <p class="hint">{sizeBack
    ? t("kept for this pipeline · a Qwen edit keeps the character best with 1024 px or less going in; what comes back is the size sent unless size back says another")
    : t("kept for this pipeline · a Qwen edit keeps the character best with 1024 px or less going in")}</p>
);

// On the picture that goes in, only when it is sent smaller: "1792×2304 → sent at 796×1024".
export function SentChip({ send }: { send: SendSide }): JSX.Element | null {
  const { source, sent } = send;
  if (!source || !sent) return null;
  return <span class="bd kind">{t("{from} → sent at {to}", { from: sizeText(source.w, source.h), to: sizeText(sent.w, sent.h) })}</span>;
}

// For a maker with no other knobs (a frame set's edit): RenderOptions' `knobs`.
export const sendOption = (send: SendSide): { summary: string[]; fields: JSX.Element } => ({
  summary: [sendSummary(send)].filter(Boolean),
  fields: <><div class="fields"><SendSideField send={send} /></div><SendSideHint /></>,
});
