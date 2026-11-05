// What is in the level, down the left of the editor (canvas 2026-10-25, LD): three views over one
// list -- layers, things, markers -- each a tree in draw order, front first, with a find field.
//
//   layers   the layers drawn in front of everything, then a row for the play plane (where the
//            things and markers are; it opens their view), the tile layers, the layers behind, and
//            the tilesets and other backgrounds that are not drawn, folded away
//   things   props drawn in front of the characters, the characters (sprites of one slot fold
//            together as "slime ×3"), then the props behind them
//   markers  every marker
//
// A group folds by its head. Rows that can be reordered (layers in their group, tile layers, props)
// are dragged by their handle; the editor turns a drop into a change of depth or of list order. A
// right click on a row opens the same menu as on the level. Typing in *find* shows only the rows
// whose name has it, every group open. The rows are list_rows.tsx.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { Segmented } from "../../ui/toggles.js";
import { MenuButton } from "../../ui/menus.js";
import { TextField } from "../../ui/fields.js";
import { IconChevronRight, IconLayers, IconLevel, IconMore } from "../../ui/icons.js";
import { EmptyState } from "../../ui/empty.js";
import { useReorderDrag } from "../../lib/hooks.js";
import type { ReorderRow } from "../../lib/hooks.js";
import { toggled } from "../../lib/collections.js";
import { Chevron, Group, Row } from "./list_rows.js";
import { COLLISIONS } from "./tiles_paint.js";
import type { ItemKind, Layer, Level, Prop, Selection, Slot, Sprite } from "./model.js";
import { t, tw, w, tc } from "../../lib/i18n.js";

export const VIEWS = ["layers", "things", "markers"] as const;
export type ListView = (typeof VIEWS)[number];
const VIEW_WORDS: Record<ListView, string> = { layers: w("layers"), things: w("things"), markers: w("markers") };

const has = (text: string | null | undefined, needle: string): boolean => !needle || String(text || "").toLowerCase().includes(needle);

// A sprite's group: the slot it plays, or one group for every sprite whose slot is gone.
const groupKey = (sprite: Sprite): string => sprite.animation_id || "gone";

// What every view reads: the find, the folds, the selection, and what a row does.
type ListContext = {
  level: Level; layers: Layer[]; needle: string; hidden: Set<string>;
  isOpen: (key: string) => boolean; flip: (key: string) => void;
  isOn: (kind: ItemKind | "layer", key: number | string) => boolean;
  // The sprite groups unfolded by hand.
  opened: Set<string>; flipOpened: (key: string) => void;
  drag: (group: string, at: number) => ReorderRow;
  slotOf: (id: string | null) => Slot | null;
  onToggle: (key: string) => void; onSelect: (selection: Selection) => void;
  onMenu: (kind: ItemKind | "layer", key: number | string, e: MouseEvent) => void;
  onView: (view: ListView) => void;
};

type GroupOf = (key: string, label: string, rows: JSX.Element[], detail?: Children) => JSX.Element;
const groupOf = (ctx: ListContext): GroupOf => (key, label, rows, detail) => <Group key={key} label={label} rows={rows} detail={detail}
  isOpen={ctx.isOpen(key)} isFinding={!!ctx.needle} onToggle={() => ctx.flip(key)} />;

function layerRow(ctx: ListContext, layer: Layer, group: string | null, at: number): JSX.Element {
  return <Row key={layer.id} label={layer.name} isOn={ctx.isOn("layer", layer.id)} image={layer.image}
    detail={!layer.image ? t("no picture") : layer.drawn ? (layer.scroll ?? layer.suggested).toFixed(2) : tw(layer.type)} isWarn={!layer.image}
    isHidden={ctx.hidden.has(layer.id)} onToggle={layer.drawn ? () => ctx.onToggle(layer.id) : null}
    onClick={() => ctx.onSelect({ kind: "layer", id: layer.id })} onMenu={(e) => ctx.onMenu("layer", layer.id, e)}
    drag={group && !ctx.needle ? ctx.drag(group, at) : null} />;
}

function tileRows(ctx: ListContext): JSX.Element[] {
  const { level, layers, needle } = ctx;
  const tilesets = new Map(layers.filter((layer) => layer.type === "tileset").map((layer) => [layer.id, layer]));
  return level.tiles.map((layer, i) => [layer, i] as const).reverse().filter(([layer]) => has(layer.name, needle))
    .map(([layer, i], at) => <Row key={"t" + i} label={layer.name} isOn={ctx.isOn("tiles", i)}
      image={tilesets.get(layer.tileset_id ?? "")?.image || null} isTile={true}
      detail={layer.cells.length === 0 ? t("empty") : tw(COLLISIONS.find(([id]) => id === layer.collision)?.[1] ?? layer.collision)}
      isHidden={ctx.hidden.has(`tiles:${i}`)} onToggle={() => ctx.onToggle(`tiles:${i}`)}
      onClick={() => ctx.onSelect({ kind: "tiles", index: i })} onMenu={(e) => ctx.onMenu("tiles", i, e)}
      drag={!needle ? ctx.drag("tiles", at) : null} />);
}

function LayersView({ ctx }: { ctx: ListContext }): JSX.Element {
  const { level, layers, needle } = ctx;
  const group = groupOf(ctx);
  const shown = (list: Layer[]): Layer[] => list.filter((layer) => has(layer.name, needle));
  const front = shown(layers.filter((layer) => layer.drawn && layer.front).reverse());
  const behind = shown(layers.filter((layer) => layer.drawn && !layer.front).reverse());
  const unused = shown(layers.filter((layer) => !layer.drawn));
  const placed = level.sprites.length + level.props.length + level.markers.length;
  return (
    <>
      {group("front", t("in front"), front.map((layer, at) => layerRow(ctx, layer, "front", at)))}
      {!needle && <button type="button" class="lv-plane" onClick={() => ctx.onView("things")}>
        <span>{t("play plane: things and markers")}</span><span class="lv-row-detail">{placed} <IconChevronRight size="xs" /></span></button>}
      {group("tiles", tc("level", "tiles"), tileRows(ctx))}
      {group("behind", t("behind"), behind.map((layer, at) => layerRow(ctx, layer, "behind", at)))}
      {group("unused", t("tilesets, not drawn"), unused.map((layer) => layerRow(ctx, layer, null, 0)))}
    </>
  );
}

function propRows(ctx: ListContext, isFront: boolean): JSX.Element[] {
  return ctx.level.props.map((prop, i) => [prop, i] as const).filter(([prop]) => !!prop.front === isFront).reverse()
    .filter(([prop]) => has(prop.name || t("prop"), ctx.needle))
    .map(([prop, i], at) => <Row key={"p" + i} label={prop.name || t("prop")} isOn={ctx.isOn("prop", i)} image={prop.draw?.image || null}
      detail={prop.draw ? (prop.solid ? t("solid") : `${prop.x}, ${prop.y}`) : t("picture gone")} isWarn={!prop.draw}
      onClick={() => ctx.onSelect({ kind: "prop", index: i })} onMenu={(e) => ctx.onMenu("prop", i, e)}
      drag={!ctx.needle ? ctx.drag(isFront ? "props-front" : "props", at) : null} />);
}

type SpriteGroup = { slot: Slot | null; items: [Sprite, number][] };

// The sprites the find shows, grouped by the slot they play.
function spriteGroups(ctx: ListContext): Map<string, SpriteGroup> {
  const groups = new Map<string, SpriteGroup>();
  ctx.level.sprites.forEach((sprite, i) => {
    const slot = ctx.slotOf(sprite.animation_id);
    if (!has(sprite.name || slot?.owner || t("gone"), ctx.needle) && !has(slot?.owner, ctx.needle)) return;
    const key = groupKey(sprite);
    if (!groups.has(key)) groups.set(key, { slot, items: [] });
    (groups.get(key) as SpriteGroup).items.push([sprite, i]); // just set
  });
  return groups;
}

function spriteRow(ctx: ListContext, [sprite, i]: [Sprite, number], depth: number, slot: Slot | null): JSX.Element {
  return <Row key={"s" + i} depth={depth} label={sprite.name || slot?.owner || t("gone")}
    isOn={ctx.isOn("sprite", i)} detail={depth ? `${sprite.x}, ${sprite.y}` : slot ? slot.animation : t("slot gone")} isWarn={!slot}
    onClick={() => ctx.onSelect({ kind: "sprite", index: i })} onMenu={(e) => ctx.onMenu("sprite", i, e)} />;
}

type ManyProps = { ctx: ListContext; group: SpriteGroup; isShown: boolean; onFlip: () => void };

// Several sprites of one slot, folded together as "slime ×3".
function ManySprites({ ctx, group, isShown, onFlip }: ManyProps): JSX.Element {
  const { slot, items } = group;
  return (
    <div>
      <button type="button" class="lv-row lv-many" aria-expanded={isShown} onClick={onFlip}>
        <Chevron isOpen={isShown} />
        <span class="lv-row-name">{slot?.owner || t("slot gone")} <span class="hint">×{items.length}</span></span>
        <span class="lv-row-detail">{slot ? slot.animation : ""}</span>
      </button>
      {isShown && items.map((item) => spriteRow(ctx, item, 2, slot))}
    </div>
  );
}

function ThingsView({ ctx }: { ctx: ListContext }): JSX.Element {
  const group = groupOf(ctx);
  const characters = [...spriteGroups(ctx).entries()].map(([key, each]) => (each.items.length === 1
    ? spriteRow(ctx, each.items[0], 0, each.slot)
    : <ManySprites key={"g" + key} ctx={ctx} group={each} onFlip={() => ctx.flipOpened(key)}
        isShown={!!ctx.needle || ctx.opened.has(key) || each.items.some(([, i]) => ctx.isOn("sprite", i))} />));
  return (
    <>
      {ctx.level.props.some((prop: Prop) => prop.front) && group("props-front", t("props in front"), propRows(ctx, true))}
      {group("characters", t("characters"), characters, ctx.level.sprites.length)}
      {group("props", t("props"), propRows(ctx, false))}
    </>
  );
}

function MarkersView({ ctx }: { ctx: ListContext }): JSX.Element {
  return <>{ctx.level.markers.map((marker, i) => [marker, i] as const).filter(([marker]) => has(marker.name, ctx.needle))
    .map(([marker, i]) => <Row key={"m" + i} label={marker.name} detail={`${marker.x}, ${marker.y}`} isOn={ctx.isOn("marker", i)}
      onClick={() => ctx.onSelect({ kind: "marker", index: i })} onMenu={(e) => ctx.onMenu("marker", i, e)} />)}</>;
}

const EMPTY: Record<ListView, [string, string]> = {
  layers: [w("no layers yet"), w("Right-click the level to add a background, or drop a picture on it.")],
  things: [w("nothing placed yet"), w("Right-click the level to add a character or a prop.")],
  markers: [w("no markers yet"), w("Right-click the level where one goes.")],
};

// The find, the folds and the selection, as every view reads them.
function useListContext(props: LevelListProps, needle: string): ListContext {
  const [folded, setFolded] = useState(() => new Set(["unused"]));
  const [opened, setOpened] = useState(() => new Set<string>());
  const drag = useReorderDrag(props.onReorder);
  const { selection } = props;
  return {
    ...props, needle, drag,
    isOpen: (key) => !!needle || !folded.has(key),
    flip: (key) => setFolded((now) => toggled(now, key)),
    opened, flipOpened: (key) => setOpened((now) => toggled(now, key)),
    isOn: (kind, key) => selection?.kind === kind && ("id" in selection ? selection.id === key : selection.index === key),
  };
}

export type LevelListProps = {
  view: ListView; onView: (view: ListView) => void; layers: Layer[]; level: Level; slotOf: (id: string | null) => Slot | null;
  selection: Selection; hidden: Set<string>; onToggle: (key: string) => void; onSelect: (selection: Selection) => void;
  onMenu: (kind: ItemKind | "layer", key: number | string, e: MouseEvent) => void;
  onReorder: (group: string, from: number, to: number) => void;
  addItems: MenuItem[]; onAdd: (id: string) => void; onSplit: () => void;
};

// `onMenu(kind, index | id, event)`; `onReorder(group, from, to)` with group "front" | "behind" |
// "tiles" | "props-front" | "props".
export function LevelList(props: LevelListProps): JSX.Element {
  const { view, onView, layers, level } = props;
  const [find, setFind] = useState("");
  const ctx = useListContext(props, find.trim().toLowerCase());
  const counts = { layers: layers.filter((layer) => layer.drawn).length + level.tiles.length, things: level.sprites.length + level.props.length, markers: level.markers.length };
  const isEmpty = view === "layers" ? layers.length + level.tiles.length === 0 : counts[view] === 0;
  const View = { layers: LayersView, things: ThingsView, markers: MarkersView }[view];
  return (
    <div class="lv-side lv-list" aria-label={t("what is in the level")}>
      <Segmented label={t("show")} value={view} onChange={onView} wide={true} options={VIEWS.map((each) => [each, `${tw(VIEW_WORDS[each])} ${counts[each]}`])} />
      <TextField bare={true} label={t("find in {what}", { what: tw(VIEW_WORDS[view]) })} value={find} placeholder={t("find in {what}…", { what: tw(VIEW_WORDS[view]) })} onInput={(e) => setFind(e.currentTarget.value)} />
      <div class="lv-tree">
        {isEmpty ? <EmptyState inline icon={IconLevel} title={tw(EMPTY[view][0])}>{tw(EMPTY[view][1])}</EmptyState> : <View ctx={ctx} />}
      </div>
      <div class="lv-list-foot">
        <MenuButton label={t("+ add")} title={t("add to the level")} items={props.addItems} onPick={props.onAdd} />
        {view === "layers" && <MenuButton label={t("more for the layers")} icon={<IconMore size="md" />} title={t("more for the layers")}
          items={[{ id: "split", label: t("split a picture into layers…"), icon: <IconLayers size="md" /> }]} onPick={props.onSplit} />}
      </div>
    </div>
  );
}
