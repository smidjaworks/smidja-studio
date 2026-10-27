"use strict";

// A field that points at a file the workbench already holds: a library entry (a sheet, an
// animation, a still) or a frame set in any known project. It stores only the pointer; nothing is
// copied, and a pointer whose target has gone is shown as broken rather than dropped. A portrait
// shows as a picture with its star and a full-size button; other links show a small thumbnail and the
// name. Choosing happens in a grid of large pictures, starred ones first, and nothing is linked until
// "use" is pressed.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { PickerBody, PickerDialog } from "../../shared/picker.js";
import { IconAlert, IconExpand, IconImage, IconStar } from "../../ui/icons.js";
import { EmptySlot, Loading } from "../../ui/empty.js";
import { Lightbox } from "../../shared/lightbox.js";
import * as api from "../../lib/api.js";
import { entrySize, linkLabel, linkThumb, markLibrary, useLibrary } from "./portrait.js";
import { fromKey, keyOf, sourceOf } from "../../shared/sources.js";
import { Thumb } from "../../shared/thumb.js";
import { folderName } from "../../lib/format.js";
import { Field } from "./fields.js";

export function describeLink(link) {
  if (!link) return "";
  const source = sourceOf(link);
  return `${source.home || source.word(link)} · ${link.ref}${link.project ? " · " + link.project : ""}`;
}

function Star({ on, small }) {
  return html`<span class=${"bd " + (on ? "star" : "star off") + (small ? " sm dot" : "")} title=${on ? "starred in the library" : "not starred"}>
    <${IconStar} size=${small ? "xs" : "sm"} filled=${on} />${!small && (on ? " starred" : " not starred")}</span>`;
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

function LinkDialog({ current, title, useLabel, onPick, onClose, kinds }) {
  const { entries } = useLibrary();
  const [chosen, setChosen] = useState(current ? keyOf(current) : "");
  const [sets, setSets] = useState([]); // every known project's frame sets, for the footer's name
  useEffect(() => { api.catalog.framesets().then((d) => setSets(d.projects.flatMap((p) => p.sets.map((s) => ({ ...s, project: p.path, projectLabel: p.label }))))).catch(() => {}); }, []);

  const every = (entries || []).filter((e) => e.exists !== false && (kinds ? kinds.includes(e.kind) : e.kind !== "track"));
  const use = (key) => { if (key) onPick(fromKey(key)); };
  const chosenEntry = chosen.startsWith("library:") ? every.find((e) => e.id === chosen.slice(8)) : null;
  const chosenLink = chosen ? fromKey(chosen) : null;
  const chosenSet = chosenLink?.kind === "frameset"
    ? sets.find((s) => s.name === chosenLink.ref && s.project === chosenLink.project) || null : null;

  return html`<${PickerDialog} title=${title} label="choose a file to link" scrimClass="cat-scrim" onClose=${onClose}
      footer=${html`${chosen
          ? html`<span class="pk-th"><${Thumb} className="pic" item=${chosenLink} w=${96} lazy=${false} /></span>
            <span class="pk-chosen"><b>${chosenEntry ? chosenEntry.label || chosenEntry.prompt || chosenEntry.id : chosenSet ? chosenSet.name : chosen}</b>
              <small class="hint">${chosenEntry ? (chosenEntry.starred ? "starred · " : "") + "library" : chosenSet ? "frame set · " + chosenSet.projectLabel : "frame set"}</small></span>`
          : html`<span class="hint">choose a picture</span>`}
        <span class="grow"></span>
        <span class="hint pk-keys">space shows it full size · enter uses it · double-click uses it</span>
        <button type="button" class="btn text" onClick=${onClose}>cancel</button>
        <button type="button" class="btn filled" disabled=${!chosen} onClick=${() => use(chosen)}>${useLabel}</button>`}>
    <${PickerBody} places=${kinds ? ["library"] : current?.kind === "frameset" ? ["frameset", "library"] : ["library", "frameset"]}
      given=${entries === null ? undefined : { library: every }} starredFirst=${true} chosen=${chosen ? [chosen] : []}
      heading=${title} useLabel=${useLabel}
      onMark=${(item, change) => markLibrary([item.entryId], change)}
      onClick=${(img) => setChosen(img.key)} onUse=${(img) => use(img.key)}
      empty=${{ library: "nothing in the library matches; save sheets and animations to it from the build steps",
        frameset: "no project has frame sets yet; build one from the gallery or import frames" }} />
  </${PickerDialog}>`;
}

// What a link looks like in the form. `portrait` draws the large tile, the rest a one-line field.
// `kinds` keeps the choice to library entries of those kinds (a slot's sheet, its animation).
export function LinkField({ label, value, onChange, portrait = false, subject = "", kinds, hint, title: asked, actions = null }) {
  const { entries, byId } = useLibrary();
  const [choosing, setChoosing] = useState(false);
  const [viewing, setViewing] = useState(false);
  const entry = value && value.kind === "library" ? byId.get(value.ref) : null;
  const known = entries !== null;
  const gone = !!value && (value.ok === false || (value.kind === "library" && known && (!entry || entry.exists === false)));
  const thumb = value && !gone ? linkThumb(value, byId, portrait ? 480 : 96) : "";
  const name = linkLabel(value, byId);
  const title = asked || (portrait ? `Choose a portrait${subject ? " for " + subject : ""}` : "Link a file");
  const useLabel = portrait ? "use as portrait" : "link this";
  const dialog = choosing && html`<${LinkDialog} current=${value} title=${title} useLabel=${useLabel} kinds=${kinds} onClose=${() => setChoosing(false)}
    onPick=${(link) => { setChoosing(false); onChange(link); }} />`;
  const viewer = viewing && value && !gone && html`<${Viewer} index=${0} heading=${portrait ? `portrait${subject ? " for " + subject : ""}` : ""}
    items=${[value.kind === "library" && entry ? itemOf(entry) : { id: value.ref, src: sourceOf(value).imageUrl(value), prompt: value.ref, kind: "still" }]}
    onIndex=${() => {}} onClose=${() => setViewing(false)} />`;

  if (!portrait) {
    return html`<${Field} label=${label} hint=${hint}>
      <div class="cat-link">
        ${value
          ? html`${thumb && html`<span class="cat-linkthumb"><${Thumb} className="pic" src=${thumb} lazy=${false} /></span>`}
            <span class=${"cat-linkname" + (gone ? " broken" : "")} title=${gone ? "the file this points at is gone" : describeLink(value)}>
              ${name}${gone ? " (missing)" : ""}</span>`
          : html`<${EmptySlot} small>nothing linked<//>`}
        <button type="button" class="btn tonal small" onClick=${() => setChoosing(true)}>${value ? "change" : "link a file"}</button>
        ${value && html`<button type="button" class="btn text small" onClick=${() => onChange(null)}>clear</button>`}
      </div>
      ${dialog}
    <//>`;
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
          ${thumb ? html`<${Thumb} className="pic" src=${thumb} alt=${`portrait${subject ? " of " + subject : ""}`} lazy=${false} />` : html`<${Loading} slot className="pt-reading">reading the picture…<//>`}
          ${value.kind === "library" ? html`<${Star} on=${!!(entry && entry.starred)} />` : html`<span class="bd kind">frame set</span>`}
          <button type="button" class="bd big" title="view at full size" aria-label="view the portrait at full size"
            onClick=${() => setViewing(true)}><${IconExpand} size="md" /></button>
        </div>`}
    ${value && html`<div class="pt-cap"><b class=${gone ? "broken" : ""}>${name}${gone ? " (missing)" : ""}</b>
      <small>${gone ? "choose another, or clear it" : value.kind === "frameset" ? `frame set in ${folderName(value.project)} · shows its first frame` : `library · ${entry ? entry.kind : ""}${entrySize(entry) ? " · " + entrySize(entry) : ""}`}</small></div>
      <div class="cat-row"><button type="button" class="btn tonal small grow" onClick=${() => setChoosing(true)}>change</button>
        ${!gone && actions}
        <button type="button" class="btn text small" onClick=${() => onChange(null)}>clear</button></div>`}
    ${dialog}${viewer}
  </div>`;
}
