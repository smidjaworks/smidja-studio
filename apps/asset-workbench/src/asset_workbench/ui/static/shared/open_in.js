"use strict";

// Open an image in another program (the ones built in and those in editors.yaml): the icon a tile,
// a lightbox and a pick frame carry. The server looks for the programs when it starts and
// the page asks once, here; an editor not installed, or hidden in settings, is not offered,
// and with none to offer there is no icon at all. The program is started on a copy of the
// image, so what is saved there never reaches the render or its thumbnail.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { pref, setPref } from "../lib/prefs.js";
import { useBanner } from "../ui/banner.js";
import { MenuButton } from "../ui/components.js";
import { IconExternal, IconTrash } from "../ui/icons.js";

const LAST = "editor.last";

// One list for the page, fetched on first use and again when settings change it.
let held = null;
let loading = null;
// Where the user's editors.yaml is and what in it could not be used, from the same answer.
let info = { file: "", problems: [] };
const listeners = new Set();

function publish(rows, about) {
  held = rows;
  if (about) info = about;
  listeners.forEach((fn) => fn(rows));
}

export const editorsInfo = () => info;

export function loadEditors() {
  if (!loading) {
    loading = api.editors.read()
      .then((answer) => publish(answer.editors, answer))
      // Without the list the icon stays hidden, which is the right thing to show.
      .catch(() => publish([]))
      .finally(() => { loading = null; });
  }
  return loading;
}

// What a change in settings (a scan, a path, a switch) answered with.
export const editorsChanged = (answer) => publish(answer.editors, answer);

// Every known editor, or null until the server has answered.
export function useEditors() {
  const [rows, setRows] = useState(held);
  useEffect(() => {
    listeners.add(setRows);
    if (held === null) loadEditors();
    else setRows(held);
    return () => listeners.delete(setRows);
  }, []);
  return rows;
}

// The editor used last, shared by every icon on the page: one used from a tile must be where
// the list opens on all the others, which were drawn before it was.
const lastListeners = new Set();
function useLastEditor() {
  const [id, setId] = useState(() => pref(LAST, "", (v) => typeof v === "string"));
  useEffect(() => {
    lastListeners.add(setId);
    return () => lastListeners.delete(setId);
  }, []);
  return id;
}
function rememberEditor(id) {
  setPref(LAST, id);
  lastListeners.forEach((fn) => fn(id));
}

export const markOf = (row) => row.mark || row.id.slice(0, 2);

// `target` says which image: { kind: "render" | "library", id } or { kind: "pick", index }.
// With `wide` it is a labelled button for a panel's foot, not the bare icon of a tile.
// `also` adds actions of the workbench's own to the menu, after the programs, each
// { id, label, onPick }: "make character…". The control is then always a menu, and is drawn
// even where no program was found. `remove` adds a red delete entry at the foot of the menu,
// { label, onPick }, so a tile can be deleted from the same menu; it too makes the control a menu.
export function OpenIn({ target, label, wide = false, also = [], remove = null }) {
  const rows = useEditors();
  const showBanner = useBanner();
  const remembered = useLastEditor();
  const offered = (rows || []).filter((row) => row.found && row.shown);
  const extra = also.length > 0 || remove !== null;
  if (offered.length === 0 && !extra) return null;
  if (!label) label = extra ? "open in another program, or make a character" : "open in another program";
  const last = offered.find((row) => row.id === remembered) || offered[0];
  const own = new Map(also.map((item) => [item.id, item]));

  const open = (id) => {
    const chosen = offered.find((row) => row.id === id);
    if (!chosen) return;
    rememberEditor(id);
    api.editors
      .open({ editor: id, ...target })
      .then((answer) => showBanner(`opened a copy in ${answer.editor}`))
      .catch((error) => showBanner(error, true));
  };
  const toSettings = () => window.dispatchEvent(new CustomEvent("workbench:settings", { detail: { tab: "programs" } }));

  // A click or double click here is about the editor, not the tile or frame under it.
  const apart = (event) => event.stopPropagation();
  const icon = html`<${IconExternal} size=${14} />`;
  if (offered.length === 1 && !extra) {
    return html`<span class="open-in" onClick=${apart} onDblClick=${apart}>
      <button type="button" class=${wide ? "btn tonal" : "icon-btn"} aria-label=${`open a copy in ${last.name}`}
        title=${`open a copy in ${last.name}`} onClick=${() => open(last.id)}>${icon}${wide && ` open in ${last.name}`}</button>
    </span>`;
  }
  const items = [
    ...offered.map((row) => ({ id: row.id, label: row.name, mark: markOf(row), on: row.id === last.id })),
    ...(also.length > 0 && offered.length > 0 ? ["divider"] : []),
    ...also.map((item) => ({ id: item.id, label: item.label })),
    ...(offered.length > 0 ? ["divider", { id: "settings", label: "manage programs in settings…" }] : []),
    ...(remove ? ["divider", { id: "delete", label: remove.label, icon: html`<${IconTrash} size=${14} />`, danger: true }] : []),
  ];
  return html`<span class="open-in" onClick=${apart} onDblClick=${apart}>
    <${MenuButton} icon=${wide ? null : icon} label=${wide ? html`${icon} open in` : label}
      title=${extra ? "open a copy in another program, or make a character" : "open a copy in another program"} items=${items}
      onPick=${(id) => (id === "settings" ? toSettings() : id === "delete" ? remove.onPick() : own.has(id) ? own.get(id).onPick() : open(id))} />
  </span>`;
}
