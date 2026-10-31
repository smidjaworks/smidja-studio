"use strict";

// "copy from another game…" (canvas 2026-10-24, S1 and S3): each game keeps its own library and
// saved prompts, so this is how one game's pictures or prompts reach the open one. Pick the game,
// tick what to bring, copy. The library copies index rows only: the files stay where they are.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { Check } from "../ui/toggles.js";
import { SelectBox } from "../ui/select.js";
import { TextField } from "../ui/fields.js";
import { useAction } from "../ui/action.js";
import { useBanner } from "../ui/banner.js";
import { useAnswer } from "../lib/hooks.js";
import { plural } from "../lib/format.js";
import { EmptyState, Loading, NoMatch } from "../ui/empty.js";
import { IconBookmark, IconFolder, IconLibrary } from "../ui/icons.js";
import { ImageTile } from "./imagetile.js";
import { Thumb } from "./thumb.js";

const KINDS = {
  library: {
    noun: "image", word: "assets", ask: (game, q) => api.games.library(game, q), copy: (game, ids) => api.games.copyLibrary(game, ids),
  },
  prompts: {
    noun: "prompt", word: "prompts", ask: (game, q) => api.games.prompts(game, q), copy: (game, ids) => api.games.copyPrompts(game, ids),
  },
};

// `kind` is "library" or "prompts"; `onCopied()` after a copy (the place reads its list again).
export function CopyFromGame({ kind, onCopied, onClose }) {
  const showBanner = useBanner();
  const how = KINDS[kind];
  const [games, setGames] = useState(null);
  const [game, setGame] = useState("");
  const [query, setQuery] = useState("");
  const [chosen, setChosen] = useState(() => new Set());
  const { busy, run } = useAction();

  useEffect(() => {
    api.projects.list().then((d) => {
      const others = d.entries.filter((e) => !e.is_active);
      setGames(others);
      if (others.length) setGame(others[0].id);
    }).catch((e) => showBanner.error(e));
  }, []);
  const [found] = useAnswer(() => game && how.ask(game, query.trim()), [game, query],
    { delay: 200, onError: (e) => showBanner.error(e), empty: null });
  useEffect(() => setChosen(new Set()), [game]);

  const entries = found ? found.entries : [];
  const toggle = (id) => setChosen((was) => { const next = new Set(was); next.has(id) ? next.delete(id) : next.add(id); return next; });
  const copy = () => run(() => how.copy(game, [...chosen]), {
    onDone: () => {
      showBanner.done(`copied ${plural(chosen.size, how.noun)}`);
      onCopied && onCopied();
      onClose();
    },
  });

  return html`<${Dialog} wide label=${`copy ${how.word} from another game`} locked=${busy} onClose=${onClose}>
    <${DialogHeader} title=${`copy from another game`} step=${how.word} disabled=${busy} onClose=${onClose} />
    <div class="dialog-body copy-body">
      ${games === null
        ? html`<${Loading} inline>reading the games…<//>`
        : games.length === 0
        ? html`<${EmptyState} inline icon=${IconFolder} title="no other game">Open or make another game, and its ${how.word} can be
            copied here.<//>`
        : html`
          <div class="copy-tools">
            <${SelectBox} label="game" value=${game} options=${games.map((g) => ({ value: g.id, label: g.label }))}
              onChange=${(e) => setGame(e.currentTarget.value)} />
            <${TextField} bare type="search" label=${`search its ${how.word}`} placeholder=${`search its ${how.word}`} value=${query}
              onInput=${(e) => setQuery(e.currentTarget.value)} />
          </div>
          ${found === null
            ? html`<${Loading} inline>reading its ${how.word}…<//>`
            : entries.length === 0
            ? (query.trim()
              ? html`<${NoMatch} inline title=${`nothing matches “${query.trim()}”`} onClear=${() => setQuery("")}>The search hides
                  everything saved there.<//>`
              : html`<${EmptyState} inline icon=${kind === "library" ? IconLibrary : IconBookmark} title="nothing saved there yet">Its
                  ${how.word} show here once that game keeps some.<//>`)
            : kind === "library"
            ? html`<div class="pkr-grid copy-grid">
                ${entries.map((e) => html`<${ImageTile} pick key=${e.id} on=${chosen.has(e.id)}
                  thumb=${html`<${Thumb} src=${api.games.libraryThumb(game, e.id)} alt=${e.label || e.prompt || ""} fallback="" />`}
                  caption=${e.label || e.kind || "still"} title=${e.prompt || e.label || ""}
                  label=${`copy ${e.label || e.id}`} onClick=${() => toggle(e.id)} />`)}
              </div>`
            : html`<ul class="copy-list">
                ${entries.map((p) => html`<li key=${p.id}>
                  <${Check} label=${p.label || p.prompt} checked=${chosen.has(p.id)} onChange=${() => toggle(p.id)} />
                  ${p.label && html`<span class="hint">${p.prompt}</span>`}
                </li>`)}
              </ul>`}`}
    </div>
    <div class="dialog-footer">
      <span class="hint">${kind === "library" ? "the pictures stay where they are; the open game's assets list them too" : "kept in the open game's saved prompts"}</span>
      <span class="grow"></span>
      <button type="button" class="btn text" disabled=${busy} onClick=${onClose}>cancel</button>
      <button type="button" class="btn filled" disabled=${busy || chosen.size === 0} onClick=${copy}>
        ${chosen.size ? `copy ${plural(chosen.size, how.noun)}` : "copy"}</button>
    </div>
  </${Dialog}>`;
}
