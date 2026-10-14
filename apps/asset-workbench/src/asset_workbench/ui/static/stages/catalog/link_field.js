"use strict";

// A field that points at a file the workbench already holds: a library entry (a sheet, an
// animation, a still) or a frame set in any known project. It stores only the pointer; nothing is
// copied, and a pointer whose target has gone is shown as broken rather than dropped. A portrait
// shows as a picture with its star and a full-size button; other links show a small thumbnail and the
// name. Choosing happens in a grid of large pictures, starred ones first, and nothing is linked until
// "use" is pressed.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { IconAlert, IconCheck, IconExpand, IconImage, IconStar, IconX } from "../../ui/icons.js";
import { Lightbox } from "../../shared/lightbox.js";
import * as api from "../../lib/api.js";
import { entrySize, folderLabel, linkLabel, linkThumb, markLibrary, useLibrary } from "./portrait.js";

const KIND_WORD = { library: "library", frameset: "frame set" };

export function describeLink(link) {
  return link ? `${KIND_WORD[link.kind]} · ${link.ref}${link.project ? " · " + link.project : ""}` : "";
}

// What is chosen in the picker, as one string: a library entry by id, a frame set by its project and name.
const keyOf = (link) => (link.kind === "frameset" ? "frameset:" + JSON.stringify([link.project, link.ref]) : `${link.kind}:${link.ref}`);
function linkOf(key) {
  const at = key.indexOf(":");
  const kind = key.slice(0, at);
  if (kind !== "frameset") return { kind, ref: key.slice(at + 1) };
  const [project, ref] = JSON.parse(key.slice(at + 1));
  return { kind, ref, project };
}

function Star({ on, small }) {
  return html`<span class=${"bd " + (on ? "star" : "star off") + (small ? " sm dot" : "")} title=${on ? "starred in the library" : "not starred"}>
    <${IconStar} size=${small ? 10 : 12} filled=${on} />${!small && (on ? " starred" : " not starred")}</span>`;
}

// The viewer for one or several pictures at full size. A library entry's star can be toggled in it.
function Viewer({ items, index, heading, onIndex, onClose, onUse, useLabel }) {
  const onMark = (item, change) => (item.entryId ? markLibrary([item.entryId], change) : undefined);
  return html`<${Lightbox} items=${items} index=${index} onIndex=${onIndex} onClose=${onClose}
    onMark=${items.every((i) => i.entryId) ? onMark : undefined} onUse=${onUse} useLabel=${useLabel} heading=${heading} />`;
}

function itemOf(entry) {
  return { ...entry, entryId: entry.id, src: api.library.imageUrl(entry.id) };
}

function LinkDialog({ current, title, useLabel, onPick, onClose }) {
  const { entries } = useLibrary();
  const [kind, setKind] = useState(current?.kind || "library");
  const [projects, setProjects] = useState(null); // every known project, with its frame sets
  const [query, setQuery] = useState("");
  const [starredOnly, setStarredOnly] = useState(false);
  const [chosen, setChosen] = useState(current ? keyOf(current) : "");
  const [viewing, setViewingState] = useState(null); // index into what is shown, while the viewer is open
  // Escape closes the viewer or the dialog, never both: the listener reads this, not a render's copy of it.
  const viewingNow = useRef(null);
  const setViewing = (at) => { viewingNow.current = at; setViewingState(at); };
  useEffect(() => { api.catalog.framesets().then((d) => setProjects(d.projects)).catch(() => setProjects([])); }, []);
  useEffect(() => {
    const onKey = (event) => { if (event.key === "Escape" && viewingNow.current === null) onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const needle = query.trim().toLowerCase();
  const every = (entries || []).filter((e) => e.exists !== false && e.kind !== "track");
  const library = every.filter((e) => !needle || `${e.label || ""} ${e.prompt || ""} ${e.kind}`.toLowerCase().includes(needle))
    .filter((e) => !starredOnly || e.starred);
  const starred = library.filter((e) => e.starred);
  const rest = library.filter((e) => !e.starred);
  const sets = (projects || []).flatMap((p) => p.sets.map((s) => ({ ...s, project: p.path, projectLabel: p.label })));
  const framesets = sets.filter((s) => !needle || `${s.name} ${s.projectLabel}`.toLowerCase().includes(needle));
  const byProject = (projects || []).map((p) => ({ ...p, sets: framesets.filter((s) => s.project === p.path) }))
    .filter((p) => p.sets.length > 0);
  // What the viewer steps through is the grid as drawn: starred first, then the rest.
  const shown = kind === "library" ? [...starred, ...rest] : [];
  const choose = (key) => setChosen(key);
  const use = (key) => { if (key) onPick(linkOf(key)); };
  const chosenEntry = chosen.startsWith("library:") ? every.find((e) => e.id === chosen.slice(8)) : null;
  const chosenLink = chosen ? linkOf(chosen) : null;
  const chosenSet = chosenLink?.kind === "frameset"
    ? sets.find((s) => s.name === chosenLink.ref && s.project === chosenLink.project) || null : null;

  const keys = (key, indexInShown) => (event) => {
    if (event.key === " " && kind === "library") { event.preventDefault(); setViewing(indexInShown); }
    else if (event.key === "Enter") { event.preventDefault(); use(key); }
  };

  const card = (entry) => {
    const key = `library:${entry.id}`;
    const at = shown.indexOf(entry);
    return html`<div key=${key} class=${"pc" + (chosen === key ? " sel" : "")}>
      <div class="im">
        <button type="button" class="pc-pick" aria-label=${`${entry.label || entry.prompt || entry.id}${entry.starred ? ", starred" : ""}`}
          aria-pressed=${chosen === key} onClick=${() => choose(key)} onDblClick=${() => use(key)} onKeyDown=${keys(key, at)}>
          <img class="pic" src=${api.library.thumbUrl(entry.id, 320)} alt="" loading="lazy" />
        </button>
        ${entry.starred && html`<${Star} on=${true} small=${true} />`}
        <button type="button" class="bd big" title="view at full size" aria-label=${`view ${entry.label || entry.prompt || entry.id} at full size`}
          onClick=${() => setViewing(at)}><${IconExpand} size=${14} /></button>
        ${chosen === key && html`<span class="bd chk" aria-hidden="true"><${IconCheck} size=${13} /></span>`}
      </div>
      <div class="tx"><b>${entry.label || entry.prompt || entry.id}</b><small>${entry.kind}${entrySize(entry) ? " · " + entrySize(entry) : ""}</small></div>
    </div>`;
  };

  return html`<div class="dialog-scrim cat-scrim" onClick=${(e) => e.target === e.currentTarget && onClose()}>
    <div class="dialog wide pk" role="dialog" aria-label="choose a file to link">
      <div class="dialog-header">
        <span>${title}</span>
        <button type="button" class="icon-btn" title="close" aria-label="close" onClick=${onClose}><${IconX} size=${15} /></button>
      </div>
      <div class="pk-bar">
        <div class="fseg" role="group" aria-label="what to link">
          <button type="button" class=${kind === "library" ? "on" : ""} aria-pressed=${kind === "library"} onClick=${() => setKind("library")}>library <span class="mono hint">${every.length}</span></button>
          <button type="button" class=${kind === "frameset" ? "on" : ""} aria-pressed=${kind === "frameset"} onClick=${() => setKind("frameset")}>frame sets <span class="mono hint">${sets.length}</span></button>
        </div>
        <input type="search" class="plib-search" aria-label="search" placeholder="search by name or prompt" value=${query}
          onInput=${(e) => setQuery(e.currentTarget.value)} />
        ${kind === "library" && html`<button type="button" class=${"fchip" + (starredOnly ? " on" : "")} aria-pressed=${starredOnly}
          onClick=${() => setStarredOnly(!starredOnly)}><${IconStar} size=${12} filled=${starredOnly} /> starred only <span class="mono">${every.filter((e) => e.starred).length}</span></button>`}
      </div>
      <div class="pk-body">
        ${kind === "library"
          ? entries === null ? html`<p class="hint">reading the library…</p>`
            : library.length === 0 ? html`<p class="hint">${starredOnly ? "nothing starred matches" : "nothing in the library matches; save sheets and animations to it from the build steps"}</p>`
            : html`${starred.length > 0 && html`<div class="pk-grp"><${IconStar} size=${13} filled=${true} /><b>Starred</b> <span class="mono hint">${starred.length}</span>
                <span class="hint">the ones you picked out in the gallery and library</span></div>
              <div class="pk-grid">${starred.map(card)}</div>`}
              ${rest.length > 0 && html`${starred.length > 0 && html`<div class="pk-grp"><b>Everything else</b> <span class="mono hint">${rest.length}</span></div>`}
              <div class="pk-grid">${rest.map(card)}</div>`}`
          : projects === null ? html`<p class="hint">reading the frame sets…</p>`
            : byProject.length === 0 ? html`<p class="hint">${sets.length ? "no frame set matches" : "no project has frame sets yet; build one from the gallery or import frames"}</p>`
            : byProject.map((p) => html`<div class="pk-grp" key=${"grp:" + p.path} title=${p.path}><b>${p.label}</b> <span class="mono hint">${p.sets.length}</span></div>
              <div class="pk-grid" key=${"grid:" + p.path}>${p.sets.map((set) => {
                const key = keyOf({ kind: "frameset", ref: set.name, project: set.project });
                return html`<div key=${key} class=${"pc" + (chosen === key ? " sel" : "")}>
                  <div class="im"><button type="button" class="pc-pick" aria-label=${`frame set ${set.name} in ${set.projectLabel}`} aria-pressed=${chosen === key}
                    onClick=${() => choose(key)} onDblClick=${() => use(key)} onKeyDown=${keys(key, -1)}>
                    <img class="pic" src=${api.catalog.framesetThumbUrl(set.project, set.name, 320)} alt="" loading="lazy" /></button>
                    <span class="bd kind">${set.count} frame${set.count === 1 ? "" : "s"}</span>
                    ${chosen === key && html`<span class="bd chk" aria-hidden="true"><${IconCheck} size=${13} /></span>`}</div>
                  <div class="tx"><b>${set.name}</b><small>frame set · ${set.projectLabel}</small></div>
                </div>`;
              })}</div>`)}
      </div>
      <div class="pk-foot">
        ${chosen
          ? html`<span class="pk-th"><img class="pic" src=${chosenEntry ? api.library.thumbUrl(chosenEntry.id, 96) : chosenSet ? api.catalog.framesetThumbUrl(chosenSet.project, chosenSet.name, 96) : ""} alt="" /></span>
            <span class="pk-chosen"><b>${chosenEntry ? chosenEntry.label || chosenEntry.prompt || chosenEntry.id : chosenSet ? chosenSet.name : chosen}</b>
              <small class="hint">${chosenEntry ? (chosenEntry.starred ? "starred · " : "") + "library" : chosenSet ? "frame set · " + chosenSet.projectLabel : "frame set"}</small></span>`
          : html`<span class="hint">choose a picture</span>`}
        <span class="grow"></span>
        <span class="hint pk-keys">space shows it full size · enter uses it · double-click uses it</span>
        <button type="button" class="btn tonal" onClick=${onClose}>cancel</button>
        <button type="button" class="btn filled" disabled=${!chosen} onClick=${() => use(chosen)}>${useLabel}</button>
      </div>
    </div>
    ${viewing !== null && shown.length > 0 && html`<${Viewer} items=${shown.map(itemOf)} index=${Math.min(viewing, shown.length - 1)} heading=${title}
      onIndex=${setViewing} onClose=${() => setViewing(null)} useLabel=${useLabel}
      onUse=${(item) => { setViewing(null); use(`library:${item.entryId}`); }} />`}
  </div>`;
}

// What a link looks like in the form. `portrait` draws the large tile, the rest a one-line field.
export function LinkField({ label, value, onChange, portrait = false, subject = "" }) {
  const { entries, byId } = useLibrary();
  const [choosing, setChoosing] = useState(false);
  const [viewing, setViewing] = useState(false);
  const entry = value && value.kind === "library" ? byId.get(value.ref) : null;
  const known = entries !== null;
  const gone = !!value && (value.ok === false || (value.kind === "library" && known && (!entry || entry.exists === false)));
  const thumb = value && !gone ? linkThumb(value, byId, portrait ? 480 : 96) : "";
  const name = linkLabel(value, byId);
  const title = portrait ? `Choose a portrait${subject ? " for " + subject : ""}` : "Link a file";
  const useLabel = portrait ? "use as portrait" : "link this";
  const dialog = choosing && html`<${LinkDialog} current=${value} title=${title} useLabel=${useLabel} onClose=${() => setChoosing(false)}
    onPick=${(link) => { setChoosing(false); onChange(link); }} />`;
  const viewer = viewing && value && !gone && html`<${Viewer} index=${0} heading=${portrait ? `Portrait${subject ? " for " + subject : ""}` : ""}
    items=${[value.kind === "library" && entry ? itemOf(entry) : { id: value.ref, src: api.catalog.framesetThumbUrl(value.project, value.ref, 640), prompt: value.ref, kind: "still" }]}
    onIndex=${() => {}} onClose=${() => setViewing(false)} />`;

  if (!portrait) {
    return html`<div class="knob cat-field">
      <span class="knob-label">${label}</span>
      <div class="cat-link">
        ${value
          ? html`${thumb && html`<span class="cat-linkthumb"><img class="pic" src=${thumb} alt="" /></span>`}
            <span class=${"cat-linkname" + (gone ? " broken" : "")} title=${gone ? "the file this points at is gone" : describeLink(value)}>
              ${name}${gone ? " (missing)" : ""}</span>`
          : html`<span class="hint">nothing linked</span>`}
        <button type="button" class="btn tonal small" onClick=${() => setChoosing(true)}>${value ? "change" : "link a file"}</button>
        ${value && html`<button type="button" class="btn text small" onClick=${() => onChange(null)}>clear</button>`}
      </div>
      ${dialog}
    </div>`;
  }

  return html`<div class="pt-col">
    ${!value
      ? html`<button type="button" class="pt none" onClick=${() => setChoosing(true)}>
          <span class="pt-glyph"><${IconImage} size=${28} /></span>
          <span>no portrait yet</span><span class="btn filled small">choose a portrait</span></button>`
      : gone
      ? html`<div class="pt broken"><span class="pt-glyph"><${IconAlert} size=${26} /></span><b>the file is gone</b>
          <span class="hint">It was removed. The link is kept so you can see what it was.</span></div>`
      : html`<div class="pt">
          ${thumb ? html`<img class="pic" src=${thumb} alt=${`Portrait${subject ? " of " + subject : ""}`} />` : html`<span class="hint">reading…</span>`}
          ${value.kind === "library" ? html`<${Star} on=${!!(entry && entry.starred)} />` : html`<span class="bd kind">frame set</span>`}
          <button type="button" class="bd big" title="view at full size" aria-label="view the portrait at full size"
            onClick=${() => setViewing(true)}><${IconExpand} size=${14} /></button>
        </div>`}
    ${value && html`<div class="pt-cap"><b class=${gone ? "broken" : ""}>${name}${gone ? " (missing)" : ""}</b>
      <small>${gone ? "choose another, or clear it" : value.kind === "frameset" ? `frame set in ${folderLabel(value.project)} · shows its first frame` : `library · ${entry ? entry.kind : ""}${entrySize(entry) ? " · " + entrySize(entry) : ""}`}</small></div>
      <div class="cat-row"><button type="button" class="btn tonal small grow" onClick=${() => setChoosing(true)}>change</button>
        <button type="button" class="btn text small" onClick=${() => onChange(null)}>clear</button></div>`}
    ${dialog}${viewer}
  </div>`;
}
