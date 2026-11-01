"use strict";

// "Add references…" (catalog canvas 2026-10-28, B2): pictures a character is drawn from, several at
// once. Three columns: where to look on the left (for the character: its board and the references it
// has; then everything: renders, library, frame sets, the game's boards, a file from disk), the
// pictures in the middle, and what is picked on the right, in order, one of them starred as the
// portrait if the person wants a new one. A click picks or unpicks, shift-click picks a range; a
// reference it already has is greyed. Only pictures are offered: a clip, a track or a sheet is
// not something a character is drawn from. Renders and board pictures are kept in the library on the way
// (`POST /catalog/characters/add-references`, `pictures`).

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import * as api from "../../lib/api.js";
import { plural } from "../../lib/format.js";
import { useAction } from "../../ui/action.js";
import { IconStar, IconX } from "../../ui/icons.js";
import { PickerBody, PickerDialog, nameOf, readImageFile } from "../../shared/picker.js";
import { isPicture } from "../../shared/pipeline_kind.js";
import { keyOf } from "../../shared/sources.js";
import { Thumb, thumbRef } from "../../shared/thumb.js";

// A board picture as a picker item: a library picture is the library's, the rest the board's own.
const boardItem = (p) => (p.source.kind === "library"
  ? { from: "library", id: p.source.ref, key: keyOf({ kind: "library", id: p.source.ref }), label: p.name || "", prompt: "", starred: false }
  : { from: "board", id: p.source.ref, key: keyOf({ kind: "board", id: p.source.ref }), label: p.name || "", prompt: "", starred: false });

// The pictures among a board's things: those named, the ones in a group named, or all of them.
function picturesOf(doc, ids) {
  const named = new Set(ids);
  const inside = (it) => named.size === 0 || named.has(it.id) || (it.group && named.has(it.group));
  const seen = new Set();
  return doc.items.filter((it) => it.kind === "picture" && it.source && inside(it)).map(boardItem)
    .filter((item) => !seen.has(item.key) && seen.add(item.key));
}

// A picked item as the body's link.
const linkOf = (item) => (item.from === "frameset" ? { kind: "frameset", ref: item.id, project: item.project }
  : { kind: item.from === "render" ? "render" : item.from, ref: item.id });

const itemOfLink = (link) => (link.kind === "frameset"
  ? { from: "frameset", id: link.ref, project: link.project, key: keyOf(link), label: link.ref, prompt: "", starred: false }
  : { from: link.kind, id: link.ref, key: keyOf({ kind: link.kind, id: link.ref }), label: "", prompt: "", starred: false });

export function ReferencesDialog({ character, act, onClose }) {
  const [picked, setPicked] = useState([]);
  const [portrait, setPortrait] = useState(null); // a picked key, or null to keep the portrait
  const [own, setOwn] = useState(null); // its board's pictures
  const [boards, setBoards] = useState(null); // every board's pictures
  const last = useRef(null);
  const { busy, problem, run } = useAction({ inline: true });
  const board = (character.boards || []).find((b) => b.here && b.name != null && !b.removed);
  const have = new Set((character.references || []).map(keyOf));

  useEffect(() => {
    if (board) api.board.read(board.board_id).then((doc) => setOwn(picturesOf(doc, board.item_ids))).catch(() => setOwn([]));
    api.board.boards()
      .then((list) => Promise.all(list.boards.map((b) => api.board.read(b.id).then((doc) => picturesOf(doc, [])))))
      .then((all) => { const seen = new Set(); setBoards(all.flat().filter((i) => !seen.has(i.key) && seen.add(i.key))); })
      .catch(() => setBoards([]));
  }, []);

  const custom = {
    ...(board ? { mine: { label: `its board: ${board.name}`, items: own } } : {}),
    refs: { label: "its references", items: (character.references || []).map(itemOfLink) },
    boards: { label: "boards", items: boards },
  };
  const side = [{ head: `for ${character.name}` }, ...(board ? ["mine"] : []), "refs",
    { head: "everything" }, "renders", "library", "frameset", "boards", "disk"];

  const toggle = (item) => setPicked((now) => (now.some((p) => p.key === item.key) ? now.filter((p) => p.key !== item.key) : [...now, item]));
  const click = (item, event, flat) => {
    if (have.has(item.key)) return;
    if (event?.shiftKey && last.current && flat) {
      const a = flat.findIndex((i) => i.key === last.current);
      const b = flat.findIndex((i) => i.key === item.key);
      if (a >= 0 && b >= 0) {
        const range = flat.slice(Math.min(a, b), Math.max(a, b) + 1).filter((i) => !have.has(i.key));
        setPicked((now) => [...now, ...range.filter((i) => !now.some((p) => p.key === i.key))]);
        last.current = item.key;
        return;
      }
    }
    last.current = item.key;
    toggle(item);
  };
  const take = (file) => readImageFile(file)
    .then((read) => api.board.picture({ upload: { name: read.name, data: read.data } }))
    .then((kept) => setPicked((now) => [...now, boardItem({ source: kept.source, name: kept.name })]))
    .catch(() => {});
  const leave = (key) => { setPicked((now) => now.filter((p) => p.key !== key)); if (portrait === key) setPortrait(null); };

  // Refused, it says so here and stays open; added, the catalog is read again and it closes.
  const submit = () => run(() => api.catalog.characters.addReferences({
    id: character.id, pictures: picked.map(linkOf),
    portrait: portrait ? picked.findIndex((p) => p.key === portrait) : null,
  }), { onDone: () => { act(Promise.resolve(), `added ${plural(picked.length, "reference")}`); onClose(); } });

  const aside = html`<aside class="pkr-picked" aria-label="picked">
    <div class="pkr-picked-head"><b>picked</b> <span class="mono hint">${picked.length}</span></div>
    ${picked.length === 0 ? html`<p class="hint">click pictures to pick them; they are added in this order</p>`
      : html`<ol class="pkr-picked-list">${picked.map((item) => html`<li key=${item.key} class=${item.key === portrait ? "portrait" : ""}>
        <${Thumb} item=${thumbRef(item)} w=${96} lazy=${false} alt="" />
        <span class="grow">${item.key === portrait ? "portrait" : "reference"}<small class="hint">${nameOf(item)}</small></span>
        <button type="button" class=${"icon-btn" + (item.key === portrait ? " on" : "")} aria-pressed=${item.key === portrait}
          aria-label=${item.key === portrait ? "keep the portrait it has" : "make it the portrait"} title=${item.key === portrait ? "keep the portrait it has" : "make it the portrait"}
          onClick=${() => setPortrait(item.key === portrait ? null : item.key)}><${IconStar} size="sm" filled=${item.key === portrait} /></button>
        <button type="button" class="icon-btn" aria-label=${"unpick " + nameOf(item)} title="unpick" onClick=${() => leave(item.key)}><${IconX} size="sm" /></button>
      </li>`)}</ol>`}
    ${problem && html`<div class="note-error" role="alert">${problem}</div>`}
  </aside>`;

  return html`<${PickerDialog} title=${`choose references for ${character.name}`} label="choose references" scrimClass="cat-scrim" onClose=${onClose}
      footer=${html`<span class="hint pk-keys">click picks · shift-click a range · space shows it big</span>
        <span class="grow"></span>
        <button type="button" class="btn text" disabled=${busy} onClick=${onClose}>cancel</button>
        <button type="button" class="btn filled" disabled=${busy || picked.length === 0} onClick=${submit}>${busy ? "adding…"
          : picked.length ? `add ${plural(picked.length, "reference")}` : "add references"}</button>`}>
    <${PickerBody} places=${["renders", "library", "frameset", "disk", ...Object.keys(custom)]} side=${side} custom=${custom}
      first=${board ? "mine" : "renders"} chosen=${picked.map((p) => p.key)} multi=${true} detail=${false} aside=${aside}
      refuse=${(item) => (have.has(item.key) ? "already a reference" : null)} starredFirst=${true}
      keep=${(item) => isPicture(item) && (item.from !== "library" || !item.kind || item.kind === "still")}
      onClick=${click} onTake=${take} heading=${`references for ${character.name}`}
      empty=${{ mine: "no pictures among the things it was made of", refs: "no references yet", boards: "no pictures on the boards",
        library: "nothing kept in assets yet", frameset: "no project has frame sets yet" }} />
  </${PickerDialog}>`;
}
