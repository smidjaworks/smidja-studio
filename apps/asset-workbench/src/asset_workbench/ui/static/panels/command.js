"use strict";

// The ctrl+K palette (feature ideas canvas 2026-10-23, 13A): one box that goes anywhere and does
// anything. Typed words are asked of the server (/search.json: projects, catalog characters and
// assets, frame sets of every project, the library, saved prompts; read through lib/commands.js's
// searchHits, which leaves out the hits of a feature turned off) and of what the page offers
// right now (lib/commands.js: the shell's places and settings, a build step's "this set" menu).
// ↑↓ move, ↵ opens, Tab shows what can be done on the highlighted hit, a leading ">" lists only
// what can be done. What was opened from here is remembered (`command.recent`) and comes first.
// A command to an experimental place ends its row in the mini badge (experimental tag canvas
// 2026-11-04, 3A), read off the command as its label is.

import { useEffect, useMemo, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { commandsNow, rank, searchHits } from "../lib/commands.js";
import { keyOf } from "../lib/keymap.js";
import { pref, setPref } from "../lib/prefs.js";
import { Dialog } from "../ui/dialog.js";
import { KeyHints } from "../ui/key_hints.js";
import { TextField } from "../ui/fields.js";
import { ExperimentalMark } from "../ui/experimental_mark.js";
import { t, tw } from "../lib/i18n.js";

const RECENT_PREF = "command.recent";
const RECENT_MAX = 8;
// A pause in typing before the server is asked.
const DELAY = 120;
// What the palette searches, said under the list.
const SCOPE = "projects, catalog, sets, assets, prompts, actions, settings";
// The build steps a frame set opens on, for Tab on a set or a project.
const STEPS = [["pick", "pick"], ["edit", "edit"], ["pack", "sheet"], ["compose", "compose"]];

const hitKey = (hit) => `${hit.kind}:${hit.project || ""}:${hit.id}`;
const commandKey = (command) => `do:${command.group}:${command.id}`;
// A command that names a keymap action ("board.fit") shows that action's key, as bound now.
const chordOfCommand = (command) => {
  if (!command.key) return null;
  const dot = command.key.lastIndexOf(".");
  return keyOf(command.key.slice(0, dot), command.key.slice(dot + 1)) || null;
};

function recentNow() {
  const kept = pref(RECENT_PREF, []);
  return Array.isArray(kept) ? kept : [];
}

function remember(entry) {
  const rest = recentNow().filter((e) => e.key !== entry.key);
  setPref(RECENT_PREF, [entry, ...rest].slice(0, RECENT_MAX), { scope: "global" });
}

// What Tab offers on a hit: where it can be opened.
function actionsOn(hit) {
  if (hit.kind === "frameset" || hit.kind === "project") {
    return STEPS.map(([step, name]) => ({ id: step, label: t("open in {step}", { step: tw(name) }), step }));
  }
  return [{ id: "open", label: t("open") }];
}

// `onOpen(hit, step)` goes where a hit lives (App knows the places); `onClose` closes the palette.
export function CommandPalette({ onOpen, onClose }) {
  const [text, setText] = useState("");
  const [hits, setHits] = useState([]);
  const [cursor, setCursor] = useState(0);
  // The hit Tab opened, whose actions the list shows instead, or null.
  const [on, setOn] = useState(null);
  const listRef = useRef(null);
  const inputRef = useRef(null);
  // Into the box before the dialog would focus itself, so typing starts at once.
  useEffect(() => { if (inputRef.current) inputRef.current.focus(); }, []);
  // Read once, as it opens: what the page offers does not change while the palette covers it.
  const commands = useMemo(() => commandsNow(), []);
  const recent = useMemo(recentNow, []);

  const actionsOnly = text.trimStart().startsWith(">");
  const needle = (actionsOnly ? text.trimStart().slice(1) : text).trim();

  useEffect(() => {
    if (actionsOnly || !needle) { setHits([]); return undefined; }
    let current = true;
    const timer = setTimeout(() => {
      searchHits(needle).then((found) => { if (current) setHits(found); }).catch(() => { if (current) setHits([]); });
    }, DELAY);
    return () => { current = false; clearTimeout(timer); };
  }, [needle, actionsOnly]);
  useEffect(() => { setCursor(0); }, [text, on, hits]);

  const openHit = (found, step) => {
    // What was typed goes along: the library and the prompts open narrowed by it, so the hit is there.
    const hit = { ...found, q: found.q ?? needle };
    remember({ key: hitKey(hit), hit });
    onClose();
    onOpen(hit, step);
  };
  const runCommand = (command) => {
    remember({ key: commandKey(command), command: { id: command.id, group: command.group, label: command.label } });
    onClose();
    command.run();
  };

  // The rows, in sections: each `{ key, section, label, detail, go }`.
  const rows = [];
  if (on) {
    for (const action of actionsOn(on)) {
      rows.push({ key: action.id, section: `on ${on.label}`, label: action.label, detail: on.detail, go: () => openHit(on, action.step) });
    }
  } else {
    const live = new Map(commands.map((c) => [commandKey(c), c]));
    const recentKeys = new Set(recent.map((e) => e.key));
    if (!needle) {
      for (const entry of recent) {
        if (entry.hit && !actionsOnly) rows.push({ key: entry.key, section: t("recent"), label: entry.hit.label, detail: entry.hit.detail, hit: entry.hit, go: () => openHit(entry.hit) });
        const command = entry.command && live.get(entry.key);
        if (command) rows.push({ key: entry.key, section: t("recent"), label: command.label, detail: command.detail || command.group, experimental: command.experimental, go: () => runCommand(command) });
      }
    }
    // Hits the person opened before go first, then the server's order.
    const ordered = [...hits].sort((a, b) => Number(recentKeys.has(hitKey(b))) - Number(recentKeys.has(hitKey(a))));
    for (const hit of ordered) {
      rows.push({ key: hitKey(hit), section: t("go to"), label: hit.label, detail: hit.detail, hit, go: () => openHit(hit) });
    }
    const fitting = commands
      .map((c) => ({ c, score: rank(c.label, needle) }))
      .filter(({ c, score }) => score !== null && !(needle === "" && recentKeys.has(commandKey(c))))
      .sort((a, b) => (needle ? a.score - b.score : 0));
    for (const { c } of fitting) {
      rows.push({ key: commandKey(c), section: c.group, label: c.label, detail: c.detail, chord: chordOfCommand(c), experimental: c.experimental, go: () => runCommand(c) });
    }
  }
  // A section's rows together, in the order the sections first appear.
  const sections = [];
  for (const row of rows) {
    let section = sections.find((s) => s.name === row.section);
    if (!section) sections.push((section = { name: row.section, rows: [] }));
    section.rows.push(row);
  }
  const flat = sections.flatMap((s) => s.rows);
  const at = Math.min(cursor, Math.max(0, flat.length - 1));

  useEffect(() => {
    const row = listRef.current && listRef.current.querySelector(".cmdk-row.on");
    if (row && row.scrollIntoView) row.scrollIntoView({ block: "nearest" });
  }, [at]);

  const onKeyDown = (e) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      if (flat.length) setCursor((at + (e.key === "ArrowDown" ? 1 : -1) + flat.length) % flat.length);
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (flat[at]) flat[at].go();
    } else if (e.key === "Tab") {
      e.preventDefault();
      if (on) setOn(null);
      else if (flat[at] && flat[at].hit) setOn(flat[at].hit);
    } else if (e.key === "Backspace" && on && text === "") {
      setOn(null);
    }
  };

  let index = -1;
  return html`<${Dialog} label=${t("search everything")} onClose=${onClose} className="cmdk" scrimClass="cmdk-scrim">
    <div class="cmdk-field">
      <${TextField} bare type="search" className="cmdk-input" label=${t("search everything")} inputRef=${inputRef}
        placeholder=${on ? t("what to do on {name}", { name: on.label }) : t("go to anything, or > to do something")}
        value=${text} onInput=${(e) => setText(e.currentTarget.value)} onKeyDown=${onKeyDown} />
      <kbd class="cmdk-chord">ctrl K</kbd>
    </div>
    <div class="cmdk-list" role="listbox" aria-label="results" ref=${listRef}>
      ${sections.map((section) => html`<div class="cmdk-section" key=${section.name}>
        <div class="cmdk-head">${section.name}</div>
        ${section.rows.map((row) => {
          index += 1;
          const mine = index;
          return html`<div key=${row.key} role="option" aria-selected=${mine === at}
            class=${"cmdk-row" + (mine === at ? " on" : "")}
            onMouseMove=${() => mine !== at && setCursor(mine)} onClick=${() => row.go()}>
            <span class="cmdk-label">${row.label}</span>
            ${row.detail && html`<span class="cmdk-detail">${row.detail}</span>`}
            <${ExperimentalMark} item=${row} size="mini" />
            ${row.chord && html`<kbd class="cmdk-key">${row.chord}</kbd>`}
            ${mine === at && html`<span class="cmdk-enter" aria-hidden="true">↵</span>`}
          </div>`;
        })}
      </div>`)}
      ${flat.length === 0 && html`<div class="cmdk-none">${needle ? t("nothing fits “{query}”", { query: needle }) : t("type to search")}</div>`}
    </div>
    <div class="cmdk-foot">
      <${KeyHints} className="cmdk-keys" keys=${[["↑↓", t("move")], ["↵", t("open")], ["tab", on ? t("back") : t("actions on it")], [">", t("actions only")]]} />
      <span class="cmdk-scope">${SCOPE}</span>
    </div>
  <//>`;
}
