"use strict";

// A search kept under a name: the image library's collections and the prompt library's saved
// searches are the same row of chips under a query box, with the typed one offered for keeping.
// The query box's own completions are spelt here too, so both boxes offer the same terms.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { Chip } from "../ui/chip.js";
import { TextField } from "../ui/components.js";
import { IconX } from "../ui/icons.js";

// A value as a search term spells it: quoted when it holds a space.
export const term = (key, value) => `${key}:${/\s/.test(value) ? `"${value}"` : value}`;

// What a query box completes to: a `tag:` term per [tag, count] and a `project:` term per
// [name, count] (or per name, where there is no count).
export const suggestionsOf = ({ tags = [], projects = [] }) => [
  ...tags.map(([tag, n]) => ({ value: term("tag", tag), label: term("tag", tag), desc: String(n) })),
  ...projects.map((p) => {
    const [name, n] = Array.isArray(p) ? p : [p, null];
    return { value: term("project", name), label: term("project", name), desc: n == null ? "" : String(n) };
  }),
];

// `kept` [{id, name, query, count?}], the one matching `query` shown on; `onPick(k)` and `onRemove(k)`.
// The typed query, not kept yet, is offered as `saveLabel`; it is named in a line under the row and
// `onSave(name)` keeps it (a promise of true once it is). `noun` names one in the remove button
// ("saved search"), `name` in the naming line ("search": "name this search", "save search").
export function SavedQueries({ label, kept, query, onPick, onRemove, onSave, noun, name, saveLabel, className = "" }) {
  const [naming, setNaming] = useState(null); // the name being typed, or null
  const typed = query.trim();
  const offer = typed !== "" && !kept.some((k) => k.query === typed) && naming === null;
  const save = () => onSave(naming).then((done) => { if (done) setNaming(null); });
  return html`
    ${(kept.length > 0 || offer) && html`<div class=${"tag-row" + (className ? " " + className : "")} role="group" aria-label=${label}>
      ${kept.map((k) => html`<span class="saved-query" key=${k.id}>
        <${Chip} on=${k.query === typed} title=${k.query} count=${k.count} onClick=${() => onPick(k)}>${k.name}<//>
        <button type="button" class="icon-btn" aria-label=${`remove the ${noun} ${k.name}`}
          title=${`remove this ${noun}`} onClick=${() => onRemove(k)}><${IconX} size=${10} /></button>
      </span>`)}
      ${offer && html`<${Chip} onClick=${() => setNaming("")}>${saveLabel}<//>`}
    </div>`}
    ${naming !== null && html`<div class="plib-meta">
      <${TextField} label=${`name this ${name}`} value=${naming} placeholder="name" onInput=${(e) => setNaming(e.currentTarget.value)} />
      <button type="button" class="btn filled small" disabled=${naming.trim() === ""} onClick=${save}>save ${name}</button>
      <button type="button" class="btn tonal small" onClick=${() => setNaming(null)}>cancel</button>
    </div>`}`;
}
