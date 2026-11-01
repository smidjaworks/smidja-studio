"use strict";

// Generate stage: with the pipeline already chosen, set the render knobs, queue
// every prompt through ComfyUI, and watch the images arrive.
//
// One column (canvas D3 A2): what a render always needs is always on screen (the pipeline, its
// picture slots, the count, size, seed, seed strategy and scope); the rest (palette, sweep, the
// workflow's optional parameters) folds to a line saying what it is set to, a FoldSection each.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { useJob, useProgress } from "../state/progress.js";
import { RenderJob, RenderResult, WaitingRenders } from "../shared/jobpanel.js";
import { Lightbox } from "../shared/lightbox.js";
import { ImagePicker } from "../shared/imagepicker.js";
import { SourceField } from "./generate_sources.js";
import { isKeptId, keptPicture, useKeptSources } from "../shared/kept_sources.js";
import { RenderBar } from "./generate_bar.js";
import { tabNames } from "./generate_tabs.js";
import { CharacterBar, useCharacters } from "./generate_character.js";
import { PALETTE_OFF, PalettePanel, isPaletteSlot, paletteBlocker, paletteBody, paletteSummary, validPalette } from "./generate_palette.js";
import { NO_SWEEP, SweepPanel, sweepSummary } from "./generate_sweep.js";
import { ClipKnobs, VIDEO_SIZES, clipLength, initialValues, knobKeys, knobOverrides, useKnobs } from "./generate_knobs.js";
import { TrackKnobs, trackEach } from "./generate_track.js";
import { StaleNote, useRowRender } from "../shared/row_render.js";
import { useBanner } from "../ui/banner.js";
import { FoldSection, useFolds } from "../ui/fold_section.js";
import { Combo, Select } from "../ui/select.js";
import { NumberField } from "../ui/fields.js";
import { IconArrowRight, IconComfy, IconDice } from "../ui/icons.js";
import { KindTag, PipelineIcon, UNITS, isPicture, kindOf } from "../shared/pipeline_kind.js";
import * as api from "../lib/api.js";
import { ownPref, pref, setPref, tabKey, usePref } from "../lib/prefs.js";
import { paramKind } from "../shared/param_kinds.js";
import { pad, plural } from "../lib/format.js";
import { useAnswer } from "../lib/hooks.js";
import { usePipelineShape } from "./clip_sources.js";
import { EmptyState, Loading } from "../ui/empty.js";
import { t, tn } from "../lib/i18n.js";
import { tagsOf } from "../shared/filter_bar.js";
import { useMarked } from "../shared/marks.js";

// Suggestions only: the size box accepts any WxH.
const SIZES = ["512x512", "768x768", "1024x1024", "768x1152", "1152x768"];
const STRATEGIES = [
  ["increment", "increment", "seed + 1 per image"],
  ["fixed", "fixed", "same seed every image"],
  ["random", "random", "new seed each time"],
];
const SCOPES = [
  ["image", "image", "a seed per image"],
  ["prompt", "prompt", "one seed per prompt"],
  ["batch", "batch", "one seed for all"],
];
const among = (list) => (value) => list.some(([id]) => id === value);
// A tab keeps its knobs under its own keys (lib/prefs.js tabKey). A tab that never chose one starts
// on the first tab's.
const sizeName = (kind) => `size.${kind === "video" ? "video" : "image"}`;

// Same range comfy-batch draws its own random seeds from.
function randomSeed() {
  return crypto.getRandomValues(new Uint32Array(1))[0];
}

export function GenerateStage({ pipeline, tab = "1", tabs, workflows = [], onTab, onChanged, goGallery, goPipeline }) {
  const track = useProgress();
  const { job: anyJob, queued: allQueued, cancel, renders, line } = useJob("generate");
  // The line is the project's; this page is one tab's. A render of another tab is named in
  // the "also in the line" bar instead (one this page just asked for is not in the line yet).
  const entries = (line && line.entries) || [];
  const elsewhere = (id) => { const e = entries.find((x) => x.id === id); return !!e && (e.tab || "1") !== tab; };
  const job = anyJob && !elsewhere(anyJob.id) ? anyJob : null;
  const queued = allQueued.filter((j) => !elsewhere(j.id));
  const others = entries.filter((e) => (e.tab || "1") !== tab && (e.state === "running" || e.state === "waiting"));
  const tk = (name) => tabKey(tab, name);
  const mainPref = (name, fallback, valid) => pref(tabKey("1", name), fallback, valid);
  const showBanner = useBanner();
  const { preset } = usePipelineShape(pipeline);
  const [size, setSize] = useState("");
  const [seed, setSeed] = useState(0);
  const [strategy, setStrategy] = usePref(tk("strategy"), mainPref("strategy", "increment", among(STRATEGIES)), { valid: among(STRATEGIES) });
  const [scope, setScope] = usePref(tk("scope"), mainPref("scope", "image", among(SCOPES)), { valid: among(SCOPES) });
  const [perPrompt, setPerPrompt] = useState(1);
  // A catalog character to render for: its description before every prompt, its references as the
  // source pictures. Kept per tab, so a batch of renders for one character is one pick.
  const characters = useCharacters();
  const isCharacter = (v) => v === null || (typeof v === "object" && typeof v.id === "string");
  const [asked, setAsked] = usePref(tk("character"), mainPref("character", null, isCharacter), { valid: isCharacter });
  const character = asked && characters.find((c) => c.id === asked.id) ? asked : null;
  // How the project was last rendered, for the clip's knobs to start where they were left.
  const [recipe, setRecipe] = useState(null);
  const [knobValues, setKnobValues] = useState({});
  const [images, setImages] = useState([]);
  // Only pictures can be a source image; a clip or a track from an earlier render cannot.
  const pictures = images.filter(isPicture);
  // Ids of the images the last render made; null until one runs this session.
  const [run, setRun] = useState(null);
  const [openAt, setOpenAt] = useState(null);
  const [busy, setBusy] = useState(0); // renders asked for and not yet over, waiting ones too
  // The folds under the essentials, open and pinned as this person left them (every project).
  const { fold, openFold } = useFolds("generate.folds");
  const [sweepAxes, setSweepAxes] = useState(NO_SWEEP);
  // The optional parameters: the fields come from the loaded workflow (and ComfyUI's node info), so
  // they are specific to the pipeline. Read once their fold is first opened, and kept while it is
  // folded again, so what was changed still goes with the render.
  const paramsFold = fold("params");
  const [paramsWanted, setParamsWanted] = useState(false);
  useEffect(() => { if (paramsFold.open) setParamsWanted(true); }, [paramsFold.open]);
  const [fields, setFields] = useState([]);
  const [values, setValues] = useState({});
  // A workflow that starts from a picture asks for one per LoadImage node; the
  // person picks each from the gallery ({node: held image id}).
  // A pipeline's source picture titled "palette" is where a palette's strip goes; it is not one to choose.
  const [slots] = useAnswer(() => (pipeline ? api.generate.sources(pipeline).then((d) => d.sources) : null), [pipeline],
    { initial: [], empty: [] });
  const sources = slots.filter((s) => !isPaletteSlot(s));
  const hasPaletteSlot = slots.some(isPaletteSlot);
  // A reference beside the picture to edit is optional: hidden until "+ add a reference picture",
  // and a render without it leaves its node out. Only the shown ones are chosen, asked for and sent.
  const isReference = (s) => s.role === "reference";
  const [added, setAdded] = useState([]);
  useEffect(() => setAdded([]), [pipeline]);
  const shownSources = sources.filter((s) => !isReference(s) || added.includes(s.node));
  const hiddenRefs = sources.filter((s) => isReference(s) && !added.includes(s.node));
  // The pictures a render cannot do without; a prompt's own picture and a paste go to the first.
  const toEdit = sources.filter((s) => !isReference(s));
  // Off until switched on; the colours and where they go are the project's, kept between visits.
  const [palette, setPalette] = usePref(tk("palette"), mainPref("palette", PALETTE_OFF, validPalette), { valid: validPalette });
  const [chosen, setChosen] = useState({});
  const [picking, setPicking] = useState(null);
  // Source pictures from disk or the library, kept in the project and chosen by a `ref:` id.
  const keep = useKeptSources();
  const [paramsLive, setParamsLive] = useState(true);
  const [loadingParams, setLoadingParams] = useState(false);
  const [skipped, setSkipped] = useState([]);
  // The prompts being rendered, for the per-prompt rows. The server skips blank
  // ones, so the index a job item carries counts only the others.
  const [prompts, setPrompts] = useState([]);
  // What the last run couldn't do: images that failed, or a stop part-way.
  const [failed, setFailed] = useState([]);
  const [stopped, setStopped] = useState(false);
  // The images a stop left unmade, with their seeds, for "render the other N".
  const [unfinished, setUnfinished] = useState([]);
  // A render this page did not start (it was reloaded mid-render): seen from the server.
  const [remote, setRemote] = useState(false);
  const rendering = busy > 0 || !!job || remote;
  const runImages = run ? images.filter((i) => run.includes(i.id)) : [];
  // Stars and tags on this run's images, the same marks the gallery sets.
  const marked = useMarked(images, setImages, api.generate.mark, showBanner);

  useEffect(() => {
    api.prompts
      .read()
      .then((d) => setPrompts(d.prompts.filter((p) => p.prompt.trim())))
      .catch((e) => showBanner.error(e));
  }, []);


  // The server keeps the newest render's outcome, so a run that finished while
  // this page was not on screen (or was reloaded) is here when it comes back.
  const load = () =>
    api.generate
      .images()
      .then((d) => {
        setImages(d.images);
        setRemote(!!d.rendering);
        if (d.last_run) {
          setRun(d.last_run.image_ids);
          setFailed(d.last_run.failed);
          setStopped(d.last_run.stopped);
          setUnfinished(d.last_run.unfinished || []);
        }
      })
      .catch((e) => showBanner.error(e));
  useEffect(() => { if (!job) load(); else setRemote(false); }, [!!job]);

  // Come back to what this project last chose, else what its last render used, else the
  // last choice made in any project, instead of the defaults. A size is remembered apart for
  // picture and video pipelines, so it waits for the pipeline's kind.
  const [recipeRead, setRecipeRead] = useState(false);
  useEffect(() => {
    api.generate.coverage().then((d) => {
      setRecipe(d.recipe || null);
      const count = ownPref(tk("per_prompt")) ?? d.recipe?.images_per_prompt ?? pref(tabKey("1", "per_prompt"), null);
      if (count) setPerPrompt(count);
    }).catch(() => {}).finally(() => setRecipeRead(true));
  }, []);
  // The list on this page is the server's own, so there is nothing to apply first.
  const rr = useRowRender({ rows: prompts, apply: () => Promise.resolve(), onChanged: () => { load(); onChanged && onChanged(); } });
  // Follow a render started elsewhere until it ends; its outcome is then waiting. The provider
  // reads the project's render line while anything in it moves, so each new read is a cue to look.
  useEffect(() => { if (remote && !job) load(); }, [line]);

  // What was chosen for a node: one image for every prompt, or one for each.
  const slot = (node) => chosen[node] || { mode: "all", one: null, many: {} };
  // A render only while it is in the gallery; a kept picture by its id, named as this page kept it
  // or as the prompt written from it says.
  const keptLabel = (id) => prompts.map((p) => p.source).find((s) => s && s.render_id === id)?.label;
  const imageOf = (id) => images.find((i) => i.id === id) || keep.kept[id] || (isKeptId(id) ? keptPicture(id, keptLabel(id)) : null);
  const gaps = (s) => {
    const c = slot(s.node);
    return c.mode === "all" ? (imageOf(c.one) ? 0 : 1) : prompts.filter((_, i) => !imageOf(c.many[i])).length;
  };
  // A character's references stand in for every source picture not chosen by hand.
  const refsOn = !!(character && character.references.length > 0 && sources.length > 0);
  const missing = refsOn ? [] : shownSources.filter((s) => gaps(s) > 0);
  const sourceBody = () =>
    Object.fromEntries(shownSources.filter((s) => !refsOn || gaps(s) === 0).map((s) => {
      const c = slot(s.node);
      return [s.node, c.mode === "all" ? c.one : prompts.map((_, i) => c.many[i])];
    }));
  const characterBody = () => character && {
    id: character.id, describe: character.describe, references: sources.length ? character.references : [],
  };
  const setMode = (node, mode) =>
    setChosen((all) => {
      const c = all[node] || { mode: "all", one: null, many: {} };
      // Going to one-per-prompt starts every empty prompt with the single choice.
      const many = { ...c.many };
      if (mode === "each" && c.one) prompts.forEach((_, i) => { if (!many[i]) many[i] = c.one; });
      return { ...all, [node]: { ...c, mode, many } };
    });
  // Clip prompts written from pictures (stages/clip_sources.js) carry the render each starts
  // from. With one picture to edit, those are the choice until the person changes it (references
  // beside it are not); with several needed, which node a picture is for cannot be told, so
  // nothing is filled in.
  const fromPrompts = Object.fromEntries(prompts.map((p, i) => [i, p.source && p.source.render_id]).filter(([, id]) => id));
  const promptPictures = Object.keys(fromPrompts).length;
  useEffect(() => {
    if (toEdit.length !== 1 || promptPictures === 0) return;
    const node = toEdit[0].node;
    setChosen((all) => (all[node] ? all : { ...all, [node]: { mode: "each", one: null, many: { ...fromPrompts } } }));
  }, [sources, prompts]);
  const setMany = (node, many) =>
    setChosen((all) => ({ ...all, [node]: { ...(all[node] || { mode: "each", one: null }), mode: "each", many } }));
  const choose = (id) =>
    setChosen((all) => {
      const { node, index } = picking;
      const c = all[node] || { mode: "all", one: null, many: {} };
      return { ...all, [node]: index == null ? { ...c, one: id } : { ...c, many: { ...c.many, [index]: id } } };
    });
  // A reference taken out is hidden again, and what was chosen for it is forgotten.
  const takeOut = (node) => {
    setAdded((now) => now.filter((n) => n !== node));
    setChosen((all) => { const { [node]: _, ...rest } = all; return rest; });
  };
  const setOne = (node, id) =>
    setChosen((all) => ({ ...all, [node]: { ...(all[node] || { mode: "all", many: {} }), one: id } }));
  // The filmstrip passes its own `onChosen`, which also moves its selection on.
  const chooseId = (id) => { if (picking.onChosen) picking.onChosen(id); else choose(id); setPicking(null); };
  const choosePicked = (pic) => chooseId(pic.id);
  const showError = (e) => showBanner.error(e);
  // A kept picture held in the gallery too: wherever it is chosen, the gallery image stands in for it.
  const toGallery = (pic) =>
    api.generate.sourceToGallery(pic.id, pic.label).then((d) => {
      const swap = (id) => (id === pic.id ? d.image.id : id);
      setImages((now) => (now.some((i) => i.id === d.image.id) ? now : [...now, d.image]));
      setChosen((all) => Object.fromEntries(Object.entries(all).map(([node, c]) => [node, {
        ...c, one: swap(c.one), many: Object.fromEntries(Object.entries(c.many).map(([i, id]) => [i, swap(id)])),
      }])));
      showBanner(`${pic.label} is in assets now`);
    }).catch(showError);

  // Read the workflow's overridable fields once their fold has been opened, and re-read
  // them if the pipeline changes.
  useEffect(() => {
    if (!paramsWanted || !pipeline) { setFields([]); setValues({}); return; }
    let alive = true;
    setLoadingParams(true);
    api.generate
      .params(pipeline)
      .then((d) => {
        if (!alive) return;
        setFields(d.fields);
        setParamsLive(d.live);
        const init = {};
        for (const f of d.fields) init[`${f.node}::${f.widget}`] = f.value;
        setValues(init);
      })
      .catch((e) => alive && showBanner.error(e))
      .finally(() => alive && setLoadingParams(false));
    return () => { alive = false; };
  }, [pipeline, paramsWanted]);

  const setVal = (key, v) => setValues((prev) => ({ ...prev, [key]: v }));

  // A video pipeline's own knobs (size, length, steps), or a music one's (length cap, tiled
  // decode), read from where its graph holds them. A track has no size, palette or seed scope.
  const kind = kindOf(preset?.type);
  const audio = kind === "audio";
  useEffect(() => {
    if (!recipeRead || !preset) return;
    setSize(String(ownPref(tk(sizeName(kind))) ?? recipe?.size ?? pref(tabKey("1", sizeName(kind)), "")));
  }, [recipeRead, preset, kind]);
  const chooseSize = (value) => { setSize(value); setPref(tk(sizeName(kind)), value); };
  const choosePerPrompt = (value) => { setPerPrompt(value); setPref(tk("per_prompt"), value); };
  const knobs = useKnobs(pipeline, preset ? kind : null);
  useEffect(() => {
    if (!knobs) return;
    const same = recipe && (recipe.workflow === pipeline);
    setKnobValues(initialValues(knobs, same ? recipe.overrides : null));
  }, [knobs, recipe && recipe.workflow]);
  // The optional parameters leave out what the card already shows.
  const shown = knobs ? knobKeys(knobs) : new Set();
  const optional = fields.filter((f) => !shown.has(`${f.node}::${f.widget}`));
  const aspectSized = !!(knobs && knobs.size && knobs.size.mode === "aspect");
  const length = clipLength(knobs, knobValues);

  // Only what was changed from the workflow's saved value is sent; the rest renders as saved.
  const isChanged = (f) => String(values[`${f.node}::${f.widget}`] ?? "") !== String(f.value ?? "");
  const changedParams = optional.filter(isChanged);
  const buildOverrides = () => {
    const overrides = {};
    for (const f of changedParams) {
      const raw = values[`${f.node}::${f.widget}`];
      if (raw === "" || raw == null) continue;
      const v = paramKind(f).parse(raw);
      if (v === undefined) continue;
      (overrides[f.node] || (overrides[f.node] = {}))[f.widget] = v;
    }
    return overrides;
  };

  const addOverrides = (body) => {
    const overrides = buildOverrides();
    for (const [node, widgets] of Object.entries(knobOverrides(knobs, knobValues))) {
      overrides[node] = { ...(overrides[node] || {}), ...widgets };
    }
    if (Object.keys(overrides).length) body.overrides = overrides;
  };

  // Render the given failed images again, each with the seed it failed on. The
  // server folds the outcome into the last run: successes join it, a second
  // failure keeps its tile with the new error.
  const retry = (picked) => {
    setBusy((n) => n + 1);
    const body = {
      workflow: pipeline,
      size: aspectSized || audio ? null : size.trim() || null,
      items: picked.map((f) => ({ prompt_index: f.prompt_index, image_index: f.image_index, seed: f.seed })),
    };
    if (sources.length) body.sources = sourceBody();
    addOverrides(body);
    track("rendering", null, { stage: "generate", render: { kind: "retry", body } })
      .then(() => onChanged && onChanged())
      .catch((e) => e.cancelled || showBanner.error(e))
      .finally(() => setBusy((n) => n - 1));
  };

  const queueBody = () => {
    const body = {
      workflow: pipeline,
      size: aspectSized || audio ? null : size.trim() || null,
      seed: Number(seed),
      seed_strategy: strategy,
      seed_scope: audio ? "image" : scope,
      images_per_prompt: Number(perPrompt),
    };
    addOverrides(body);
    if (sources.length) body.sources = sourceBody();
    if (character) body.use_character = characterBody();
    const colours = audio ? null : paletteBody(palette, hasPaletteSlot);
    if (colours) body.use_palette = colours;
    return body;
  };

  // The same prompts and seeds over a few values of one or two settings: one render per combination.
  const sweep = (axes) => {
    setBusy((n) => n + 1);
    api.renders.sweep(queueBody(), axes)
      .then((d) => {
        showBanner(`Sweeping ${d.renders.length} renders; they wait their turn in the line.`);
        onChanged && onChanged();
      })
      .catch((e) => showBanner.error(e))
      .finally(() => setBusy((n) => n - 1));
  };

  const queue = () => {
    setBusy((n) => n + 1);
    const body = queueBody();
    // The body is fixed now; the page's view of "this run" is cleared only when
    // the render starts, so one waiting its turn leaves the last run on screen.
    track("rendering", null, {
      stage: "generate",
      render: { kind: "queue", body },
      onStart: () => {
        setFailed([]);
        setStopped(false);
        setUnfinished([]);
        setRun(null);
      },
      outcome: (data) => {
        const made = ((data && data.run_image_ids) || []).length;
        return data && data.failed_count
          ? `Rendered ${made} of ${made + data.failed_count}: ${data.failed_count} failed`
          : null;
      },
    })
      .then((data) => {
        setSkipped(data.skipped || []);
        onChanged && onChanged();
      })
      .catch((e) => e.cancelled || showBanner.error(e))
      .finally(() => setBusy((n) => n - 1));
  };

  const paramField = (f) => {
    const key = `${f.node}::${f.widget}`;
    const { Field } = paramKind(f);
    return html`<${Field} key=${key} field=${f} value=${values[key] ?? ""} onChange=${(raw) => setVal(key, raw)} />`;
  };

  // What one render makes, in the pipeline's word: images, clips or tracks.
  const unit = UNITS[kindOf(preset?.type)];

  // The bar under the form: the cost of pressing render, and what stops it.
  const per = Math.max(1, parseInt(perPrompt, 10) || 1);
  const timed = images.slice(-16).map((i) => i.params && i.params.render_seconds)
    .filter((t) => typeof t === "number" && t > 0);
  const seconds = timed.length ? timed.reduce((a, b) => a + b, 0) / timed.length : null;
  const gapList = missing.flatMap((m) => {
    const c = slot(m.node);
    return c.mode === "each" ? prompts.map((_, i) => i).filter((i) => !imageOf(c.many[i])) : [];
  });
  const numbers = [...new Set(gapList)].sort((a, b) => a - b).map((i) => pad(i + 1));
  const paletteBlock = !audio ? paletteBlocker(palette, hasPaletteSlot) : null;
  const blocker = !pipeline ? "choose a pipeline in the pipeline step first"
    : prompts.length === 0 ? "write prompts in the prompts step first"
    : paletteBlock ? paletteBlock
    : missing.length === 0 ? null
    : numbers.length ? `${numbers.length === 1 ? "prompt " + numbers[0] + " still needs" : "prompts " + numbers.join(", ") + " still need"} a source image`
    : "choose a source image";
  // A slot is drawn as what the render waits on only while it is the one thing in the way.
  const slotsBlock = !!pipeline && prompts.length > 0 && !paletteBlock && missing.length > 0;
  const blocking = new Set(slotsBlock ? missing.map((m) => m.node) : []);

  // The blocker's ↑: to the first slot in the way (its first empty row, or its choose button),
  // or into the palette fold.
  const focusBlocker = () => {
    if (paletteBlock) {
      openFold("palette");
      requestAnimationFrame(() => {
        const head = document.querySelector(".render-fold-palette .fold-head");
        if (head) { head.scrollIntoView({ block: "center" }); head.focus({ preventScroll: true }); }
      });
      return;
    }
    const node = missing[0] && missing[0].node;
    const root = node != null && document.querySelector(`.source-field[data-node="${CSS.escape(String(node))}"]`);
    if (!root) return;
    const target = root.querySelector('.source-row.pick[aria-label$="needs an image"]')
      || root.querySelector(".source-choose .btn, .source-row .btn");
    root.scrollIntoView({ block: "center" });
    if (target) target.focus({ preventScroll: true });
  };

  // What each fold says while folded, and whether that is other than its default.
  const paletteLine = paletteSummary(palette, hasPaletteSlot);
  const sweepLine = sweepSummary(sweepAxes);
  const paramsLine = changedParams.length
    ? { summary: tn(changedParams.length, "{n} changed", "{n} changed"), changed: true }
    : { summary: t("the workflow's saved values"), changed: false };

  return html`
    <div class="stage">
      <div class="stage-head">
        <span class="stage-title">render the prompts</span>
        <span class="hint">${plural(prompts.length, "prompt")} ready${preset ? " · " + preset.name : ""}</span>
      </div>
      <div class="stage-body">
        <${StaleNote} rr=${rr} />
        ${!pipeline
          ? html`<${EmptyState} icon=${IconComfy} title="no pipeline chosen">Choose one in the pipeline step first.<//>`
          : html`
            <section class="render-setup" aria-label=${t("what and how to render")}>
              <div class="render-pipe">
                <span class="p-icon"><${PipelineIcon} type=${preset?.type} size="lg" /></span>
                <span class="render-pipe-name">${preset?.name || pipeline}</span>
                ${preset && html`<${KindTag} type=${preset.type} />`}
                <span class="grow"></span>
                ${goPipeline && html`<button type="button" class="btn text small" onClick=${goPipeline}>
                  ${t("change in pipeline")} <${IconArrowRight} size="sm" /></button>`}
              </div>
              <${CharacterBar} characters=${characters} value=${character} takesPictures=${sources.length > 0}
                onChange=${setAsked} />
              ${sources.length > 0 && html`<div class="sources">
                ${shownSources.map((src) => html`<${SourceField} key=${src.node} source=${src} slot=${slot(src.node)}
                  prompts=${prompts} images=${pictures} imageOf=${imageOf} disabled=${false}
                  keep=${keep} onOne=${(id) => setOne(src.node, id)} onToGallery=${toGallery} onError=${showError}
                  pasteHere=${src.node === toEdit[0]?.node && !picking} warn=${blocking.has(src.node)}
                  fromPrompts=${toEdit.length === 1 && src.node === toEdit[0].node && promptPictures ? fromPrompts : null}
                  onMode=${(mode) => setMode(src.node, mode)}
                  onChoose=${(index, onChosen) => setPicking({ node: src.node, index: index ?? null, onChosen })}
                  onMany=${(many) => setMany(src.node, many)}
                  onTakeOut=${isReference(src) ? () => takeOut(src.node) : null} />`)}
                ${hiddenRefs.length > 0 && html`<p class="hint">
                  <button type="button" class="btn text small" onClick=${() => setAdded((now) => [...now, hiddenRefs[0].node])}>
                    ${t("+ add a reference picture")}</button>
                  ${" " + tn(hiddenRefs.length, "this pipeline takes {n} more · without it the render uses only the picture to edit",
                    "this pipeline takes {n} more · without them the render uses only the picture to edit")}</p>`}
                ${missing.length > 0 && html`<p class="hint">${"this workflow starts from a picture; choose "
                  + (missing.some((m) => slot(m.node).mode === "each") ? "an image for every prompt" : "one")
                  + ": from the assets, or drop or paste a picture"}${promptPictures > 0 && promptPictures < prompts.length
                    ? ` · the prompts written from words have no picture of their own` : ""}</p>`}
                ${toEdit.length > 1 && promptPictures > 0 && html`<p class="hint">the prompts' own pictures are not filled in: this
                  pipeline takes ${toEdit.length} pictures, and which one each is for cannot be told</p>`}
              </div>`}
              ${knobs && !audio && html`<${ClipKnobs} knobs=${knobs} values=${knobValues} onChange=${setKnobValues} />`}
              ${knobs && audio && html`<${TrackKnobs} track=${knobs.track} values=${knobValues.track || {}}
                onChange=${(track) => setKnobValues((prev) => ({ ...prev, track }))} />`}
              <div class="fields render-knobs">
                <${NumberField} label=${unit[1] + " per prompt"} min="1" max="64" unit=${unit[1]} value=${perPrompt}
                  onInput=${(e) => choosePerPrompt(e.currentTarget.value)} />
                ${audio ? null : aspectSized
                  ? html`<div class="knob"><span class="knob-label">size</span>
                      <span class="hint">set by the aspect ratio and megapixels above (${knobs.size.source})</span></div>`
                  : html`<${Combo} label="size (optional, WxH)" value=${size}
                      placeholder=${knobs && knobs.size ? `${knobs.size.width}x${knobs.size.height}` : kind === "video" ? "832x480" : "768x768"}
                      options=${kind === "video" ? VIDEO_SIZES : SIZES} onInput=${(e) => chooseSize(e.currentTarget.value)} />`}
                <${NumberField} label="seed" min="0" stepper=${false} value=${seed}
                  title="the seed the first image starts from; the dice picks a random one"
                  action=${{ icon: IconDice, label: "random seed", disabled: false,
                    onClick: () => setSeed(String(randomSeed())) }}
                  onInput=${(e) => setSeed(e.currentTarget.value)} />
                <${Select} label="seed strategy" value=${strategy} options=${STRATEGIES}
                  onChange=${(e) => setStrategy(e.currentTarget.value)} />
                ${!audio && html`<${Select} label="seed scope" value=${scope} options=${SCOPES}
                  onChange=${(e) => setScope(e.currentTarget.value)} />`}
              </div>
            </section>

            <div class="render-folds">
              ${kind !== "video" && !audio && html`<${FoldSection} title="palette" className="render-fold-palette"
                summary=${paletteLine.summary} changed=${paletteLine.changed} ...${fold("palette")}>
                <${PalettePanel} value=${palette} onChange=${setPalette} hasSlot=${hasPaletteSlot} pictures=${pictures} />
              <//>`}
              <${FoldSection} title="sweep" summary=${sweepLine.summary} changed=${sweepLine.changed} ...${fold("sweep")}>
                <${SweepPanel} pipeline=${pipeline} open=${fold("sweep").open} axes=${sweepAxes} onAxes=${setSweepAxes}
                  renders=${prompts.length * Number(perPrompt || 1)} unit=${unit[1]} disabled=${!!blocker} onSweep=${sweep} />
              <//>
              <${FoldSection} title=${t("optional parameters")} summary=${paramsLine.summary} changed=${paramsLine.changed}
                ...${paramsFold}>
                <div class="adv-params">
                  <p class="hint">${t("these come from the loaded workflow; change one to override its saved value (steps, cfg, sampler, negative prompt)")}</p>
                  ${loadingParams
                    ? html`<${Loading} inline>reading the workflow…<//>`
                    : fields.length === 0
                    ? html`<p class="hint">this workflow exposes no overridable parameters</p>`
                    : html`
                      ${!paramsLive &&
                      html`<p class="hint">ComfyUI offline — showing saved values; sampler and scheduler are free text</p>`}
                      <div class="fields">${optional.map(paramField)}</div>
                      ${skipped.length > 0 &&
                      html`<p class="note">note: left ${skipped.join(", ")} unchanged — the
                        mapped node has no such widget. Pin it in the pipeline step.</p>`}
                    `}
                </div>
              <//>
            </div>
          `}
      </div>

      ${others.length > 0 && html`<div class="stage-body"><${AlsoInLine} entries=${others} tabs=${tabs} workflows=${workflows} onTab=${onTab} /></div>`}

      ${remote && !job && others.every((e) => e.state !== "running") &&
      html`<div class="stage-body"><div class="empty-line">
        <span><b>rendering</b> in progress for this project; the result will show here when it ends</span>
      </div></div>`}

      ${job &&
      html`<div class="stage-body">
        <${RenderJob} job=${job} prompts=${prompts} onStop=${() => cancel(job.id)} controls=${renders} waiting=${queued.length} />
      </div>`}

      ${queued.length > 0 &&
      html`<div class="stage-body"><${WaitingRenders} queued=${queued} onCancel=${cancel} /></div>`}

      ${!job && (runImages.length > 0 || failed.length > 0 || unfinished.length > 0) &&
      html`<div class="stage-head section">
          <span class="stage-title">this run</span>
          <span class="grow"></span>
          <button class="btn tonal" onClick=${goGallery}>review in assets <${IconArrowRight} size="md" /></button>
        </div>
        <div class="stage-body">
          <${RenderResult} images=${runImages} prompts=${prompts} failed=${failed} stopped=${stopped} unfinished=${unfinished} onRetry=${retry}
            onStar=${(img) => marked.apply([img.id], { starred: !img.starred })}
            onOpen=${(id) => setOpenAt(runImages.findIndex((i) => i.id === id))} />
        </div>`}

      ${!job && runImages.length === 0 && failed.length === 0 && images.length > 0 &&
      html`<div class="stage-body">
        <div class="empty-line">
          <span><b>${plural(images.length, "image")}</b> in this project</span>
          <span class="grow"></span>
          <button class="btn tonal" onClick=${goGallery}>review in assets <${IconArrowRight} size="md" /></button>
        </div>
      </div>`}
      <${RenderBar} prompts=${prompts.length} per=${per} seconds=${seconds} blocker=${blocker} unit=${unit}
        each=${knobs && audio ? trackEach(knobs.track, knobValues.track || {})
          : length && length.seconds ? `≈ ${Number(length.seconds.toFixed(1))} s each` : ""}
        rendering=${rendering} waiting=${queued.length} onRender=${queue}
        onBlocker=${slotsBlock || paletteBlock ? focusBlocker : null} />
      ${picking != null && html`<${ImagePicker} images=${pictures}
        title=${"choose " + (sources.find((s) => s.node === picking.node)?.label || "a source image") +
          (picking.index == null ? "" : " for prompt " + (picking.index + 1))}
        current=${(() => { const c = slot(picking.node); return picking.index == null ? c.one : c.many[picking.index]; })()}
        onPick=${chooseId}
        onLibrary=${(item) => keep.keepLibrary(item).then(choosePicked).catch(showError)}
        onTake=${(file) => file && keep.keepFile(file).then(choosePicked).catch(showError)}
        onClose=${() => setPicking(null)} />`}
      ${openAt != null && html`<${Lightbox}
        items=${runImages.map((img) => ({ ...img, src: api.generate.imageUrl(img.id) }))}
        index=${openAt} onIndex=${setOpenAt} onClose=${() => setOpenAt(null)}
        onMark=${(item, change) => marked.apply([item.id], change)}
        suggestOf=${(item) => ({ render_id: item.id })}
        knownTags=${[...new Set(images.flatMap(tagsOf))]} />`}
    </div>
  `;
}

// The renders other tabs have in the project's line (canvas 2026-10-24, G): the one going with
// how far it is, and those waiting, each opening its tab.
function AlsoInLine({ entries, tabs, workflows, onTab }) {
  const names = tabNames(tabs ? [...tabs.tabs, ...tabs.closed] : [], workflows);
  return html`<div class="also-line" role="status">
    <span class="hint">also in the line</span>
    ${entries.map((e) => {
      const id = e.tab || "1";
      const name = names[id] ? names[id].name : "another tab";
      const items = e.items || [];
      const done = items.filter((i) => i.status !== "queued" && i.status !== "running").length;
      return html`<button key=${e.id} type="button" class="also-entry" title=${"open " + name} onClick=${() => onTab && onTab(id)}>
        <b>${name}</b> · ${e.state === "running" ? `${done} / ${items.length || "?"}` : "waiting"}
      </button>`;
    })}
  </div>`;
}
