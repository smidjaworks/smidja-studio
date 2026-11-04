// The pick page's parts (pick.tsx): its head with the size chip, the knob row, the note on the
// picks that are off size, and the grid of frames with the keys that move through it.

import type { ComponentType, JSX } from "preact";
import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import * as api from "./api.js";
import { actionOf, chordOf } from "../../lib/keymap.js";
import { StageHead } from "./chrome.js";
import { IconCheck, IconChevronDown, IconChevronUp, IconFilm, IconWarn } from "../../ui/icons.js";
import { EmptyState } from "../../ui/empty.js";
import { tileInRow } from "../../lib/gridnav.js";
import { percent } from "./sizes.js";
import type { Survey } from "./sizes.js";
import { NumberField } from "../../ui/fields.js";
import { Select } from "../../ui/select.js";
import { Slider } from "./slider.js";
import { Switch } from "../../ui/toggles.js";
import { KEYS, cellClass, fmt, groupingSummary, sameSet, suggestedOf } from "./pick_model.js";
import type { PickFrame, Standing } from "./pick_model.js";
import type { CellActionProps, Mark, PickPage, ToolbarProps } from "./pick.js";

type Selection = Set<number>;
type GridAsk = {
  frames: PickFrame[]; shown: number[] | null;
  choose: (next: Selection | ((now: Selection) => Selection), follow?: boolean) => void; toggle: (i: number) => void;
};

// Where the cursor is in the grid, the frame enlarged, and the clicks and keys that move and pick.
export function usePickGrid({ frames, shown, choose, toggle }: GridAsk) {
  const [focus, setFocus] = useState(0);
  const [isEnlarged, setEnlarged] = useState(false);
  const lastClicked = useRef<number | null>(null);
  const grid = useRef<HTMLDivElement | null>(null);
  useEffect(() => {
    const cell = grid.current && (grid.current.children[focus] as HTMLElement | undefined); // the grid's children are its tiles
    if (cell) cell.focus({ preventScroll: false });
  }, [focus]);
  const onClick = (event: MouseEvent, i: number) => {
    if (event.shiftKey && lastClicked.current !== null) {
      const lo = Math.min(lastClicked.current, i);
      const hi = Math.max(lastClicked.current, i);
      choose((set) => {
        const next = new Set(set);
        for (let j = lo; j <= hi; j++) next.add(j);
        return next;
      });
    } else {
      toggle(i);
    }
    lastClicked.current = i;
    setFocus(i);
  };
  // A pick clicked in the tray: the grid scrolls to it and the cursor lands on it.
  const find = (i: number) => {
    const cell = grid.current && grid.current.children[i];
    if (cell) cell.scrollIntoView({ block: "center", behavior: "smooth" });
    setFocus(i);
  };
  const onGridKey = (event: KeyboardEvent) => gridKey(event, { frames, shown, toggle, focus, setFocus, isEnlarged, setEnlarged, grid });
  return { focus, setFocus, isEnlarged, setEnlarged, grid, onClick, find, onGridKey };
}

type GridKeyAsk = Pick<GridAsk, "frames" | "shown" | "toggle"> & {
  focus: number; setFocus: (at: number | ((now: number) => number)) => void;
  isEnlarged: boolean; setEnlarged: (on: boolean) => void; grid: { current: HTMLDivElement | null };
};

// Arrows move through the frames drawn, space or Enter picks, the enlarge key enlarges.
function gridKey(event: KeyboardEvent, { frames, shown, toggle, focus, setFocus, isEnlarged, setEnlarged, grid }: GridKeyAsk) {
  if (isEnlarged) return; // the lightbox has the keys
  // A frame the filter hides is not drawn, so the keys step over it.
  const isDrawn = (i: number) => !shown || shown.includes(i);
  if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
    event.preventDefault();
    const step = event.key === "ArrowLeft" ? -1 : 1;
    setFocus((at) => {
      for (let i = at + step; i >= 0 && i < frames.length; i += step) if (isDrawn(i)) return i;
      return at;
    });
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
  }
}

type PickHeadProps = { pick: PickPage; folder: string; standing: Standing | null };

// The title, how many are picked with the height chip, and back to suggestions or clear.
export function PickHead({ pick, folder, standing }: PickHeadProps): JSX.Element {
  const { frames, selected, size, choose } = pick;
  const count = selected.size;
  const suggested = suggestedOf(frames);
  const isOffSuggestions = frames.length > 0 && !sameSet(selected, suggested);
  return (
    <StageHead
      title="pick candidates"
      count={<><span title={KEYS}>{count} of {frames.length} picked</span>{size.survey && <> <SizeChip survey={size.survey}
        offCount={size.offIndices.length} isPicked={count > 0} standing={standing} /></>}</>}
      folder={folder}
      actions={<>{isOffSuggestions && <button class="btn text"
          title="pick the frame each run would give up, and follow the knobs again"
          onClick={() => choose(suggested, true)}>back to suggestions</button>}
        <button class="btn tonal" disabled={!count} onClick={() => choose(new Set())}>clear</button></>}
    />
  );
}

type SizeChipProps = { survey: Survey; offCount: number; isPicked: boolean; standing: Standing | null };

function SizeChip({ survey, offCount, isPicked, standing }: SizeChipProps): JSX.Element {
  const which = isPicked ? "the picks" : "every frame";
  return (
    <span class={"size-chip" + (offCount ? " warn" : "")}
      title={standing
        ? `the character's height in ${which}, against ${standing.name}'s ${standing.height} px`
        : `the character's height in ${which}, against their median of ${survey.target} px`}>
      height {survey.min === survey.max ? survey.min : `${survey.min}–${survey.max}`} px{offCount ? ` · ${offCount} off size` : ""}{standing ? ` · ${standing.name} ${standing.height}` : ""}
    </span>
  );
}

// The grouping knobs (folded behind their summary), the host's toolbar, and the thumbnail size.
export function PickKnobsRow({ pick, Toolbar }: { pick: PickPage; Toolbar: ComponentType<ToolbarProps> | null }): JSX.Element {
  const { knobs: { knobs, set: setKnob }, view, setView, frames, selected, choose } = pick;
  const isOpen = view.grouping && knobs.unique;
  return (
    <div class="knobs">
      <Switch label="near-duplicates" title="end a run when the picture stops looking the same" checked={knobs.unique}
        // the Switch's change comes from its checkbox
        onChange={(e) => setKnob("unique", (e.currentTarget as HTMLInputElement).checked)} />
      <Select label="keep" title="which frame of a run to keep" value={knobs.pick} options={["first", "middle", "sharpest"]}
        onChange={(e) => setKnob("pick", e.currentTarget.value as typeof knobs.pick)} /* the options are the knob's values */ />
      <button type="button" class="btn text grouping-toggle" aria-label="run grouping"
        aria-expanded={isOpen} disabled={!knobs.unique}
        title={knobs.unique ? "what ends a run" : "frames are not grouped into runs while near-duplicates is off"}
        onClick={() => setView("grouping", !view.grouping)}>
        {groupingSummary(knobs)} {isOpen ? <IconChevronUp size="sm" /> : <IconChevronDown size="sm" />}
      </button>
      {Toolbar && <Toolbar frames={frames} selected={selected} setSelected={choose} />}
      <span class="grow"></span>
      <Slider label="size" title="thumbnail size" min="80" max="320"
        value={view.zoom} onInput={(e) => setView("zoom", Number(e.currentTarget.value))} />
      {isOpen && <GroupingKnobs pick={pick} />}
    </div>
  );
}

// What ends a run: the hash distance, what a frame is measured against, and scene cuts.
function GroupingKnobs({ pick }: { pick: PickPage }): JSX.Element {
  const { knobs, set: setKnob } = pick.knobs;
  return (
    <div class="knobs-more" role="group" aria-label="run grouping knobs">
      <Slider label="t" title="hash distance that ends a run" min="0" max="64"
        value={knobs.threshold}
        onInput={(e) => setKnob("threshold", Number(e.currentTarget.value))} />
      <Select label="compare" title="what each frame is measured against"
        value={knobs.compare} options={["last", "first", "all"]}
        onChange={(e) => setKnob("compare", e.currentTarget.value as typeof knobs.compare)} /* the options are the knob's values */ />
      <Switch label="scenes" title="end a run on a scene cut"
        checked={knobs.scenes}
        // the Switch's change comes from its checkbox
        onChange={(e) => setKnob("scenes", (e.currentTarget as HTMLInputElement).checked)} />
      <NumberField label="cut" title="histogram distance that counts as a cut"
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
    const way = frame.drift < 0 ? "shorter" : "taller";
    return <><b>Pick {at + 1} is {Math.abs(Math.round(frame.drift * 100))}% {way} than the rest.</b>
      In the animation the character would {frame.drift < 0 ? "shrink" : "grow"} for one frame. The picks as a group span {spread}.</>;
  }
  return <><b>{offIndices.length} picks are off size.</b>
    In the animation the character would change size between frames. The picks as a group span {spread}, against {standing ? `${standing.name}'s ${survey.target} px` : `a median of ${survey.target} px`}.</>;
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
        title="show only the frames that are off size" onClick={() => settings.setOffOnly(!settings.isOffOnly)}>
        off size <b>{size.offIndices.length}</b>
      </button>
      <Switch label="normalise on save"
        title="after the picks are saved, edit opens on the normalise dialog for them"
        // the Switch's change comes from its checkbox
        checked={settings.isNormalising} onChange={(e) => settings.setNormalising((e.currentTarget as HTMLInputElement).checked)} />
    </div>
  );
}

type PickGridProps = { pick: PickPage; revision: string; marks: Record<number, Mark> | null; CellAction: ComponentType<CellActionProps> | null };

export function PickGrid({ pick, revision, marks, CellAction }: PickGridProps): JSX.Element {
  const { frames, grid, view } = pick;
  if (!frames.length) {
    return <EmptyState icon={IconFilm} title="no frames found in this folder">Pick reads the PNGs in the set's folder; this
      one has none. Import frames or a video into the set.</EmptyState>;
  }
  return (
    <div class="grid" ref={grid.grid} tabIndex={0} onKeyDown={grid.onGridKey} title={KEYS} style={`--cell: ${view.zoom}px`}>
      {frames.map((frame, i) => <PickCell key={i} pick={pick} index={i} frame={frame} revision={revision}
        mark={marks && marks[i]} CellAction={CellAction} />)}
    </div>
  );
}

type PickCellProps = { pick: PickPage; index: number; frame: PickFrame; revision: string; mark: Mark | null | undefined; CellAction: ComponentType<CellActionProps> | null };

function PickCell({ pick, index: i, frame, revision, mark, CellAction }: PickCellProps): JSX.Element {
  const { selected, shown, size, grid, view } = pick;
  const drift = size.driftOf(i);
  return (
    <div class={cellClass(frame, selected.has(i), !!mark, !!shown && !shown.includes(i))}
      tabIndex={-1}
      title={`${frame.name} - run ${frame.group} of ${frame.group_size} - sharpness ${frame.sharpness}`}
      onClick={(event) => grid.onClick(event, i)}
      onDblClick={() => { grid.setFocus(i); grid.setEnlarged(true); }}>
      <img loading="lazy" draggable={false} alt={frame.name}
        src={api.pick.thumbUrl(i, Math.min(640, Math.round(view.zoom * 2)), revision)} />
      <span class="badge">
        run {frame.group} ×{frame.group_size} · {fmt(frame.sharpness)}
      </span>
      <span class="mark" title="suggested, not picked"></span>
      {selected.has(i) && <span class="cell-tick" aria-hidden="true"><IconCheck size="xs" stroke={3} /></span>}
      {/* a frame with a drift is in a survey */}
      {drift && drift.off &&
        <span class="size-chip warn size-badge" title={`${size.heights[i]} px against a median of ${size.survey!.target} px`}>
          {size.heights[i]} px · {percent(drift.drift)}</span>}
      {mark && <span class="flag" title={mark.title || ""}>{mark.text}</span>}
      {CellAction && <span class="cell-open"><CellAction index={i} frame={frame} /></span>}
    </div>
  );
}
