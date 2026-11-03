"use strict";

// Prompts stage: an anchor and a count -> a batch of variation prompts written
// by the LLM, which the user then edits and culls; the list is saved as it is edited.
// The list is the page (prompts canvas 2026-10-31, P1B2): the writer is one line over it, its
// rules and axes folded under it, and the batch a table with a select column, a bulk bar, rows
// edited in place and the keys of the `prompts` scope.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { t, tn, w } from "../lib/i18n.js";
import { defineKeys, useKeymap } from "../lib/keymap.js";
import { useJob, useProgress } from "../state/progress.js";
import { PromptsJob, PromptsOutcome } from "../shared/jobpanel.js";
import { useBanner } from "../ui/banner.js";
import { takeOfferedPrompt } from "../state/prompt_offer.js";
import { Check, Segmented } from "../ui/toggles.js";
import { SelectBox } from "../ui/select.js";
import { NumberField, TextArea, TextField } from "../ui/fields.js";
import { MenuButton, SplitButton } from "../ui/menus.js";
import { FoldSection, useFolds } from "../ui/fold_section.js";
import { KeyHints } from "../ui/key_hints.js";
import { EmptyState, NoMatch } from "../ui/empty.js";
import { TARGET_MODELS } from "../lib/target_models.js";
import { IconBookmark, IconImage, IconMore, IconPlus, IconText } from "../ui/icons.js";
import { StaleNote, useRowRender } from "../shared/row_render.js";
import { RemoveDialog } from "../shared/remove_dialog.js";
import { DescribeDialog } from "./describe_dialog.js";
import { OwnPromptsDialog } from "./own_prompts.js";
import { RefinePanel } from "./refine_panel.js";
import { recordOf, useRefineLoops } from "../state/refine.js";
import { PromptLibrary, withStyle } from "./prompt_library.js";
import { ClipPanel, KindChip, TARGET_FOR_KIND, picturesOf, usePipelineShape } from "./clip_sources.js";
import { SourcesPicker } from "../shared/sourcespicker.js";
import { isKeptId, useKeptSources } from "../shared/kept_sources.js";
import { ImagePicker } from "../shared/imagepicker.js";
import { isPicture } from "../shared/pipeline_kind.js";
import { copyText, saveBlob } from "../lib/download.js";
import * as api from "../lib/api.js";
import { usePref } from "../lib/prefs.js";
import { Thumb } from "../shared/thumb.js";
import { plural } from "../lib/format.js";
import { SONG_MODES } from "./prompt_song.js";
import { CopyToTab } from "./prompt_copy.js";
import { BatchRow, tagsOf } from "./batch_row.js";
import { toggled } from "../lib/collections.js";
import { RemoveSelected, SelectionBar } from "../shared/selection_bar.js";

// The step's keys (settings › keys, `prompts`): a cursor over the table's rows, and what it does
// to the row it is on. Escape clears the selection first, then the cursor.
defineKeys("prompts", {
  move: { keys: ["arrowup", "arrowdown"], label: w("move"), fixed: true },
  select: { keys: ["x"], label: w("select") },
  edit: { keys: ["enter"], label: w("edit the row in place"), fixed: true },
  render: { keys: ["r"], label: w("render") },
  remove: { keys: ["d"], label: w("delete") },
  clear: { keys: ["escape"], label: w("clear the selection"), fixed: true },
});

// What generate does once a batch exists. "replace" is the only one that throws
// work away, so it alone leaves an undo behind.
const UNDO_MS = 30000;
// How long the list rests after a change before it is saved.
const SAVE_MS = 600;
let rewriteSeq = 0;
let rowSeq = 0;

// The page's fields for a prompt, without the editing and culling it adds. Tags are
// left out too: they belong to the prompt library, not to the saved batch.
// `yours` marks a prompt written by hand, and is saved with it. `refine` is what its refine panel
// kept (settings and rounds), which travels with the prompt. `source` is the render a clip prompt starts from.
// `lyrics` are what a song's caption is sung with (prompt_song.js).
const plain = ({ label, prompt, lyrics, axes, yours, refine, source, from_library }) =>
  ({ label, prompt, lyrics: lyrics || undefined, axes, yours, refine, source, from_library });
const folded = (text) => (text || "").toLowerCase().replace(/\s+/g, " ").trim();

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
  // Writing prompts by hand: the "+ my own" dialog (own_prompts.js).
  const [ownOpen, setOwnOpen] = useState(false);
  // The table: the rows selected and the keyboard's row (by `rid`), and the filter typed over it.
  const [selected, setSelected] = useState(() => new Set());
  const [cursorRid, setCursorRid] = useState(null);
  const [filter, setFilter] = useState("");
  const [removing, setRemoving] = useState(null);
  // The texts of the renders kept in assets, folded, so a row whose render was kept says so.
  const [keptTexts, setKeptTexts] = useState(() => new Set());
  const folds = useFolds("prompts.folds");
  // The row being refined (see refine_panel.js), by its `rid`: its place in the list moves when
  // a culled row is dropped or a row is removed, and the panel must stay on the same prompt.
  const [refineRid, setRefineRid] = useState(null);
  // The refine loops, which carry on with their panel shut and outlive this page (state/refine.js).
  const loops = useRefineLoops();
  const anchorRef = useRef(null);
  const writing = busy || !!job;
  // The chosen pipeline decides how prompts are started: words for pictures, pictures for clips.
  const shape = usePipelineShape(pipeline);
  const [targetPinned, setTargetPinned] = useState(false);
  // Counts the saved default arriving, so the kind is applied again after it (the kind wins).
  const [defaultsLoaded, setDefaultsLoaded] = useState(0);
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

  // What the server holds, as the page last sent or read it. The list is saved as it is edited:
  // a moment after a change the kept rows go to the server, which keeps them in the tab's
  // prompts.json; leaving sends what is still unsent, so nothing typed is lost.
  const synced = useRef(null);
  const latest = useRef({ rows: [], reference: null, busy: false });
  const project = useRef(api.projects.opened());
  // The kept rows and the picture they were made from, as one string to compare.
  const snapshot = (list, picture) => JSON.stringify([list.filter((r) => !r.culled).map(plain), picture || null]);
  useEffect(() => () => {
    const { rows: now, reference: picture, busy: writingNow } = latest.current;
    // Left for another project: the server already writes to that one, so this list stays unsent.
    if (api.projects.opened() !== project.current) return;
    if (writingNow || synced.current === null || snapshot(now, picture) === synced.current) return;
    api.prompts.edit(now.filter((r) => !r.culled).map(plain), picture).catch((e) => showBanner.error(e)); // the page is gone; the toast is not
  }, []);

  useEffect(() => {
    api.prompts
      .read()
      .then((data) => {
        synced.current = snapshot(data.prompts, data.request?.image);
        // A prompt sent from the details view joins the list as one of the person's own.
        const offer = takeOfferedPrompt();
        const first = Math.max(-1, ...data.prompts.map((r) => r.index)) + 1;
        const held = offer
          ? [...data.prompts, { index: first, label: offer.label, prompt: offer.prompt, axes: [], tags: [], yours: true, fresh: true }]
          : data.prompts;
        // Rows the person added before the list arrived (the step opens with none) go after it,
        // numbered on from its last, and are then saved like any other change.
        setRows((early) => {
          const next = Math.max(-1, ...held.map((r) => r.index)) + 1;
          return [...held, ...early.map((r, k) => ({ ...r, index: next + k }))];
        });
        if (offer) {
          showBanner.done("added the prompt from the details view; render it from its row");
        }
        if (data.defaults?.target_model) {
          setTarget(data.defaults.target_model);
          setDefaultsLoaded((n) => n + 1);
        }
        if (data.request?.anchor) setAnchor(data.request.anchor);
        if (data.request?.rules) setRules(data.request.rules);
        if (data.request?.song) setSong(data.request.song);
        if (data.request?.image) setReference(data.request.image);
      })
      .catch((e) => showBanner.error(e));
  }, []);

  // Saved as edited: a rest after the last change, while the writer is not writing.
  useEffect(() => {
    if (synced.current === null || writing || rows.some((r) => !r.rid)) return undefined;
    const now = snapshot(rows, reference);
    if (now === synced.current) return undefined;
    const timer = setTimeout(() => {
      synced.current = now;
      api.prompts.edit(rows.filter((r) => !r.culled).map(plain), reference)
        .then(() => onChanged && onChanged()).catch((e) => showBanner.error(e));
    }, SAVE_MS);
    return () => clearTimeout(timer);
  }, [rows, reference, writing]);

  // The target model follows the pipeline's kind until the person picks one themselves, also
  // when the saved default arrives after the kind is known.
  useEffect(() => {
    const wanted = TARGET_FOR_KIND[shape.kind];
    if (wanted && !targetPinned) setTarget(wanted);
  }, [shape.kind, targetPinned, defaultsLoaded]);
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
  const loadKept = () => api.assets.search("state:kept", { limit: 1000 })
    .then((d) => setKeptTexts(new Set((d.entries || []).map((e) => folded(e.prompt)).filter(Boolean))))
    .catch(() => {});
  useEffect(() => { loadSaved(); loadStyles(); loadKept(); }, []);

  // The undo is a toast with the button; it and the rows it keeps go after a while, the rows
  // being only worth keeping briefly.
  useEffect(() => {
    if (!undo) return undefined;
    const close = showBanner.done(undo.message, { ms: UNDO_MS, action: { label: "undo", onClick: undoReplace } });
    const timer = setTimeout(() => setUndo(null), UNDO_MS);
    return () => { clearTimeout(timer); close(); };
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
  const clips = shape.kind === "video";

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
  // The panel's history goes onto its row and to the server at once.
  const saveRefines = (updates) => {
    const next = rows.map((r, i) => (updates.has(i) ? { ...r, refine: updates.get(i) } : r));
    setRows(next);
    synced.current = snapshot(next, reference);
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
    setRows((rs) => rs.map((r, i) => (i === index ? { ...r.old, rid: r.rid } : r)));
  const undoReplace = () => {
    const { rows: previous } = undo;
    setUndo(null);
    setRows(previous);
  };

  const yoursCount = rows.filter((r) => r.yours).length;
  // Added after what is there. A missing label takes the next "Variation N", as the writer's do.
  const addOwn = (items, tags = []) =>
    setRows((rs) => {
      const first = Math.max(-1, ...rs.map((r) => r.index)) + 1;
      return [...rs, ...items.map(({ label, prompt, axes }, k) => ({
        index: first + k, label: label || `Variation ${rs.length + k + 1}`, prompt, axes: axes || [], tags: [...tags], yours: true, fresh: true,
      }))];
    });
  const addFromDialog = (items, { tags, save: alsoSave }) => {
    addOwn(items, tags);
    setOwnOpen(false);
    showBanner.done(tn(items.length, "added {n} prompt of your own", "added {n} prompts of your own"));
    if (alsoSave) saveToLibrary(items.map((item) => ({ ...item, tags })));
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
  // Culling and the open parts of a row are client-only; they ride on the row objects
  // and are stripped before a batch is sent back to the server.
  const toggle = (index, key) =>
    setRows((rs) => rs.map((r, i) => (i === index ? { ...r, [key]: !r[key] } : r)));
  // Editing in place: what the row was is kept, so Escape leaves it as it was.
  const startEdit = (index) => {
    setCursorRid(rows[index]?.rid || null);
    setRows((rs) => rs.map((r, i) => (i === index
      ? { ...r, editing: true, before: { label: r.label, prompt: r.prompt, lyrics: r.lyrics, tags: r.tags } }
      : r.editing ? { ...r, editing: false, before: undefined } : r)));
  };
  const leaveEdit = (index, keepIt) =>
    setRows((rs) => rs.map((r, i) => (i !== index ? r
      : keepIt || !r.before ? { ...r, editing: false, before: undefined }
      : { ...r, ...r.before, editing: false, before: undefined })));
  const copyRow = (prompt) => {
    copyText(prompt).then((ok) => ok && showBanner.done("prompt copied"));
  };

  // Only the kept prompts are committed; a culled one stays in the list until the
  // page drops it (a render, refine or download), so a review is reversible until then.
  const kept = () => rows.filter((r) => !r.culled);
  latest.current = { rows, reference, busy: writing };
  const apply = () =>
    api.prompts
      .edit(kept().map(plain), reference)
      // The server keeps the order, so each row gets back the tags and the identity it had.
      .then((data) => {
        synced.current = snapshot(data.prompts, reference);
        const sent = kept();
        setRows(data.prompts.map((row, i) => ({ ...row, tags: tagsOf(sent[i] || {}), rid: (sent[i] || {}).rid })));
        onChanged && onChanged();
      })
      .catch((e) => showBanner.error(e));

  // Render from the list: one row, or all that are behind their renders.
  const rr = useRowRender({ rows, apply, onChanged: () => { loadKept(); onChanged && onChanged(); } });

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
          `added ${plural(n, "prompt")} to saved prompts` +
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
      { index: Math.max(-1, ...rs.map((r) => r.index)) + 1, label: entry.label || "From saved prompts",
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
    // The rules fold opens to show the lines that went into it.
    if (forRules.length) { setRules([rules.trim(), ...forRules].filter(Boolean).join("\n")); folds.openFold("rules"); }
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

  // Edits are sent first so the file is what the page shows.
  const exportFile = () =>
    apply()
      .then(() => api.prompts.exportFile())
      .then((blob) => { saveBlob(blob, "prompts.json"); showBanner.done("exported prompts.json"); })
      .catch((e) => showBanner.error(e));

  // ---- the table: filter, selection, the keyboard's row ----

  const needle = folded(filter);
  const shown = rows.map((row, i) => i).filter((i) => !needle
    || folded(rows[i].prompt).includes(needle) || folded(rows[i].label).includes(needle));
  const chosenIdx = rows.map((r, i) => (selected.has(r.rid) ? i : -1)).filter((i) => i >= 0);
  const chosenRows = chosenIdx.map((i) => rows[i]);
  // A row gone (removed, replaced) leaves the selection.
  useEffect(() => {
    const live = new Set(rows.map((r) => r.rid));
    if ([...selected].some((rid) => !live.has(rid))) setSelected(new Set([...selected].filter((rid) => live.has(rid))));
    if (cursorRid && !live.has(cursorRid)) setCursorRid(null);
  }, [rows]);
  const select = (index, on) => setSelected((now) => toggled(now, rows[index].rid, on));
  const allShown = shown.length > 0 && shown.every((i) => selected.has(rows[i].rid));
  const selectShown = (on) => setSelected(on ? new Set([...selected, ...shown.map((i) => rows[i].rid)]) : new Set());
  const cursorAt = cursorRid ? rows.findIndex((r) => r.rid === cursorRid) : -1;
  const point = (index) => setCursorRid(rows[index]?.rid || null);
  const kRendered = rows.filter((r, i) => !r.culled && rr.states[i]?.state === "current").length;
  const keptRow = (row) => !row.culled && keptTexts.has(folded(row.prompt));
  const kKept = rows.filter(keptRow).length;

  useKeymap("prompts", {
    move: (e) => {
      if (!shown.length) return false;
      const at = shown.indexOf(cursorAt);
      const next = e.key === "ArrowUp" ? (at <= 0 ? 0 : at - 1) : at < 0 ? 0 : Math.min(shown.length - 1, at + 1);
      e.preventDefault();
      setCursorRid(rows[shown[next]].rid);
      const el = document.querySelectorAll(".ptable tbody.prow")[next];
      if (el) el.scrollIntoView({ block: "nearest" });
      return true;
    },
    select: () => (cursorAt < 0 ? false : (select(cursorAt, !selected.has(cursorRid)), true)),
    edit: (e) => {
      if (cursorAt < 0 || rows[cursorAt].culled || rows[cursorAt].editing) return false;
      e.preventDefault();
      startEdit(cursorAt);
      return true;
    },
    render: () => (cursorAt < 0 || !rr.isReady ? false : (rr.renderOne(cursorAt), true)),
    remove: () => {
      if (cursorAt < 0) return false;
      // The cursor moves on to the next row shown (or the one before, at the end).
      const at = shown.indexOf(cursorAt);
      const next = shown[at + 1] ?? shown[at - 1];
      setCursorRid(next === undefined ? null : rows[next].rid);
      removeRow(cursorAt);
      return true;
    },
    clear: () => {
      if (selected.size) { setSelected(new Set()); return true; }
      if (cursorRid) { setCursorRid(null); return true; }
      return false;
    },
  }, { active: !ownOpen && !removing && !libraryOpen && refineAt < 0 && !describeOpen && picking === null });

  // ---- the writer's line ----

  const writeLabel = writing ? t("writing…")
    : fromPictures
      ? effective === "replace" && rows.length ? t("replace all {n}", { n: rows.length })
        : tn(clipPics.length, "write {n} clip prompt", "write {n} clip prompts")
    : effective === "refill" ? t("refill {n} culled", { n: toWrite })
    : effective === "replace" ? (rows.length ? t("replace all {n}", { n: rows.length }) : t("write {n}", { n: toWrite }))
    : t("add {n}", { n: toWrite });
  const writeItems = [
    { id: "add", label: t("add"), on: effective === "add", disabled: rows.length === 0,
      desc: clips && fromPictures
        ? t("adds the clip prompts after the {n} you have", { n: rows.length })
        : t("writes {count} new after the {n} you have", { count: toWrite, n: rows.length }) },
    ...(fromPictures ? [] : [{ id: "refill", label: t("refill culled · {n}", { n: culledCount }), on: effective === "refill",
      disabled: !culledCount,
      desc: culledCount ? t("rewrites only the {n} culled; the rest stay", { n: culledCount }) : t("cull a prompt first") }]),
    { id: "replace", label: t("replace all"), on: effective === "replace" && rows.length > 0, danger: true, disabled: rows.length === 0,
      desc: yoursCount
        ? t("throws away all {n}, including your {yours} own, and writes a fresh batch; you can undo it", { n: rows.length, yours: yoursCount })
        : t("throws away all {n} and writes a fresh batch; you can undo it", { n: rows.length }) },
  ];
  const ideaLabel = music && song === "lyrics" ? t("your lyrics (and a line on the style, if you like)")
    : music ? t("the song: what it is for, its mood, its voice")
    : shape.kind === "video" && !shape.needsPicture ? t("the subject and what happens (no picture to start from)")
    : t("write about");
  const axesList = axes.split(",").map((a) => a.trim()).filter(Boolean);
  const foldSummary = [
    rules.trim() && t("rules: {rules}", { rules: rules.trim().split("\n")[0] }),
    axesList.length && t("axes: {axes}", { axes: axesList.join(", ") }),
  ].filter(Boolean).join(" · ") || t("none");
  const madeFrom = (fromPrompt || reference) && html`<div class="writer-from">
    ${fromPrompt
      ? html`<span class="hint">made from <b>${fromPrompt}</b></span>`
      : html`${!referenceGone && html`<${Thumb} src=${api.prompts.referenceUrl(reference.file, 64)} lazy=${false}
          onError=${() => setReferenceGone(true)} />`}
        <span class="hint">made from <b>${reference.name}</b>${reference.origin ? ` · ${reference.origin}` : ""}</span>
        ${referenceGone
          ? html`<span class="hint">image no longer stored</span>`
          : html`<button type="button" class="btn text small" onClick=${() => setDescribeOpen("again")}>ask again</button>`}`}
    ${describeUndo && html`<button type="button" class="btn text small" onClick=${undoDescribe}>undo insert</button>`}
  </div>`;

  const moreItems = [
    { id: "save-all", label: kept().length < rows.length ? t("add kept to saved prompts") : t("add all to saved prompts"),
      disabled: kept().length === 0, icon: html`<${IconBookmark} size="sm" />` },
    { id: "download", label: t("download prompts.json"), desc: t("for forge-prompts and comfy-batch"), disabled: rows.length === 0 },
  ];
  const pickMore = (id) => (id === "save-all" ? saveToLibrary(kept()) : exportFile());

  const bulk = selected.size > 0 && html`<${SelectionBar} count=${selected.size} label=${t("selected prompts")}
      onClear=${() => setSelected(new Set())}>
    <span class="bulk-group">
      ${rr.isReady && html`<button type="button" class="btn tonal small" onClick=${() => rr.renderSome(chosenIdx)}>
        ${t("render ×{per}", { per: rr.per })}</button>`}
      <button type="button" class="btn tonal small" onClick=${() => saveToLibrary(chosenRows)}>
        <${IconBookmark} size="sm" /> ${t("add to saved prompts")}</button>
      ${tabs && html`<${CopyToTab} tabs=${tabs} workflows=${workflows} prompts=${chosenRows} onDone=${onTabsChanged} />`}
    </span>
    <${RemoveSelected} count=${selected.size} onClick=${() => setRemoving(chosenRows.map((r) => r.rid))} />
  <//>`;

  // What a row does, by name (batch_row.js).
  const rowActs = {
    variationsOf, openRefine, keepOld, toggle, editRow, tagRow, useEdited, rewrite, copyRow, saveToLibrary, removeRow, useLoopProposal,
    choosePicture: (i) => { loadImages(); setPicking(i); },
    select, startEdit, leaveEdit, point,
  };

  // What generate does with the writer's line: the main action, or the clip prompts'.
  const runWrite = () => (fromPictures ? writeClips(clipPics) : generate());
  const canWrite = !writing && (fromPictures ? clipPics.length > 0 : anchor.trim() && toWrite > 0);

  return html`
    <div class="stage prompts-stage">
      <div class="stage-head">
        <span class="stage-title">${t("write variation prompts")}</span>
        <${KindChip} preset=${shape.preset} />
      </div>
      <div class="stage-body writer-body">
        ${shape.fromPictures && !kindNoteShut && rows.some((r) => !r.culled) && !rows.some((r) => r.source) && html`<div class="kind-note" role="status">
          <${IconImage} size="lg" />
          <span>These ${kept().length} prompts were written for pictures. <b>${shape.preset.name.replace(/\.json$/, "")}</b> makes a clip from a picture${
            picturesOf(rows, images).length ? `, and ${picturesOf(rows, images).length} of their renders are here to start from` : ""}.</span>
          <span class="grow"></span>
          <button type="button" class="btn tonal small" disabled=${writing}
            onClick=${() => { setWordsOpen(false); setClipPics(picturesOf(rows, images)); setPicking("clips"); }}>turn them into clip prompts</button>
          <button type="button" class="btn text small" onClick=${() => setKindNoteShut(true)}>keep them as they are</button>
        </div>`}
        ${shape.fromPictures && html`<${ClipPanel} images=${images} chosen=${clipPics} note=${motion} onNote=${setMotion}
          bases=${bases} onBase=${(id, text) => setBases((now) => {
            const next = { ...now };
            if (text == null) delete next[id]; else next[id] = text;
            return next;
          })}
          disabled=${writing} onChoose=${() => { loadImages(); setPicking("clips"); }}
          kept=${keep.kept} onFiles=${addClipFiles}
          onRemove=${(id) => setClipPics((now) => now.filter((x) => x !== id))} />`}
        <section class="writer" aria-label=${t("write prompts")}>
          <div class="writer-line">
            ${fromPictures
              ? html`<div class="writer-idea clips"><span class="hint">${tn(clipPics.length, "one prompt per picture · {n} picture", "one prompt per picture · {n} pictures")}</span>
                  <span class="grow"></span>
                  <button type="button" class="btn text small" onClick=${() => setWordsOpen(true)}>${t("or start from words")}</button></div>`
              : html`<label class="writer-idea">
                  <span class="writer-cue">${ideaLabel}</span>
                  <${TextArea} bare inputRef=${anchorRef} rows="1" value=${anchor} label=${ideaLabel === t("write about") ? t("anchor prompt (or a rough idea)") : ideaLabel}
                    onInput=${(e) => setAnchor(e.currentTarget.value)}
                    placeholder=${music ? "a calm temple theme for a fox spirit platformer, female alto, koto and soft strings"
                      : t("a deer, side view, pixel art")} />
                  <button type="button" class="btn text small" onClick=${() => setDescribeOpen("new")}>
                    <${IconImage} size="sm" /> ${t("from an image")}</button>
                </label>`}
            <div class="writer-model"><${SelectBox} label=${t("target model")} value=${target} options=${TARGET_MODELS}
              onChange=${(e) => { setTarget(e.currentTarget.value); setTargetPinned(true); }} /></div>
            ${!fromPictures && html`<div class="writer-count"><${NumberField} label=${t("how many")} min="1"
              value=${toWrite} disabled=${effective === "refill"}
              onInput=${(e) => setCount(e.currentTarget.value)} /></div>`}
            <${SplitButton} filled danger=${effective === "replace" && rows.length > 0} label=${writeLabel}
              disabled=${!canWrite} onClick=${runWrite}
              menuLabel=${t("what generate does")} menuDisabled=${rows.length === 0 || writing}
              items=${writeItems} onPick=${setMode} />
          </div>
          ${shape.fromPictures && wordsOpen && html`<button type="button" class="btn text small words-fold"
            onClick=${() => setWordsOpen(false)}>${t("back to pictures")}</button>`}
          ${music && html`<div class="knob song-mode">
            <span class="knob-label">what the writer is given</span>
            <${Segmented} label="what the writer is given" value=${song} onChange=${setSong}
              options=${SONG_MODES.map(([value, label, title]) => ({ value, label, title }))} />
          </div>`}
          ${madeFrom}
          <${FoldSection} title=${t("rules and axes")} summary=${foldSummary} changed=${!!(rules.trim() || axesList.length)}
            ...${folds.fold("rules")}>
            <${TextArea} label="rules for the writer (optional)" value=${rules} onInput=${(e) => setRules(e.currentTarget.value)}
              placeholder="keep each prompt under 40 words, no background description, no wings"
              hint="length, style, things to leave out; applied to every variation" />
            <${TextField} label="axes (optional, comma-separated)" value=${axes}
              placeholder="element, rarity tier"
              onInput=${(e) => setAxes(e.currentTarget.value)} />
          <//>
        </section>
        ${job && html`<${PromptsJob} job=${job} count=${Number(count)} onStop=${cancel} />`}
        ${!job && incomplete && html`<${PromptsOutcome} incomplete=${incomplete} received=${rows.length} wanted=${incomplete.wanted}
          onKeep=${() => setIncomplete(null)} onRetry=${generate} />`}
      </div>

      <div class="stage-head section ptable-head" role="group" aria-label=${t("the prompts")}>
          <span class="stage-title">${t("prompts")}</span>
          <span class="pcount">${rows.length}</span>
          ${rows.length > 0 && html`<span class="hint">${t("{rendered} rendered · {kept} kept · saved as you edit", { rendered: kRendered, kept: kKept })}${
            yoursCount ? " · " + t("{n} yours", { n: yoursCount }) : ""}${culledCount ? " · " + t("{n} culled", { n: culledCount }) : ""}</span>`}
          <span class="grow"></span>
          ${rows.length > 0 && html`<${TextField} bare className="select text ptable-filter" ariaLabel=${t("filter the prompts")}
            placeholder=${t("filter")} value=${filter} onInput=${(e) => setFilter(e.currentTarget.value)} />`}
          <button type="button" class="btn tonal small" onClick=${() => setOwnOpen(true)}><${IconPlus} size="sm" /> ${t("my own")}</button>
          <button type="button" class=${"btn tonal small" + (libraryOpen ? " on" : "")} aria-expanded=${libraryOpen}
            onClick=${() => setLibraryOpen(!libraryOpen)}><${IconBookmark} size="sm" /> saved prompts
            <span class="pcount">${saved.total + styles.length}</span></button>
          <${MenuButton} label=${t("more for the prompts")} icon=${html`<${IconMore} size="md" />`} items=${moreItems} onPick=${pickMore} />
      </div>
      <div class="stage-body ptable-body">
        <${StaleNote} rr=${rr} primary=${false} />
        ${rows.length === 0
          ? html`<${EmptyState} inline icon=${IconText} title=${t("no prompts yet")}
              action=${html`<button type="button" class="btn tonal small" onClick=${() => setOwnOpen(true)}><${IconPlus} size="sm" /> ${t("write my own")}</button>`}>
              ${t("Write some with the line above, or add your own: no model needed.")}<//>`
          : shown.length === 0
          ? html`<${NoMatch} inline title=${t("no prompt matches “{filter}”", { filter })} clear=${t("clear the filter")}
              onClear=${() => setFilter("")} />`
          : html`<div class="plist"><table class="ptable" aria-label=${t("prompts")}>
              <thead><tr>
                <th class="pt-sel"><${Check} ariaLabel=${t("select every prompt shown")} checked=${allShown}
                  onChange=${(e) => selectShown(e.currentTarget.checked)} /></th>
                <th class="pidx" aria-label=${t("number")}></th>
                <th class="plabel">${t("label")}</th>
                <th>${t("prompt")}</th>
                <th class="pt-takes">${t("takes")}</th>
                <th class="pt-state">${t("state")}</th>
                <th class="rowacts" aria-label=${t("actions")}></th>
              </tr></thead>
              ${shown.map((i) => {
                const row = rows[i];
                return html`<${BatchRow} key=${row.rid || row.index} row=${row} i=${i} rows=${rows}
                  loop=${refining[i]} loops=${loops} rr=${rr} music=${music} shape=${shape} writing=${writing}
                  knownTags=${knownTags} target=${target} rules=${rules} onGallery=${onGallery} acts=${rowActs}
                  selected=${selected.has(row.rid)} cursor=${row.rid === cursorRid} kept=${keptRow(row)} />`;
              })}
            </table></div>`}
        ${rows.length > 0 && html`<${KeyHints} scope="prompts" dock=${bulk} />`}
      </div>

      ${ownOpen && html`<${OwnPromptsDialog} rows=${rows} knownTags=${knownTags} onAdd=${addFromDialog} onClose=${() => setOwnOpen(false)} />`}

      ${removing && html`<${RemoveDialog} what=${tn(removing.length, "{n} prompt", "{n} prompts")}
        action=${tn(removing.length, "remove {n} prompt", "remove {n} prompts")}
        stays=${t("Their renders stay in assets, and saved prompts are not touched.")}
        onConfirm=${() => { setRows((rs) => rs.filter((r) => !removing.includes(r.rid))); setSelected(new Set()); }}
        onClose=${() => setRemoving(null)} />`}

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
