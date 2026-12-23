// The filmstrip under the workspace, by hand and with AI (canvas 6rWxswnqEiCdUcnMXLvfmu, A): its head
// (film_head.tsx) over one cell per frame. A cell is the picture, bare but for a chip of what the
// frame carries (anchors, hand work), showing the edited pixels once the frame has been touched and
// the server's thumbnail until then; under it a tick that checks it, its number and the character's
// height. The open frame is always scrolled into view, whatever opened it: a key, the play, a step of
// the history. A shift-click checks the range from the last frame checked. A right click is the
// frame's menu (`onMenu`, menus.tsx).

import type { JSX } from "preact";
import { useEffect, useRef } from "../../../vendor/hooks.module.js";
import { routes } from "./routes.js";
import { IconBrush, IconCheck, IconDiamond } from "../../../ui/icons.js";
import { FilmHead } from "./film_head.js";
import type { FilmHeights } from "./film_head.js";
import type { FilmPlay } from "./film_play.js";
import type { FrameEntry, Survey } from "./live.js";
import type { Frame, HeldFrames, Point } from "./model/types.js";
import type { MenuButtonType } from "./panel_anchors.js";
import { touched } from "./store.js";
import type { StrayFrame } from "./strays.js";
import { percent } from "../sizes.js";
import * as api from "../../../lib/api.js";
import { toggled } from "../../../lib/collections.js";
import { pad } from "../../../lib/format.js";
import { useRangePick } from "../../../lib/range_pick.js";
import { t, tn } from "../../../lib/i18n.js";

type FrameHeight = Survey["frames"][number];

type FilmstripProps = {
  frames: FrameEntry[];
  // The store's map of loaded frames, read for the pictures and the hand work.
  held: HeldFrames;
  revision: string | undefined;
  active: number;
  checked: Set<number>;
  setChecked: StateSetter<Set<number>>;
  // The frames cleaned here, a key or hand work on them.
  cleaned: Set<number>;
  // The frames that carry anchors.
  marks: Set<number>;
  onSelect: (index: number) => void;
  onMenu: (index: number, at: Point) => void;
  film: FilmPlay;
  heights: FilmHeights;
  MenuButton: MenuButtonType | null;
  // The new pictures not saved yet, by frame (redraw/): shown in their frames' places.
  redrawn?: Map<number, string> | null;
  // What the strays tab found in each frame it looked at; empty while the tab is not on screen.
  strays: Map<number, StrayFrame>;
};

// A frame picked is known by its index.
const ownKey = (index: number): number => index;

const numberText = (index: number): string => pad(index + 1, 3);

// What the frame carries, over its picture's corner: anchors, hand work.
function CellMarks({ hasAnchors, isWorked }: { hasAnchors: boolean; isWorked: boolean }): JSX.Element | null {
  if (!hasAnchors && !isWorked) return null;
  return (
    <span class="film-marks">
      {hasAnchors && <span class="has-anchors" title={t("this frame carries anchors")}><IconDiamond size="xs" /></span>}
      {isWorked && <span class="has-work" title={t("this frame was changed here")}><IconBrush size="xs" /></span>}
    </span>
  );
}

// The character's height in the frame; off the set's, which way it is off.
function CellHeight({ size }: { size: FrameHeight }): JSX.Element | null {
  if (!(size.height > 0)) return null;
  const title = size.off ? t("the character is {n} px here, {pct} of the set", { n: size.height, pct: percent(size.drift) })
    : t("the character's height in this frame");
  return <span class="film-height" title={title}>{size.off ? (size.drift < 0 ? "↓" : "↑") : ""}{size.height}</span>;
}

type FilmCellProps = {
  frame: FrameEntry; loaded: Frame | undefined; revision: string | undefined; isOpen: boolean; isChecked: boolean;
  size: FrameHeight | null; hasAnchors: boolean; redrawn: string | undefined; strays: number | undefined;
  onClick: (event: MouseEvent) => void; onCheck: (event: MouseEvent) => void; onMenu: (at: Point) => void;
};

function FilmCell({ frame, loaded, revision, isOpen, isChecked, size, hasAnchors, redrawn, strays, onClick, onCheck, onMenu }: FilmCellProps): JSX.Element {
  const picture = redrawn ? api.generate.thumbUrl(redrawn, 128) : loaded && loaded.thumb ? loaded.thumb : routes.sourceUrl(frame.index, 128, revision);
  return (
    <div class={"film-tile" + (isOpen ? " on" : "") + (isChecked ? " checked" : "") + (size && size.off ? " off" : "") + (redrawn ? " new" : "")}
      title={frame.name} onClick={onClick} onContextMenu={(event) => { event.preventDefault(); onMenu({ x: event.clientX, y: event.clientY }); }}>
      <span class="film-pic">
        <img src={picture} alt={frame.name} draggable={false} loading="lazy" />
        {redrawn && <span class="film-new" title={t("a new frame, not saved yet")}>{t("new")}</span>}
        {strays !== undefined && <span class="hud-chip film-strays" title={tn(strays, "{n} stray on this frame", "{n} strays on this frame")}>{strays}</span>}
        <CellMarks hasAnchors={hasAnchors} isWorked={!!loaded && (touched(loaded) || !!loaded.sourceOp)} />
      </span>
      <span class="film-cap">
        <button type="button" class={"tile-check" + (isChecked ? " on" : "")} aria-pressed={isChecked}
          title={isChecked ? t("uncheck frame {n}", { n: frame.index + 1 }) : t("check frame {n}", { n: frame.index + 1 })} onClick={onCheck}>
          {isChecked && <IconCheck size="xs" />}
        </button>
        <span class="tile-num">{numberText(frame.index)}</span>
        {size && <CellHeight size={size} />}
      </span>
    </div>
  );
}

// The focus taken off the filmstrip, when it has it.
export function leaveFilmstrip(): void {
  const focused = document.activeElement;
  if (focused instanceof HTMLElement && focused.closest(".filmstrip")) focused.blur();
}

// The open frame's cell brought into view as it changes.
function useFollow(active: number, count: number) {
  const strip = useRef<HTMLDivElement | null>(null);
  useEffect(() => {
    const open = strip.current && strip.current.querySelector(".film-tile.on");
    if (open) open.scrollIntoView({ block: "nearest", inline: "nearest" });
  }, [active, count]);
  return strip;
}

// The tiles take the focus (one clicked, or tabbed to), so their keys (Del removes a frame) are
// heard there and not on the canvas: a press on the canvas leaves them (`leaveFilmstrip`), since the
// canvas keeps the pointer from moving the focus.
export function Filmstrip({ frames, held, revision, active, checked, setChecked, cleaned, marks, onSelect, onMenu, film, heights, MenuButton, redrawn = null, strays }: FilmstripProps): JSX.Element {
  const strip = useFollow(active, frames.length);
  const every = frames.map((frame) => frame.index);
  const pick = useRangePick(ownKey, {
    plain: "toggle",
    onToggle: (index) => setChecked((was) => toggled(was, index)),
    onRange: (range) => setChecked((was) => new Set([...was, ...range])),
  });
  const handleClick = (index: number) => (event: MouseEvent) => (event.shiftKey ? pick.click(index, event, every) : onSelect(index));
  const handleCheck = (index: number) => (event: MouseEvent) => { event.stopPropagation(); pick.click(index, event, every); };
  const sizes = heights.isOn && heights.survey ? heights.survey.frames : null;
  const checks = {
    every, checked, off: sizes ? every.filter((index) => sizes[index] && sizes[index].off) : [], uncleaned: every.filter((index) => !cleaned.has(index)),
    onCheck: (indices: number[]) => setChecked(new Set(indices)),
  };
  return (
    <div class="film">
      <FilmHead checks={checks} film={film} heights={heights} MenuButton={MenuButton} />
      <div class="filmstrip" ref={strip} tabIndex={0} aria-label={t("filmstrip")}>
        {frames.map((frame) => <FilmCell key={frame.index} frame={frame} loaded={held.get(frame.index)} revision={revision}
          isOpen={frame.index === active} isChecked={checked.has(frame.index)} size={(sizes && sizes[frame.index]) || null}
          hasAnchors={marks.has(frame.index)} redrawn={redrawn?.get(frame.index)} strays={strays.get(frame.index)?.finds.length}
          onClick={handleClick(frame.index)} onCheck={handleCheck(frame.index)} onMenu={(at) => onMenu(frame.index, at)} />)}
      </div>
    </div>
  );
}
