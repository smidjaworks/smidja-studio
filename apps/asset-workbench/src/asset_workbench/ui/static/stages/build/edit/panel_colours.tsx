// The panel's colours tab (canvas 2026-11-13, F1): the set's colours as groups (colour_rows.tsx),
// what the look in hand does to the group picked (a colour to become, with or without its
// shading, then hue, saturation and lightness), the looks the game keeps, and the two ends: the
// look laid on this set in place, or on new sets. The canvas shows the look as it goes.

import type { JSX } from "preact";
import { useState } from "../../../vendor/hooks.module.js";
import { Chip } from "../../../ui/chip.js";
import { ColorBox } from "../../../ui/color_box.js";
import type { Sampler } from "../../../ui/color_box.js";
import { EmptyState } from "../../../ui/empty.js";
import { TextField } from "../../../ui/fields.js";
import { IconPalette, IconPipette, IconRefresh } from "../../../ui/icons.js";
import { Switch } from "../../../ui/toggles.js";
import { checkedOf } from "./inputs.js";
import { hexToRgb } from "./pixels.js";
import { hexOf, isStill, movedColour } from "./colour_math.js";
import type { Group, Move, Table } from "./colour_math.js";
import { joined, locked, nameOf, renamed, split } from "./colour_table.js";
import { ColourRows } from "./colour_rows.js";
import type { RowActs } from "./colour_rows.js";
import type { Colours, Look } from "./colours.js";
import { Body, Cap, Range } from "./panel_parts.js";
import { t, tn } from "../../../lib/i18n.js";

type OnSample = (sampler: Sampler | null) => void;

export type ColoursTabProps = {
  colours: Colours; busy: boolean; frameCount: number; makesSets: boolean; isSampling: boolean;
  palette: () => string[]; sample: OnSample; onHere: () => void; onNewSet: () => void;
};

export function coloursSummary(colours: Colours): string {
  const { table, moved } = colours;
  if (!table) return t("not found yet");
  const count = Object.keys(moved).length;
  return count ? tn(count, "{n} group moved", "{n} groups moved") : tn(table.groups.length, "{n} group", "{n} groups");
}

function rowActs(colours: Colours, table: Table): RowActs {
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

type HeadProps = { colours: Colours; table: Table; busy: boolean; isSampling: boolean; sample: OnSample };

// How much was found, the pipette that picks a group off the frame, and "find again".
function ColoursHead({ colours, table, busy, isSampling, sample }: HeadProps): JSX.Element {
  const arm = () => sample(isSampling ? null : {
    preview: (hex) => colours.light(colours.groupOf(hex)),
    take: (hex) => { colours.pick(colours.groupOf(hex)); colours.light(null); },
    cancel: () => colours.light(null),
  });
  return (
    <div class="colours-head">
      <span class="panel-hint">{tn(table.groups.length, "{n} group", "{n} groups")} · {tn(table.colours, "{n} colour", "{n} colours")} · {tn(table.frames, "{n} frame", "{n} frames")}</span>
      <button type="button" class={"icon-btn" + (isSampling ? " on" : "")} aria-pressed={isSampling} aria-label={t("pick a group from the frame")}
        title={isSampling ? t("click a pixel to pick its group · esc gives up") : t("pick a group from the frame")} onClick={arm}><IconPipette size="sm" /></button>
      <button type="button" class="icon-btn" disabled={busy} aria-label={t("find the colours again")}
        title={t("find the colours again: read every frame as it is now")} onClick={() => { colours.find(); }}><IconRefresh size="sm" /></button>
    </div>
  );
}

type KnobsProps = { group: Group; move: Move; onMove: (patch: Partial<Move>) => void; palette: () => string[]; sample: OnSample };

// What happens to the group picked.
function MoveKnobs({ group, move, onMove, palette, sample }: KnobsProps): JSX.Element {
  const hasTarget = move.target != null;
  return (
    <div class="colour-knobs">
      <Cap>{nameOf(group)}</Cap>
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
        checked={!move.flat} onChange={(event) => onMove({ flat: !checkedOf(event) })} />}
      <Range label={t("hue")} unit="°" min="-180" max="180" value={move.hue ?? 0} onInput={(hue) => onMove({ hue })} />
      <Range label={t("saturation")} unit="%" min="0" max="200" value={Math.round((move.saturation ?? 1) * 100)}
        onInput={(percent) => onMove({ saturation: percent / 100 })} />
      <Range label={t("lightness")} min="-100" max="100" value={move.lightness ?? 0} onInput={(lightness) => onMove({ lightness })} />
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

type LooksProps = { colours: Colours; busy: boolean };

// The looks the game keeps for this set and the sets made from the same source, and the look in
// hand kept as one.
function Looks({ colours, busy }: LooksProps): JSX.Element {
  const { looks, worn } = colours;
  const [name, setName] = useState("");
  const hasMoves = Object.keys(colours.moved).length > 0;
  const keep = () => colours.keepLook(name.trim()).then(() => setName(""));
  return (
    <div class="colour-looks">
      <Cap>{t("looks")}</Cap>
      {looks.length
        ? <div class="look-chips" role="group" aria-label={t("looks")}>
          {looks.map((look) =>
            <Chip key={look.name} className="look-chip" on={worn === look.name} title={t("made on {set}", { set: look.set })} onClick={() => colours.wear(look)}>
              <span class="look-dots">{lookColours(look).map((colour) => <i key={colour} style={`background:${colour}`}></i>)}</span>{look.name}
            </Chip>)}
        </div>
        : <p class="panel-hint">{t("none kept yet. A look is what happens to each group, kept by name for this set and its siblings.")}</p>}
      {worn && <button type="button" class="btn text small" disabled={busy} onClick={() => { colours.forgetLook(worn); }}>{t("forget {name}", { name: worn })}</button>}
      <div class="look-keep">
        <TextField bare label={t("look name")} placeholder={t("name the look")} value={name} onInput={(event) => setName(event.currentTarget.value)}
          onEnter={() => { if (hasMoves && name.trim()) keep(); }} />
        <button type="button" class="btn tonal small" disabled={busy || !hasMoves || !name.trim()} onClick={keep}>{t("keep as a look")}</button>
      </div>
    </div>
  );
}

type FootProps = Pick<ColoursTabProps, "colours" | "busy" | "frameCount" | "makesSets" | "onHere" | "onNewSet">;

function ColoursFoot({ colours, busy, frameCount, makesSets, onHere, onNewSet }: FootProps): JSX.Element {
  const isIdle = busy || !colours.paint;
  return (
    <div class="tab-foot">
      <Switch label={t("preview on the canvas")} title={t("hold O for the frame as it is")} checked={colours.isPreviewing}
        onChange={(event) => colours.setPreviewing(checkedOf(event))} />
      <div class="tab-foot pair">
        <button type="button" class="btn tonal" disabled={isIdle} onClick={onHere}
          title={t("recolour all {n} frames of this set in place; one undo step", { n: frameCount })}>{t("on this set")}</button>
        {makesSets && <button type="button" class="btn filled" disabled={isIdle} onClick={onNewSet}
          title={t("a new set of all {n} frames in these colours; this one stays as it is", { n: frameCount })}>{t("recolour · new set…")}</button>}
      </div>
    </div>
  );
}

// What the find left out or folded, said once under the rows.
function tableNote(table: Table): string {
  const merged = table.merged ? tn(table.merged, "{n} small group was folded into its nearest", "{n} small groups were folded into their nearest") : "";
  const reduced = table.reduced ? t("the set has more colours than are read one by one; they were gathered first") : "";
  return [merged, reduced].filter(Boolean).join(" · ");
}

export function ColoursTab(props: ColoursTabProps): JSX.Element {
  const { colours, busy, palette, sample } = props;
  const { table, picked } = colours;
  const isBusy = busy || colours.isFinding;
  if (!table || !table.groups.length) {
    return (
      <Body className="colours-section">
        <EmptyState inline icon={IconPalette} title={table ? t("no colours in this set") : t("the colours are not found yet")}
          action={<button type="button" class="btn filled small" disabled={isBusy || table === undefined} onClick={() => { colours.find(); }}>
            {colours.isFinding ? t("finding…") : t("find the colours")}</button>}>
          {t("Every frame is read and its colours gathered into groups by hue, so a robe or a skin can change as one.")}
        </EmptyState>
      </Body>
    );
  }
  const group = table.groups.find((each) => each.id === picked) || null;
  return (
    <Body className="colours-section">
      <ColoursHead colours={colours} table={table} busy={isBusy} isSampling={props.isSampling} sample={sample} />
      <ColourRows table={table} moves={colours.moves} picked={picked} busy={isBusy} acts={rowActs(colours, table)} />
      {tableNote(table) && <p class="panel-hint">{tableNote(table)}</p>}
      {group
        ? <MoveKnobs group={group} move={colours.moves[group.id] || {}} onMove={(patch) => colours.move(group.id, patch)} palette={palette} sample={sample} />
        : <p class="panel-hint">{t("pick a group to change it; hover one to see where it is.")}</p>}
      <Looks colours={colours} busy={isBusy} />
      <ColoursFoot {...props} busy={isBusy} />
    </Body>
  );
}
