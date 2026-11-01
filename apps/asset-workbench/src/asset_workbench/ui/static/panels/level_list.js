"use strict";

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
// whose name has it, every group open.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { Segmented } from "../ui/toggles.js";
import { MenuButton } from "../ui/menus.js";
import { TextField } from "../ui/fields.js";
import { IconChevronDown, IconChevronRight, IconGrip, IconLayers, IconLevel, IconMore } from "../ui/icons.js";
import { EmptyState } from "../ui/empty.js";

export const VIEWS = ["layers", "things", "markers"];

const has = (text, needle) => !needle || String(text || "").toLowerCase().includes(needle);

// A sprite's group: the slot it plays, or one group for every sprite whose slot is gone.
const groupKey = (sprite) => sprite.animation_id || "gone";

function Thumb({ image, tile = false }) {
  return html`<span class=${"lv-thumb" + (image ? "" : " none") + (tile ? " tile" : "")}
    style=${image ? `background-image:url("${image}")` : ""} aria-hidden="true"></span>`;
}

function Head({ label, detail, open, onToggle }) {
  return html`<button type="button" class="lv-group" aria-expanded=${open} onClick=${onToggle}>
    <span class="lv-chev" aria-hidden="true">${open ? html`<${IconChevronDown} size="xs" />` : html`<${IconChevronRight} size="xs" />`}</span>
    <span class="lv-group-name">${label}</span>
    ${detail != null && html`<span class="lv-row-detail">${detail}</span>`}
  </button>`;
}

// One row: an optional drag handle, a picture, an eye, its name (the button that selects it) and a detail.
function Row({ on, label, detail, warn, image, tile, hidden, onToggle, onClick, onMenu, drag, depth = 0 }) {
  return html`<div class=${"lv-row" + (on ? " on" : "") + (drag?.over ? " drop" : "")} style=${depth ? `padding-left:${depth * 14}px` : ""}
    draggable=${!!drag} onDragStart=${drag?.start} onDragOver=${drag?.hover} onDrop=${drag?.drop} onDragEnd=${drag?.end}
    onContextMenu=${onMenu}>
    ${drag && html`<span class="lv-grip" aria-hidden="true" title="drag to reorder"><${IconGrip} size="xs" /></span>`}
    ${image !== undefined && html`<${Thumb} image=${image} tile=${tile} />`}
    ${onToggle && html`<button type="button" class=${"lv-eye" + (hidden ? " off" : "")} aria-pressed=${!hidden}
      aria-label=${`${hidden ? "show" : "hide"} ${label}`} title=${hidden ? "show" : "hide"} onClick=${onToggle}></button>`}
    <button type="button" class="lv-row-name" onClick=${onClick}>${label}</button>
    ${detail && html`<span class=${"lv-row-detail" + (warn ? " warn" : "")}>${detail}</span>`}
  </div>`;
}

// Drag to reorder within one group: `onDrop(from, to)` takes positions in the order shown.
function useDrag(onDrop) {
  const [state, setState] = useState(null); // {group, from, over}
  return (group, at) => ({
    over: state && state.group === group && state.over === at && state.from !== at,
    start: (e) => { e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", String(at)); setState({ group, from: at, over: at }); },
    hover: (e) => { if (state?.group !== group) return; e.preventDefault(); if (state.over !== at) setState({ ...state, over: at }); },
    drop: (e) => { e.preventDefault(); if (state?.group === group && state.from !== at) onDrop(group, state.from, at); setState(null); },
    end: () => setState(null),
  });
}

// `on(kind, key)` says whether a row is selected; `onSelect(selection)`; `onMenu(kind, index | id, event)`;
// `onReorder(group, from, to)` with group "front" | "behind" | "tiles" | "props-front" | "props".
export function LevelList({ view, onView, layers, level, slotOf, selection, hidden, onToggle, onSelect, onMenu, onReorder,
  addItems, onAdd, onSplit }) {
  const [find, setFind] = useState("");
  const [folded, setFolded] = useState(() => new Set(["unused"]));
  const [opened, setOpened] = useState(() => new Set());
  const needle = find.trim().toLowerCase();
  const drag = useDrag(onReorder);
  const open = (key) => !!needle || !folded.has(key);
  const flip = (key) => setFolded((now) => { const next = new Set(now); if (next.has(key)) next.delete(key); else next.add(key); return next; });
  const isOn = (kind, key) => selection?.kind === kind && (kind === "layer" ? selection.id === key : selection.index === key);
  const props = level.props || [];

  const layerRow = (l, group, at) => html`<${Row} key=${l.id} label=${l.name} on=${isOn("layer", l.id)} image=${l.image}
    detail=${!l.image ? "no picture" : l.drawn ? (l.scroll ?? l.suggested).toFixed(2) : l.type} warn=${!l.image}
    hidden=${hidden.has(l.id)} onToggle=${l.drawn ? () => onToggle(l.id) : null}
    onClick=${() => onSelect({ kind: "layer", id: l.id })} onMenu=${(e) => onMenu("layer", l.id, e)}
    drag=${group && !needle ? drag(group, at) : null} />`;

  const group = (key, label, rows, detail = rows.length) => (needle && rows.length === 0 ? null : html`<div class="lv-tree-group" key=${key}>
    <${Head} label=${label} detail=${detail} open=${open(key)} onToggle=${() => flip(key)} />
    ${open(key) && rows}
  </div>`);

  let body;
  if (view === "layers") {
    const front = layers.filter((l) => l.drawn && l.front).reverse().filter((l) => has(l.name, needle));
    const behind = layers.filter((l) => l.drawn && !l.front).reverse().filter((l) => has(l.name, needle));
    const unused = layers.filter((l) => !l.drawn).filter((l) => has(l.name, needle));
    const tiles = level.tiles.map((l, i) => [l, i]).reverse().filter(([l]) => has(l.name, needle));
    const tilesets = new Map(layers.filter((l) => l.type === "tileset").map((l) => [l.id, l]));
    const placed = level.sprites.length + props.length + level.markers.length;
    body = html`
      ${group("front", "in front", front.map((l, at) => layerRow(l, "front", at)))}
      ${!needle && html`<button type="button" class="lv-plane" onClick=${() => onView("things")}>
        <span>play plane: things and markers</span><span class="lv-row-detail">${placed} <${IconChevronRight} size="xs" /></span></button>`}
      ${group("tiles", "tiles", tiles.map(([l, i], at) => html`<${Row} key=${"t" + i} label=${l.name} on=${isOn("tiles", i)}
        image=${tilesets.get(l.tileset_id)?.image || null} tile=${true}
        detail=${l.cells.length === 0 ? "empty" : l.collision === "one_way" ? "one way" : l.collision}
        hidden=${hidden.has(`tiles:${i}`)} onToggle=${() => onToggle(`tiles:${i}`)}
        onClick=${() => onSelect({ kind: "tiles", index: i })} onMenu=${(e) => onMenu("tiles", i, e)}
        drag=${!needle ? drag("tiles", at) : null} />`))}
      ${group("behind", "behind", behind.map((l, at) => layerRow(l, "behind", at)))}
      ${group("unused", "tilesets, not drawn", unused.map((l) => layerRow(l, null, 0)))}`;
  } else if (view === "things") {
    const propRows = (front) => props.map((p, i) => [p, i]).filter(([p]) => !!p.front === front).reverse()
      .filter(([p]) => has(p.name || "prop", needle))
      .map(([p, i], at) => html`<${Row} key=${"p" + i} label=${p.name || "prop"} on=${isOn("prop", i)} image=${p.draw?.image || null}
        detail=${p.draw ? (p.solid ? "solid" : `${p.x}, ${p.y}`) : "picture gone"} warn=${!p.draw}
        onClick=${() => onSelect({ kind: "prop", index: i })} onMenu=${(e) => onMenu("prop", i, e)}
        drag=${!needle ? drag(front ? "props-front" : "props", at) : null} />`);
    const groups = new Map();
    level.sprites.forEach((s, i) => {
      const slot = slotOf(s.animation_id);
      if (!has(s.name || slot?.owner || "gone", needle) && !has(slot?.owner, needle)) return;
      const key = groupKey(s);
      if (!groups.has(key)) groups.set(key, { slot, items: [] });
      groups.get(key).items.push([s, i]);
    });
    const spriteRow = ([s, i], depth, slot) => html`<${Row} key=${"s" + i} depth=${depth} label=${s.name || slot?.owner || "gone"}
      on=${isOn("sprite", i)} detail=${depth ? `${s.x}, ${s.y}` : slot ? slot.animation : "slot gone"} warn=${!slot}
      onClick=${() => onSelect({ kind: "sprite", index: i })} onMenu=${(e) => onMenu("sprite", i, e)} />`;
    const characters = [...groups.entries()].map(([key, { slot, items }]) => {
      if (items.length === 1) return spriteRow(items[0], 0, slot);
      const shown = !!needle || opened.has(key) || items.some(([, i]) => isOn("sprite", i));
      return html`<div key=${"g" + key}>
        <button type="button" class="lv-row lv-many" aria-expanded=${shown}
          onClick=${() => setOpened((now) => { const next = new Set(now); if (next.has(key)) next.delete(key); else next.add(key); return next; })}>
          <span class="lv-chev" aria-hidden="true">${shown ? html`<${IconChevronDown} size="xs" />` : html`<${IconChevronRight} size="xs" />`}</span>
          <span class="lv-row-name">${slot?.owner || "slot gone"} <span class="hint">×${items.length}</span></span>
          <span class="lv-row-detail">${slot ? slot.animation : ""}</span>
        </button>
        ${shown && items.map((item) => spriteRow(item, 2, slot))}
      </div>`;
    });
    body = html`
      ${props.some((p) => p.front) && group("props-front", "props in front", propRows(true))}
      ${group("characters", "characters", characters, level.sprites.length)}
      ${group("props", "props", propRows(false))}`;
  } else {
    body = level.markers.map((m, i) => [m, i]).filter(([m]) => has(m.name, needle))
      .map(([m, i]) => html`<${Row} key=${"m" + i} label=${m.name} detail=${`${m.x}, ${m.y}`} on=${isOn("marker", i)}
        onClick=${() => onSelect({ kind: "marker", index: i })} onMenu=${(e) => onMenu("marker", i, e)} />`);
  }

  const counts = {
    layers: layers.filter((l) => l.drawn).length + level.tiles.length,
    things: level.sprites.length + props.length,
    markers: level.markers.length,
  };
  const empty = view === "layers" ? layers.length + level.tiles.length === 0 : counts[view] === 0;
  return html`<div class="lv-side lv-list" aria-label="what is in the level">
    <${Segmented} label="show" value=${view} onChange=${onView} wide=${true}
      options=${VIEWS.map((v) => [v, `${v} ${counts[v]}`])} />
    <${TextField} bare=${true} label=${`find in ${view}`} value=${find} placeholder=${`find in ${view}…`}
      onInput=${(e) => setFind(e.currentTarget.value)} />
    <div class="lv-tree">
      ${empty ? html`<${EmptyState} inline icon=${IconLevel} title=${view === "layers" ? "no layers yet"
          : view === "things" ? "nothing placed yet" : "no markers yet"}>${view === "layers"
          ? "Right-click the level to add a background, or drop a picture on it."
          : view === "things" ? "Right-click the level to add a character or a prop."
          : "Right-click the level where one goes."}<//>`
        : body}
    </div>
    <div class="lv-list-foot">
      <${MenuButton} label="+ add" title="add to the level" items=${addItems} onPick=${onAdd} />
      ${view === "layers" && html`<${MenuButton} label="more for the layers" icon=${html`<${IconMore} size="md" />`} title="more for the layers"
        items=${[{ id: "split", label: "split a picture into layers…", icon: html`<${IconLayers} size="md" />` }]} onPick=${onSplit} />`}
    </div>
  </div>`;
}
