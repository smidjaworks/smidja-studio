// The left of the sheet's animations view: the animations the atlas carries, dragged into another
// order (sheet canvas, O1: the atlas keeps it, the engine files follow), "+ new animation", the
// flip being made, and what the chosen one offers (duplicate it, or a flip of it).

import type { JSX } from "preact";
import { ReorderList } from "../../../ui/reorder.js";
import { rowSummary, NEW, NEW_FLIP } from "./animate_model.js";
import type { AnimRow, Draft, SheetState } from "./animate_model.js";
import { t } from "../../../lib/i18n.js";

type AnimationListProps = {
  sheet: SheetState;
  rows: AnimRow[];
  item: AnimRow | null;
  // A name, NEW, or NEW_FLIP (of `flipping`).
  chosen: string | null;
  flipping: string | null;
  drafts: Record<string, Draft>;
  onOpen: (key: string) => void;
  onMove: (from: number, to: number) => void;
  onCopy: () => void;
  onFlip: () => void;
};

const Unsaved = (): JSX.Element => <span class="unsaved-dot" title={t("not saved yet")} aria-label={t("not saved yet")}></span>;

export function AnimationList({ sheet, rows, item, chosen, flipping, drafts, onOpen, onMove, onCopy, onFlip }: AnimationListProps): JSX.Element {
  return (
    <div class="anim-list">
      <div class="card-label sub">{t("animations on this sheet")}</div>
      <ReorderList items={rows} keyOf={(a) => a.name} onMove={onMove} label={t("animations on this sheet")}
        role="listbox" itemRole="none" renderItem={(a) => <button type="button" role="option"
          aria-selected={a.name === chosen} class={"anim-item" + (a.name === chosen ? " on" : "")}
          onClick={() => onOpen(a.name)}>
          <span class="anim-name">{a.name}{drafts[a.name] ? <Unsaved /> : null}</span>
          <span class="anim-meta">{rowSummary(a)}</span>
        </button>}>
        <button type="button" role="option" aria-selected={chosen === NEW}
          class={"anim-item new" + (chosen === NEW ? " on" : "")} onClick={() => onOpen(NEW)}>
          {t("+ new animation")}{drafts[NEW] ? <Unsaved /> : null}</button>
        {chosen === NEW_FLIP && <button type="button" role="option" aria-selected="true" class="anim-item new on">
          {t("+ flip of \"{name}\"", { name: flipping })}</button>}
      </ReorderList>
      {item && !item.flip_of && <>
        <button type="button" class="btn text" onClick={onCopy}>{t("duplicate \"{name}\"", { name: item.name })}</button>
        {!item.parts && <button type="button" class="btn text" title={t("the same frames mirrored, kept in step with it")} onClick={onFlip}>{t("+ flip of \"{name}\"", { name: item.name })}</button>}
      </>}
      <p class="anim-hint">{t("Frames are the sheet's (1–{count}); one frame can play in many animations.", { count: sheet.count })}</p>
      {sheet.behind && <p class="note-warn" role="note">{t("The frames changed after this sheet was saved. The animations play the saved sheet; save the sheet again to play the new frames.")}</p>}
    </div>
  );
}
