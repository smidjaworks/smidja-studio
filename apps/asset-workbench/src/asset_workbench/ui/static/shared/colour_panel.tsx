// The colour work drawn (canvas 2026-11-13 F1; make from canvas 2026-11-15, 5A): the colours as
// groups (colour_rows.tsx), what the look in hand does to the group picked (a colour to become,
// with or without its shading, then hue, saturation and lightness) and the looks the game keeps.
// Edit's colours tab (stages/build/edit/panel_colours.tsx) puts it over its two ends, the
// recolour dialog (recolour_picture.tsx) beside the picture; the work itself is colour_work.ts.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { Chip } from "../ui/chip.js";
import { ColorBox } from "../ui/color_box.js";
import type { Sampler } from "../ui/color_box.js";
import { TextField } from "../ui/fields.js";
import { IconPipette, IconRefresh } from "../ui/icons.js";
import { TabCap } from "../ui/panel_tabs.js";
import { Slider } from "../ui/slider.js";
import { Switch } from "../ui/toggles.js";
import { hexOf, hexToRgb, isStill, movedColour } from "./colour_math.js";
import type { Group, Move, Table } from "./colour_math.js";
import { joined, locked, nameOf, renamed, split } from "./colour_table.js";
import { ColourRows } from "./colour_rows.js";
import type { RowActs } from "./colour_rows.js";
import type { ColourWork, Look } from "./colour_work.js";
import { t, tn } from "../lib/i18n.js";

export type OnSample = (sampler: Sampler | null) => void;

// `sample` (with `isSampling`) is the place's pipette, where it has pixels to pick from by one;
// `palette()` the colours a group may become; `words` what the place says in its own way.
export type ColourPanelProps = {
  colours: ColourWork; busy: boolean; palette: () => string[];
  sample?: OnSample; isSampling?: boolean; words?: PanelWords;
};
export type PanelWords = { refind?: string; noLooks?: string };

const valueOf = (event: Event): number => Number((event.currentTarget as HTMLInputElement).value);

function rowActs(colours: ColourWork, table: Table): RowActs {
  return {
    pick: colours.pick,
    light: colours.light,
    rename: (id, name) => { colours.change(renamed(table, id, name)); },
    lock: (id, isLocked) => { colours.change(locked(table, id, isLocked)); },
    join: (into, gone) => { colours.change(joined(table, into, gone)); },
    split: (id) => { colours.change(split(table, id)); },
    rest: colours.rest,
  };
}

// How much was found, in the head's words; the frames only where there is more than one.
function foundLine(table: Table): string {
  const parts = [tn(table.groups.length, "{n} group", "{n} groups"), tn(table.colours, "{n} colour", "{n} colours")];
  if (table.frames > 1) parts.push(tn(table.frames, "{n} frame", "{n} frames"));
  return parts.join(" · ");
}

type HeadProps = Pick<ColourPanelProps, "colours" | "busy" | "sample" | "isSampling" | "words"> & { table: Table };

// How much was found, the pipette that picks a group off the frame, and "find again".
function ColoursHead({ colours, table, busy, isSampling = false, sample, words }: HeadProps): JSX.Element {
  const arm = () => sample?.(isSampling ? null : {
    preview: (hex) => colours.light(colours.groupOf(hex)),
    take: (hex) => { colours.pick(colours.groupOf(hex)); colours.light(null); },
    cancel: () => colours.light(null),
  });
  return (
    <div class="colours-head">
      <span class="panel-hint">{foundLine(table)}</span>
      {sample && <button type="button" class={"icon-btn" + (isSampling ? " on" : "")} aria-pressed={isSampling} aria-label={t("pick a group from the frame")}
        title={isSampling ? t("click a pixel to pick its group · esc gives up") : t("pick a group from the frame")} onClick={arm}><IconPipette size="sm" /></button>}
      <button type="button" class="icon-btn" disabled={busy} aria-label={t("find the colours again")}
        title={words?.refind ?? t("find the colours again: read every frame as it is now")} onClick={() => { colours.find(); }}><IconRefresh size="sm" /></button>
    </div>
  );
}

type KnobsProps = { group: Group; move: Move; onMove: (patch: Partial<Move>) => void; palette: () => string[]; sample?: OnSample };

// What happens to the group picked.
function MoveKnobs({ group, move, onMove, palette, sample }: KnobsProps): JSX.Element {
  const hasTarget = move.target != null;
  return (
    <div class="colour-knobs">
      <TabCap>{nameOf(group)}</TabCap>
      {group.locked && <p class="panel-hint">{t("locked: unlock it to change it")}</p>}
      <div class="knob-row pill-row colour-target">
        <span class="row-label">{t("becomes")}</span>
        <span class="colour-target-pick">
          <ColorBox label={t("the colour the group becomes")} value={move.target ?? group.colour} palette={palette} onSample={sample}
            onInput={(event) => onMove({ target: event.currentTarget.value })} />
          {hasTarget && <button type="button" class="btn text small" onClick={() => onMove({ target: undefined })}>{t("clear")}</button>}
        </span>
      </div>
      {hasTarget && <Switch label={t("keep the shading")} title={t("each shade keeps its step in lightness; off fills the group with the one colour")}
        checked={!move.flat} onChange={(event) => onMove({ flat: !(event.currentTarget as HTMLInputElement).checked })} />}
      <Slider layout="row" label={t("hue")} unit="°" min="-180" max="180" value={move.hue ?? 0} onInput={(event) => onMove({ hue: valueOf(event) })} />
      <Slider layout="row" label={t("saturation")} unit="%" min="0" max="200" value={Math.round((move.saturation ?? 1) * 100)}
        onInput={(event) => onMove({ saturation: valueOf(event) / 100 })} />
      <Slider layout="row" label={t("lightness")} min="-100" max="100" value={move.lightness ?? 0} onInput={(event) => onMove({ lightness: valueOf(event) })} />
    </div>
  );
}

// What a look's moved groups become, a few of them, for its chip.
export function lookColours(look: Pick<Look, "groups" | "table">, most = 4): string[] {
  return look.table.groups
    .filter((group) => !isStill(look.groups[group.id]))
    .slice(0, most)
    .map((group) => hexOf(...movedColour(...hexToRgb(group.colour), group, look.groups[group.id])));
}

type LooksProps = Pick<ColourPanelProps, "colours" | "busy" | "words">;

// The looks the game keeps for what is in hand and what was made from the same source, and the
// look in hand kept as one.
function Looks({ colours, busy, words }: LooksProps): JSX.Element {
  const { looks, worn } = colours;
  const [name, setName] = useState("");
  const hasMoves = Object.keys(colours.moved).length > 0;
  const keep = () => colours.keepLook(name.trim()).then((kept) => { if (kept) setName(""); });
  return (
    <div class="colour-looks">
      <TabCap>{t("looks")}</TabCap>
      {looks.length
        ? <div class="look-chips" role="group" aria-label={t("looks")}>
          {looks.map((look) =>
            <Chip key={look.name} className="look-chip" on={worn === look.name} title={t("made on {set}", { set: look.picture ?? look.set })} onClick={() => colours.wear(look)}>
              <span class="look-dots">{lookColours(look).map((colour) => <i key={colour} style={`background:${colour}`}></i>)}</span>{look.name}
            </Chip>)}
        </div>
        : <p class="panel-hint">{words?.noLooks ?? t("none kept yet. A look is what happens to each group, kept by name for this set and its siblings.")}</p>}
      {worn && <button type="button" class="btn text small" disabled={busy} onClick={() => { colours.forgetLook(worn); }}>{t("forget {name}", { name: worn })}</button>}
      <div class="look-keep">
        <TextField bare label={t("look name")} placeholder={t("name the look")} value={name} onInput={(event) => setName(event.currentTarget.value)}
          onEnter={() => { if (hasMoves && name.trim()) keep(); }} />
        <button type="button" class="btn tonal small" disabled={busy || !hasMoves || !name.trim()} onClick={keep}>{t("keep as a look")}</button>
      </div>
    </div>
  );
}

// What the find left out or folded, said once under the rows.
function tableNote(table: Table): string {
  const merged = table.merged ? tn(table.merged, "{n} small group was folded into its nearest", "{n} small groups were folded into their nearest") : "";
  const reduced = table.reduced ? t("the set has many colours, so they were gathered into shades first; each group still changes as one") : "";
  return [merged, reduced].filter(Boolean).join(" · ");
}

// The work on groups that were found: the head, a row per group, the picked group's knobs, the looks.
export function ColourPanel({ colours, busy, palette, sample, isSampling, words }: ColourPanelProps): JSX.Element | null {
  const { table, picked } = colours;
  if (!table) return null;
  const group = table.groups.find((each) => each.id === picked) || null;
  return (
    <>
      <ColoursHead colours={colours} table={table} busy={busy} isSampling={isSampling} sample={sample} words={words} />
      <ColourRows table={table} moves={colours.moves} picked={picked} busy={busy} acts={rowActs(colours, table)} />
      {tableNote(table) && <p class="panel-hint">{tableNote(table)}</p>}
      {group
        ? <MoveKnobs group={group} move={colours.moves[group.id] || {}} onMove={(patch) => colours.move(group.id, patch)} palette={palette} sample={sample} />
        : <p class="panel-hint">{t("click a group to change it; hover one to see where it is.")}</p>}
      <Looks colours={colours} busy={busy} words={words} />
    </>
  );
}
