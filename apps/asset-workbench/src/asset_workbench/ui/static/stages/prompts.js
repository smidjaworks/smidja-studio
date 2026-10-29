"use strict";

// Prompts stage: an anchor and a count -> a batch of variation prompts written
// by the LLM, which the user then edits and culls before saving the batch.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { useJob, useProgress } from "../state/progress.js";
import { PromptsJob, PromptsOutcome } from "../shared/jobpanel.js";
import { useBanner } from "../ui/banner.js";
import { takeOfferedPrompt } from "../state/prompt_offer.js";
import { Segmented } from "../ui/toggles.js";
import { Select } from "../ui/select.js";
import { MenuButton } from "../ui/menus.js";
import { NumberField, TextField } from "../ui/fields.js";
import { TARGET_MODELS } from "../lib/target_models.js";
import { IconBookmark, IconCheck, IconChevronDown, IconCopy, IconImage, IconPencil, IconPlus, IconRefine, IconRefresh, IconTrash } from "../ui/icons.js";
import { TagEditor } from "../shared/marks.js";
import { RowRender, RowTakes, StaleNote, useRowRender } from "../shared/row_render.js";
import { DescribeDialog } from "./describe_dialog.js";
import { Composer, PasteDialog } from "./own_prompts.js";
import { RefineOnRow, RefinePanel } from "./refine_panel.js";
import { isBusy, recordOf, useRefineLoops } from "../state/refine.js";
import { PromptLibrary, withStyle } from "./prompt_library.js";
import { AskField, PromptChat } from "../shared/prompt_chat.js";
import { ClipPanel, KindChip, RowSource, TARGET_FOR_KIND, picturesOf, usePipelineShape } from "./clip_sources.js";
import { SourcesPicker } from "../shared/sourcespicker.js";
import { isKeptId, useKeptSources } from "../shared/kept_sources.js";
import { ImagePicker } from "../shared/imagepicker.js";
import { PipelineIcon, isPicture } from "../shared/pipeline_kind.js";
import { tabNames } from "./generate_tabs.js";
import { copyText, saveBlob } from "../lib/download.js";
import * as api from "../lib/api.js";
import { usePref } from "../lib/prefs.js";
import { Thumb } from "../shared/thumb.js";
import { pad, plural } from "../lib/format.js";
import { SONG_MODES, SongEditor, SongLine } from "./prompt_song.js";

// What generate does once a batch exists. "replace" is the only one that throws
// work away, so it alone leaves an undo behind.
const MODES = [
  ["add", "add to batch", IconPlus],
  ["refill", "refill culled", IconRefresh],
  ["replace", "replace all", IconTrash],
];
const QUICK_NUDGES = ["shorter", "different pose", "more detail", "change the element"];
const UNDO_MS = 30000;
let rewriteSeq = 0;
let rowSeq = 0;

// The page's fields for a prompt, without the editing and culling it adds. Tags are
// left out too: they belong to the prompt library, not to the saved batch.
// `yours` marks a prompt written by hand, and is saved with it. `refine` is what its refine panel
// kept (settings and rounds), which travels with the prompt. `source` is the render a clip prompt starts from.
// `lyrics` are what a song's caption is sung with (prompt_song.js).
const plain = ({ label, prompt, lyrics, axes, yours, refine, source, from_library }) =>
  ({ label, prompt, lyrics: lyrics || undefined, axes, yours, refine, source, from_library });
const tagsOf = (row) => row.tags || [];

export function PromptsStage({ pipeline, tabs, workflows = [], onTabsChanged, onChanged, onContinue, onGallery }) {
  const track = useProgress();
  // A write belongs to the tab it was started in: another tab's prompts are neither hidden nor held by it.
  const tab = tabs?.active ?? "1";
  const { job, cancel } = useJob("prompts", { tab });
  const showBanner = useBanner();
  const [anchor, setAnchor] = useState("");
  // How many to write is remembered; whether to add or replace is not, so a list is never
  // replaced because of a choice made last week.
  const [count, setCount] = usePref("prompts.count", 8, { valid: (n) => Number(n) >= 1 });
  const [target, setTarget] = useState("qwen");
  // For the music target: what the anchor is (an idea, the person's lyrics, or nothing sung).
  const [song, setSong] = useState("idea");
  const music = target === "music";
  const [axes, setAxes] = useState("");
  const [rules, setRules] = useState("");
  const [rows, setRows] = useState([]);
  const [busy, setBusy] = useState(false);
  // Set when a run was stopped or cut off part-way; the rows that arrived are kept.
  const [incomplete, setIncomplete] = useState(null);
  const [mode, setMode] = useState("add");
  const [undo, setUndo] = useState(null);
  // The game's saved prompts, and whether their drawer is open.
  // The drawer searches the library itself; the stage keeps how many there are and their tags.
  const [saved, setSaved] = useState({ total: 0, tags: [] });
  const [revision, setRevision] = useState(0); // up whenever the library changed, so the drawer asks again
  const [styles, setStyles] = useState([]);
  const [libraryOpen, setLibraryOpen] = useState(false);
  // Describing a picture: the dialog ("new" on the picker, "again" on the stored picture), the picture the
  // batch was made from (kept with the saved batch), and how to take an insert back.
  const [describeOpen, setDescribeOpen] = useState(null);
  const [reference, setReference] = useState(null);
  const [referenceGone, setReferenceGone] = useState(false);
  // Set by "write variations of this one"; page-only, and shown in place of the picture while it is the anchor.
  const [fromPrompt, setFromPrompt] = useState(null);
  // The library prompt the anchor came from, so the variations written from it are filed under it.
  const [fromLibrary, setFromLibrary] = useState(null);
  const [describeUndo, setDescribeUndo] = useState(null);
  // Writing prompts by hand: the composer at the end of the list, and the paste dialog.
  const [composerOpen, setComposerOpen] = useState(false);
  const [pasteOpen, setPasteOpen] = useState(false);
  // The row being refined (see refine_panel.js), by its `rid`: its place in the list moves when
  // "apply" drops culled rows or a row is removed, and the panel must stay on the same prompt.
  const [refineRid, setRefineRid] = useState(null);
  // The refine loops, which carry on with their panel shut and outlive this page (state/refine.js).
  const loops = useRefineLoops();
  const anchorRef = useRef(null);
  const writing = busy || !!job;
  // The chosen pipeline decides how prompts are started: words for pictures, pictures for clips.
  const shape = usePipelineShape(pipeline);
  const [targetPinned, setTargetPinned] = useState(false);
  const [wordsOpen, setWordsOpen] = useState(false);
  const [clipPics, setClipPics] = useState([]);
  const [motion, setMotion] = useState("");
  // Base prompts edited in the strip, by render id; the rest are written from the picture's own.
  const [bases, setBases] = useState({});
  // The project's renders, for choosing pictures: "clips" picks the list, a number re-picks one row's.
  const [images, setImages] = useState([]);
  const [picking, setPicking] = useState(null);
  // Source pictures from disk or the library, kept in the project and chosen by a `ref:` id.
  const keep = useKeptSources();
  const showError = (e) => showBanner.error(e);
  // The names kept pictures are shown by, for the rows written from them.
  const labelsOf = (ids) => {
    const named = ids.filter(isKeptId).map((id) => [id, keep.kept[id]?.label]).filter(([, label]) => label);
    return named.length ? Object.fromEntries(named) : null;
  };
  const addClipFiles = (files) => keep.keepFiles(files)
    .then((pics) => setClipPics((now) => [...now, ...pics.map((p) => p.id).filter((id) => !now.includes(id))]))
    .catch(showError);
  const [kindNoteShut, setKindNoteShut] = useState(false);
  const fromPictures = shape.fromPictures && !wordsOpen;

  // What the server holds, as the page last saw it; leaving with a different list applies it, so a
  // removed, culled or edited prompt does not come back on the next step (or the next visit).
  const synced = useRef(null);
  const latest = useRef({ rows: [], reference: null, busy: false });
  const project = useRef(api.projects.opened());
  useEffect(() => () => {
    const { rows: now, reference: picture, busy: writingNow } = latest.current;
    const kept = now.filter((r) => !r.culled).map(plain);
    // Left for another project: the server already writes to that one, so this list stays unapplied.
    if (api.projects.opened() !== project.current) return;
    if (writingNow || synced.current === null || JSON.stringify(kept) === synced.current) return;
    api.prompts.edit(kept, picture).catch((e) => showBanner.error(e)); // the page is gone; the toast is not
  }, []);

  useEffect(() => {
    api.prompts
      .read()
      .then((data) => {
        synced.current = JSON.stringify(data.prompts.map(plain));
        // A prompt sent from the details view joins the list as one of the person's own.
        const offer = takeOfferedPrompt();
        const first = Math.max(-1, ...data.prompts.map((r) => r.index)) + 1;
        setRows(offer
          ? [...data.prompts, { index: first, label: offer.label, prompt: offer.prompt, axes: [], tags: [], yours: true, fresh: true }]
          : data.prompts);
        if (offer) {
          showBanner.done("added the prompt from the details view; render it from its row");
        }
        if (data.defaults?.target_model) setTarget(data.defaults.target_model);
        if (data.request?.anchor) setAnchor(data.request.anchor);
        if (data.request?.rules) setRules(data.request.rules);
        if (data.request?.song) setSong(data.request.song);
        if (data.request?.image) setReference(data.request.image);
      })
      .catch((e) => showBanner.error(e));
  }, []);

  // The target model follows the pipeline's kind until the person picks one themselves.
  useEffect(() => {
    const wanted = TARGET_FOR_KIND[shape.kind];
    if (wanted && !targetPinned) setTarget(wanted);
  }, [shape.kind, targetPinned]);
  const loadImages = () => api.generate.images().then((d) => setImages(d.images)).catch(() => {});
  useEffect(() => { if (shape.fromPictures) loadImages(); }, [shape.fromPictures]);

  const loadSaved = () => {
    setRevision((n) => n + 1);
    return Promise.all([api.promptLibrary.search("", { limit: 1 }), api.promptLibrary.facets()])
      .then(([found, facets]) => setSaved({ total: found.total, tags: facets.tags.map(([tag]) => tag) }))
      .catch((e) => showBanner.error(e));
  };
  const loadStyles = () =>
    api.promptLibrary.styles().then((d) => setStyles(d.styles)).catch((e) => showBanner.error(e));
  useEffect(() => { loadSaved(); loadStyles(); }, []);

  // The undo is a toast with the button; it and the rows it keeps go after a while, the rows
  // being only worth keeping briefly.
  useEffect(() => {
    if (!undo) return undefined;
    const close = showBanner.done(undo.message, { ms: UNDO_MS, action: { label: "undo", onClick: undoReplace } });
    const t = setTimeout(() => setUndo(null), UNDO_MS);
    return () => { clearTimeout(t); close(); };
  }, [undo]);

  // Every row has a stable `rid` for the page's own bookkeeping; it is not sent to the server.
  useEffect(() => {
    if (rows.some((r) => !r.rid)) setRows((rs) => rs.map((r) => (r.rid ? r : { ...r, rid: `r${++rowSeq}` })));
  }, [rows]);

  const culledCount = rows.filter((r) => r.culled).length;
  // With nothing yet, or nothing culled to refill, the choice falls back to what
  // makes sense: a first batch is a plain generate.
  const effective = rows.length === 0 ? "replace"
    : mode === "refill" && (!culledCount || fromPictures) ? "add" : mode;
  const toWrite = effective === "refill" ? culledCount : Number(count);
  // A video pipeline is written for in clips, whatever starts them.
  const unitWord = shape.kind === "video" ? "clip prompts" : "prompts";

  // One call to the writer. Every row goes along as "already written" (culled
  // ones too, so a rejected idea is not written again); `place` says what to do
  // with the rows that come back.
  const write = ({ asked, nudge, keep, place, label, after }) => {
    setBusy(true);
    const body = {
      anchor,
      count: asked,
      target_model: target,
      axes: axes.split(",").map((a) => a.trim()).filter(Boolean),
      rules: rules.trim() || null,
      existing: keep ? rows.map(plain) : null,
      nudge: nudge || null,
      parent: fromPrompt && fromLibrary ? fromLibrary : null,
      song: music ? song : null,
    };
    setIncomplete(null);
    track(label, (id) => api.prompts.generate(body, id), {
      stage: "prompts", tab,
      outcome: (data) =>
        data && data.incomplete ? `Wrote ${data.added} of ${asked} prompts` : null,
    })
      .then((data) => {
        const written = data.prompts.slice(data.prompts.length - data.added);
        // Rows are keyed by position, so renumber after merging.
        setRows((rs) => place(written, rs).map((r, i) => ({ ...r, index: i })));
        setIncomplete(data.incomplete ? { ...data.incomplete, wanted: asked } : null);
        after && after(data);
        onChanged && onChanged();
      })
      .catch((e) => {
        showBanner.error(e);
        setRows((rs) => rs.map((r) => (r.rewriting ? { ...r, rewriting: false } : r)));
      })
      .finally(() => setBusy(false));
  };

  const mark = (written) => written.map((r) => ({ ...r, fresh: true }));
  const generate = () => {
    if (effective === "replace") {
      const previous = rows;
      write({ asked: Number(count), place: mark, label: "writing prompts",
        after: () => previous.length && setUndo({
          rows: previous, sync: true, message: `Replaced ${previous.length} prompts with a new batch`,
        }) });
    } else if (effective === "refill") {
      write({ asked: culledCount, keep: true, label: "refilling culled prompts",
        place: (written, rs) => [...rs.filter((r) => !r.culled), ...mark(written)] });
    } else {
      write({ asked: Number(count), keep: true, label: "adding prompts",
        place: (written, rs) => [...rs, ...mark(written)] });
    }
  };

  // Clip prompts from the chosen pictures, one each, added after the batch (or in place of it,
  // with the same undo a replace has). The pictures stay chosen until the prompts arrive.
  const writeClips = (ids) => {
    const replacing = effective === "replace" && rows.length > 0;
    const previous = rows;
    setBusy(true);
    setIncomplete(null);
    const edited = Object.fromEntries(ids.filter((id) => bases[id] != null).map((id) => [id, bases[id]]));
    const body = {
      render_ids: ids, note: motion.trim(), rules: rules.trim() || null, existing: replacing ? null : rows.map(plain),
      bases: Object.keys(edited).length ? edited : null, labels: labelsOf(ids),
    };
    track("writing clip prompts", (id) => api.prompts.fromSources(body, id), {
      stage: "prompts", tab,
      outcome: (data) => (data && data.incomplete ? `Wrote ${data.added} of ${ids.length} clip prompts` : null),
    })
      .then((data) => {
        const written = data.prompts.slice(data.prompts.length - data.added);
        setRows((rs) => (replacing ? mark(written) : [...rs, ...mark(written)]).map((r, i) => ({ ...r, index: i })));
        setIncomplete(data.incomplete ? { ...data.incomplete, wanted: ids.length } : null);
        if (!data.incomplete) { setClipPics([]); setBases({}); }
        if (replacing) setUndo({ rows: previous, sync: true, message: `Replaced ${previous.length} prompts with ${data.added} clip prompts` });
        onChanged && onChanged();
      })
      .catch((e) => showBanner.error(e))
      .finally(() => setBusy(false));
  };
  // Another picture for one clip prompt; its words stay, and say what the old picture was until rewritten.
  const changePicture = (index, id) => {
    const img = images.find((i) => i.id === id);
    const label = keep.kept[id]?.label;
    setRows((rs) => rs.map((r, i) => (i === index
      ? { ...r, source: { render_id: id, prompt: img ? img.prompt : "", ...(label ? { label } : {}) } } : r)));
  };

  // Rewrite one row. The old text stays on the row until the new one arrives, so
  // a stopped or failed rewrite loses nothing, and "keep old" puts it back.
  const rewrite = (index) => {
    const row = rows[index];
    if (row.source) { rewriteClip(index); return; }
    // The row is found again by this tag, not by position: it may be removed or
    // moved while the writer works, and a position would then hit another row.
    const uid = `rw${++rewriteSeq}`;
    setRows((rs) => rs.map((r, i) => (i === index ? { ...r, uid, regen: false, editing: false, rewriting: true } : r)));
    write({
      asked: 1, keep: true, nudge: row.nudge, label: "rewriting a prompt",
      place: (written, rs) => rs.map((r) =>
        r.uid !== uid ? r : written.length
          ? { ...written[0], source: row.source, from_library: row.from_library, fresh: true, rewritten: true, old: { ...plain(row), tags: row.tags }, tags: row.tags }
          : { ...r, regen: false, editing: false, rewriting: false }),
    });
  };
  // A clip prompt is rewritten from its picture, with the note on what to change.
  const rewriteClip = (index) => {
    const row = rows[index];
    const uid = `rw${++rewriteSeq}`;
    setRows((rs) => rs.map((r, i) => (i === index ? { ...r, uid, regen: false, editing: false, rewriting: true } : r)));
    setBusy(true);
    const body = {
      render_ids: [row.source.render_id], note: [motion.trim(), (row.nudge || "").trim()].filter(Boolean).join("\n"),
      rules: rules.trim() || null, existing: rows.map(plain),
      labels: row.source.label ? { [row.source.render_id]: row.source.label } : null,
    };
    track("rewriting a clip prompt", (id) => api.prompts.fromSources(body, id), { stage: "prompts", tab })
      .then((data) => {
        const written = data.prompts.slice(data.prompts.length - data.added);
        setRows((rs) => rs.map((r) => (r.uid !== uid ? r : written.length
          ? { ...written[0], label: r.label, from_library: r.from_library, fresh: true, rewritten: true, old: { ...plain(r), tags: r.tags }, tags: r.tags }
          : { ...r, rewriting: false })));
      })
      .catch((e) => {
        showBanner.error(e);
        setRows((rs) => rs.map((r) => (r.uid === uid ? { ...r, rewriting: false } : r)));
      })
      .finally(() => setBusy(false));
  };
  // A prompt chosen in the refine panel goes in as a rewrite does, so "keep old" brings the old one back.
  const useRefined = (index, text, refine) =>
    setRows((rs) => rs.map((r, i) => (i !== index ? r
      : r.prompt === text ? { ...r, refine }
      : { ...r, prompt: text, refine, fresh: true, rewritten: true, old: { ...plain(r), tags: r.tags } })));
  // The panel's history goes onto its row and to the server with the other edits; it is written
  // to the saved batch by "save prompts", like every other change to a row.
  const saveRefines = (updates) => {
    const next = rows.map((r, i) => (updates.has(i) ? { ...r, refine: updates.get(i) } : r));
    setRows(next);
    api.prompts.edit(next.filter((r) => !r.culled).map(plain), reference).catch((e) => showBanner.error(e));
  };
  const saveRefine = (index, refine) => saveRefines(new Map([[index, refine]]));
  // A loop's rounds go onto its row as they finish, whether its panel is open or not, and when
  // this page is built again after a round ended elsewhere.
  useEffect(() => {
    if (rows.length === 0 || rows.some((r) => !r.rid)) return;
    const updates = new Map();
    for (const s of loops.sessions) {
      if (s.changed <= s.synced) continue;
      const at = rows.findIndex((r) => r.label === s.label && !r.culled);
      if (at < 0) continue;
      s.synced = s.changed;
      updates.set(at, recordOf(s));
    }
    if (updates.size) saveRefines(updates);
  });
  // "show" on a loop's notice brings this page up; the panel opens once its row is here.
  useEffect(() => {
    const s = loops.sessions.find((x) => x.wantsOpen);
    if (!s || refineRid || rows.length === 0 || rows.some((r) => !r.rid)) return;
    const row = rows.find((r) => r.label === s.label && !r.culled);
    if (row) setRefineRid(row.rid);
    else loops.update(s, { wantsOpen: false });
  });
  // An edit made by talking to the writer goes in as a rewrite does, so "keep old" brings the old one back.
  const useEdited = (index, text) =>
    setRows((rs) => rs.map((r, i) => (i !== index ? r
      : { ...r, prompt: text, regen: false, fresh: true, rewritten: true, old: { ...plain(r), tags: r.tags } })));
  const keepOld = (index) =>
    setRows((rs) => rs.map((r, i) => (i === index ? { ...r.old } : r)));
  const undoReplace = () => {
    const { rows: previous } = undo;
    setUndo(null);
    setRows(previous);
    // A replace changed the batch on the server; a style only changed this page's rows.
    // No picture is sent: undoing a replace does not change what the batch was made from.
    if (undo.sync) api.prompts.edit(previous.map(plain)).catch((e) => showBanner.error(e));
  };

  const yoursCount = rows.filter((r) => r.yours).length;
  // Added after what is there. A missing label takes the next "Variation N", as the writer's do.
  const addOwn = (items) =>
    setRows((rs) => {
      const first = Math.max(-1, ...rs.map((r) => r.index)) + 1;
      return [...rs, ...items.map(({ label, prompt }, k) => ({
        index: first + k, label: label || `Variation ${rs.length + k + 1}`, prompt, axes: [], tags: [], yours: true, fresh: true,
      }))];
    });
  const addPasted = (items, skipped) => {
    addOwn(items);
    setPasteOpen(false);
    showBanner.done(`added ${plural(items.length, "prompt")} of your own` + (skipped ? ` · ${skipped} already there` : ""));
  };
  // Your own prompt becomes the anchor, so the writer can make variations of it. The old
  // anchor and rules are kept for the same one-step undo "from an image" has.
  const variationsOf = (index) => {
    const row = rows[index];
    setDescribeUndo({ anchor, rules, reference, fromPrompt });
    setAnchor(row.prompt);
    setFromPrompt(`your prompt “${row.label}”`);
    setFromLibrary(row.from_library || null);
    setMode("add");
    showBanner("your prompt is now the anchor; say how many and press add");
    if (anchorRef.current) { anchorRef.current.scrollIntoView({ block: "center" }); anchorRef.current.focus(); }
  };

  const editRow = (index, prompt, extra) =>
    setRows((rs) => rs.map((r, i) => (i === index ? { ...r, prompt, ...extra } : r)));
  const tagRow = (index, change) =>
    setRows((rs) => rs.map((r, i) => (i === index ? { ...r, tags: change(tagsOf(r)) } : r)));
  const removeRow = (index) => setRows((rs) => rs.filter((_, i) => i !== index));
  // Culling and expand-to-edit are client-only; they ride on the row objects
  // and are stripped before a batch is sent back to the server.
  const toggle = (index, key) =>
    setRows((rs) => rs.map((r, i) => (i === index ? { ...r, [key]: !r[key] } : r)));
  const copyRow = (prompt) => {
    copyText(prompt).then((ok) => ok && showBanner.done("prompt copied"));
  };

  // Only the kept prompts are committed; a culled one stays in the list until
  // then, so a review is reversible right up to apply/save.
  const kept = () => rows.filter((r) => !r.culled);
  latest.current = { rows, reference, busy: writing };
  const apply = () =>
    api.prompts
      .edit(kept().map(plain), reference)
      // The server keeps the order, so each row gets back the tags and the identity it had.
      .then((data) => {
        synced.current = JSON.stringify(data.prompts.map(plain));
        const sent = kept();
        setRows(data.prompts.map((row, i) => ({ ...row, tags: tagsOf(sent[i] || {}), rid: (sent[i] || {}).rid })));
        onChanged && onChanged();
      })
      .catch((e) => showBanner.error(e));

  // Render from the list: one row, or all that are behind their renders.
  const rr = useRowRender({ rows, apply, onChanged });

  // The list is committed before the panel opens, so the slot it renders under is the one the page
  // shows; nothing moves while a round runs.
  const openRefine = (index) => {
    const rid = rows[index].rid;
    apply().then(() => setRefineRid(rid));
  };
  const refineAt = refineRid ? rows.findIndex((r) => r.rid === refineRid) : -1;
  // Each row's loop, if one was started since the page loaded.
  const refining = rows.map((r, i) => (r.culled ? null : loops.find(r.label, rr.states[i].slot)));
  // "use it" on a row: the proposal goes in as the panel's "use" does, with the loop's history.
  const useLoopProposal = (index, text) => {
    const s = refining[index];
    useRefined(index, text, recordOf(s));
    s.synced = s.changed;
    loops.update(s, { unseen: false });
  };

  const saveToLibrary = (chosen) =>
    api.promptLibrary
      .add(chosen.map((row) => ({ label: row.label, prompt: row.prompt, lyrics: row.lyrics || undefined, tags: tagsOf(row),
        parent_id: row.from_library || null })))
      .then((r) => {
        const n = r.added.length;
        showBanner.done(
          `saved ${plural(n, "prompt")} to the library` +
            (r.already ? ` · ${r.already} already there` : "")
        );
        return loadSaved();
      })
      .catch((e) => showBanner.error(e));

  // Rows are keyed by their index, and removing one leaves a gap, so a new one
  // takes the next number above the highest rather than the row count.
  const insertSaved = (entry) =>
    setRows((rs) => [
      ...rs,
      { index: Math.max(-1, ...rs.map((r) => r.index)) + 1, label: entry.label || "From the library",
        prompt: entry.prompt, lyrics: entry.lyrics, axes: [], tags: entry.tags || [], from_library: entry.id, fresh: true },
    ]);
  const editing = rows.map((r, i) => (r.editing ? i : -1)).filter((i) => i >= 0);
  const replaceSaved = (entry) => editing.length === 1 && editRow(editing[0], entry.prompt, entry.lyrics ? { lyrics: entry.lyrics } : {});
  const untagSaved = (entry, tag) =>
    api.promptLibrary.tag(entry.id, { remove_tags: [tag] }).then(loadSaved).catch((e) => showBanner.error(e));
  // Tags offered when typing one: those in the library and those on this batch.
  const knownTags = [...new Set([...saved.tags, ...rows.flatMap(tagsOf)])];
  const saveStyle = (name) =>
    api.promptLibrary
      .saveStyle(name, rules)
      .then((r) => {
        showBanner(r.replaced ? `replaced the style “${r.style.name}”` : `saved the style “${r.style.name}”`);
        return loadStyles().then(() => true);
      })
      .catch((e) => { showBanner.error(e); return false; });
  const addToRules = (style) => {
    setRules((now) => (now.includes(style.line) ? now : now.trim() ? `${now.trimEnd()}\n${style.line}` : style.line));
    showBanner.done(`added “${style.name}” to the rules; the next prompts written follow it`);
  };
  // Every prompt not culled gets the style's line after it; one that already says it is left alone.
  const appendToAll = (style) => {
    const previous = rows;
    const next = rows.map((r) => (r.culled ? r : { ...r, prompt: withStyle(r.prompt, style.line) }));
    const changed = next.filter((r, i) => r.prompt !== previous[i].prompt).length;
    if (changed === 0) {
      showBanner(`every prompt already says “${style.line}”`);
      return;
    }
    setRows(next);
    setUndo({ rows: previous, sync: false, message: `Added “${style.name}” to ${plural(changed, "prompt")}` });
  };
  const removeStyle = (style) =>
    api.promptLibrary.removeStyle(style.id).then(loadStyles).catch((e) => showBanner.error(e));
  const removeSaved = (entry) =>
    api.promptLibrary.remove(entry.id).then(loadSaved).catch((e) => showBanner.error(e));

  // Lines the model read off a picture: the subject lines go to the anchor, the
  // way-it-is-drawn lines to the rules. Adding keeps what was written; the previous
  // text is kept for one undo.
  const insertDescribed = ({ anchor: forAnchor, rules: forRules, replaceAnchor, source }) => {
    setDescribeUndo({ anchor, rules, reference, fromPrompt });
    if (forAnchor.length) {
      const head = replaceAnchor ? "" : anchor.trim().replace(/[\s,]+$/, "");
      setAnchor([head, forAnchor.join(", ")].filter(Boolean).join(", "));
    }
    if (forRules.length) setRules([rules.trim(), ...forRules].filter(Boolean).join("\n"));
    if (source.image) { setReference(source.image); setReferenceGone(false); }
    setFromPrompt(null);
    showBanner.done(`inserted ${forAnchor.length + forRules.length} lines from ${source.name}`);
  };
  const undoDescribe = () => {
    setAnchor(describeUndo.anchor);
    setRules(describeUndo.rules);
    setReference(describeUndo.reference);
    setFromPrompt(describeUndo.fromPrompt);
    setDescribeUndo(null);
  };

  const save = () =>
    apply()
      .then(() => api.prompts.save())
      .then((r) => { showBanner.done(`saved to ${r.output}`); onContinue && onContinue(); })
      .catch((e) => showBanner.error(e));

  // Edits are applied first so the file is what the page shows, not the last save.
  const exportFile = () =>
    apply()
      .then(() => api.prompts.exportFile())
      .then((blob) => { saveBlob(blob, "prompts.json"); showBanner.done("exported prompts.json"); })
      .catch((e) => showBanner.error(e));

  return html`
    <div class="stage prompts-stage">
      <div class="stage-head">
        <span class="stage-title">write variation prompts</span>
        <${KindChip} preset=${shape.preset} />
        <span class="grow"></span>
        <button type="button" class=${"btn tonal small" + (libraryOpen ? " on" : "")} aria-expanded=${libraryOpen}
          onClick=${() => setLibraryOpen(!libraryOpen)}><${IconBookmark} size="sm" /> prompt library
          <span class="pcount">${saved.total + styles.length}</span></button>
      </div>
      <div class="stage-body">
        ${shape.fromPictures && !kindNoteShut && rows.some((r) => !r.culled) && !rows.some((r) => r.source) && html`<div class="kind-note" role="status">
          <${IconImage} size="lg" />
          <span>These ${kept().length} prompts were written for pictures. <b>${shape.preset.name.replace(/\.json$/, "")}</b> makes a clip from a picture${
            picturesOf(rows, images).length ? `, and ${picturesOf(rows, images).length} of their renders are here to start from` : ""}.</span>
          <span class="grow"></span>
          <button type="button" class="btn filled small" disabled=${writing}
            onClick=${() => { setWordsOpen(false); setClipPics(picturesOf(rows, images)); setPicking("clips"); }}>turn them into clip prompts</button>
          <button type="button" class="btn tonal small" onClick=${() => setKindNoteShut(true)}>keep them as they are</button>
        </div>`}
        ${shape.fromPictures && html`<${ClipPanel} images=${images} chosen=${clipPics} note=${motion} onNote=${setMotion}
          bases=${bases} onBase=${(id, text) => setBases((now) => {
            const next = { ...now };
            if (text == null) delete next[id]; else next[id] = text;
            return next;
          })}
          disabled=${writing} onChoose=${() => { loadImages(); setPicking("clips"); }}
          kept=${keep.kept} onFiles=${addClipFiles}
          onRemove=${(id) => setClipPics((now) => now.filter((x) => x !== id))} />
          <button type="button" class="btn text small words-fold" aria-expanded=${wordsOpen}
            onClick=${() => setWordsOpen(!wordsOpen)}>${wordsOpen ? "back to pictures" : "or start from words (anchor prompt, from an image)"}</button>`}
        ${(!shape.fromPictures || wordsOpen) && html`<label class="field"><span>${
          music && song === "lyrics" ? "your lyrics (and a line on the style, if you like)"
          : music ? "the song: what it is for, its mood, its voice"
          : shape.kind === "video" && !shape.needsPicture ? "anchor: the subject and what happens (no picture to start from)" : "anchor prompt (or a rough idea)"}</span>
          <textarea ref=${anchorRef} value=${anchor} onInput=${(e) => setAnchor(e.target.value)}
            placeholder=${music ? "a calm temple theme for a fox spirit platformer, female alto, koto and soft strings"
              : "A 2D pixel art sprite of a deer, side view, flat white background"}></textarea></label>`}
        ${music && html`<div class="knob song-mode">
          <span class="knob-label">what the writer is given</span>
          <${Segmented} label="what the writer is given" value=${song} onChange=${setSong}
            options=${SONG_MODES.map(([value, label, title]) => ({ value, label, title }))} />
        </div>`}
        ${(!shape.fromPictures || wordsOpen) && html`<div class="describe-row">
          <button type="button" class="btn tonal small" onClick=${() => setDescribeOpen("new")}>
            <${IconImage} size="sm" /> from an image</button>
          ${(fromPrompt || reference) && html`<span class="made-from">
            ${fromPrompt
              ? html`<span class="hint">made from <b>${fromPrompt}</b></span>`
              : html`${!referenceGone && html`<${Thumb} src=${api.prompts.referenceUrl(reference.file, 64)} lazy=${false}
                  onError=${() => setReferenceGone(true)} />`}
                <span class="hint">made from <b>${reference.name}</b>${reference.origin ? ` · ${reference.origin}` : ""}</span>
                ${referenceGone
                  ? html`<span class="hint">image no longer stored</span>`
                  : html`<button type="button" class="btn tonal small" onClick=${() => setDescribeOpen("again")}>ask again</button>`}`}
            ${describeUndo && html`<button type="button" class="btn text small" onClick=${undoDescribe}>undo insert</button>`}
          </span>`}
        </div>`}
        <label class="field"><span>rules for the writer (optional)</span>
          <textarea value=${rules} onInput=${(e) => setRules(e.target.value)}
            placeholder="keep each prompt under 40 words, no background description, no wings"></textarea>
          <span class="hint">length, style, things to leave out; applied to every variation</span></label>
        <div class="fields">
          <${Select} label="target model" value=${target}
            title=${!targetPinned && TARGET_FOR_KIND[shape.kind] === target ? "from the pipeline: " + shape.kind + " is written for " + target : ""}
            options=${TARGET_MODELS}
            onChange=${(e) => { setTarget(e.currentTarget.value); setTargetPinned(true); }} />
          <${TextField} label="axes (optional, comma-separated)" value=${axes}
            placeholder="element, rarity tier"
            onInput=${(e) => setAxes(e.currentTarget.value)} />
        </div>
        <div class=${"genbar" + (fromPictures ? " clips" : "")}>
          ${rows.length > 0 && html`<${Segmented} className="genmodes" label="what generate does" value=${effective} onChange=${setMode}
            options=${MODES.filter(([id]) => !(fromPictures && id === "refill")).map(([id, text, Ico]) => ({
              value: id,
              disabled: id === "refill" && !culledCount,
              title: id === "refill" && !culledCount ? "cull a prompt first" : "",
              label: html`<${Ico} size="md" />${text}${id === "refill" && html`<span class="pcount">${culledCount}</span>`}`,
            }))} />`}
          ${fromPictures
            ? html`<span class="clip-count">one prompt per picture · <b>${plural(clipPics.length, "picture")}</b></span>`
            : html`<${NumberField} label=${effective === "add" ? "how many more" : "how many"} min="1"
              value=${toWrite} disabled=${effective === "refill"}
              onInput=${(e) => setCount(e.currentTarget.value)} />`}
          <span class="grow"></span>
          ${fromPictures
            ? html`<button class=${"btn filled" + (effective === "replace" && rows.length ? " danger" : "")}
                disabled=${writing || clipPics.length === 0} onClick=${() => writeClips(clipPics)}>
                ${writing ? "writing…" : effective === "replace" && rows.length
                  ? `replace all ${rows.length} with ${clipPics.length} clip prompts`
                  : `write ${plural(clipPics.length, "clip prompt")}`}</button>`
            : html`<button class=${"btn filled" + (effective === "replace" && rows.length ? " danger" : "")}
            disabled=${writing || !anchor.trim() || !toWrite} onClick=${generate}>
            ${writing ? "writing…" : effective === "add" ? `add ${toWrite} ${unitWord}`
              : effective === "refill" ? `refill ${toWrite} culled`
              : rows.length ? `replace all ${rows.length}` : "generate"}</button>`}
          ${fromPictures && html`<p class="hint genhelp">${clipPics.length === 0
            ? "Choose the renders to start from; each becomes one clip prompt, and generate starts each clip from its picture."
            : effective === "replace" && rows.length
            ? `Throws away all ${rows.length} and writes ${clipPics.length} clip prompts. You can undo it afterwards.`
            : `Adds ${clipPics.length} after the ${rows.length} you have. Each keeps its picture, so generate starts each clip from it.`}</p>`}
          ${!fromPictures && rows.length > 0 && html`<p class="hint genhelp">${
            effective === "add"
              ? `Writes ${toWrite} new after the ${rows.length} you have. Yours stay, and the writer sees them so it does not repeat one.`
              : effective === "refill"
              ? `Rewrites only the ${culledCount} culled. The ${rows.length - culledCount} you kept stay, and the writer sees them all, culled ones too.`
              : `Throws away all ${rows.length}, ${yoursCount ? `including your ${yoursCount} own,` : "kept ones too,"} and writes a fresh batch. ${
                yoursCount ? "Use add to batch to keep them. " : ""}You can undo it afterwards.`}</p>`}
        </div>
        ${rows.length === 0 && !composerOpen && html`<div class="own-start">
          <div class="own-or"><span>or skip the writer</span></div>
          <div class="actions">
            <button type="button" class="btn tonal" onClick=${() => setComposerOpen(true)}><${IconPlus} size="md" /> write a prompt myself</button>
            <button type="button" class="btn tonal" onClick=${() => setPasteOpen(true)}>paste a list of prompts</button>
            <span class="hint">Your prompts go straight into the batch, no model needed.</span>
          </div>
        </div>`}
      </div>

      ${!job && incomplete &&
      html`<div class="stage-body">
        <${PromptsOutcome} incomplete=${incomplete} received=${rows.length} wanted=${incomplete.wanted}
          onKeep=${() => setIncomplete(null)} onRetry=${generate} />
      </div>`}

      ${(rows.length > 0 || composerOpen) &&
      html`<div class="stage-head section">
          <span class="stage-title">prompts</span>
          <span class="pcount">${rows.length}</span>
          ${yoursCount > 0 && html`<span class="pcount you">${yoursCount} yours</span>`}
          ${kept().length < rows.length &&
          html`<span class="pcount keep">${kept().length} keep</span>`}
          <span class="grow"></span>
          <div class="actions">
            <button class="btn tonal" onClick=${() => setComposerOpen(true)}><${IconPlus} size="md" /> add my own</button>
            ${tabs && html`<${CopyToTab} tabs=${tabs} workflows=${workflows} prompts=${kept()} onDone=${onTabsChanged} />`}
            <button class="btn tonal" disabled=${kept().length === 0}
              title="keep these prompts for other projects" onClick=${() => saveToLibrary(kept())}>
              save ${kept().length < rows.length ? "kept " : ""}to library</button>
            <button class="btn tonal" disabled=${rows.length === 0} onClick=${apply}>apply edits</button>
            <button class="btn filled" disabled=${rows.length === 0} onClick=${save}>save prompts</button>
            <button class="btn tonal" disabled=${rows.length === 0}
              title="download prompts.json, for forge-prompts and comfy-batch" onClick=${exportFile}>download</button>
          </div>
        </div>
        <div class="stage-body">
          <${StaleNote} rr=${rr} />
          <div class="plist">
            ${rows.map(
              (row, i) => html`<div
                class=${"prow" + (row.editing ? " editing" : "") + (row.culled ? " culled" : "")
                  + (row.fresh ? " fresh" : "") + (row.rewriting ? " rewriting" : "")}
                key=${row.index}>
                <div class="pidx">${pad(i + 1)}</div>
                <div class="pbody">
                  <div class="phead"><span class="plabel">${row.label}</span>
                    ${row.yours && html`<span class="yourtag">yours</span>`}
                    ${row.from_library && html`<span class="yourtag" title="from the prompt library; variations written from it are filed under it">from library</span>`}
                    ${(row.yours || row.from_library) && html`<button class="btn text small" disabled=${writing}
                      onClick=${() => variationsOf(i)}>write variations of this one</button>`}
                    ${!(refining[i] && (isBusy(refining[i]) || refining[i].unseen)) && row.refine && row.refine.rounds.length > 0 && html`<button class="btn text small"
                      title="open the refine panel for this prompt" onClick=${() => openRefine(i)}>refined · ${plural(row.refine.rounds.length, "round")}</button>`}
                    ${row.rewriting && html`<span class="hint">rewriting…</span>`}
                    ${row.fresh && !row.rewriting && html`<span class="newtag">${row.rewritten ? "rewritten" : "new"}</span>`}
                    ${row.rewritten && row.old && html`<button class="btn text small"
                      onClick=${() => keepOld(i)}>keep old</button>`}</div>
                  <div class=${"ptext" + (music || row.lyrics ? " song-caption" : "")}
                    onClick=${() => !row.culled && toggle(i, "editing")}>${row.prompt}</div>
                  ${(music || row.lyrics) && !row.editing && html`<${SongLine} lyrics=${row.lyrics} />`}
                  ${row.source && !row.editing && html`<${RowSource} source=${row.source} rows=${rows}
                    used=${shape.needsPicture} pipelineName=${shape.preset && shape.preset.name.replace(/\.json$/, "")}
                    disabled=${writing} onChange=${() => { loadImages(); setPicking(i); }} />`}
                  ${!row.editing && tagsOf(row).length > 0 && html`<div class="tag-row">
                    ${tagsOf(row).map((tag) => html`<span class="tag-chip" key=${tag}>${tag}</span>`)}</div>`}
                  ${refining[i] && !row.editing && html`<${RefineOnRow} s=${refining[i]} job=${loops.jobOf(refining[i])}
                    onOpen=${() => openRefine(i)} onStop=${() => loops.stop(refining[i])}
                    onDismiss=${() => loops.update(refining[i], { unseen: false })}
                    onResume=${() => loops.resume(refining[i])} onDiscard=${() => loops.discard(refining[i])}
                    onUse=${(text) => useLoopProposal(i, text)} />`}
                  ${!row.editing && html`<${RowTakes} rr=${rr} at=${i} onOpen=${onGallery} />`}
                  <div class="peditor">
                    ${music || row.lyrics
                      ? html`<${SongEditor} caption=${row.prompt} lyrics=${row.lyrics}
                          onCaption=${(text) => editRow(i, text)} onLyrics=${(lyrics) => editRow(i, row.prompt, { lyrics })} />`
                      : html`<textarea value=${row.prompt} onInput=${(e) => editRow(i, e.target.value)}></textarea>`}
                    <${TagEditor} tags=${tagsOf(row)} suggestions=${knownTags}
                      onAdd=${(tag) => tagRow(i, (tags) => [...tags, tag])}
                      onRemove=${(tag) => tagRow(i, (tags) => tags.filter((t) => t !== tag))} />
                    <div class="peditor-foot">
                      <span class="mono">${row.prompt.length} chars</span>
                      <span class="grow"></span>
                      <button class="btn tonal small" onClick=${() => toggle(i, "editing")}>done</button>
                    </div>
                  </div>
                  ${row.regen && html`<div class="regen">
                    <${Segmented} label="how to rewrite" value=${row.regenMode || "variation"}
                      options=${[["variation", "new variation"], ["edit", "edit this one"]]}
                      onChange=${(mode) => editRow(i, row.prompt, { regenMode: mode })} />
                    ${row.regenMode === "edit"
                      ? html`<${PromptChat} key=${row.rid} prompt=${row.prompt} target=${target} rules=${rules.trim()}
                          quick=${QUICK_NUDGES} onUse=${(text) => useEdited(i, text)}>
                          <button type="button" class="btn text small" onClick=${() => toggle(i, "regen")}>cancel</button>
                        <//>
                        <span class="hint">Keeps your wording and changes only what you ask. Keep asking until it is right, then use it.</span>`
                      : html`<${AskField} label="what should change? (optional)" value=${row.nudge || ""}
                      placeholder="no wings, a calmer pose" onInput=${(nudge) => editRow(i, row.prompt, { nudge })}
                      quick=${QUICK_NUDGES} onQuick=${(nudge) => editRow(i, row.prompt, { nudge })}>
                      <button type="button" class="btn text small" onClick=${() => toggle(i, "regen")}>cancel</button>
                      <button type="button" class="btn filled small" disabled=${writing}
                        onClick=${() => rewrite(i)}>rewrite this one</button>
                    <//>
                    <span class="hint">Only this prompt changes. The writer sees the others so the new one stays distinct.</span>`}
                  </div>`}
                  ${row.axes?.length
                    ? html`<div class="paxes">${row.axes.map((a) => html`<span class="chip">${a}</span>`)}</div>`
                    : ""}
                </div>
                <div class="rowacts">
                  <${RowRender} rr=${rr} at=${i} />
                  <button class="icon-btn" title="edit" onClick=${() => toggle(i, "editing")}>
                    <${IconPencil} size="md" /></button>
                  <button class="icon-btn" title="copy" onClick=${() => copyRow(row.prompt)}>
                    <${IconCopy} size="md" /></button>
                  <button class="icon-btn" title="save to the library" aria-label="save to the library"
                    onClick=${() => saveToLibrary([row])}><${IconBookmark} size="md" /></button>
                  <button class="icon-btn" title="rewrite this prompt" disabled=${writing}
                    onClick=${() => toggle(i, "regen")}><${IconRefresh} size="md" /></button>
                  ${!(music || row.lyrics) && html`<button class="icon-btn" title="refine this prompt: render it, see what came out, improve it"
                    aria-label="refine this prompt" disabled=${writing || !rr.ready || rr.states[i].slot == null}
                    onClick=${() => openRefine(i)}><${IconRefine} size="md" /></button>`}
                  <button class=${"keep" + (row.culled ? " off" : "")} title="keep / cull"
                    onClick=${() => toggle(i, "culled")}>
                    <${IconCheck} size="sm" /><span>${row.culled ? "culled" : "keep"}</span></button>
                  <button class="icon-btn" title="remove this prompt" aria-label="remove this prompt" onClick=${() => removeRow(i)}>
                    <${IconTrash} size="md" /></button>
                </div>
              </div>`
            )}
            ${composerOpen && html`<${Composer} nextLabel=${`Variation ${rows.length + 1}`} onAdd=${(item) => addOwn([item])}
              onPaste=${() => setPasteOpen(true)} onClose=${() => setComposerOpen(false)} />`}
          </div>
        </div>`}

      ${job &&
      html`<div class="stage-body">
        <${PromptsJob} job=${job} count=${Number(count)} onStop=${cancel} />
      </div>`}

      ${pasteOpen && html`<${PasteDialog} rows=${rows} onAdd=${addPasted} onClose=${() => setPasteOpen(false)} />`}

      ${libraryOpen && html`<${PromptLibrary} count=${saved.total} revision=${revision} styles=${styles} rules=${rules}
        hasPrompts=${rows.some((r) => !r.culled)} replaceable=${editing.length === 1}
        onSaveStyle=${saveStyle} onAddToRules=${addToRules} onAppendToAll=${appendToAll} onRemoveStyle=${removeStyle}
        onInsert=${insertSaved} onReplace=${replaceSaved} onRemove=${removeSaved} onUntag=${untagSaved}
        onClose=${() => setLibraryOpen(false)} />`}

      ${refineAt >= 0 && html`<${RefinePanel} key=${refineRid} row=${rows[refineAt]} slot=${rr.states[refineAt].slot}
        rules=${rules} onUse=${(text, refine) => useRefined(refineAt, text, refine)}
        onSave=${(refine) => saveRefine(refineAt, refine)} onClose=${() => setRefineRid(null)} />`}

      ${picking === "clips" && html`<${SourcesPicker} images=${images} initial=${clipPics} keep=${keep} onError=${showError}
        onUse=${(ids) => { setClipPics(ids); setPicking(null); }} onClose=${() => setPicking(null)} />`}
      ${typeof picking === "number" && rows[picking] && html`<${ImagePicker} images=${images.filter(isPicture)}
        title=${"choose the picture prompt " + (picking + 1) + " starts from"}
        current=${rows[picking].source && rows[picking].source.render_id}
        onPick=${(id) => { changePicture(picking, id); setPicking(null); }}
        onLibrary=${(item) => keep.keepLibrary(item).then((pic) => { changePicture(picking, pic.id); setPicking(null); }).catch(showError)}
        onTake=${(file) => file && keep.keepFile(file).then((pic) => { changePicture(picking, pic.id); setPicking(null); }).catch(showError)}
        onClose=${() => setPicking(null)} />`}

      ${describeOpen && html`<${DescribeDialog} initial=${describeOpen === "again" ? reference : null}
        onInsert=${insertDescribed} onClose=${() => setDescribeOpen(null)} />`}

    </div>
  `;
}

// What a pipeline of each kind wants of a prompt copied to it, beside the tab's name.
const WANTS = { image: "", video: "needs a start picture each", audio: "needs lyrics" };

// "copy to tab ▾" (canvas 2026-10-24, D): this tab's kept prompts go after another tab's own,
// or start a new tab, which opens on its pipeline step. The prompts stay here too.
function CopyToTab({ tabs, workflows, prompts, onDone }) {
  const showBanner = useBanner();
  const names = tabNames(tabs.tabs, workflows);
  const others = tabs.tabs.filter((t) => t.id !== tabs.active);
  const n = prompts.length;
  const items = [
    ...others.map((t) => ({
      id: t.id, label: names[t.id].name, desc: WANTS[names[t.id].kind] || plural(t.prompts, "prompt"),
      icon: names[t.id].kind && html`<span class=${"k-icon k-" + names[t.id].kind}><${PipelineIcon} type=${names[t.id].kind} size="sm" /></span>`,
    })),
    ...(others.length ? ["divider"] : []),
    { id: "new", label: "a new tab with these prompts…", desc: "choose its pipeline next" },
  ];
  const copy = (prompts) => prompts.map(({ prompt, label, axes, lyrics, source }) => ({ prompt, label, axes, lyrics, source }));
  const pick = (id) => {
    if (id === "new") {
      api.generate.newTab("blank", { prompts: copy(prompts) }).then((d) => onDone(d, "pipeline")).catch((e) => showBanner.error(e));
      return;
    }
    api.generate.copyPrompts(id, copy(prompts))
      .then((d) => { onDone(d); showBanner.done(`copied ${plural(n, "prompt")} to ${names[id].name}`); })
      .catch((e) => showBanner.error(e));
  };
  return html`<${MenuButton} title=${`copy ${n < 1 ? "the" : "these " + n} prompts to another tab`} disabled=${n === 0}
    label=${html`copy to tab <${IconChevronDown} size="sm" />`} items=${items} onPick=${pick} />`;
}
