// What the board (board.tsx) shows about its selection: the bar over the board for the one thing,
// the several things or the relation selected, and the one thing's relations in the corner. What a
// kind's bar holds is its own (kinds.tsx `bar`).

import type { JSX } from "preact";
import { useEffect, useRef } from "../../vendor/hooks.module.js";
import { keyOf, useKeymapVersion } from "../../lib/keymap.js";
import { Switch } from "../../ui/toggles.js";
import { ComboBox } from "../../ui/select.js";
import { TextField } from "../../ui/fields.js";
import { RELATIONS, coloursOf, membersOf, ownName, pictureUrl } from "./model.js";
import type { BoardDoc, BoardEdge, BoardItem, ChangeOptions, EdgePatch, ItemPatch } from "./model.js";
import { kindFor, nameOf, reading } from "./kinds.js";
import type { KindContext } from "./kinds.js";
import { becomes, makeItems } from "./board_menus.js";
import { scopeOf } from "./making.js";
import { useCast } from "./character.js";
import type { CastRead } from "./cast.js";
import { CatalogSave } from "./board_catalog_save.js";
import { t, tn, tw } from "../../lib/i18n.js";

// What the bar's buttons ask the place to do (board.tsx `action`).
export type BarAction = "note" | "reverse" | "remove" | "group" | "relate" | "edit" | "colours" | "draw";

type FieldRef = { current: HTMLSpanElement | null };
const keep = (e: Event) => e.stopPropagation();
// Enter in a field leaves it: onEnter hears the input's own keydown, so its target is the input.
const leave = (e: KeyboardEvent) => (e.currentTarget as HTMLInputElement).blur();

type EdgeBarProps = { doc: BoardDoc; edge: BoardEdge; fieldRef: FieldRef; onEdge: (id: string, patch: EdgePatch) => void; onAction: (what: BarAction) => void };

// A relation's bar: its two ends, its name, loose, its note, between two character cards *save to
// the catalog as ▾*, reverse and remove.
function EdgeBar({ doc, edge, fieldRef, onEdge, onAction }: EdgeBarProps): JSX.Element {
  const from = doc.items.find((it) => it.id === edge.from);
  const to = doc.items.find((it) => it.id === edge.to);
  return (
    <div class="bd-bar" onPointerDown={keep}>
      <span class="hint">{nameOf(from)} →</span>
      <span class="bd-bar-field" ref={fieldRef}>
        <ComboBox label={t("what it is to it")} value={edge.label} placeholder={t("name it: favourite weapon, lives in…")}
          options={RELATIONS} onInput={(e) => onEdge(edge.id, { label: e.currentTarget.value.slice(0, 80) })} />
      </span>
      <span class="hint">→ {nameOf(to)}</span>
      <Switch label={t("loose")} title={t("dashed: reminds me of, left out when making")} checked={!!edge.loose}
        onChange={() => onEdge(edge.id, { loose: !edge.loose })} />
      <button type="button" class="btn tonal small" title={edge.note ? t("edit its note") : t("write why the two are related, in markdown")}
        onClick={() => onAction("note")}>{t("note")}</button>
      <CatalogSave doc={doc} edge={edge} />
      <button type="button" class="btn text small" onClick={() => onAction("reverse")}>{t("reverse")}</button>
      <button type="button" class="btn text small danger" onClick={() => onAction("remove")}>{t("remove")}</button>
    </div>
  );
}

// Several things' bar: group them, relate two, remove.
function ManyBar({ count, onAction }: { count: number; onAction: (what: BarAction) => void }): JSX.Element {
  return (
    <div class="bd-bar" onPointerDown={keep}>
      <span class="hint">{t("{n} selected", { n: count })}</span>
      <button type="button" class="btn tonal small" onClick={() => onAction("group")}>{t("group them")} <kbd>{keyOf("board", "group")}</kbd></button>
      {count === 2 && <button type="button" class="btn tonal small" onClick={() => onAction("relate")}>{t("relate them")} <kbd>{keyOf("board", "relate")}</kbd></button>}
      <button type="button" class="btn text small danger" onClick={() => onAction("remove")}>{t("remove")}</button>
    </div>
  );
}

type SelectionBarProps = {
  doc: BoardDoc;
  selection: ReadonlySet<string>;
  selEdge: string | null;
  focusTick: number;
  onItem: (id: string, patch: ItemPatch, opts?: ChangeOptions) => void;
  onEdge: (id: string, patch: EdgePatch) => void;
  onAction: (what: BarAction) => void;
  boardColours?: (() => string[]) | null;
  // Several things put on at once (one step of undo), a make… entry picked for a thing, and the
  // catalog opened on what a thing points at.
  onPut: (items: BoardItem[]) => void;
  onMake: (id: string, itemId: string) => void;
  onCatalog?: ((kind: string, id: string) => void) | null;
};

// What a kind's bar is handed (kinds.tsx KindContext) for the one thing selected.
function contextOf(props: SelectionBarProps, it: BoardItem, fieldRef: FieldRef, cast: CastRead | null): KindContext {
  const { doc, onItem, onAction, boardColours } = props;
  const makes = makeItems(scopeOf(doc.items, new Set([it.id])), cast).filter((entry) => entry !== "divider");
  const nameField = (
    <span class="bd-bar-field" ref={fieldRef}>
      <TextField bare ariaLabel={t("name")} value={ownName(it)} placeholder={tw(kindFor(it).namePlaceholder) || t("name it")}
        maxLength={120} onInput={(e) => onItem(it.id, { name: e.currentTarget.value })} onEnter={leave} />
    </span>
  );
  return {
    nameField, patch: (patch, opts) => onItem(it.id, patch, opts), edit: () => onAction("edit"), coloursFrom: () => onAction("colours"),
    draw: () => onAction("draw"), remove: () => onAction("remove"), boardColours: boardColours ? boardColours() : [],
    things: doc.items, put: props.onPut, makes, becomes: becomes(it, true), make: (id) => props.onMake(id, it.id), openCatalog: props.onCatalog ?? null,
    count: (id) => membersOf(doc.items, id).length, pictures: reading(doc.items, "pictures", cast), colours: (picture) => coloursOf(pictureUrl(picture, 200)),
  };
}

// What can be done to the one thing selected, or to a relation, in a bar over the board.
// `boardColours()` the colours a picker offers (a drawing's: the swatches' and those drawn with).
export function BoardSelectionBar(props: SelectionBarProps): JSX.Element | null {
  const { doc, selection, selEdge, focusTick, onEdge, onAction } = props;
  useKeymapVersion();
  const cast = useCast();
  // Naming asked for (a new group, a new relation, a double-click on a name): its field takes the keys.
  const fieldRef = useRef<HTMLSpanElement | null>(null);
  useEffect(() => { if (focusTick > 0) fieldRef.current?.querySelector("input")?.focus(); }, [focusTick]);
  const edge = selEdge ? doc.edges.find((e) => e.id === selEdge) : null;
  if (edge) return <EdgeBar doc={doc} edge={edge} fieldRef={fieldRef} onEdge={onEdge} onAction={onAction} />;
  if (selection.size > 1) return <ManyBar count={selection.size} onAction={onAction} />;
  const it = selection.size === 1 ? doc.items.find((x) => x.id === [...selection][0]) : null;
  if (!it) return null;
  const kind = kindFor(it);
  return (
    <div class="bd-bar" onPointerDown={keep}>
      {kind.bar ? kind.bar(it, contextOf(props, it, fieldRef, cast)) : <span class="hint">{tw(kind.label)}</span>}
    </div>
  );
}

type RelationsProps = { doc: BoardDoc; item: BoardItem; onPick: (edgeId: string) => void; inline?: boolean };

// The relations of the one thing selected, both ways, in the board's corner.
export function Relations({ doc, item, onPick, inline = false }: RelationsProps): JSX.Element | null {
  const byId = new Map(doc.items.map((it) => [it.id, it]));
  const mine = doc.edges.filter((e) => e.from === item.id || e.to === item.id);
  if (!mine.length) return null;
  return (
    <div class={"bd-relations" + (inline ? " inline" : "")} onPointerDown={keep}>
      <div class="bd-relations-head"><b>{nameOf(item)}</b> <span class="hint">{tn(mine.length, "{n} relation", "{n} relations")}</span></div>
      {mine.map((e) => {
        const isOut = e.from === item.id;
        const other = byId.get(isOut ? e.to : e.from);
        return (
          <button type="button" key={e.id} class={"bd-relation" + (e.loose ? " loose" : "")} onClick={() => onPick(e.id)}>
            <span class="hint">{isOut ? "" : "← "}{e.label || t("related")}{isOut ? " →" : ""}</span><span>{nameOf(other)}</span>
          </button>
        );
      })}
    </div>
  );
}
