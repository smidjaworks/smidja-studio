"use strict";

// Make moves (movement set canvas 2026-11-02, M1 + M3 + M4 + M5): one picture of a character
// through a clip pipeline that takes a picture (MiniMax H3), a clip per move the game names in
// its animation types (idle, walk, run…). Then one clip is picked per move, its loop checked, and
// each picked clip runs the clip lane's steps (extract, pick, remove background) before every move
// is packed onto one sheet, an animation per move (the atlas's sets); a catalog character gets
// each move as its anim type. Opened from a picture in assets (its ⋯ menu, the viewer, the
// selection bar's more) and from a character's portrait in the catalog (make ▾ › moves…).
// The clips wait on the render line with the dialog closed; opened again, it is where it was.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { EmptyState, GoTo } from "../../ui/empty.js";
import { Check, Segmented } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { TextArea, TextField } from "../../ui/fields.js";
import { useAction } from "../../ui/action.js";
import { useBanner } from "../../ui/banner.js";
import { useProgress } from "../../state/progress.js";
import { EditTiles, SEED_LIMIT, forgetEdit, pipelineLabel, startEdit, useEditRun } from "../../shared/edit_render.js";
import { Thumb } from "../../shared/thumb.js";
import { usePref } from "../../lib/prefs.js";
import * as api from "../../lib/api.js";
import { errorText, t, tn, tw, w } from "../../lib/i18n.js";
import { laneKnobs } from "./lane.js";
import { heightSpread } from "./clip_lane.js";
import { SEAM_FLAG, findLoop, seamOf } from "./moves_seam.js";

const SEEDS = [1, 2, 4];
const LENGTHS = [2, 4, 6];
// The most frames a move's clip is decoded into before pick thins them.
const MAX_FRAMES = 48;

// Which way the picture faces, the words a move takes for it, and the catalog direction it is.
export const FACES = [
  { value: "right", label: w("right"), way: "to the right", direction: "right" },
  { value: "left", label: w("left"), way: "to the left", direction: "left" },
  { value: "front", label: w("front"), way: "towards the camera", direction: "down" },
  { value: "back", label: w("back"), way: "away from the camera", direction: "up" },
];

// What each common move does, in the words a video model reads (English, never translated).
const MOTIONS = {
  idle: "stands still, breathes slowly and blinks once; ends as it began",
  walk: "walks {way} at an easy pace, two full steps, arms swinging",
  run: "runs {way}, leaning forward, a steady stride",
  jump: "crouches, jumps straight up and lands where it started",
  attack: "strikes {way} in one quick motion, then stands again",
  hurt: "flinches back from a hit, then recovers",
  death: "staggers, sinks down and falls to the side",
};

// What every move's words end with, so its clip makes good sprites; each can be left off.
export const KEEPS = [
  { id: "camera", label: w("the camera does not move"), text: "fixed camera that does not move" },
  { id: "place", label: w("in place, does not travel"), text: "the character moves in place and stays where it is in the frame" },
  { id: "whole", label: w("whole body in frame"), text: "the whole body stays in the frame" },
  { id: "plain", label: w("plain white background"), text: "plain white background" },
];

const canClip = (wf) => wf.type === "video" && (wf.needs || []).length > 0;
const wayOf = (faces) => (FACES.find((f) => f.value === faces) || FACES[0]).way;

/** The words a move starts from. */
export function motionOf(name, faces) {
  return (MOTIONS[name] || `does its ${name} move`).replace("{way}", wayOf(faces));
}

/** The instruction a move's clip is rendered with: its words, then what keeps it a sprite. */
export function instructionOf(text, keeps) {
  const ends = KEEPS.filter((k) => keeps[k.id] !== false).map((k) => k.text);
  return [`the character ${text.trim()}`, ...ends].join(", ");
}

// A clip's length as knob overrides on the pipeline's graph: its duration in seconds, else its
// frame count at its frame rate. None when the graph has neither.
export function lengthOverride(knobs, seconds) {
  if (!knobs || !seconds) return null;
  if (knobs.duration) return { [knobs.duration.node]: { [knobs.duration.widget || "value"]: seconds } };
  const fps = knobs.fps ? Number(knobs.fps.value) : 0;
  if (knobs.frames && fps) return { [knobs.frames.node]: { [knobs.frames.widget]: Math.round(seconds * fps) } };
  return null;
}

// What the dialog had reached, by picture: it outlives the dialog, not a reload.
const sessions = new Map();

/**
 * `source`: {key, name, thumb, seed, render?, library?, step?}. `character` ({id, name,
 * directions, owed}) ticks the moves it owes and is who the sheet's moves go to.
 * `onOpen(result, stage)` opens the build half on the set the sheet was packed from.
 */
export function MovesDialog({ source, character = null, onClose, onOpen = null }) {
  const track = useProgress();
  const showBanner = useBanner();
  const { busy, problem, run } = useAction({ inline: true });
  const [session, setSession] = useState(() => sessions.get(source.key) || {
    phase: "ask", faces: "right", rows: null, keeps: {}, asked: [], picks: {}, ranges: {}, image: null, sheet: null,
  });
  const update = (change) => setSession((now) => {
    const next = { ...now, ...(typeof change === "function" ? change(now) : change) };
    sessions.set(source.key, next);
    return next;
  });

  const [catalog, setCatalog] = useState(null);
  const [workflows, setWorkflows] = useState(null);
  const [workflow, setWorkflow] = usePref("moves.workflow", "");
  const [seeds, setSeeds] = usePref("moves.seeds", 2, { valid: (n) => SEEDS.includes(n) });
  const [sameSeed, setSameSeed] = usePref("moves.same_seed", true);
  const [knobs, setKnobs] = useState(null);
  const [drafting, setDrafting] = useState(false);
  useEffect(() => {
    api.catalog.read().then(setCatalog).catch((e) => { setCatalog({ anim_types: [], characters: [] }); showBanner.error(e); });
    api.generate.workflows()
      .then((d) => {
        setWorkflows(d.workflows);
        const clips = d.workflows.filter(canClip);
        if (clips.length && !clips.some((wf) => wf.ref === workflow)) setWorkflow(clips[0].ref);
      })
      .catch((e) => { setWorkflows([]); showBanner.error(e); });
  }, []);
  // The pipeline's own length knob, so each move can ask for its own length.
  useEffect(() => {
    setKnobs(null);
    if (workflow) api.generate.knobs(workflow).then(setKnobs).catch(() => setKnobs(null));
  }, [workflow]);

  const types = catalog ? catalog.anim_types : [];
  // Each move's row, made once the anim types are known: the character's owed ones ticked, else
  // the first five; a looping move four seconds long, the others two.
  useEffect(() => {
    if (!catalog || session.rows) return;
    const owed = character ? new Set(character.owed || []) : null;
    const rows = Object.fromEntries(types.map((type, i) => [type.id, {
      on: owed ? owed.has(type.name) : i < 5,
      length: type.loops && type.name === "idle" ? 4 : 2,
      text: motionOf(type.name, session.faces),
    }]));
    update({ rows });
  }, [catalog]);

  const runKey = (typeId) => `moves:${source.key}:${typeId}`;
  const finish = () => {
    for (const move of session.asked) forgetEdit(runKey(move.id));
    sessions.delete(source.key);
    onClose();
  };
  const shell = (body, foot, className = "") => html`<${Dialog} label=${t("make moves")} size="large" className=${"rot moves " + className}
    locked=${busy} onClose=${onClose}>
    <${DialogHeader} title=${t("make moves of {name}", { name: source.name })} step=${source.step || ""} onClose=${onClose} />
    <div class="dialog-body">${body}${problem && html`<p class="rot-err" role="alert">${problem}</p>`}</div>
    <div class="dialog-footer">${foot}</div>
  <//>`;

  if (session.phase === "ask") {
    const clips = (workflows || []).filter(canClip);
    const rows = session.rows || {};
    const row = (id) => rows[id] || { on: false, length: 2, text: "" };
    const setRow = (id, change) => update((now) => ({ rows: { ...now.rows, [id]: { ...now.rows[id], ...change } } }));
    const chosen = types.filter((type) => row(type.id).on);
    const lengthy = !!(knobs && (knobs.duration || (knobs.frames && knobs.fps)));
    const hasSeed = source.seed != null;
    const seedFits = hasSeed && source.seed + seeds <= SEED_LIMIT;
    const fromSeed = sameSeed && seedFits;
    const ready = workflow && clips.some((wf) => wf.ref === workflow) && chosen.length > 0 && chosen.every((type) => row(type.id).text.trim());
    const faceTo = (faces) => update((now) => ({
      faces,
      // A move's words that were never changed follow the new way; words written by hand stay.
      rows: Object.fromEntries(Object.entries(now.rows || {}).map(([id, r]) => {
        const type = types.find((tp) => tp.id === id);
        return [id, type && r.text === motionOf(type.name, now.faces) ? { ...r, text: motionOf(type.name, faces) } : r];
      })),
    }));
    const draftAll = () => {
      setDrafting(true);
      Promise.all(chosen.map((type) => api.prompts.motion({
        still: `${source.name}, facing ${wayOf(session.faces).replace(/^(to|towards|away from) the /, "")}`,
        note: `${type.name}: ${row(type.id).text.trim()}`,
      }).then((made) => setRow(type.id, { text: made.prompt.replace(/^the character /i, "") }))))
        .catch((e) => showBanner.error(e))
        .finally(() => setDrafting(false));
    };
    const begin = () => run(async () => {
      // A library picture is copied into the project first, so the render line can load it.
      const image = source.render || (await api.generate.keepSource({ library_id: source.library })).id;
      const asked = chosen.map((type) => ({ id: type.id, name: type.name, loops: !!type.loops, instruction: instructionOf(row(type.id).text, session.keeps) }));
      for (const move of asked) {
        const length = lengthy ? lengthOverride(knobs, row(move.id).length) : null;
        startEdit(track, runKey(move.id), {
          workflow, images: [image], instruction: move.instruction, seeds,
          ...(fromSeed ? { seed: source.seed } : {}),
          ...(length ? { overrides: length } : {}),
          label: `${source.name} · ${move.name} · clip`,
          tags: ["moves", move.name, ...(character ? [character.name] : [])],
        }, t("{name} · {move} clip", { name: source.name, move: move.name }), seeds);
      }
      update({ phase: "pick", asked, picks: {}, ranges: {}, image });
    });

    if (catalog && !types.length) {
      return shell(html`<${EmptyState} inline needs title=${t("no animation types yet")}
          action=${html`<${GoTo} href="#/catalog/setup">${t("catalog setup")}<//>`}>${t("The moves are the game's animation types: add idle, walk and the rest in the catalog's setup.")}<//>`,
        html`<button type="button" class="btn text" onClick=${onClose}>${t("close")}</button>`);
    }

    return shell(html`<div class="moves-ask">
        <div class="fedit-in">
          <span class="fedit-cap">${t("every move starts from")}</span>
          <div class="moves-source"><${Thumb} src=${source.thumb} alt=${t("the picture every move starts from")} lazy=${false} /></div>
          <div class="rot-field"><span class="rot-cap">${t("this picture faces")}</span>
            <${SelectBox} label=${t("this picture faces")} value=${session.faces}
              options=${FACES.map((f) => ({ value: f.value, label: tw(f.label) }))}
              onChange=${(e) => faceTo(e.currentTarget.value)} /></div>
          <span class="hint">${t("the other way is a mirrored copy, made on the sheet step")}</span>
          <div class="moves-keeps" role="group" aria-label=${t("for sprites, added to every move")}>
            <span class="fedit-cap">${t("for sprites, added to every move")}</span>
            ${KEEPS.map((k) => html`<${Check} key=${k.id} label=${tw(k.label)} checked=${session.keeps[k.id] !== false}
              onChange=${(e) => { const on = e.currentTarget.checked; update((now) => ({ keeps: { ...now.keeps, [k.id]: on } })); }} />`)}
          </div>
        </div>
        <div class="moves-form">
          <div class="moves-knobs">
            ${workflows && !clips.length
              ? html`<${EmptyState} inline needs title=${t("needs a video pipeline that starts from a picture")}
                  action=${html`<${GoTo} href="#/game?tab=pipelines">${t("pipelines")}<//>`}>${t("Import an image-to-video workflow, like MiniMax H3.")}<//>`
              : html`<div class="rot-field grow"><span class="rot-cap">${t("clip pipeline")}</span>
                  <${SelectBox} label=${t("clip pipeline")} value=${workflow}
                    options=${clips.map((wf) => ({ value: wf.ref, label: pipelineLabel(wf) }))}
                    onChange=${(e) => setWorkflow(e.currentTarget.value)} /></div>`}
            <div class="rot-knob"><span class="rot-cap">${t("seeds each")}</span>
              <${Segmented} label=${t("seeds each")} value=${seeds} onChange=${setSeeds}
                options=${SEEDS.map((n) => [n, String(n)])} /></div>
          </div>
          <div class="moves-head">
            <span class="fedit-cap">${t("moves · the game's animation types")}</span>
            <span class="grow"></span>
            <button type="button" class="btn text small" disabled=${drafting || !chosen.length}
              title=${t("ask the writer for each chosen move's words")} onClick=${draftAll}>${drafting ? t("drafting…") : t("draft all with the writer")}</button>
          </div>
          <div class="move-rows" role="list" aria-label=${t("moves")}>
            ${types.map((type) => {
              const r = row(type.id);
              return html`<div key=${type.id} role="listitem" class=${"move-row" + (r.on ? "" : " off")}>
                <${Check} ariaLabel=${type.name} checked=${r.on} onChange=${(e) => setRow(type.id, { on: e.currentTarget.checked })} />
                <span class="move-name"><b>${type.name}</b><span>${type.loops ? t("loops") : t("once")}</span></span>
                ${lengthy
                  ? html`<${Segmented} className="move-length" label=${t("{move} length", { move: type.name })} value=${r.length}
                      onChange=${(n) => setRow(type.id, { length: n })} options=${LENGTHS.map((n) => [n, `${n} s`])} />`
                  : html`<span class="hint">${t("the pipeline's length")}</span>`}
                <${TextArea} bare rows="1" label=${t("how {move} moves", { move: type.name })} value=${r.text}
                  onInput=${(e) => setRow(type.id, { text: e.currentTarget.value })} />
              </div>`;
            })}
          </div>
          <div class="moves-knobs">
            ${hasSeed && html`<${Check} label=${t("start from its seed ({seed})", { seed: source.seed })} checked=${fromSeed}
              disabled=${!seedFits} title=${seedFits ? "" : t("too high to count on from")}
              onChange=${(e) => setSameSeed(e.currentTarget.checked)} />`}
          </div>
        </div>
      </div>`,
      html`<span class="hint grow">${chosen.length
        ? `${tn(chosen.length, "{n} move", "{n} moves")} × ${tn(seeds, "{n} seed", "{n} seeds")} = ${tn(chosen.length * seeds, "{n} clip", "{n} clips")} · ${t("kept in assets as {label}", { label: `${source.name} · ${chosen[0].name} · clip` })}`
        : t("no move chosen")}</span>
        <button type="button" class="btn text" onClick=${onClose}>${t("cancel")}</button>
        <button type="button" class="btn filled" disabled=${busy || !ready} onClick=${begin}>${busy ? t("starting…")
          : tn(chosen.length, "render {n} move", "render {n} moves")}</button>`, "moves-asking");
  }

  // Picking (M3): a column per move, its clips under it; one is clicked. A looping move shows its
  // seam, and a big one offers to end the move where its first pose comes back.
  const picked = session.asked.filter((move) => session.picks[move.id]);
  const pick = (id, image) => update((now) => ({ picks: { ...now.picks, [id]: image }, ranges: { ...now.ranges, [id]: null } }));
  const setRange = (id, range) => update((now) => ({ ranges: { ...now.ranges, [id]: range } }));

  if (session.phase === "pick") {
    const keep = () => run(() => api.library.keep(picked.map((move) => session.picks[move.id])), {
      onDone: () => { finish(); showBanner.done(tn(picked.length, "kept {n} clip in assets", "kept {n} clips in assets")); },
    });
    return shell(html`<div class="rot-cols">
        <section class="rot-col here" aria-label=${t("the picture")}>
          <div class="rot-col-head"><h4>${t("start")}</h4><span class="rot-head">${t("this picture")}</span></div>
          <div class="rot-big"><${Thumb} src=${source.thumb} lazy=${false} /></div>
          <span class="hint">${t("every clip starts from it")}</span>
        </section>
        ${session.asked.map((move) => html`<${MovePick} key=${move.id} move=${move} runKey=${runKey(move.id)}
          chosen=${session.picks[move.id] || null} range=${session.ranges[move.id] || null}
          onPick=${(image) => pick(move.id, image)} onRange=${(range) => setRange(move.id, range)} />`)}
      </div>
      <p class="hint">${t("The clips not picked stay in assets. The renders go on if you close this.")}</p>`,
      html`<span class="hint grow">${t("{picked} / {asked} picked", { picked: picked.length, asked: session.asked.length })}</span>
        <button type="button" class="btn text" onClick=${() => update({ phase: "ask" })}>${t("← moves")}</button>
        <button type="button" class="btn tonal" disabled=${busy || !picked.length} onClick=${keep}>${t("keep {n} in assets", { n: picked.length })}</button>
        <button type="button" class="btn filled" disabled=${busy || !picked.length} title=${picked.length ? "" : t("pick a clip first")}
          onClick=${() => update({ phase: "sheet", sheet: null })}>${t("keep and build the sheet…")}</button>`, "rot-pick");
  }

  return shell(html`<${MovesSheet} source=${source} character=${character} catalog=${catalog} faces=${session.faces}
      moves=${picked.map((move) => ({ ...move, clip: session.picks[move.id], range: session.ranges[move.id] || null }))}
      state=${session.sheet} onState=${(sheet) => update({ sheet })} />`,
    html`<${SheetFoot} state=${session.sheet} character=${character} onBack=${() => update({ phase: "pick" })}
      onDone=${finish} onOpen=${onOpen && ((result, stage) => { finish(); onOpen(result, stage); })} />`, "rot-pick moves-sheet");
}

function MovePick({ move, runKey, chosen, range, onPick, onRange }) {
  const run = useEditRun(runKey);
  // A move with one clip has nothing to choose between: it is picked as it lands.
  const only = run && run.done && run.ids.length === 1 ? run.ids[0] : null;
  useEffect(() => { if (only && !chosen) onPick(only); }, [only]);
  const [seam, setSeam] = useState(null);
  const [looking, setLooking] = useState(false);
  useEffect(() => {
    setSeam(null);
    if (!chosen || !move.loops) return;
    seamOf(chosen).then(setSeam).catch(() => setSeam(null));
  }, [chosen]);
  const find = () => {
    setLooking(true);
    findLoop(chosen, seam).then((found) => onRange({ start: 0, end: found.end, seam: found.seam }))
      .catch(() => onRange(null)).finally(() => setLooking(false));
  };
  const shown = range ? range.seam : seam ? seam.seam : null;
  return html`<section class="rot-col" aria-label=${t("{move} clips", { move: move.name })}>
    <div class="rot-col-head"><h4>${move.name}</h4><span class="mono hint">${move.loops ? t("loops") : t("once")}</span><span class="grow"></span>
      ${run && html`<span class=${"hint" + (chosen ? " rot-ok" : "")}>${run.failed ? t("did not run: {why}", { why: run.failed })
        : chosen ? t("picked") : run.done ? t("pick one") : t("{done} of {total}", { done: run.ids.length, total: run.total })}</span>`}</div>
    ${run ? html`<${EditTiles} run=${run} chosen=${chosen} onChoose=${onPick} />`
      : html`<p class="hint">${t("this move was asked before a reload; its clips are in assets")}</p>`}
    ${chosen && move.loops && html`<div class="moves-seam">
      ${shown !== null
        ? html`<span class=${"seam " + (shown > SEAM_FLAG ? "warn" : "ok")} title=${t("how far the last frame is from the first")}>${t("seam {n} %", { n: shown })}</span>`
        : html`<span class="hint">${t("measuring the seam…")}</span>`}
      ${range && html`<span class="mono hint">${t("loop 0 – {end} s", { end: range.end.toFixed(2) })}</span>`}
      ${seam && seam.seam > SEAM_FLAG && !range && html`<button type="button" class="btn text small" disabled=${looking}
        onClick=${find}>${looking ? t("looking…") : t("find the loop in it")}</button>`}
      ${range && html`<button type="button" class="btn text small" onClick=${() => onRange(null)}>${t("use the whole clip")}</button>`}
    </div>`}
    <span class="hint rot-ask-line" title=${move.instruction}>${move.instruction}</span>
  </section>`;
}

// The steps each move goes through before the sheet, and what each one's line says.
const STATUS = {
  waiting: () => t("waiting"),
  running: () => t("running"),
  done: () => t("on the sheet"),
  ready: () => t("ready"),
  stopped: () => t("needs you"),
};

// M4: each picked clip runs extract, pick and remove background (the clip lane's steps, with the
// knobs each build page last remembered) as a frame set of its own; the moves that went through
// are packed onto one sheet, the first move's set holding it and the others joining it as sets.
// A move that needs a person stops there; the others go on.
function MovesSheet({ source, character, catalog, faces, moves, state, onState }) {
  const [name, setName] = useState(() => state?.name || slug(source.name) + "-moves");
  const [owner, setOwner] = useState(character ? character.id : "");
  const started = state && state.lines;
  const start = () => {
    const lines = Object.fromEntries(moves.map((m) => [m.id, { status: "waiting", text: "" }]));
    let now = { name: name.trim(), lines, result: null, sheet: null, failed: null };
    const set = (change) => { now = { ...now, ...change }; onState(now); };
    const line = (id, status, text = "") => set({ lines: { ...now.lines, [id]: { ...now.lines[id], status, text } } });
    set({});
    (async () => {
      const knobs = laneKnobs();
      const taken = new Set((await api.build.sets()).sets.map((s) => s.name));
      const free = (wanted) => { let n = 1; let at = wanted; while (taken.has(at)) at = `${wanted}-${++n}`; taken.add(at); return at; };
      const ready = [];
      for (const move of moves) {
        line(move.id, "running", t("extracting the frames"));
        try {
          const made = await api.build.importFrames({
            source: "video", render_id: move.clip, name: free(`${now.name}-${move.name}`), mode: "new", max_frames: MAX_FRAMES,
            ...(move.range ? { start: move.range.start, end: move.range.end } : {}),
          });
          line(move.id, "running", t("{n} frames · picking", { n: made.frames.length }));
          const grouped = await api.postJson("/build/pick/group", knobs.pick);
          const picks = grouped.frames.filter((f) => f.suggested).map((f) => f.index);
          if (picks.length < 2) { lineWith(move.id, "stopped", tn(picks.length, "only {n} frame stands out: pick them by hand", "only {n} frames stand out: pick them by hand"), made); continue; }
          await api.postJson("/build/pick/save", { indices: picks });
          line(move.id, "running", t("picked {n} · removing the background", { n: picks.length }));
          const cut = await api.build.derive({ op: "remove-background", knobs: knobs.background });
          const sizes = await api.getJson("/build/pick/sizes.json");
          const spread = heightSpread(sizes.frames);
          if (spread > sizes.flag) { lineWith(move.id, "stopped", t("heights differ by {spread}%: look before packing", { spread }), cut); continue; }
          lineWith(move.id, "ready", t("picked {n} · cut out", { n: picks.length }), cut);
          ready.push({ move, set: cut.name, result: cut });
        } catch (e) {
          line(move.id, "stopped", errorText(e));
        }
      }
      if (!ready.length) { set({ failed: t("no move reached the sheet") }); return; }
      try {
        const [first, ...rest] = ready;
        await api.build.open(first.set);
        const saved = await api.postJson("/build/pack/save", {
          ...knobs.pack,
          own_animation: first.move.name,
          sets: rest.map((r) => ({ set: r.set, animation: r.move.name })),
        });
        for (const r of ready) line(r.move.id, "done", (now.lines[r.move.id] || {}).text);
        set({ result: first.result, sheet: { set: first.set, file: saved.output, moves: ready.map((r) => r.move.name) } });
      } catch (e) {
        set({ failed: errorText(e) });
      }
    })();
    // A line that keeps the frame set it reached, so a stopped move's button can open it.
    function lineWith(id, status, text, result) { set({ lines: { ...now.lines, [id]: { status, text, result } } }); }
  };
  const types = catalog ? catalog.anim_types : [];
  const characters = catalog ? catalog.characters : [];
  return html`<div class="moves-build">
    <div class="moves-build-main">
      <div class="moves-knobs">
        <div class="rot-field grow"><span class="rot-cap">${t("frame sets and sheet")}</span>
          <${TextField} bare label=${t("frame sets and sheet")} value=${name} disabled=${!!started} maxLength=${80}
            onInput=${(e) => setName(e.currentTarget.value)} /></div>
        ${!started && html`<button type="button" class="btn filled" disabled=${!name.trim()} onClick=${start}>
          ${tn(moves.length, "build {n} move", "build {n} moves")}</button>`}
      </div>
      <span class="hint">${t("Each clip is extracted, thinned to the frames that stand out and cut out, as a frame set of its own, with the knobs each build page last remembered; the moves that went through share one sheet, an animation each.")}</span>
      <ol class="lane-steps" aria-label=${t("moves to the sheet")}>
        ${moves.map((move, i) => {
          const now = started ? state.lines[move.id] : { status: "waiting", text: "" };
          return html`<li key=${move.id} class=${"lane-step " + (now.status === "ready" ? "running" : now.status)}>
            <span class="lane-num" aria-hidden="true">${i + 1}</span>
            <span class="lane-text"><b>${move.name}</b>${now.text && html`<span class="hint">${now.text}</span>`}</span>
            <span class="lane-status">${STATUS[now.status]()}</span>
          </li>`;
        })}
      </ol>
      ${started && state.failed && html`<p class="rot-err" role="alert">${state.failed}</p>`}
      ${started && state.sheet && html`<${AssignMoves} sheet=${state.sheet} types=${types} characters=${characters}
        character=${character} owner=${owner} onOwner=${setOwner} faces=${faces} />`}
    </div>
  </div>`;
}

function slug(text) {
  return String(text).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 40) || "moves";
}

// The sheet's moves to a catalog character: each to the anim type of its name, for the direction
// the picture faces (a one-direction character's only one). A slot that points elsewhere is named,
// and the button becomes "replace and assign".
function AssignMoves({ sheet, types, characters, character, owner, onOwner, faces }) {
  const showBanner = useBanner();
  const { busy, problem, run } = useAction({ inline: true });
  const [conflict, setConflict] = useState(false);
  const [done, setDone] = useState(null);
  const who = characters.find((c) => c.id === owner) || null;
  const typeOf = (move) => types.find((tp) => tp.name === move);
  const face = FACES.find((f) => f.value === faces) || FACES[0];
  const directions = who ? (who.directions === 1 ? [""] : directionsOf(who.directions).includes(face.direction) ? [face.direction] : null) : null;
  const moves = sheet.moves.filter((m) => typeOf(m));
  const assign = (replace) => run(() => send(replace).catch((e) => {
    if (e && e.code === "catalog.slot_taken") setConflict(true);
    throw e;
  }), {
    onDone: (n) => { setDone(n); showBanner.done(tn(n, "assigned {n} move to {name}", "assigned {n} moves to {name}", { name: who.name })); },
  });
  const send = async (replace) => {
    const entries = (await api.library.list()).entries
      .filter((e) => e.kind === "sheet" && e.exists !== false && (e.provenance || {}).set === sheet.set)
      .sort((a, b) => String(b.created).localeCompare(String(a.created)));
    if (!entries.length) throw new Error(t("the sheet is not in assets yet"));
    for (const move of moves) {
      await api.catalog.animations.assign({ entry_id: entries[0].id, use: "sheet", animation: move, character_id: who.id,
        anim_type_id: typeOf(move).id, directions, replace });
    }
    return moves.length;
  };
  return html`<div class="moves-assign">
    <div class="moves-head"><span class="fedit-cap">${t("then · into the catalog")}</span><span class="grow"></span>
      ${!character && html`<${SelectBox} label=${t("character")} value=${owner}
        options=${[{ value: "", label: t("no one") }, ...characters.map((c) => ({ value: c.id, label: c.name }))]}
        onChange=${(e) => onOwner(e.currentTarget.value)} />`}</div>
    ${who && html`<ul class="moves-assign-list">
      ${sheet.moves.map((m) => html`<li key=${m}><b>${m}</b> <span class="hint">${typeOf(m)
        ? t("→ {type} · {where}", { type: m, where: directions ? (directions[0] || t("its one direction")) : t("no {side} direction", { side: tw(face.label) }) })
        : t("no anim type called {name}: add it in setup", { name: m })}</span></li>`)}
    </ul>`}
    ${who && html`<div class="moves-knobs">
      <span class="hint grow">${done !== null ? tn(done, "{n} move assigned; its slots wait for review", "{n} moves assigned; their slots wait for review")
        : conflict ? t("a slot already points at another file") : t("slots go to needs review")}</span>
      <button type="button" class="btn tonal" disabled=${busy || done !== null || !directions || !moves.length}
        onClick=${() => assign(conflict)}>${conflict ? t("replace and assign") : tn(moves.length, "assign {n} to {name}", "assign {n} to {name}", { name: who.name })}</button>
    </div>`}
    ${problem && html`<p class="rot-err" role="alert">${problem}</p>`}
  </div>`;
}

// A character's directions by count, as the catalog names them (catalog/vocab.py).
function directionsOf(count) {
  return { 1: [""], 2: ["left", "right"], 4: ["up", "right", "down", "left"],
    8: ["up", "up_right", "right", "down_right", "down", "down_left", "left", "up_left"] }[count] || [""];
}

function SheetFoot({ state, onBack, onDone, onOpen }) {
  const running = state && state.lines && !state.sheet && !state.failed;
  const stopped = state && state.lines ? Object.values(state.lines).find((l) => l.status === "stopped" && l.result) : null;
  return html`<span class="hint grow">${!state || !state.lines ? t("it stops at a move that needs you and goes on with the others")
      : running ? t("building…") : state.sheet ? t("the sheet holds {moves}", { moves: state.sheet.moves.join(", ") }) : ""}</span>
    ${!state?.lines && html`<button type="button" class="btn text" onClick=${onBack}>${t("← pick")}</button>`}
    ${onOpen && stopped && !running && html`<button type="button" class="btn text"
      onClick=${() => onOpen(stopped.result, "pick")}>${t("open {set} →", { set: stopped.result.name })}</button>`}
    ${onOpen && state?.sheet && html`<button type="button" class="btn text" onClick=${() => onOpen(state.result, "pack")}>${t("open the sheet →")}</button>`}
    <button type="button" class="btn filled" disabled=${running} onClick=${onDone}>${t("done")}</button>`;
}
