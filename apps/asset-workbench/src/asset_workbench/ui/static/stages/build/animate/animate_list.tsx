// The left of the sheet's animations view: the animations the atlas carries, dragged into another
// order (sheet canvas, O1: the atlas keeps it, the engine files follow), "+ new animation", the
// flip being made, and what the chosen one offers (duplicate it, or a flip of it).

import type { JSX } from "preact";
import { ReorderList } from "../../../ui/reorder.js";
import { rowSummary } from "./animate_model.js";
import type { AnimRow, Draft, SheetState } from "./animate_model.js";

type AnimationListProps = {
  sheet: SheetState;
  rows: AnimRow[];
  item: AnimRow | null;
  // A name, "+new", or "+flip" (of `flipping`).
  chosen: string | null;
  flipping: string | null;
  drafts: Record<string, Draft>;
  onOpen: (key: string) => void;
  onMove: (from: number, to: number) => void;
  onCopy: () => void;
  onFlip: () => void;
};

const Unsaved = (): JSX.Element => <span class="unsaved-dot" title="not saved yet" aria-label="not saved yet"></span>;

export function AnimationList({ sheet, rows, item, chosen, flipping, drafts, onOpen, onMove, onCopy, onFlip }: AnimationListProps): JSX.Element {
  return (
    <div class="anim-list">
      <div class="card-label sub">animations on this sheet</div>
      <ReorderList items={rows} keyOf={(a) => a.name} onMove={onMove} label="animations on this sheet"
        role="listbox" itemRole="none" renderItem={(a) => <button type="button" role="option"
          aria-selected={a.name === chosen} class={"anim-item" + (a.name === chosen ? " on" : "")}
          onClick={() => onOpen(a.name)}>
          <span class="anim-name">{a.name}{drafts[a.name] ? <Unsaved /> : null}</span>
          <span class="anim-meta">{rowSummary(a)}</span>
        </button>}>
        <button type="button" role="option" aria-selected={chosen === "+new"}
          class={"anim-item new" + (chosen === "+new" ? " on" : "")} onClick={() => onOpen("+new")}>
          + new animation{drafts["+new"] ? <Unsaved /> : null}</button>
        {chosen === "+flip" && <button type="button" role="option" aria-selected="true" class="anim-item new on">
          + flip of "{flipping}"</button>}
      </ReorderList>
      {item && !item.flip_of && <>
        <button type="button" class="btn text" onClick={onCopy}>duplicate "{item.name}"</button>
        {!item.parts && <button type="button" class="btn text" title="the same frames mirrored, kept in step with it" onClick={onFlip}>+ flip of "{item.name}"</button>}
      </>}
      <p class="anim-hint">Frames are the sheet's (1–{sheet.count}); one frame can play in many animations.</p>
      {sheet.behind && <p class="note-warn" role="note">The frames changed after this sheet was saved. The
        animations play the saved sheet; save the sheet again to play the new frames.</p>}
    </div>
  );
}
