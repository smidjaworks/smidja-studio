"use strict";

// "Generate with character": above the prompts, one row that puts a catalog character to work. Its
// description goes in front of every prompt, and, for a pipeline that starts from a picture, its
// references become the source pictures (a picture chosen for a node by hand still wins). The choice
// is the project's and is remembered, so a batch of renders for one character is one pick.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { SelectBox } from "../ui/components.js";
import { useBanner } from "../ui/banner.js";
import * as api from "../lib/api.js";

// The characters of the catalog with what the bar needs of each; none while it is empty or unread.
export function useCharacters() {
  const showBanner = useBanner();
  const [characters, setCharacters] = useState([]);
  useEffect(() => {
    let alive = true;
    api.catalog.read().then((d) => alive && setCharacters(d.characters)).catch((e) => alive && showBanner(e, true));
    return () => { alive = false; };
  }, []);
  return characters;
}

const NONE = "";

// `value` is `{id, references: [library ids], describe}` or null; `takesPictures` says whether the
// pipeline has a source picture to put a reference in.
export function CharacterBar({ characters, value, takesPictures, onChange }) {
  if (characters.length === 0) return null;
  const character = value && characters.find((c) => c.id === value.id);
  const refs = character ? (character.references || []).filter((r) => r.kind === "library" && r.ok !== false) : [];
  const picked = new Set(value ? value.references : []);
  const choose = (id) => {
    if (id === NONE) return onChange(null);
    const next = characters.find((c) => c.id === id);
    // A new character starts with its description on and every reference chosen.
    onChange({
      id,
      references: (next.references || []).filter((r) => r.kind === "library" && r.ok !== false).slice(0, 4).map((r) => r.ref),
      describe: !!(next.description || "").trim(),
    });
  };
  const toggle = (ref) =>
    onChange({ ...value, references: picked.has(ref) ? value.references.filter((r) => r !== ref) : [...value.references, ref] });

  return html`<section class="char-bar" aria-label="generate with a character">
    <div class="char-line">
      <span class="knob-label">character</span>
      <div class="char-pick"><${SelectBox} label="character" value=${character ? character.id : NONE}
        onChange=${(e) => choose(e.currentTarget.value)}
        options=${[[NONE, "none"], ...characters.map((c) => [c.id, c.name])]} /></div>
      ${character && html`<button type="button" class=${"fchip" + (value.describe ? " on" : "")} aria-pressed=${value.describe}
        disabled=${!(character.description || "").trim()}
        title=${(character.description || "").trim() || "this character has no description"}
        onClick=${() => onChange({ ...value, describe: !value.describe })}>add description</button>`}
      ${character && value.describe && html`<span class="hint char-desc" title=${character.description}>${character.description}</span>`}
    </div>
    ${character && html`<div class="char-line">
      <span class="knob-label">references</span>
      ${refs.length === 0
        ? html`<span class="hint">this character has no pictures in the library; add some in the catalog</span>`
        : refs.map((r, i) => html`<button type="button" key=${r.ref} class=${"char-ref" + (picked.has(r.ref) ? " on" : "")}
            aria-pressed=${picked.has(r.ref)} aria-label=${`reference ${i + 1}`} onClick=${() => toggle(r.ref)}>
            <img src=${api.library.thumbUrl(r.ref, 96)} alt="" loading="lazy" /></button>`)}
      ${refs.length > 0 && !takesPictures && html`<span class="hint">this pipeline starts from no picture, so only the description is used</span>`}
    </div>`}
  </section>`;
}
