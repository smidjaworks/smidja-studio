// The pick page's parts (pick.tsx): its head with the size chip, the knob row, the note on the
// picks that are off size, and the grid of frames with the keys that move through it.

import type { ComponentType, JSX } from "preact";
import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import * as api from "./api.js";
import { actionOf, chordOf } from "../../lib/keymap.js";
import { StageHead } from "./chrome.js";
import { IconCheck, IconChevronDown, IconChevronUp, IconFilm, IconWarn } from "../../ui/icons.js";
import { EmptyState, Loading } from "../../ui/empty.js";
import { tileInRow } from "../../lib/gridnav.js";
import { useRangePick } from "../../lib/range_pick.js";
import { percent } from "./sizes.js";
import type { Survey } from "./sizes.js";
import { NumberField } from "../../ui/fields.js";
import { Select } from "../../ui/select.js";
import { Slider } from "../../ui/slider.js";
import { Switch } from "../../ui/toggles.js";
import { HelpTip } from "../../ui/help_tip.js";
import { cellClass, fmt, groupingSummary, sameSet, suggestedOf } from "./pick_model.js";
import type { PickFrame, Standing } from "./pick_model.js";
import { CountKnobs, PickBy, StretchBand } from "./pick_count.js";
import type { CellActionProps, Mark, PickPage, ToolbarProps } from "./pick.js";
import { t } from "../../lib/i18n.js";
import { Thumb } from "../../shared/thumb.js";

type Selection = Set<number>;
type GridAsk = {
  frames: PickFrame[]; shown: number[] | null;
  choose: (next: Selection | ((now: Selection) => Selection), follow?: boolean) => void; toggle: (i: number) => void;
};

// Where the cursor is in the grid, the frame enlarged, the picks viewed, and the clicks and keys
// that move and pick.
export function useFrameGrid({ frames, shown, choose, toggle }: GridAsk) {
  const [focus, setFocus] = useState(0);
  const [isEnlarged, setEnlarged] = useState(false);
  const grid = useRef<HTMLDivElement | null>(null);
  useEffect(() => {
    const cell = grid.current && (grid.current.children[focus] as HTMLElement | undefined); // the grid's children are its tiles
    if (cell) cell.focus({ preventScroll: false });
  }, [focus]);
  // A shift-click's range is by frame number, the hidden frames between the two included.
  const pick = useRangePick((i: number) => i, {
    plain: "toggle",
    onToggle: toggle,
    onRange: (range) => choose((set) => new Set([...set, ...range])),
  });
  const onClick = (event: MouseEvent, i: number) => {
    pick.click(i, event, frames.map((_, at) => at));
    setFocus(i);
  };
  // A pick clicked in the tray (or found from the picks viewer): the grid scrolls to it and the
  // cursor lands on it, focused even when it was there already.
  const find = (i: number) => {
    const cell = grid.current && (grid.current.children[i] as HTMLElement | undefined); // the grid's children are its tiles
    if (cell) {
      cell.scrollIntoView({ block: "center", behavior: "smooth" });
      cell.focus({ preventScroll: true });
    }
    setFocus(i);
  };
  // Every frame drawn picked, beside the picks there are: with no filter on, every frame.
  const pickAll = () => choose((set) => new Set([...set, ...drawnOf(frames, shown)]));
  // The pick the picks viewer is open at (an index into the picks), or null while it is shut.
  const [viewing, setViewing] = useState<number | null>(null);
  const isCovered = isEnlarged || viewing !== null;
  const onGridKey = (event: KeyboardEvent) => gridKey(event, { frames, shown, toggle, pickAll, focus, setFocus, isCovered, setEnlarged, grid });
  return { focus, setFocus, isEnlarged, setEnlarged, viewing, setViewing, grid, onClick, find, pickAll, onGridKey };
}

// The frames the grid draws, by index: all of them, or those a filter shows.
export const drawnOf = (frames: PickFrame[], shown: number[] | null): number[] => (shown ? shown : frames.map((_, i) => i));

// The frame drawn before or after `at` (`step` -1 or 1), stepping over those a filter hides; `at` when there is none.
export function nextDrawn(at: number, step: number, count: number, shown: number[] | null): number {
  for (let i = at + step; i >= 0 && i < count; i += step) if (!shown || shown.includes(i)) return i;
  return at;
}

type GridKeyAsk = Pick<GridAsk, "frames" | "shown" | "toggle"> & {
  pickAll: () => void;
  focus: number; setFocus: (at: number | ((now: number) => number)) => void;
  isCovered: boolean; setEnlarged: (on: boolean) => void; grid: { current: HTMLDivElement | null };
};

// Arrows move through the frames drawn, space or Enter picks, the enlarge key enlarges.
function gridKey(event: KeyboardEvent, { frames, shown, toggle, pickAll, focus, setFocus, isCovered, setEnlarged, grid }: GridKeyAsk) {
  if (isCovered) return; // the lightbox or the picks viewer has the keys
  // A frame the filter hides is not drawn, so the keys step over it.
  const isDrawn = (i: number) => !shown || shown.includes(i);
  if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
    event.preventDefault();
    const step = event.key === "ArrowLeft" ? -1 : 1;
    setFocus((at) => nextDrawn(at, step, frames.length, shown));
  } else if (event.key === "ArrowUp" || event.key === "ArrowDown") {
    event.preventDefault();
    const cells = grid.current!.children; // the keys reach the grid only while it is drawn
    // The frame drawn above or below, which is not a column count away once some are hidden.
    if (!isDrawn(focus)) {
      // The filter hid the frame the cursor was on: start from the first one shown.
      const first = frames.findIndex((_, i) => isDrawn(i));
      if (first >= 0) setFocus(first);
      return;
    }
    const from = cells[focus];
    const to = from && tileInRow(cells, from, event.key === "ArrowUp" ? -1 : 1);
    if (to) setFocus(Array.prototype.indexOf.call(cells, to));
  } else if (event.key === " " || event.key === "Enter") {
    event.preventDefault();
    toggle(focus);
  } else if (actionOf("pick", chordOf(event)) === "enlarge") {
    setEnlarged(true);
  } else if (actionOf("pick", chordOf(event)) === "pickAll") {
    event.preventDefault();
    pickAll();
  }
}

type PickHeadProps = { pick: PickPage; folder: string; standing: Standing | null };

// The title, how many are picked with the height chip, and back to suggestions, every frame, or clear.
export function PickHead({ pick, folder, standing }: PickHeadProps): JSX.Element {
  const { frames, selected, size, choose, shown, grid } = pick;
  const count = selected.size;
  const isAllPicked = drawnOf(frames, shown).every((i) => selected.has(i));
  const suggested = suggestedOf(frames);
  const isOffSuggestions = frames.length > 0 && !sameSet(selected, suggested);
  return (
    <StageHead
      title={t("pick candidates")}
      count={<><span>{t("{n} of {count} picked", { n: count, count: frames.length })}</span>{size.survey && <> <SizeChip survey={size.survey}
        offCount={size.offIndices.length} isPicked={count > 0} standing={standing} /></>}</>}
      folder={folder}
      actions={<>{isOffSuggestions && <button type="button" class="btn text"
          title={t("pick the suggested frames again, and follow the knobs")}
          onClick={() => choose(suggested, true)}>{t("back to suggestions")}</button>}
        <button type="button" class="btn tonal" disabled={!frames.length || isAllPicked} title={t("pick every frame shown (ctrl+A)")}
          onClick={grid.pickAll}>{t("select all")}</button>
        <button type="button" class="btn tonal" disabled={!count} onClick={() => choose(new Set())}>{t("deselect")}</button></>}
    />
  );
}

type SizeChipProps = { survey: Survey; offCount: number; isPicked: boolean; standing: Standing | null };

function SizeChip({ survey, offCount, isPicked, standing }: SizeChipProps): JSX.Element {
  const which = isPicked ? t("the picks") : t("every frame");
  const span = survey.min === survey.max ? String(survey.min) : `${survey.min}–${survey.max}`;
  return (
    <span class={"size-chip" + (offCount ? " warn" : "")}
      title={standing
        ? t("the character's height in {which}, against {name}'s {height} px", { which, name: standing.name, height: standing.height })
        : t("the character's height in {which}, against their median of {n} px", { which, n: survey.target })}>
      {t("height {span} px", { span })}{offCount ? " · " + t("{n} off size", { n: offCount }) : ""}{standing ? ` · ${standing.name} ${standing.height}` : ""}
    </span>
  );
}

// Never suggesting a frame blurrier than the frames near it (frame-picker's --skip-blur); its "?"
// says the guide's section on it, as near-duplicates' "?" says how the suggestion is made. With
// near-duplicates off every frame is suggested, so it is greyed (the stage skips nothing then).
function SkipBlur({ pick }: { pick: PickPage }): JSX.Element {
  const { knobs, set: setKnob } = pick.knobs;
  return (
    <>
      <Switch label={t("skip blurred")} disabled={!knobs.unique} checked={knobs.skip_blur}
        title={knobs.unique ? t("never suggest a frame blurrier than the frames near it") : t("every frame is suggested while near-duplicates is off")}
        // the Switch's change comes from its checkbox
        onChange={(e) => setKnob("skip_blur", (e.currentTarget as HTMLInputElement).checked)} />
      <HelpTip title={t("skip blurred")} guide={{ page: "app-pick", anchor: "skipping-blurred-frames" }} />
    </>
  );
}

// Picking what differs: whether frames group into runs, which frame a run gives, and the grouping
// knobs' summary, which unfolds them.
function DifferenceKnobs({ pick, isOpen }: { pick: PickPage; isOpen: boolean }): JSX.Element {
  const { knobs: { knobs, set: setKnob }, view, setView } = pick;
  return (
    <>
      <Switch label={t("near-duplicates")} title={t("end a run when the picture stops looking the same")} checked={knobs.unique}
        // the Switch's change comes from its checkbox
        onChange={(e) => setKnob("unique", (e.currentTarget as HTMLInputElement).checked)} />
      <HelpTip title={t("near-duplicates")} guide={{ page: "app-pick", anchor: "how-runs-are-made" }} />
      <Select label={t("keep")} title={t("which frame of a run to keep")} value={knobs.pick} options={["first", "middle", "sharpest"]}
        onChange={(e) => setKnob("pick", e.currentTarget.value as typeof knobs.pick)} /* the options are the knob's values */ />
      <SkipBlur pick={pick} />
      <button type="button" class="btn text grouping-toggle" aria-label={t("run grouping")}
        aria-expanded={isOpen} disabled={!knobs.unique}
        title={knobs.unique ? t("what ends a run") : t("frames are not grouped into runs while near-duplicates is off")}
        onClick={() => setView("grouping", !view.grouping)}>
        {groupingSummary(knobs)} {isOpen ? <IconChevronUp size="sm" /> : <IconChevronDown size="sm" />}
      </button>
    </>
  );
}

// How the suggestions are made and its knobs, the host's toolbar, and the thumbnail size.
export function PickKnobsRow({ pick, revision, Toolbar }: { pick: PickPage; revision: string; Toolbar: ComponentType<ToolbarProps> | null }): JSX.Element {
  const { knobs: { knobs }, view, setView, frames, selected, choose } = pick;
  const isCount = knobs.by === "count";
  const isOpen = !isCount && view.grouping && knobs.unique;
  return (
    <div class="knobs">
      <PickBy pick={pick} />
      {isCount ? <CountKnobs pick={pick} /> : <DifferenceKnobs pick={pick} isOpen={isOpen} />}
      {Toolbar && <Toolbar frames={frames} revision={revision} selected={selected} setSelected={choose} />}
      <span class="grow"></span>
      <Slider label={t("size")} title={t("thumbnail size")} min="80" max="320"
        value={view.zoom} onInput={(e) => setView("zoom", Number(e.currentTarget.value))} />
      {isOpen && <GroupingKnobs pick={pick} />}
      {isCount && <StretchBand pick={pick} revision={revision} />}
    </div>
  );
}

// What ends a run: the hash distance, what a frame is measured against, and scene cuts.
function GroupingKnobs({ pick }: { pick: PickPage }): JSX.Element {
  const { knobs, set: setKnob } = pick.knobs;
  return (
    <div class="knobs-more" role="group" aria-label={t("run grouping knobs")}>
      <Slider label="t" title={t("hash distance that ends a run")} min="0" max="64"
        value={knobs.threshold}
        onInput={(e) => setKnob("threshold", Number(e.currentTarget.value))} />
      <Select label={t("compare")} title={t("what each frame is measured against")}
        value={knobs.compare} options={["last", "first", "all"]}
        onChange={(e) => setKnob("compare", e.currentTarget.value as typeof knobs.compare)} /* the options are the knob's values */ />
      <Switch label={t("scenes")} title={t("end a run on a scene cut")}
        checked={knobs.scenes}
        // the Switch's change comes from its checkbox
        onChange={(e) => setKnob("scenes", (e.currentTarget as HTMLInputElement).checked)} />
      <NumberField label={t("cut")} title={t("histogram distance that counts as a cut")}
        min="0" max="1" step="0.01" value={knobs.scene_threshold}
        onInput={(e) => setKnob("scene_threshold", Number(e.currentTarget.value))} />
    </div>
  );
}

// What the advisory says about the picks that are off size, in a sentence.
function SizeAdvice({ survey, offIndices, picked, standing }: { survey: Survey; offIndices: number[]; picked: number[]; standing: Standing | null }): JSX.Element {
  const spread = `${survey.min}–${survey.max} px`;
  if (offIndices.length === 1) {
    const at = picked.indexOf(offIndices[0]);
    const frame = survey.frames[at];
    const params = { n: at + 1, pct: Math.abs(Math.round(frame.drift * 100)), spread };
    return frame.drift < 0
      ? <><b>{t("Pick {n} is {pct}% shorter than the rest.", params)}</b>{" "}
        {t("In the animation the character would shrink for one frame. The picks as a group span {spread}.", params)}</>
      : <><b>{t("Pick {n} is {pct}% taller than the rest.", params)}</b>{" "}
        {t("In the animation the character would grow for one frame. The picks as a group span {spread}.", params)}</>;
  }
  return <><b>{t("{n} picks are off size.", { n: offIndices.length })}</b>{" "}
    {standing
      ? t("In the animation the character would change size between frames. The picks as a group span {spread}, against {name}'s {n} px.", { spread, name: standing.name, n: survey.target })
      : t("In the animation the character would change size between frames. The picks as a group span {spread}, against a median of {n} px.", { spread, n: survey.target })}</>;
}

// The note on the picks that are off size: what it means, the filter, and normalising on save.
export function SizeNote({ pick, standing }: { pick: PickPage; standing: Standing | null }): JSX.Element {
  const { size, settings } = pick;
  return (
    <div class="size-note" role="note">
      <IconWarn size="xl" />
      {/* the note shows only with a survey */}
      <div class="grow"><SizeAdvice survey={size.survey!} offIndices={size.offIndices} picked={size.scope} standing={standing} /></div>
      <button type="button" class={"size-chip filter" + (settings.isOffOnly ? " on" : "")} aria-pressed={settings.isOffOnly}
        title={t("show only the frames that are off size")} onClick={() => settings.setOffOnly(!settings.isOffOnly)}>
        {t("off size")} <b>{size.offIndices.length}</b>
      </button>
      <Switch label={t("normalise on save")}
        title={t("after the picks are saved, edit opens on the normalise dialog for them")}
        // the Switch's change comes from its checkbox
        checked={settings.isNormalising} onChange={(e) => settings.setNormalising((e.currentTarget as HTMLInputElement).checked)} />
    </div>
  );
}

// `onMenu`: a right-click on a frame (pick_menu.tsx).
type OnMenu = (event: MouseEvent, index: number) => void;
type FrameGridProps = { pick: PickPage; revision: string; marks: Record<number, Mark> | null; CellAction: ComponentType<CellActionProps> | null; onMenu?: OnMenu };

export function FrameGrid({ pick, revision, marks, CellAction, onMenu }: FrameGridProps): JSX.Element {
  const { frames, grid, view, isReading } = pick;
  // Until the folder is read there are no frames yet, which is not the same as none.
  if (isReading) return <Loading>{t("reading the frames…")}</Loading>;
  if (!frames.length) {
    return <EmptyState icon={IconFilm} title={t("no frames found in this folder")}>{t("Pick reads the PNGs in the set's folder; this one has none. Import frames or a video into the set.")}</EmptyState>;
  }
  return (
    <div class="grid" ref={grid.grid} tabIndex={0} onKeyDown={grid.onGridKey} style={`--cell: ${view.zoom}px`}
      role="listbox" aria-multiselectable="true" aria-label={t("frames")}>
      {frames.map((frame, i) => <PickCell key={i} pick={pick} index={i} frame={frame} revision={revision}
        mark={marks && marks[i]} CellAction={CellAction} onMenu={onMenu} />)}
    </div>
  );
}

type PickCellProps = { pick: PickPage; index: number; frame: PickFrame; revision: string; mark: Mark | null | undefined; CellAction: ComponentType<CellActionProps> | null; onMenu?: OnMenu };

function PickCell({ pick, index: i, frame, revision, mark, CellAction, onMenu }: PickCellProps): JSX.Element {
  const { selected, shown, size, grid, view } = pick;
  const drift = size.driftOf(i);
  const isByRun = pick.knobs.knobs.by !== "count";
  const facts = { name: frame.name, group: frame.group, size: frame.group_size, sharpness: frame.sharpness };
  return (
    <div class={cellClass(frame, selected.has(i), !!mark, !!shown && !shown.includes(i), isByRun)}
      tabIndex={-1} role="option" aria-selected={selected.has(i)} aria-label={frame.name}
      title={isByRun ? t("{name} - run {group} of {size} - sharpness {sharpness}", facts) : t("{name} - sharpness {sharpness}", facts)}
      onClick={(event) => grid.onClick(event, i)}
      onContextMenu={onMenu ? (event) => onMenu(event, i) : undefined}
      onDblClick={() => { grid.setFocus(i); grid.setEnlarged(true); }}>
      <Thumb draggable={false} alt={frame.name}
        src={api.pick.thumbUrl(i, Math.min(640, Math.round(view.zoom * 2)), revision)} />
      <span class="thumb-badge">
        {isByRun ? t("run {group} ×{size} · {sharpness}", { ...facts, sharpness: fmt(frame.sharpness) }) : fmt(frame.sharpness)}
      </span>
      <span class="mark" title={t("suggested, not picked")}></span>
      {selected.has(i) && <span class="cell-tick" aria-hidden="true"><IconCheck size="xs" stroke={3} /></span>}
      {/* a frame with a drift is in a survey */}
      {drift && drift.off &&
        <span class="size-chip warn size-badge" title={t("{height} px against a median of {n} px", { height: size.heights[i], n: size.survey!.target })}>
          {size.heights[i]} px · {percent(drift.drift)}</span>}
      {mark && <span class="flag" title={mark.title || ""}>{mark.text}</span>}
      {CellAction && <span class="cell-open"><CellAction index={i} frame={frame} /></span>}
    </div>
  );
}
