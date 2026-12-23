// How the catalog says a status, who something belongs to, and how much of it is done: one word with a
// mark in front, a round mark with initials, a ring. Every view that shows one uses these, so a status
// looks the same in the matrix, a drawer and the gap list. The colour is never the only signal: each
// status also has its word, and planned and in progress have their own shape of mark.

import type { JSX } from "preact";
import { IconStar } from "../ui/icons.js";
import { Thumb } from "./thumb.js";
import { clamp } from "../lib/format.js";
import { t, tc, tw, w } from "../lib/i18n.js";

// An area's kind in the board's words (TODO canvas 2026-12-19, ok-a1/ok-k4): the schema keeps
// level / biome / screen, the page says level / area / menu. Unknown kinds read as they are.
export type AreaKind = Schema<"Area">["kind"];
export const AREA_KIND_WORDS: ReadonlyArray<readonly [kind: AreaKind, word: string]> = [["level", w("level")], ["biome", w("area")], ["screen", w("menu")]];
export const areaKindLabel = (kind: string): string => tw(AREA_KIND_WORDS.find(([at]) => at === kind)?.[1] ?? kind);
export const areaKindOptions = (): [AreaKind, string][] => AREA_KIND_WORDS.map(([kind, word]) => [kind, tw(word)]);

// Lowest first, as the server orders them: a cell shows the lowest among its directions.
type StatusInfo = { id: string; label: string; cls: string };

export const STATUSES: StatusInfo[] = [
  { id: "missing", label: t("missing"), cls: "missing" },
  { id: "planned", label: t("planned"), cls: "planned" },
  { id: "in_progress", label: t("in progress"), cls: "wip" },
  { id: "needs_review", label: t("to review"), cls: "review" },
  { id: "approved", label: t("approved"), cls: "done" },
];

// A character's role, and the types a background layer may be: the values the server keeps, drawn
// with tw() (ROLE_OPTIONS, LAYER_OPTIONS).
export const ROLES = [w("player"), w("npc"), w("enemy"), w("boss"), w("other")];
export const LAYER_TYPES = [w("parallax"), w("scene"), w("tileset"), w("skybox"), w("overlay")];
export const ROLE_OPTIONS = ROLES.map((role) => ({ value: role, label: tw(role) }));
export const LAYER_OPTIONS = LAYER_TYPES.map((type) => ({ value: type, label: tw(type) }));

export const PRIORITIES = [{ id: "must", label: t("must") }, { id: "nice", label: t("nice") }];

export const STATUS_OPTIONS = STATUSES.map((status) => ({ value: status.id, label: status.label }));

export const statusMeta = (id: string | null | undefined): StatusInfo => STATUSES.find((status) => status.id === id) || STATUSES[0];

// A direction in English words ("up left"), as a job's name and tags keep it.
export const directionLabel = (name: string | null | undefined): string => (name ? name.replace(/_/g, " ") : "");

// The eight directions in the page's language; a set's own direction reads as it is.
const DIRECTION_WORDS: Record<string, string> = {
  up: tc("direction", "up"), down: tc("direction", "down"), left: tc("direction", "left"), right: tc("direction", "right"),
  up_left: tc("direction", "up left"), up_right: tc("direction", "up right"),
  down_left: tc("direction", "down left"), down_right: tc("direction", "down right"),
};

// A direction as the page draws it.
export const directionText = (name: string | null | undefined): string => (name ? DIRECTION_WORDS[name] ?? directionLabel(name) : "");

// A status as a word with its mark; `none` draws a requirement that does not apply.
type StatusTagProps = { status?: string | null; none?: boolean; title?: string };

export function StatusTag({ status, none = false, title }: StatusTagProps): JSX.Element {
  if (none) return <span class="st none" title={title}>-</span>;
  const meta = statusMeta(status);
  return <span class={"st " + meta.cls} title={title}>{meta.label}</span>;
}

// One square per direction, coloured by that direction's status. A single-direction cell still draws
// its one square, so every cell is the same height.
// A slot as the marks read it: its direction, its status, the frame set it is linked to.
type StatusSlot = { direction?: string | null; status?: string | null; source?: { stages?: Stages | null } | null };

type DirectionSquaresProps = { slots: ReadonlyArray<StatusSlot> };

export function DirectionSquares({ slots }: DirectionSquaresProps): JSX.Element {
  return <span class="sq" aria-hidden="true">
    {slots.map((slot, i) => <i key={slot.direction || i} class={statusMeta(slot.status).cls}
      title={(directionText(slot.direction) || t("single direction")) + ": " + statusMeta(slot.status).label}></i>)}
  </span>;
}

// How far a linked frame set got through the build half (the server reads it from the disk and
// the library: `source.stages`). `step` is the stage of the workbench that does the next one, and
// `stepName` the place it opens in (the editor; the sheet step packs and animates).
export type StageInfo = { id: string; label: string; step: string | null; stepName: string | null };
// Which stages a frame set has reached, by id.
export type Stages = Record<string, boolean>;

export const STAGES: StageInfo[] = [
  { id: "frames", label: t("frames"), step: null, stepName: null },
  { id: "picked", label: t("picked"), step: "pick", stepName: t("pick") },
  { id: "cutout", label: t("cutout"), step: "edit", stepName: t("the editor") },
  { id: "sheet", label: t("sheet"), step: "pack", stepName: t("sheet") },
  { id: "animation", label: t("anim"), step: "animate", stepName: t("sheet") },
];

// The stages of the slots a cell is made of: a stage counts as reached when every linked slot has it,
// and `null` when none of them is linked to a frame set (nothing to read).
export function stagesOf(slots: ReadonlyArray<StatusSlot>): Stages | null {
  const linked = slots.map((slot) => slot.source && slot.source.stages).filter((stages): stages is Stages => !!stages);
  if (linked.length === 0) return null;
  return Object.fromEntries(STAGES.map((stage) => [stage.id, linked.every((reached) => reached[stage.id])]));
}

// The first stage not reached, after the frames the set is made of; null when all are, or when
// there are no frames to go on from.
export function nextStage(stages: Stages | null | undefined): StageInfo | null {
  if (!stages || !stages.frames) return null;
  return STAGES.find((stage) => !stages[stage.id]) || null;
}

// Five small marks, one per stage, in order. Green is reached, the next one is outlined, the rest empty.
type StagePipsProps = { stages: Stages | null | undefined };

export function StagePips({ stages }: StagePipsProps): JSX.Element {
  const next = nextStage(stages);
  const reached = stages ? STAGES.filter((stage) => stages[stage.id]).map((stage) => stage.label) : [];
  return <span class="stage-pips" role="img"
    aria-label={stages ? t("stages reached: {stages}", { stages: reached.join(", ") || t("none") }) : t("not linked to a frame set")}
    title={stages ? t("reached: {stages}", { stages: reached.join(", ") || t("none") }) + (next ? " · " + t("next: {step}", { step: next.label }) : "")
      : t("no frame set linked")}>
    {STAGES.map((stage) => <i key={stage.id}
      class={stages ? (stages[stage.id] ? "done" : next && next.id === stage.id ? "next" : "") : "off"}></i>)}
  </span>;
}

// A quest's steps as pips (story canvas 2026-10-29, 1D): one per step, filled when done, half
// when begun. The same shape as StagePips, so a row's progress reads the same in the story and the
// catalog; `label` says it in words for a screen reader.
type StepPipsProps = { states: ReadonlyArray<string>; label: string };

export function StepPips({ states, label }: StepPipsProps): JSX.Element | null {
  if (!states.length) return null;
  return <span class="stage-pips steps" role="img" aria-label={label} title={label}>
    {states.map((state, i) => <i key={i} class={state === "done" ? "done" : state === "begun" ? "half" : ""}></i>)}
  </span>;
}

// The round mark of a character, area or asset: its initials on one of six identity colours, chosen
// from the name so it never changes. A linked portrait replaces it.
const IDENTITIES = 6;

function identity(name: string): number {
  let sum = 0;
  for (const char of String(name)) sum = (sum * 31 + char.charCodeAt(0)) % 997;
  return sum % IDENTITIES;
}

export function initials(name: string): string {
  const words = String(name).split(/[\s-]+/).filter(Boolean);
  return ((words[0] || "?")[0] + (words.length > 1 ? words[1][0] : "")).toUpperCase();
}

// `src` is a linked portrait's thumbnail and replaces the initials; `starred` adds the small star
// that says the picture is starred in the library.
type AvatarProps = { name: string; size?: string; src?: string | null; starred?: boolean };

export function Avatar({ name, size = "m", src = "", starred = false }: AvatarProps): JSX.Element {
  if (!src) return <span class={`av av-${identity(name)} ${size}`} aria-hidden="true">{initials(name)}</span>;
  return <span class="avw" aria-hidden="true"><span class={`av ph ${size}`}><Thumb src={src} fallback={initials(name)} /></span>
    {starred && <span class="mini"><IconStar size="xs" filled={true} /></span>}</span>;
}

// How much of a row is approved, as a ring.
export function Ring({ percent }: { percent: number }): JSX.Element {
  return <span class="ring" style={`--p:${clamp(percent, 0, 100)}`} role="img"
    aria-label={t("{percent}% approved", { percent })}></span>;
}
