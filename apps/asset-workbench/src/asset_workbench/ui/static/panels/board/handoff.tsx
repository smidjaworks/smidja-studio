// The dashed button at the board's foot, above the map (board fixes canvas 2026-11-14, H4-B): the
// way on to generate carries the board with it. With things selected it is *make from the
// selection…*, with none *make from the board…* (everything on it), and its line says what the
// make would read; a press opens the same make… the selection's bar and the menus offer
// (board_menus.ts `makeItems`, board_actions.ts `makeOf`). Once the board has made prompts, and
// nothing is selected, it says how many wait in generate and goes there. A board with nothing
// to make from, and nothing waiting, has no button.
//
//   <BoardHandoff board={board} actions={actions} doc={doc} />   // board.tsx

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { ContextMenu } from "../../ui/menus.js";
import { t, tn } from "../../lib/i18n.js";
import type { BoardDoc, Point } from "./model.js";
import { isContainer } from "./kinds.js";
import { makeItems } from "./board_menus.js";
import { readsSummary, scopeOf } from "./making.js";
import type { CastRead } from "./cast.js";
import { waitingOf } from "./board_model.js";
import type { PartProps } from "./board_parts.js";

// What the button is: a make of some things (`ids`, with the make entries for them), or the way
// to the prompts that wait.
export type Handoff =
  | { makes: MenuItem[]; ids: ReadonlySet<string>; title: string; line: string }
  | { makes: null; title: string; line: string };

// A make of these things, when anything can be made of them.
function makeOf(doc: BoardDoc, ids: ReadonlySet<string>, title: string, cast: CastRead | null): Handoff | null {
  const scope = scopeOf(doc.items, ids);
  const makes = makeItems(scope, cast).filter((entry) => entry !== "divider");
  if (!makes.length) return null;
  const reads = readsSummary(scope.things, cast);
  return { makes, ids, title, line: reads ? t("reads {what}", { what: reads }) : "" };
}

// The prompts this board made, when any wait: "6 prompts wait in generate →", "from 2 groups".
function waiting(doc: BoardDoc): Handoff | null {
  const { prompts, things } = waitingOf(doc);
  if (!prompts) return null;
  const from = things.every(isContainer) ? tn(things.length, "from {n} group", "from {n} groups") : tn(things.length, "from {n} thing", "from {n} things");
  return { makes: null, title: tn(prompts, "{n} prompt waits in generate →", "{n} prompts wait in generate →"), line: from };
}

// The button for a board and its selection, or null for none. The whole board is its things in
// no group and its groups (a group stands for what it holds, as a selected one does); a
// character's card as the board's catalog `cast` has it.
export function handoffOf(doc: BoardDoc, selection: ReadonlySet<string>, cast: CastRead | null): Handoff | null {
  const picked = doc.items.filter((it) => selection.has(it.id)).map((it) => it.id);
  if (picked.length) return makeOf(doc, new Set(picked), t("make from the selection… →"), cast) ?? waiting(doc);
  const all = doc.items.filter((it) => !it.group).map((it) => it.id);
  return waiting(doc) ?? makeOf(doc, new Set(all), t("make from the board… →"), cast);
}

export function BoardHandoff({ board, actions, doc }: PartProps): JSX.Element | null {
  const [menuAt, setMenuAt] = useState<Point | null>(null);
  const handoff = handoffOf(doc, board.sel.selection, board.cast);
  const onGenerate = board.props.onGenerate;
  if (!handoff || (!handoff.makes && !onGenerate)) return null;
  const press = (e: MouseEvent) => {
    if (!handoff.makes) { onGenerate?.(); return; }
    const box = (e.currentTarget as HTMLElement).getBoundingClientRect();
    setMenuAt({ x: box.left, y: box.top });
  };
  return (
    <>
      <button type="button" class="bd-handoff" aria-haspopup={handoff.makes ? "menu" : undefined} onClick={press}
        title={handoff.makes ? t("make prompts, a catalog entry or a palette from it") : t("go on to generate")}>
        <span class="bd-handoff-title">{handoff.title}</span>{handoff.line && <span class="hint">{handoff.line}</span>}
      </button>
      {menuAt && handoff.makes && <ContextMenu at={menuAt} label={t("make…")} items={handoff.makes}
        onPick={(id) => actions.makeOf(id, handoff.ids)} onClose={() => setMenuAt(null)} />}
    </>
  );
}
