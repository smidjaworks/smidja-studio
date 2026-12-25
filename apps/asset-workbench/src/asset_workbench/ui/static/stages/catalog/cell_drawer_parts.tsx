// The parts of a cell's drawer (cell_drawer.tsx): the compass of directions, the quick picks, the
// form's numbers, the files the picked directions point at, the offer to make the missing
// directions, and the stages of the linked frame set.

import type { JSX } from "preact";
import { NumberField } from "../../ui/fields.js";
import { Avatar, STAGES, directionText, nextStage, statusMeta } from "../../shared/catalog_status.js";
import type { StageInfo, Stages } from "../../shared/catalog_status.js";
import { LinkField } from "./link_field.js";
import type { FieldLink } from "./link_field.js";
import { Chip } from "../../ui/chip.js";
import { PriorityField, StatusField } from "./fields.js";
import type { CatalogAnimation, OpenSet, SlotRows } from "./state.js";
import { IconChevronRight } from "../../ui/icons.js";
import { t, tn, tw, tx, w } from "../../lib/i18n.js";

export type CellForm = { status: string; priority: string; frames: string; fps: string; frame_w: string; frame_h: string; source: FieldLink | null; notes: string };
// The files changed in the form: only those are sent, so a save of several directions keeps each one's own.
export type FileChanges = { sheet_ref?: string; anim_ref?: string; anim_name?: string };
type FileField = "sheet_ref" | "anim_ref";

const FILE_LINES: ReadonlyArray<readonly [FileField, "sheet_ok" | "anim_ok", string, string[]]> = [
  ["sheet_ref", "sheet_ok", w("sheet"), ["sheet"]], ["anim_ref", "anim_ok", w("animation"), ["animation"]],
];

// A slot's file as the link field shows it: a library entry, with whether it is still there.
const fileLink = (ref: string, ok: boolean | undefined): FieldLink | null => (ref ? { kind: "library", ref, ok } : null);
// Said beside a link the picked directions differ in.
export const differText = (): string => t("the picked directions differ; choosing one sets it for all");
// The picked directions' one file, or "mixed" when they point at different ones.
function shared(rows: ReadonlyArray<CatalogAnimation | undefined>, field: FileField | "anim_name"): string {
  const refs = [...new Set(rows.map((row) => (row && row[field]) || ""))];
  return refs.length > 1 ? "mixed" : refs[0] || "";
}

type CompassProps = { name: string; layout: Array<Array<string | null>>; rows: SlotRows; picked: string[]; onToggle: (direction: string) => void };

export function Compass({ name, layout, rows, picked, onToggle }: CompassProps): JSX.Element {
  return (
    <div class="cat-compass" role="group" aria-label={t("directions")}>
      {layout.flat().map((d, i) => (d === null
        ? <span key={i} class="center">{i === 4 && <Avatar name={name} size="s" />}</span>
        : (
          <button type="button" key={d} class={"cat-dir" + (picked.includes(d) ? " on" : "")}
            aria-pressed={picked.includes(d)} onClick={() => onToggle(d)}>
            <span>{directionText(d) || t("single direction")}</span>
            <i class={"dot " + statusMeta(rows[d] ? rows[d]?.status : "missing").cls}></i></button>
        )))}
    </div>
  );
}

type MakeOfferProps = { toMake: string[]; from: string[]; onMake: () => void };

export function MakeOffer({ toMake, from, onMake }: MakeOfferProps): JSX.Element {
  return (
    <div class="cat-stage-note">
      <span>{tn(toMake.length, "{these} has no frames yet; make it from {from}", "{these} have no frames yet; make them from {from}",
        { these: toMake.map(directionText).join(", "), from: from.map(directionText).join(", ") })}</span>
      <button type="button" class="btn tonal small" onClick={onMake}>{t("make {n} more", { n: toMake.length })} <IconChevronRight size="sm" /></button></div>
  );
}

type QuickPicksProps = { directions: string[]; notApproved: string[]; picked: string[]; onPick: (directions: string[]) => void };

export function QuickPicks({ directions, notApproved, picked, onPick }: QuickPicksProps): JSX.Element {
  return (
    <div class="cat-quick">
      <Chip onClick={() => onPick(directions)}>{t("all {n}", { n: directions.length })}</Chip>
      <Chip on={notApproved.length === picked.length && notApproved.every((d) => picked.includes(d))}
        disabled={notApproved.length === 0} onClick={() => onPick(notApproved)}>{t("not approved")}</Chip>
      <Chip onClick={() => onPick([])}>{t("none")}</Chip>
      <span class="hint">{tx("{n} of {count} picked", { n: <b>{picked.length}</b>, count: directions.length })}</span>
    </div>
  );
}

type FormFieldsProps = { form: CellForm; mixed: ReadonlySet<keyof CellForm>; set: (change: Partial<CellForm>) => void };

// The form's choices and numbers; one the picked directions differ in is empty and says *mixed*.
export function FormFields({ form, mixed, set }: FormFieldsProps): JSX.Element {
  const mixedWord = (key: keyof CellForm): string => (mixed.has(key) ? t("mixed") : "");
  return (
    <div class="cat-grid2">
      <StatusField value={form.status} mixed={mixed.has("status")} onChange={(status) => set({ status })} />
      <PriorityField wide value={form.priority} mixed={mixed.has("priority")} onChange={(priority) => set({ priority })} />
      <NumberField label={t("frames")} value={form.frames} min={1} placeholder={mixedWord("frames")} onInput={(e) => set({ frames: e.currentTarget.value })} />
      <NumberField label={t("fps")} value={form.fps} min={1} placeholder={mixedWord("fps")} onInput={(e) => set({ fps: e.currentTarget.value })} />
      <NumberField label={t("frame width")} value={form.frame_w} min={1} placeholder={mixedWord("frame_w")} unit="px" stepper={false} onInput={(e) => set({ frame_w: e.currentTarget.value })} />
      <NumberField label={t("frame height")} value={form.frame_h} min={1} placeholder={mixedWord("frame_h")} unit="px" stepper={false} onInput={(e) => set({ frame_h: e.currentTarget.value })} />
    </div>
  );
}

type FileLinksProps = { rows: Array<CatalogAnimation | undefined>; files: FileChanges; onChange: (change: (now: FileChanges) => FileChanges) => void };

// The picked directions' sheet and animation file: their one file, or "mixed".
export function FileLinks({ rows, files, onChange }: FileLinksProps): JSX.Element {
  return (
    <>
      {FILE_LINES.map(([field, okKey, label, kinds]) => {
        const was = shared(rows, field);
        const now = files[field] ?? was;
        const ok = rows.find((row) => row && row[field] === now)?.[okKey];
        // A sheet's line names which of its animations the slot is; another sheet drops the name.
        const name = field === "sheet_ref" && !("anim_name" in files) ? shared(rows, "anim_name") : null;
        const plays = name && name !== "mixed" ? t("plays its animation {name}", { name }) : "";
        return (
          <LinkField key={field} label={tw(label)} kinds={kinds} title={t("choose the {what}", { what: tw(label) })}
            hint={now === "mixed" ? differText() : plays}
            value={now === "mixed" ? null : fileLink(now, ok)}
            onChange={(link) => onChange((before) => ({ ...before, [field]: link ? link.ref : "", ...(field === "sheet_ref" ? { anim_name: "" } : {}) }))} />
        );
      })}
    </>
  );
}

type StagesNoteProps = {
  stages: Stages;
  savedRows: CatalogAnimation[];
  canApprove: boolean;
  isApproved: boolean;
  onApprove: () => void;
  onOpenSet?: OpenSet;
};

// The stages of the linked frame set, and what to do next: approve once every one is done, or open the next.
export function StagesNote({ stages, savedRows, canApprove, isApproved, onApprove, onOpenSet }: StagesNoteProps): JSX.Element {
  const next: StageInfo | null = nextStage(stages);
  const isEveryStage = STAGES.every((st) => stages[st.id]);
  const source = savedRows.find((row) => row.source && row.source.stages)?.source;
  return (
    <div class="stack gap-8" role="group" aria-label={t("stages of the linked frame set")}>
      <div class="cat-stage-row">{STAGES.map((st) => <span key={st.id}
        class={"cat-stage" + (stages[st.id] ? " done" : next && next.id === st.id ? " next" : "")}>{st.label}</span>)}</div>
      {isEveryStage && !isApproved && (
        <div class="cat-stage-note">
          <span>{t("Every stage is done. Mark approved?")}</span>
          <button type="button" class="btn filled small" disabled={!canApprove} onClick={onApprove}>{t("mark approved")}</button></div>
      )}
      {next && next.step && source && onOpenSet && (
        <div class="cat-stage-note">
          <span>{t("Next: {step}", { step: next.label })}</span>
          <button type="button" class="btn tonal small"
            onClick={() => onOpenSet({ project_path: source.project, set: source.ref }, next.step ?? undefined)}>{t("open in {step} →", { step: next.stepName })}</button></div>
      )}
    </div>
  );
}
