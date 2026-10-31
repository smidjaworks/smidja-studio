"use strict";

// Open an image in another program (the ones built in and those in editors.yaml): the icon a tile,
// a lightbox and a pick frame carry. The server looks for the programs when it starts and
// the page asks once, here; an editor not installed, or hidden in settings, is not offered,
// and with none to offer there is no icon at all. Which programs are offered is set in
// settings › programs only; the menu holds no way there. Each program says which file types it
// opens (`opens`, extensions), and is offered only for those: a clip is never handed to a paint
// program. The program is started on a copy of the image, so what is saved there never reaches
// the render or its thumbnail.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { pref, setPref } from "../lib/prefs.js";
import { folderName } from "../lib/format.js";
import { useBanner } from "../ui/banner.js";
import { MenuButton } from "../ui/menus.js";
import { IconExternal } from "../ui/icons.js";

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

// Whether a program opens `file` (a name or a path), by its extension; "*" opens anything.
export function canOpen(row, file) {
  const opens = row.opens || [];
  if (opens.includes("*")) return true;
  const name = folderName(file || "");
  const dot = name.lastIndexOf(".");
  return dot > 0 && opens.includes(name.slice(dot).toLowerCase());
}

// `target` says which image: { kind: "render" | "library", id } or { kind: "pick", index }; `file`
// is its file's name or path, for which programs open it. With `wide` it is a labelled button for a panel's foot, not the bare icon of a tile. It only
// opens: the workbench's own actions on the picture and remove are the ItemMenu beside it.
export function OpenIn({ target, file, label = "open in another program", wide = false }) {
  const rows = useEditors();
  const showBanner = useBanner();
  const remembered = useLastEditor();
  const offered = (rows || []).filter((row) => row.found && row.shown && canOpen(row, file));
  if (offered.length === 0) return null;
  const last = offered.find((row) => row.id === remembered) || offered[0];

  const open = (id) => {
    const chosen = offered.find((row) => row.id === id);
    if (!chosen) return;
    rememberEditor(id);
    api.editors
      .open({ editor: id, ...target })
      .then((answer) => showBanner.done(`opened a copy in ${answer.editor}`))
      .catch((error) => showBanner.error(error));
  };

  // A click or double click here is about the editor, not the tile or frame under it.
  const apart = (event) => event.stopPropagation();
  const icon = html`<${IconExternal} size="md" />`;
  if (offered.length === 1) {
    return html`<span class="open-in" onClick=${apart} onDblClick=${apart}>
      <button type="button" class=${wide ? "btn tonal" : "icon-btn"} aria-label=${`open a copy in ${last.name}`}
        title=${`open a copy in ${last.name}`} onClick=${() => open(last.id)}>${icon}${wide && ` open in ${last.name}`}</button>
    </span>`;
  }
  const items = offered.map((row) => ({ id: row.id, label: row.name, mark: markOf(row), on: row.id === last.id }));
  return html`<span class="open-in" onClick=${apart} onDblClick=${apart}>
    <${MenuButton} icon=${wide ? null : icon} label=${wide ? html`${icon} open in` : label}
      title="open a copy in another program" items=${items} onPick=${open} />
  </span>`;
}
