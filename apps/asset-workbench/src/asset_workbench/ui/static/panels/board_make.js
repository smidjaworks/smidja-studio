"use strict";

// Making things from the board (idea board canvas 2026-10-25, M): what a group or a selection holds
// becomes a character in the catalog, prompts in a generate tab, or the palette of a tab. Each is
// remembered on the thing it was made from (`made`, drawn as chips the person can follow). Also the
// empty board's "start from a sentence" (R1): the writer turns one line into notes and a palette.
//
// What is read from the board: the notes' text, each picture described first by the describe
// pipeline (optional), the swatches' colours and the firm relations between the things (a loose one
// is a "reminds me of" and is left out, as its switch says). The sentence dialog reads the same of
// the things chosen for it.

import { useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { plural } from "../lib/format.js";
import { pref, setPref, tabKey } from "../lib/prefs.js";
import { defineKeys, keyOf, useKeymap } from "../lib/keymap.js";
import { titleOf } from "../lib/markdown.js";
import { useAction } from "../ui/action.js";
import { useBanner } from "../ui/banner.js";
import { Check, NumberField, Segmented, SelectBox, TextField } from "../ui/components.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { Chip } from "../ui/chip.js";
import { IconNote, IconPage, IconPalette, IconRectDashed } from "../ui/icons.js";
import { useProgress } from "../state/progress.js";
import { ROLES } from "../shared/catalog_status.js";
import { ImageTile } from "../shared/imagetile.js";
import { TARGET_FOR_KIND, kindOf } from "../shared/pipeline_kind.js";
import { membersOf } from "./board_model.js";
import { isContainer, kindFor, nameOf, pictureUrl, reading } from "./board_kinds.js";
import { t, tn, tw, w } from "../lib/i18n.js";

const DESCRIBE = "Describe this picture for an image prompt: the subject, its look, colours and art style. " +
  "One short paragraph. Leave out the background unless it is the subject.";
const MAX_COUNT = 50;
const MAX_PALETTE = 16;

// What a make acts on: a group's things (and the things of the groups inside it), or the things
// selected (a selected group counts as its things). `owners` are what the made link is kept on.
export function scopeOf(items, ids) {
  const picked = items.filter((it) => ids.has(it.id));
  const inside = (groupId, seen = new Set()) => {
    if (seen.has(groupId)) return [];
    seen.add(groupId);
    return membersOf(items, groupId).flatMap((it) => (isContainer(it) ? inside(it.id, seen) : [it]));
  };
  const things = new Map();
  for (const it of picked) for (const t of isContainer(it) ? inside(it.id) : [it]) things.set(t.id, t);
  const group = picked.length === 1 && isContainer(picked[0]) ? picked[0] : null;
  return { things: [...things.values()], group, owners: picked };
}

// The scope's parts the writer can read.
function partsOf(doc, scope) {
  const things = scope.things;
  const ids = new Set(things.map((t) => t.id));
  const byId = new Map(doc.items.map((it) => [it.id, it]));
  const colours = [...new Set(reading(things, "colours").flatMap((t) => t.colours))].slice(0, MAX_PALETTE);
  // A colour's name, where a swatch gives it one: the writer reads "coat #c84b2c".
  const colourNames = {};
  for (const sw of reading(things, "colours")) sw.colours.forEach((c, i) => { if (sw.names?.[i] && !colourNames[c]) colourNames[c] = sw.names[i]; });
  return {
    pictures: reading(things, "pictures"),
    notes: reading(things, "notes").filter((t) => t.text.trim()),
    colours,
    colourNames,
    relations: doc.edges.filter((e) => !e.loose && (ids.has(e.from) || ids.has(e.to)) && byId.get(e.from) && byId.get(e.to))
      .map((e) => `${nameOf(byId.get(e.from))} — ${e.label || "related to"} → ${nameOf(byId.get(e.to))}`
        + (e.note?.trim() ? `: ${e.note.trim().replace(/\s+/g, " ")}` : "")),
    // A group's make may also read the notes of no group: the board's loose thoughts about the game.
    loose: scope.group ? reading(doc.items, "notes").filter((it) => !it.group && it.text.trim() && !ids.has(it.id)) : [],
  };
}

// A board picture as describe and the catalog take it.
const pictureBody = (p) => (p.source.kind === "library" ? { library_id: p.source.ref } : { board: p.source.ref });

// One describe per picture, in turn; {item id: text}. Stops at the first failure.
export async function describePictures(track, pictures) {
  const said = {};
  for (const [i, p] of pictures.entries()) {
    const label = t("describing {name} ({at} of {all})", { name: nameOf(p) || t("a picture"), at: i + 1, all: pictures.length });
    const data = await track(label, (id) => api.describe.run({ ...pictureBody(p), question: DESCRIBE, shape: "free" }, id), { stage: "board" });
    if (data.cancelled) break;
    said[p.id] = (data.items || []).map((x) => x.text).filter(Boolean).join(" ").trim() || String(data.raw || "").trim();
  }
  return said;
}

// What the writer is given: the scope's name, its notes, the pictures as described, the relations and
// the colours, each as a short section.
export function ideaOf({ name, notes, described, relations, colours, colourNames = {} }) {
  const parts = [];
  if (name) parts.push(`Subject: ${name}`);
  if (notes.length) parts.push("Notes:\n" + notes.map((n) => n.text.trim()).join("\n\n"));
  if (described.length) parts.push("Reference pictures:\n" + described.map(([n, d]) => `- ${n ? n + ": " : ""}${d}`).join("\n"));
  if (relations.length) parts.push("Relations:\n" + relations.map((r) => `- ${r}`).join("\n"));
  if (colours.length) parts.push(`Palette: ${colours.map((c) => (colourNames[c] ? `${colourNames[c]} ${c}` : c)).join(", ")}`);
  return parts.join("\n\n");
}

const pipelinesOf = (workflows) => workflows.filter((w) => w.type !== "text");
const titleOfPipeline = (w) => (w.title || w.name || w.ref).replace(/\.json$/, "");

// "prompts…": what the writer reads, how many, for which pipeline and into which tab.
export function PromptsDialog({ doc, scope, tabs, workflows, onMade, onClose }) {
  const track = useProgress();
  const parts = partsOf(doc, scope);
  const name = scope.group?.name || (scope.owners.length === 1 ? nameOf(scope.owners[0]) : "");
  const pipelines = pipelinesOf(workflows);
  const open = tabs?.tabs || [];
  const active = open.find((t) => t.id === tabs?.active);
  const [read, setRead] = useState({ pictures: parts.pictures.length > 0, notes: true, colours: true, relations: true, loose: false });
  const [count, setCount] = useState(6);
  const [into, setInto] = useState("new");
  const [pipeline, setPipeline] = useState(active?.pipeline || pipelines[0]?.ref || "");
  const [step, setStep] = useState("");
  const { busy, problem, run } = useAction({ inline: true });

  const tab = open.find((t) => t.id === into);
  const chosen = pipelines.find((w) => w.ref === (tab ? tab.pipeline : pipeline));
  const target = TARGET_FOR_KIND[kindOf(chosen?.type)] || "qwen";
  const anything = (read.pictures && parts.pictures.length) || (read.notes && parts.notes.length) ||
    (read.colours && parts.colours.length) || (read.relations && parts.relations.length) || (read.loose && parts.loose.length) || name;
  const n = Math.max(1, Math.min(MAX_COUNT, Number(count) || 1));
  const why = !anything ? t("there is nothing here to write from")
    : into === "new" && !pipeline ? t("choose a pipeline: there is none yet")
    : tab && !tab.pipeline ? t("that tab has no pipeline yet") : "";

  const write = (thenOpen) => run(async () => {
    setStep(read.pictures && parts.pictures.length ? t("describing the pictures…") : t("writing…"));
    const said = read.pictures ? await describePictures(track, parts.pictures) : {};
    // The tab is opened (or made) first: the writer writes into the active one.
    const tabs2 = into === "new" ? await api.generate.newTab("blank", { pipeline }) : await api.generate.openTab(into);
    const tabId = tabs2.active;
    setStep(t("writing…"));
    const existing = into === "new" ? null : (await api.prompts.read()).prompts;
    const idea = ideaOf({
      name,
      notes: [...(read.notes ? parts.notes : []), ...(read.loose ? parts.loose : [])],
      described: parts.pictures.filter((p) => said[p.id]).map((p) => [p.name, said[p.id]]),
      relations: read.relations ? parts.relations : [],
      colours: read.colours ? parts.colours : [],
      colourNames: parts.colourNames,
    });
    const data = await track(tn(n, "writing {n} prompt from the board", "writing {n} prompts from the board"),
      (id) => api.prompts.generate({ idea, count: n, target_model: target, existing }, id), { stage: "prompts", tab: tabId });
    if (data.cancelled) return;
    await api.prompts.save();
    onMade({ kind: "prompts", label: `${plural(data.added, "prompt")} · tab ${tabId}`, tab: tabId }, tabs2, thenOpen);
  });

  const reads = [
    ["pictures", parts.pictures.length && tn(parts.pictures.length, "{n} picture, described first", "{n} pictures, described first")],
    ["notes", parts.notes.length && (parts.notes.length === 1 ? t("the note: \"{text}…\"", { text: parts.notes[0].text.trim().slice(0, 40) }) : tn(parts.notes.length, "{n} note", "{n} notes"))],
    ["colours", parts.colours.length && tn(parts.colours.length, "{n} colour, as the palette", "{n} colours, as the palette")],
    ["relations", parts.relations.length && tn(parts.relations.length, "{n} relation", "{n} relations")],
    ["loose", parts.loose.length && t("the board's loose notes ({n})", { n: parts.loose.length })],
  ].filter(([, label]) => label);

  return html`<${Dialog} label=${t("prompts from the board")} className="bd-make-dialog" locked=${busy} onClose=${onClose}>
    <${DialogHeader} title=${t("prompts from {what}", { what: name || tn(scope.things.length, "{n} thing", "{n} things") })} disabled=${busy} onClose=${onClose} />
    <div class="dialog-body bd-make">
      <div class="handoff-field"><span class="cap">${t("the writer reads")}</span>
        ${reads.length ? reads.map(([key, label]) => html`<${Check} key=${key} label=${label} checked=${read[key]} disabled=${busy}
          onChange=${() => setRead((r) => ({ ...r, [key]: !r[key] }))} />`)
          : html`<span class="hint">${t("only the name: put notes or pictures in it first")}</span>`}
      </div>
      <div class="bd-make-row">
        <${NumberField} label=${t("how many")} value=${count} min=${1} max=${MAX_COUNT} disabled=${busy} onInput=${(e) => setCount(e.currentTarget.value)} />
        <label class="handoff-field"><span class="cap">${t("into")}</span>
          <${SelectBox} label=${t("into tab")} value=${into} disabled=${busy}
            options=${[["new", t("a new tab")], ...open.map((one) => [one.id, t("tab {id}", { id: one.id }),
              one.pipeline ? titleOfPipeline(pipelines.find((w) => w.ref === one.pipeline) || { ref: one.pipeline }) : t("no pipeline")])]}
            onChange=${(e) => setInto(e.currentTarget.value)} /></label>
        ${into === "new" && html`<label class="handoff-field grow"><span class="cap">${t("for")}</span>
          <${SelectBox} label=${t("pipeline")} value=${pipeline} disabled=${busy || !pipelines.length} placeholder=${t("no pipelines yet")}
            options=${pipelines.map((w) => [w.ref, titleOfPipeline(w)])} onChange=${(e) => setPipeline(e.currentTarget.value)} /></label>`}
      </div>
      <span class="hint">${read.pictures && parts.pictures.length ? t("Each picture is described by the describe pipeline, then the writer writes {prompts} for {target}; they wait in the tab's prompts step.", { prompts: tn(n, "{n} prompt", "{n} prompts"), target })
        : t("The writer writes {prompts} for {target}; they wait in the tab's prompts step.", { prompts: tn(n, "{n} prompt", "{n} prompts"), target })}</span>
      ${problem && html`<div class="note-error" role="alert">${problem}</div>`}
    </div>
    <div class="dialog-footer">
      <span class="hint grow">${busy ? step : why}</span>
      <button type="button" class="btn text" disabled=${busy} onClick=${onClose}>${t("cancel")}</button>
      <button type="button" class="btn tonal" disabled=${busy || !!why} onClick=${() => write(false)}>${t("write, stay here")}</button>
      <button type="button" class="btn filled" disabled=${busy || !!why} onClick=${() => write(true)}>${t("write, open in generate")}</button>
    </div>
  <//>`;
}

// "character in the catalog…": the pictures become its references (kept in the library on the way),
// one of them the portrait; the notes start its look.
export function CharacterDialog({ doc, scope, onMade, onClose }) {
  const showBanner = useBanner();
  const track = useProgress();
  const parts = partsOf(doc, scope);
  const pictures = parts.pictures;
  const [name, setName] = useState(scope.group?.name || (pictures.length === 1 ? pictures[0].name : ""));
  const [role, setRole] = useState("other");
  const [look, setLook] = useState(parts.notes.map((n) => n.text.trim()).join("\n\n").slice(0, 2000));
  const [portrait, setPortrait] = useState(pictures[0]?.id);
  const [describing, setDescribing] = useState(false);
  const { busy, problem, run } = useAction({ inline: true });
  const clean = name.trim();

  const describe = () => {
    setDescribing(true);
    describePictures(track, pictures.filter((p) => p.id === portrait))
      .then((said) => { if (said[portrait]) setLook((l) => (l.trim() ? l.trim() + "\n\n" : "") + said[portrait]); })
      .catch((e) => { if (!e.cancelled) showBanner.error(e); })
      .finally(() => setDescribing(false));
  };
  const submit = () => {
    const library = pictures.filter((p) => p.source.kind === "library");
    const board = pictures.filter((p) => p.source.kind === "board");
    const order = [...library, ...board];
    run(() => api.catalog.characters.fromImages({
      name: clean, role, description: look.trim(), portrait: order.findIndex((p) => p.id === portrait),
      library_ids: library.map((p) => p.source.ref), board_pictures: board.map((p) => p.source.ref),
    }), { onDone: (saved) => onMade({ kind: "character", label: `character ${clean}`, ref: saved.id }) });
  };

  return html`<${Dialog} label=${t("a character from the board")} className="bd-make-dialog" locked=${busy} onClose=${onClose}>
    <${DialogHeader} title=${tn(pictures.length, "a character from {n} picture", "a character from {n} pictures")} disabled=${busy} onClose=${onClose} />
    <div class="dialog-body bd-make">
      <label class="handoff-field"><span class="cap">${t("name")}</span>
        <${TextField} bare label=${t("character name")} value=${name} maxLength=${64} placeholder="Ember"
          onInput=${(e) => setName(e.currentTarget.value)} /></label>
      <div class="handoff-field"><span class="cap">${t("role")}</span>
        <${Segmented} wide label=${t("role")} value=${role} onChange=${setRole} options=${ROLES.map((r) => [r, tw(r)])} /></div>
      <div class="handoff-field"><span class="cap">${t("portrait · the others are its references")}</span>
        <div class="bd-make-pictures">
          ${pictures.map((p) => html`<${ImageTile} key=${p.id} pick mini on=${p.id === portrait} label=${p.name || t("a picture")}
            title=${t("make it the portrait")} onClick=${() => setPortrait(p.id)}
            thumb=${html`<img src=${pictureUrl(p, 160)} alt=${p.name || ""} loading="lazy" />`} />`)}
        </div>
      </div>
      <div class="handoff-field"><span class="cap">${t("look")}</span>
        <textarea class="cat-notes" rows="4" aria-label=${t("look description")} value=${look}
          placeholder=${t("what it looks like, for the prompts that will draw it")} onInput=${(e) => setLook(e.currentTarget.value)}></textarea>
        <div class="handoff-choices">
          <button type="button" class="btn tonal small" disabled=${describing || busy || !portrait} onClick=${describe}>
            ${describing ? t("describing…") : t("add what the portrait shows")}</button>
        </div>
      </div>
      <span class="hint">${t("The pictures are kept in the library; the character links to them.")}</span>
      ${problem && html`<div class="note-error" role="alert">${problem}</div>`}
    </div>
    <div class="dialog-footer">
      <span class="hint grow"></span>
      <button type="button" class="btn text" disabled=${busy} onClick=${onClose}>${t("cancel")}</button>
      <button type="button" class="btn filled" disabled=${busy || describing || !clean} onClick=${submit}>${busy ? t("making…") : t("make character")}</button>
    </div>
  <//>`;
}

// "palette for generate": the colours become the active tab's palette, switched on; the rest of
// that palette's choices (in the words, as a picture, snapped) stay as they were.
export function handPalette(tabs, colours) {
  const tab = tabs?.active || "1";
  const key = tabKey(tab, "palette");
  const was = pref(key, null, (v) => v && typeof v === "object");
  setPref(key, { prompt: true, picture: false, snap: false, ...(was || {}), on: true, colors: colours.slice(0, MAX_PALETTE) });
  return { kind: "palette", label: `palette · tab ${tab}`, tab };
}

// The palette of a scope: its swatches' colours.
export const paletteOf = (doc, scope) => partsOf(doc, scope).colours;

// "start from a sentence…" (sentence dialog canvas 2026-10-27, B): one line in, notes and a palette
// out, listed under the line first. Each note is ticked to land, each colour pressed to stay in the
// swatch; the page places what is kept. The line stays, so "write again" asks once more.
//
// The writer may also read things on the board (sentence context canvas 2026-10-27, B): `reads`,
// the ids of what was selected when the dialog opened, shown as chips. "pick on the board…" folds
// the dialog into a bar over the board (`picking`), where a click ticks a thing; done or Enter
// brings the dialog back as it was. Pictures are described first; the writer builds on what it
// reads and offers no colour the board's swatches have.
const MAX_SENTENCE = 600;
const MAX_CONTEXT = 12000;

// The bar's keys while things are ticked on the board (settings › keys).
defineKeys("board.pick", {
  done: { keys: ["enter", "escape"], label: w("back to the sentence"), fixed: true },
});

// What a thing is called on a chip: a note without a title by its first words.
const chipName = (it) => {
  if (kindFor(it).reads !== "notes" || titleOf(it.text)) return nameOf(it);
  const words = it.text.replace(/[#*_`>[\]]|- \[[ x]\]/g, " ").replace(/\s+/g, " ").trim();
  return words.length > 32 ? words.slice(0, 31) + "…" : words || nameOf(it);
};
const chipIcon = (it) => (it.kind === "picture" ? html`<img class="bd-reads-thumb" src=${pictureUrl(it, 40)} alt="" />`
  : isContainer(it) ? html`<${IconRectDashed} size="sm" />` : kindFor(it).reads === "colours" ? html`<${IconPalette} size="sm" />`
  : it.page ? html`<${IconPage} size="sm" />` : html`<${IconNote} size="sm" />`);

// "2 notes · a page · a picture · a swatch": what the things read are.
function readsSummary(things) {
  const notes = reading(things, "notes");
  const pages = notes.filter((n) => n.page).length;
  const pictures = reading(things, "pictures").length;
  const swatches = reading(things, "colours").length;
  return [
    notes.length - pages && tn(notes.length - pages, "{n} note", "{n} notes"),
    pages && tn(pages, "{n} page", "{n} pages"),
    pictures && tn(pictures, "{n} picture", "{n} pictures"),
    swatches && tn(swatches, "{n} swatch", "{n} swatches"),
  ].filter(Boolean).join(" · ");
}

// The dialog folded: a bar over the board while things are ticked there.
function PickBar({ count, summary, onNone, onDone }) {
  useKeymap("board.pick", { done: (e) => { e.preventDefault(); onDone(); } });
  return html`<div class="bd-bar bd-pick-bar" role="toolbar" aria-label=${t("what the writer reads")} onPointerDown=${(e) => e.stopPropagation()}>
    <span>${t("the writer reads")} <b>${tn(count, "{n} thing", "{n} things")}</b></span>
    ${summary && html`<span class="hint">${summary}</span>`}
    <span class="hint bd-pick-how">${t("click a thing to tick it; a group takes what it holds")}</span>
    <button type="button" class="btn text small" disabled=${!count} onClick=${onNone}>${t("none")}</button>
    <button type="button" class="btn filled small" title=${`${t("done")} (${keyOf("board.pick", "done")})`} onClick=${onDone}>${t("done")}</button>
  </div>`;
}

export function SentenceDialog({ doc, reads, onReads, picking, onPicking, onStarted, onClose }) {
  const track = useProgress();
  const [sentence, setSentence] = useState("");
  const [wrote, setWrote] = useState(/** @type {{ notes: {title: string, text: string}[], colours: string[] } | null} */ (null));
  const [offNotes, setOffNotes] = useState(new Set());
  const [offColours, setOffColours] = useState(new Set());
  const [paletteOn, setPaletteOn] = useState(true);
  const [step, setStep] = useState("");
  // What each picture was described as, kept for "write again".
  const said = useRef(/** @type {Record<string, string>} */ ({}));
  const { busy, problem, run } = useAction({ inline: true });
  const clean = sentence.trim();

  const owners = doc.items.filter((it) => reads.has(it.id));
  const scope = scopeOf(doc.items, reads);
  const parts = partsOf(doc, scope);
  const summary = readsSummary(scope.things);
  const toDescribe = parts.pictures.filter((p) => !said.current[p.id]);

  if (picking) {
    return html`<${PickBar} count=${owners.length} summary=${summary} onNone=${() => onReads(new Set())} onDone=${() => onPicking(false)} />`;
  }

  const write = () => run(async () => {
    if (toDescribe.length) {
      setStep(t("describing the pictures…"));
      Object.assign(said.current, await describePictures(track, toDescribe));
    }
    setStep(t("writing…"));
    const context = ideaOf({
      name: scope.group?.name || "",
      notes: parts.notes,
      described: parts.pictures.filter((p) => said.current[p.id]).map((p) => [p.name, said.current[p.id]]),
      relations: parts.relations,
      colours: parts.colours,
      colourNames: parts.colourNames,
    }).slice(0, MAX_CONTEXT);
    return api.board.fromSentence(clean, context);
  }, {
    onDone: (data) => { setWrote(data); setOffNotes(new Set()); setOffColours(new Set()); setPaletteOn(true); },
  });
  const flip = (set, setSet, key) => setSet(set.has(key) ? new Set([...set].filter((k) => k !== key)) : new Set([...set, key]));
  const drop = (id) => onReads(new Set([...reads].filter((k) => k !== id)));

  const notes = wrote ? wrote.notes.filter((_, i) => !offNotes.has(i)) : [];
  const colours = wrote && paletteOn ? wrote.colours.filter((c) => !offColours.has(c)) : [];
  const ask = toDescribe.length ? tn(toDescribe.length, "describe {n} picture, then write", "describe {n} pictures, then write") : t("write notes");
  const yes = !wrote ? ask
    : notes.length && colours.length ? tn(notes.length, "add {n} note and the palette", "add {n} notes and the palette")
    : notes.length ? tn(notes.length, "add {n} note", "add {n} notes")
    : colours.length ? t("add the palette") : t("add to the board");
  const add = () => onStarted({ notes, colours });

  return html`<${Dialog} label=${t("start from a sentence")} className="bd-make-dialog" locked=${busy} onClose=${onClose}>
    <${DialogHeader} title=${t("start from a sentence")} disabled=${busy} onClose=${onClose} />
    <div class="dialog-body bd-make">
      <label class="handoff-field"><span class="cap">${t("what is the game about?")}</span>
        <textarea class="cat-notes bd-sentence" rows="3" aria-label=${t("the game in a sentence")} value=${sentence}
          maxLength=${MAX_SENTENCE} autoFocus disabled=${busy}
          placeholder=${t("a cozy platformer about a fox who carries lanterns through a forest at dusk")}
          onInput=${(e) => setSentence(e.currentTarget.value)}
          onKeyDown=${(e) => { if (e.key === "Enter" && !e.shiftKey && clean) { e.preventDefault(); write(); } }}></textarea>
        <span class="bd-count mono">${sentence.length} / ${MAX_SENTENCE}</span></label>
      ${doc.items.length > 0 && html`<div class="handoff-field bd-reads">
        <div class="bd-reads-head">
          <span class="cap grow">${owners.length ? t("the writer also reads {things}", { things: summary || tn(owners.length, "{n} thing", "{n} things") })
            : t("the writer reads nothing on the board")}</span>
          ${owners.length > 0 && html`<button type="button" class="btn text small" disabled=${busy} onClick=${() => onReads(new Set())}>${t("none")}</button>`}
          <button type="button" class="btn tonal small" disabled=${busy} onClick=${() => onPicking(true)}>${t("pick on the board…")}</button>
        </div>
        ${owners.length > 0 && html`<div class="bd-reads-chips" role="list" aria-label=${t("what the writer reads")}>
          ${owners.map((it) => html`<${Chip} key=${it.id} label=${chipName(it)} removeLabel=${t("leave {name} out", { name: chipName(it) })}
            count=${isContainer(it) ? membersOf(doc.items, it.id).length : null} onRemove=${busy ? undefined : () => drop(it.id)}>
            ${chipIcon(it)}<span class="bd-reads-name">${chipName(it)}</span><//>`)}
        </div>`}
        ${(parts.pictures.length > 0 || parts.relations.length > 0) && html`<span class="hint">${[
          parts.pictures.length ? tn(parts.pictures.length, "{n} picture is described first.", "{n} pictures are described first.") : "",
          parts.relations.length ? tn(parts.relations.length, "{n} relation goes with them.", "{n} relations go with them.") : "",
        ].filter(Boolean).join(" ")}</span>`}
      </div>`}
      ${wrote ? html`
        <div class="handoff-field"><span class="cap">${t("what lands on the board")}</span>
          <ul class="bd-start-list" aria-label=${t("what the writer wrote")}>
            ${wrote.notes.map((n, i) => html`<li key=${i} class=${`bd-start-row${offNotes.has(i) ? " off" : ""}`}>
              <${Check} checked=${!offNotes.has(i)} disabled=${busy} ariaLabel=${n.title || t("a note")}
                onChange=${() => flip(offNotes, setOffNotes, i)}
                label=${html`<span class="bd-start-text"><b>${n.title || t("a note")}</b><span class="hint">${n.text}</span></span>`} /></li>`)}
            ${wrote.colours.length > 0 && html`<li class=${`bd-start-row${paletteOn ? "" : " off"}`}>
              <${Check} checked=${paletteOn} disabled=${busy} ariaLabel=${t("the palette")} onChange=${() => setPaletteOn(!paletteOn)}
                label=${html`<span class="bd-start-text"><b>${t("the palette")}</b>
                  <span class="hint">${t("{kept} of {all} colours · press a colour to leave it out", { kept: wrote.colours.length - offColours.size, all: wrote.colours.length })}</span></span>`} />
              <div class="bd-start-colours" role="group" aria-label=${t("the colours")}>
                ${wrote.colours.map((c) => html`<button type="button" key=${c} class=${`bd-colour${offColours.has(c) ? " off" : ""}`}
                  style=${{ background: c }} disabled=${busy || !paletteOn} aria-pressed=${!offColours.has(c)} title=${c}
                  aria-label=${c} onClick=${() => flip(offColours, setOffColours, c)}></button>`)}
              </div></li>`}
          </ul>
        </div>
        <span class="hint">${t("What is ticked lands in the middle of the board, selected. Change or remove any of it there.")}</span>`
        : html`<span class="hint">${t("The writer turns it into a few notes and a palette, listed here first: tick what should land on the board.")}</span>`}
      ${problem && html`<div class="note-error" role="alert">${problem}</div>`}
    </div>
    <div class="dialog-footer">
      <span class="hint grow">${busy ? step : wrote ? tn(wrote.notes.length, "the writer wrote {n} note", "the writer wrote {n} notes") : ""}</span>
      <button type="button" class="btn text" disabled=${busy} onClick=${onClose}>${t("cancel")}</button>
      ${wrote && html`<button type="button" class="btn tonal" disabled=${busy || !clean} onClick=${write}>${t("write again")}</button>`}
      <button type="button" class="btn filled" disabled=${busy || !clean || (wrote && !notes.length && !colours.length)}
        onClick=${wrote ? add : write}>${yes}</button>
    </div>
  <//>`;
}
