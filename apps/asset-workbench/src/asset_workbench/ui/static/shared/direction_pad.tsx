// The direction pad (change view canvas, C2a): eight sides as a 3×3 grid of buttons round a
// picture, each with an arrow pointing its way and its name, any number of them chosen. The cell
// the picture already faces is dashed and cannot be chosen; the centre is the picture, not a
// button. The arrow keys move the focus across the pad, Space or Enter chooses. Change view
// (rotate_ask.tsx) draws it; `DirectionArrow` is the same arrow on a row beside it.

import type { ComponentChildren, JSX } from "preact";
import { IconArrowUp } from "../ui/icons.js";
import type { IconSize } from "../ui/icons.js";
import { t } from "../lib/i18n.js";

// Where a side sits, by compass point: its cell on the pad (row by row, 4 the centre) and the turn
// of its arrow from pointing up.
const CELL: Record<string, number> = { nw: 0, n: 1, ne: 2, w: 3, e: 5, sw: 6, s: 7, se: 8 };
const TURN: Record<string, number> = { n: 0, ne: 45, e: 90, se: 135, s: 180, sw: 225, w: 270, nw: 315 };

// How an arrow key moves across the 3×3: a column or a row at a time.
const STEP: Record<string, [number, number]> = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };

// `at` is the side's compass point (n, ne, … nw); `text` the word it is drawn with.
export type PadSide = { id: string; text: string; at: string };

type DirectionArrowProps = { at: string; size?: IconSize };

// Lucide's arrow-up, turned to point at `at`.
export function DirectionArrow({ at, size = "md" }: DirectionArrowProps): JSX.Element {
  return <span class="dpad-arrow" style={{ transform: `rotate(${TURN[at] ?? 0}deg)` }}><IconArrowUp size={size} /></span>;
}

// The cell the arrow key leads to from `cell`, past the centre and the cells that cannot be
// chosen; `cell` itself at the pad's edge.
function nextCell(grid: HTMLElement, cell: number, key: string): number {
  const [across, down] = STEP[key];
  let [x, y] = [cell % 3, Math.floor(cell / 3)];
  for (;;) {
    [x, y] = [x + across, y + down];
    if (x < 0 || x > 2 || y < 0 || y > 2) return cell;
    const button = grid.querySelector<HTMLButtonElement>(`[data-cell="${y * 3 + x}"]`);
    if (button && !button.disabled) return y * 3 + x;
  }
}

function handleKeys(event: KeyboardEvent): void {
  const grid = event.currentTarget as HTMLElement;
  const from = (event.target as HTMLElement).dataset?.cell;
  if (!STEP[event.key] || from == null) return;
  event.preventDefault();
  grid.querySelector<HTMLButtonElement>(`[data-cell="${nextCell(grid, Number(from), event.key)}"]`)?.focus();
}

type PadCellProps = { side: PadSide; isHere: boolean; isOn: boolean; onToggle: (id: string) => void };

function PadCell({ side, isHere, isOn, onToggle }: PadCellProps): JSX.Element {
  return (
    <button type="button" data-cell={CELL[side.at]} class={"dpad-cell" + (isOn ? " on" : "") + (isHere ? " here" : "")}
      style={{ gridArea: `${Math.floor(CELL[side.at] / 3) + 1} / ${(CELL[side.at] % 3) + 1}` }}
      disabled={isHere} aria-pressed={isHere ? undefined : isOn} title={isHere ? t("the picture already faces this way") : undefined}
      onClick={() => onToggle(side.id)}>
      <DirectionArrow at={side.at} />
      <span>{isHere ? t("{side} (this)", { side: side.text }) : side.text}</span>
    </button>
  );
}

type DirectionPadProps = {
  label: string;
  sides: ReadonlyArray<PadSide>;
  chosen: ReadonlyArray<string>;
  here: string;
  onToggle: (id: string) => void;
  centre: ComponentChildren;
};

// `sides` the eight round the centre, `chosen` the ids on, `here` the one the picture faces;
// `centre` what sits in the middle (the picture's thumb); `label` names the group.
export function DirectionPad({ label, sides, chosen, here, onToggle, centre }: DirectionPadProps): JSX.Element {
  return (
    <div class="dpad" role="group" aria-label={label} onKeyDown={handleKeys}>
      {sides.map((side) => <PadCell key={side.id} side={side} isHere={side.id === here} isOn={chosen.includes(side.id)} onToggle={onToggle} />)}
      <span class="dpad-centre" aria-hidden="true">{centre}</span>
    </div>
  );
}
