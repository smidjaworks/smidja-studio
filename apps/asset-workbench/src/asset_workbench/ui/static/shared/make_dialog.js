"use strict";

// "Add to the catalog…" (catalog canvas 2026-10-28, C4): pictures chosen in the gallery, the library
// or on the board become a character, an asset of a type or a background. One dialog laid out as
// settings is: the kinds in a side list on the left (a search at its top, a head per group), the
// kind's form beside it, the pictures in it as make character had them. Describe reads the portrait
// and says which kind it looks like; the list marks that kind and moves to it until one is picked by
// hand. A character links every picture (one the portrait, the rest its references); an asset or a
// background links one, its source, so the others are left. Renders and board pictures are kept in
// the library first (one already kept there is reused), so what is made outlives them.
//
// A picture is {id, kind: "render" | "library" | "board", ref, name, media?, src?}: `src` draws a
// board picture, the rest draw by their ref (fromRenders, fromLibrary).

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { t, tn, tw, w } from "../lib/i18n.js";
import { useAction } from "../ui/action.js";
import { useBanner } from "../ui/banner.js";
import { Check, Segmented } from "../ui/toggles.js";
import { Tabs } from "../ui/tabs.js";
import { SelectBox } from "../ui/select.js";
import { NumberField, TextField } from "../ui/fields.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { IconBox, IconImage, IconSearch, IconUser, IconX } from "../ui/icons.js";
import { useProgress } from "../state/progress.js";
import { LAYER_TYPES, PRIORITIES, ROLES } from "./catalog_status.js";
import { CHECK_MIN, MatchSummary, useMatchCheck } from "./handoff.js";
import { DescribePipelineSelect } from "./describe_pick.js";
import { ImageTile } from "./imagetile.js";
import { Thumb, libraryRef, renderRef } from "./thumb.js";

export const fromRenders = (images) => images.map((image) => ({ id: image.id, kind: "render", ref: image.id, name: image.prompt, media: image.media }));
export const fromLibrary = (entries) => entries.map((entry) => ({ id: entry.id, kind: "library", ref: entry.id, name: entry.prompt || entry.name, media: entry.media }));

const BODY_KEY = { render: "render_ids", library: "library_ids", board: "board_pictures" };
const DESCRIBE_KEY = { render: "render_id", library: "library_id", board: "board" };

// The kinds, as the side list shows them: "character", "asset:<type id>" ("asset:" has no type),
// "background:<layer type>".
function kindsOf(data) {
  const types = data?.asset_types || [];
  const under = (parent, depth) => types.filter((x) => (x.parent_id || null) === parent)
    .flatMap((x) => [{ id: `asset:${x.id}`, group: "asset", name: x.name, typeId: x.id, depth }, ...under(x.id, depth + 1)]);
  return [
    { id: "character", group: "character", name: tw("character") },
    ...(types.length ? under(null, 0) : [{ id: "asset:", group: "asset", name: tw("asset"), typeId: null, depth: 0 }]),
    ...LAYER_TYPES.map((layer) => ({ id: `background:${layer}`, group: "background", name: tw(layer), layer, depth: 0 })),
  ];
}

const GROUPS = {
  character: { head: w("character"), about: w("a character · its pictures, one the portrait"), icon: IconUser },
  asset: { head: w("asset"), about: w("an asset · one picture, its source"), icon: IconBox },
  background: { head: w("background"), about: w("a background · one picture, its source"), icon: IconImage },
};
// The background layers' names, for tw().
w("parallax"); w("scene"); w("tileset"); w("skybox"); w("overlay");

// The question describe is asked: the look, then the kind on a line of its own.
const question = (kinds) => "Describe this picture for an image prompt: the subject, its look, colours and art style. " +
  "One short paragraph. Leave out the background unless it is the subject. Then, on a last line of its own, write " +
  `"kind:" and the one word from this list that fits it best: ${kinds.map((k) => k.name.toLowerCase()).join(", ")}.`;

// The answer's look, and the kind it named (a kind of the list, or null).
export function readKind(text, kinds) {
  const line = /^\s*kind\s*:\s*(.+?)\s*\.?\s*$/im.exec(text);
  const look = text.replace(/^\s*kind\s*:.*$/im, "").trim();
  if (!line) return { look, kind: null };
  const said = line[1].toLowerCase();
  const hit = kinds.find((k) => k.name.toLowerCase() === said) || kinds.find((k) => said.includes(k.name.toLowerCase()));
  return { look, kind: hit ? hit.id : null };
}

// `pictures` (above), `kind` the one picked first, `name` and `words` what the name and the look
// start with (the board's group and notes), `extra.character` more of a character's body (the
// board it is made on); `onMade({kind, id, name})`.
export function MakeDialog({ pictures, kind: firstKind = "character", name: firstName = "", words: firstWords = "", extra = null, onClose, onMade }) {
  const showBanner = useBanner();
  const track = useProgress();
  const [data, setData] = useState(null);
  const [kind, setKind] = useState(firstKind);
  const [byHand, setByHand] = useState(false);
  const [suggested, setSuggested] = useState(null);
  const [query, setQuery] = useState("");
  const [chosen, setChosen] = useState(pictures);
  const [portrait, setPortrait] = useState(pictures[0].id);
  const [name, setName] = useState(firstName);
  const [role, setRole] = useState("other");
  const [words, setWords] = useState(firstWords);
  const [size, setSize] = useState({ w: "", h: "" });
  const [priority, setPriority] = useState("must");
  const [area, setArea] = useState("");
  const [areaName, setAreaName] = useState("");
  const [tileable, setTileable] = useState(false);
  const [describing, setDescribing] = useState(false);
  const { busy, problem, run } = useAction({ inline: true });

  useEffect(() => {
    api.catalog.read().then((d) => { setData(d); setArea(d.areas[0]?.id || "new"); }).catch((e) => showBanner.error(e));
  }, []);

  const kinds = kindsOf(data);
  const picked = kinds.find((k) => k.id === kind) || kinds[0];
  const group = picked.group;
  const renders = chosen.filter((p) => p.kind === "render");
  const match = useMatchCheck(renders.length === chosen.length ? renders.map((p) => p.ref) : []);
  const showsMatch = group === "character" && renders.length === chosen.length;
  const portraitOf = chosen.find((p) => p.id === portrait) || chosen[0];

  const choose = (id) => { setKind(id); setByHand(true); };
  const leave = (id) => {
    const rest = chosen.filter((p) => p.id !== id);
    setChosen(rest);
    if (id === portrait) setPortrait(rest[0].id);
  };

  const describe = () => {
    setDescribing(true);
    const body = { [DESCRIBE_KEY[portraitOf.kind]]: portraitOf.ref, question: question(kinds), shape: "free", workflow: match.pick.workflow || null };
    track(t("describing the portrait"), (id) => api.describe.run(body, id), { stage: "describe-character" })
      .then((answer) => {
        if (answer.cancelled) return;
        const text = (answer.items || []).map((item) => item.text).filter(Boolean).join(" ").trim() || String(answer.raw || "").trim();
        const read = readKind(text, kinds);
        setWords(read.look);
        setSuggested(read.kind);
        if (read.kind && !byHand) setKind(read.kind);
      })
      .catch((e) => { if (!e.cancelled) showBanner.error(e); })
      .finally(() => setDescribing(false));
  };

  // The pictures in the body's order (renders, library, board), the portrait by its place there.
  const order = ["render", "library", "board"].flatMap((k) => chosen.filter((p) => p.kind === k));
  const pics = { portrait: order.indexOf(portraitOf) };
  for (const p of order) (pics[BODY_KEY[p.kind]] ||= []).push(p.ref);
  const clean = name.trim();
  const sized = { ...(size.w ? { w: Number(size.w) } : {}), ...(size.h ? { h: Number(size.h) } : {}) };
  const newArea = group === "background" && area === "new";
  const why = !clean ? t("name it first") : newArea && !areaName.trim() ? t("name the new area") : "";

  const submit = () => {
    const made = (saved) => onMade({ kind: group, id: saved.id, name: clean });
    if (group === "character") {
      return run(() => api.catalog.characters.fromImages({ name: clean, role, description: words.trim(), ...pics, ...(extra?.character || {}) }), { onDone: made });
    }
    const common = { name: clean, priority, notes: words.trim(), ...sized, ...pics };
    if (group === "asset") return run(() => api.catalog.assets.fromImages({ ...common, type_id: picked.typeId }), { onDone: made });
    return run(() => api.catalog.backgrounds.fromImages({ ...common, type: picked.layer, tileable,
      ...(newArea ? { area_name: areaName.trim() } : { area_id: area }) }), { onDone: made });
  };

  const needle = query.trim().toLowerCase();
  const shown = kinds.filter((k) => !needle || k.name.toLowerCase().includes(needle));
  const nav = Object.keys(GROUPS).flatMap((g) => {
    const mine = shown.filter((k) => k.group === g);
    const Icon = GROUPS[g].icon;
    return mine.length ? [tw(GROUPS[g].head), ...mine.map((k) => [k.id, html`<span class="set-nav-it" style=${k.depth ? `padding-left: ${k.depth * 14}px` : ""}>
      <${Icon} size="md" /><span class="set-nav-name">${k.name}</span>
      ${k.id === suggested && html`<span class="set-nav-dot testing" title=${t("what describe says it is")}></span>`}
    </span>`])] : [];
  });
  const searchKeys = (e) => {
    if (e.key === "Enter" && shown.length) { e.preventDefault(); choose(shown[0].id); }
    else if (e.key === "Escape" && query) { e.preventDefault(); e.stopPropagation(); setQuery(""); }
  };
  const yes = group === "character" ? t("make character") : t("add {kind}", { kind: picked.name.toLowerCase() });
  const one = group !== "character";

  return html`<${Dialog} size="medium" label=${t("add to the catalog")} className="settings make-dialog" locked=${busy} onClose=${onClose}>
    <${DialogHeader} title=${tn(chosen.length, "add to the catalog from {n} image", "add to the catalog from {n} images")} disabled=${busy} onClose=${onClose} />
    <div class="settings-main">
      <nav class="settings-nav" aria-label=${t("what it is")}>
        <label class="settings-search">
          <${IconSearch} size="sm" />
          <${TextField} bare className="" type="search" label=${t("search kinds")} placeholder=${t("search kinds")}
            value=${query} onInput=${(e) => setQuery(e.currentTarget.value)} onKeyDown=${searchKeys} />
        </label>
        <${Tabs} vertical label=${t("what it is")} value=${picked.id} onChange=${choose} tabs=${nav} />
      </nav>
      <div class="settings-page make-page">
        <div class="set-head">
          <span class="set-head-icon" aria-hidden="true"><${GROUPS[group].icon} size="lg" /></span>
          <span class="set-head-words"><h3>${picked.name}</h3>
            <span>${tw(GROUPS[group].about)}${picked.id === suggested ? html` · <span class="make-said">${t("what describe says it is")}</span>` : ""}</span></span>
        </div>

        <div class="mc-top">
          <div class="handoff-field mc-portrait"><span class="cap">${one ? t("picture") : t("portrait")}</span>
            <${Thumb} item=${portraitOf.src ? null : (portraitOf.kind === "library" ? libraryRef : renderRef)(portraitOf.ref, portraitOf.media)}
              src=${portraitOf.src || null} w=${320} alt=${t("the portrait")} lazy=${false} />
          </div>
          <div class="handoff-main grow">
            <label class="handoff-field"><span class="cap">${t("name")}</span>
              <${TextField} bare label=${t("name")} value=${name} maxLength=${64} autoFocus
                placeholder=${group === "character" ? "Fox Girl" : group === "asset" ? t("Lantern") : t("Castle wall")}
                onInput=${(e) => setName(e.currentTarget.value)} /></label>
            ${group === "character" && html`<div class="handoff-field"><span class="cap">${t("role")}</span>
              <${Segmented} wide label=${t("role")} value=${role} onChange=${setRole} options=${ROLES.map((r) => [r, tw(r)])} /></div>`}
            ${group === "background" && html`<div class="make-row">
              <label class="handoff-field grow"><span class="cap">${t("area")}</span>
                <${SelectBox} label=${t("area")} value=${area} onChange=${(e) => setArea(e.currentTarget.value)}
                  options=${[...(data?.areas || []).map((a) => [a.id, a.name]), ["new", t("a new area…")]]} /></label>
              ${newArea && html`<label class="handoff-field grow"><span class="cap">${t("new area")}</span>
                <${TextField} bare label=${t("new area")} value=${areaName} maxLength=${64} placeholder=${t("Castle")}
                  onInput=${(e) => setAreaName(e.currentTarget.value)} /></label>`}
            </div>`}
            ${one && html`<div class="make-row">
              <${NumberField} label=${t("width")} value=${size.w} min=${1} unit="px" stepper=${false} onInput=${(e) => setSize((s) => ({ ...s, w: e.currentTarget.value }))} />
              <${NumberField} label=${t("height")} value=${size.h} min=${1} unit="px" stepper=${false} onInput=${(e) => setSize((s) => ({ ...s, h: e.currentTarget.value }))} />
              <div class="handoff-field"><span class="cap">${t("priority")}</span>
                <${Segmented} label=${t("priority")} value=${priority} onChange=${setPriority} options=${PRIORITIES.map((p) => [p.id, tw(p.label)])} /></div>
              ${group === "background" && html`<${Check} label=${t("tiles")} checked=${tileable} onChange=${() => setTileable((v) => !v)} />`}
            </div>`}
          </div>
        </div>

        <div class="handoff-field"><span class="cap">${group === "character" ? t("look") : t("notes")}</span>
          <textarea class="cat-notes" rows="3" aria-label=${group === "character" ? t("look description") : t("notes")} value=${words}
            placeholder=${group === "character" ? t("what it looks like, for the prompts that will draw it") : t("what it is, where the game uses it")}
            onInput=${(e) => setWords(e.currentTarget.value)}></textarea>
          <div class="handoff-choices">
            <button type="button" class="btn tonal small" disabled=${describing || busy || match.pick.none || !data}
              title=${match.pick.none ? t("no describe pipeline is set up; add one in settings") : t("read it from the portrait, and what it is")}
              onClick=${describe}>${describing ? t("describing…") : t("describe from the portrait")}</button>
            <${DescribePipelineSelect} pick=${match.pick} disabled=${describing || match.running} />
          </div>
        </div>

        <div class="handoff-field"><span class="cap">${one ? t("pictures · click one to make it the source") : t("references · click one to make it the portrait")}</span>
          <ul class="mc-refs">
            ${chosen.map((p) => {
              const odd = showsMatch && match.oddOf(p.ref);
              return html`<li key=${p.id} class=${(p.id === portraitOf.id ? "portrait" : "") + (odd ? " odd" : "")}>
                <${ImageTile} pick mini className="mc-thumb" on=${p.id === portraitOf.id} title=${odd ? odd.reason : one ? t("make it the source") : t("make it the portrait")}
                  thumb=${html`<${Thumb} item=${p.src ? null : (p.kind === "library" ? libraryRef : renderRef)(p.ref, p.media)} src=${p.src || null} alt=${p.name || ""} />`}
                  onClick=${() => setPortrait(p.id)} />
                ${chosen.length > 1 && html`<button type="button" class="icon-btn mc-leave" aria-label=${t("leave this one out")}
                  title=${t("leave it out")} onClick=${() => leave(p.id)}><${IconX} size="xs" /></button>`}
                ${odd && html`<span class="lk-differs" title=${odd.reason}>${t("differs")}</span>`}
              </li>`;
            })}
          </ul>
          ${one && chosen.length > 1 && html`<span class="hint">${tn(chosen.length - 1, "the other picture is left out", "the other {n} pictures are left out")}</span>`}
        </div>

        ${showsMatch && html`<div class="handoff-field lk-check" role="region" aria-label=${t("do they match")}>
          <span class="cap">${t("do they match")}</span>
          <div class="handoff-choices">
            <button type="button" class="btn tonal small" disabled=${match.running || !!match.why} title=${match.why}
              onClick=${match.run}>${match.result ? t("check again") : t("check they match")}</button>
            ${match.running && html`<span class="hint">${match.progress || t("describing the images…")}</span>
              <button type="button" class="btn text small" onClick=${match.stop}>${t("stop")}</button>`}
            ${!match.running && !match.result && html`<span class="hint">${chosen.length < CHECK_MIN
              ? t("needs at least {n} images", { n: CHECK_MIN }) : match.why || t("says whether they all show the same character")}</span>`}
          </div>
          ${match.result && !match.running && html`<${MatchSummary} result=${match.result} />`}
        </div>`}

        ${problem && html`<div class="note-error" role="alert">${problem}</div>`}
      </div>
    </div>
    <div class="dialog-footer">
      <span class="hint grow">${chosen.some((p) => p.kind !== "library") ? t("The pictures are kept in the library; what is made links to them.") : t("What is made links to these library pictures.")}</span>
      <button type="button" class="btn text" disabled=${busy} onClick=${onClose}>${t("cancel")}</button>
      <button type="button" class="btn filled" disabled=${busy || describing || !!why || !data} title=${why} onClick=${submit}>${busy ? t("adding…") : yes}</button>
    </div>
  <//>`;
}
