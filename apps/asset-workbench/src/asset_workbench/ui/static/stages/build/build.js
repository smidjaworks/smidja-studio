"use strict";

// The build half's page: sprite-workbench's own pick, edit, sheet and compose
// pages (the sheet page packs the frames and makes the sheet's animations), mounted here rather than copied. Their code is served from its package
// under /build-ui/ (see web/routes/build_ui.py) and loaded the first time a
// build step is opened, so a session that only makes images never pays for it.
// They take a stage ({input, count, ...}), and call back when something is
// saved; this module supplies those from /build/state.json and keeps a bar of
// frame sets above them.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { useBanner } from "../../ui/banner.js";
import { useProgress } from "../../state/progress.js";
import { MenuButton, SelectBox, Switch } from "../../ui/components.js";
import * as api from "../../lib/api.js";
import { ImportSheet } from "./framesource.js";
import { LikenessBar, LikenessProvider, useLikeness } from "./likeness.js";
import { OpenIn } from "../../shared/open_in.js";
import { MirrorSheet } from "./mirror.js";
import { FrameEditSheet } from "./frame_edit.js";
import { NormaliseDialog } from "./normalise.js";
import { RemoveSheet } from "../../shared/removeset.js";
import { ComposeGallery } from "./compose_gallery.js";
import { Thumb, renderRef } from "../../shared/thumb.js";
import { useAction } from "../../ui/action.js";
import { usePref } from "../../lib/prefs.js";
import { useKeys } from "../../lib/keys.js";
import { useCommands } from "../../lib/commands.js";
import { AssignDialog } from "../../shared/assign_dialog.js";
import { ConfirmDialog } from "../../shared/confirm.js";
import { folderName, plural } from "../../lib/format.js";
import { EmptyState, Loading } from "../../ui/empty.js";
import { IconFilm } from "../../ui/icons.js";

// One frame of the pick grid, named by its position in the open set.
const PickOpenIn = ({ index }) => html`<${OpenIn} target=${{ kind: "pick", index }} />`;

// A piece of this app handed to a sprite-workbench stage. Its `.host-ui` box (display: contents)
// is an island the stage's scoped stylesheet does not reach (web/scopecss.py), so the stage's
// own `.badge`, `.hint` or `.btn.small` leaves this app's pieces as they look everywhere else.
const island = (Piece) => (props) => html`<div class="host-ui"><${Piece} ...${props} /></div>`;
const HostLikenessBar = island(LikenessBar);
const HostOpenIn = island(PickOpenIn);
const HostMenuButton = island(MenuButton);
const HostGallery = island(ComposeGallery);

const PAGES = {
  pick: ["/build-ui/stages/pick.js", "PickStage"],
  edit: ["/build-ui/stages/edit/index.js", "EditStage"],
  pack: ["/build-ui/stages/pack.js", "PackStage"],
  compose: ["/build-ui/stages/compose.js", "ComposeStage"],
};

// One import per page for the life of the session.
const loading = {};
function loadPage(name) {
  if (!loading[name]) {
    const [url, exported] = PAGES[name];
    loading[name] = import(url).then((module) => module[exported]);
    loading[name].catch(() => { delete loading[name]; });
  }
  return loading[name];
}

// The "replace without asking" switch rides on every write sprite-workbench's
// pages make, as a header its api.js reads (and the server turns into an
// overwrite). Off whenever no build page is on screen.
function sendOverwrite(on) {
  window.SPRITE_EXTRA_HEADERS = on ? { "X-Overwrite": "1" } : {};
}

// The refusal of a save that would overwrite, as a question: "<file> already
// exists" and where. The save is held until the person answers.
function ReplaceAsk({ message, onAnswer }) {
  const [what, ...rest] = message.split(";")[0].split(" already exists");
  const leaf = folderName(what);
  return html`<div class="replace-ask" role="alert">
    <div class="replace-ask-text">
      <b>${leaf} already exists</b>
      <span>${what === leaf ? "" : "in " + what.slice(0, what.length - leaf.length).replace(/[\\/]+$/, "") + ", "}from an earlier save. Replace it?</span>
    </div>
    <button class="btn tonal small" onClick=${() => onAnswer(false)}>keep the old one</button>
    <button class="btn filled small" autofocus onClick=${() => onAnswer(true)}>replace</button>
  </div>`;
}

// Kept renders the open set was not built from: a chip that opens what they are and
// adds them in one click. Nothing changes until that click.
function NewerRenders({ ids, set, onAdd, onChoose }) {
  const [shown, setShown] = useState(false);
  const { busy, run } = useAction();
  const wrapRef = useRef(null);
  const chipRef = useRef(null);
  // Closed by a click anywhere outside, or Escape, as every popover is (ui-components.md).
  useEffect(() => {
    if (!shown) return undefined;
    const away = (e) => { if (wrapRef.current && !wrapRef.current.contains(e.target)) setShown(false); };
    document.addEventListener("mousedown", away);
    return () => document.removeEventListener("mousedown", away);
  }, [shown]);
  useKeys((e, key) => {
    if (key !== "escape") return false;
    setShown(false);
    chipRef.current && chipRef.current.focus();
    return true;
  }, { active: shown, typing: "escape" });
  if (ids.length === 0) return null;
  const add = () => run(onAdd).then(() => setShown(false));
  return html`<span class="newer" ref=${wrapRef}>
    <button type="button" ref=${chipRef} class="newer-chip" aria-expanded=${shown} onClick=${() => setShown(!shown)}>
      +${plural(ids.length, "kept render")} not in the set ▾</button>
    ${shown && html`<div class="newer-pop" role="dialog" aria-label="kept renders not in the frame set">
      <span class="newer-label">kept, and not in ${set}</span>
      <div class="newer-thumbs">
        ${ids.slice(0, 8).map((id) => html`<${Thumb} key=${id} item=${renderRef(id)} w=${96} alt="a kept render" lazy=${false} />`)}
        ${ids.length > 8 && html`<span class="hint">+${ids.length - 8} more</span>`}
      </div>
      <div class="newer-actions">
        <button type="button" class="btn tonal small" onClick=${onChoose}>choose in the gallery</button>
        <button type="button" class="btn filled small" disabled=${busy} onClick=${add}>
          add ${ids.length} to ${set}</button>
      </div>
      <span class="hint">added at the end of the set; the set is not changed until you click.</span>
    </div>`}
  </span>`;
}

// Two buttons, two kinds of action: "+ import…" brings frames in from outside, "this set"
// acts on the open one (a copy, a flipped copy, removing it).
const IMPORTS = [
  { id: "folder", label: "from a folder of images", desc: "every image in it, in natural order" },
  { id: "video", label: "from a video", desc: "decoded into frames" },
  { id: "renders", label: "from your renders", desc: "choose kept renders in the gallery" },
];
// The library kind a step's save makes, which "add to catalog…" offers.
const SAVED = { pack: "sheet" };
// A folder of frames opened as it is was not made here: it can be mirrored, not copied or removed.
const THIS_SET = (set, external, step) => [
  ...(step === "edit" ? [{ id: "size", label: "character size…", desc: "the heights of the frames, and a new set at one height" }] : []),
  { id: "duplicate", label: "duplicate", desc: external ? "import the folder first" : `${set}-copy, the same frames`, disabled: external },
  { id: "mirror", label: "mirrored copy…", desc: "every frame flipped, as a set of its own" },
  { id: "qwen-edit", label: "edit with Qwen…", desc: "an instruction for one frame or all of them, as a new set" },
  ...(SAVED[step] ? [{ id: "assign", label: "add to catalog…", desc: `this set's saved ${SAVED[step]} as a character's anim type` }] : []),
  "divider",
  { id: "manage", label: "manage sets…", desc: "every set of this project: sizes, what uses them, remove" },
  { id: "remove", label: "remove set…", desc: external ? "a folder of yours; nothing here to delete" : "asks first, and says what goes with it", danger: true, disabled: external },
];

// "+ add footage…" at the foot of the set list: a row that opens the sources dialog, not a set.
const ADD_FOOTAGE = "+add-footage";

// The sets grouped by where they come from (canvas 2026-10-24, G2): the game's own, then each
// footage folder's. One group (no footage) needs no headings.
function setOptions(sets, game, onFootage) {
  const own = sets.filter((s) => !s.source);
  const footage = sets.filter((s) => s.source);
  const headed = footage.length > 0;
  const row = (s) => ({
    value: s.name, label: `${s.name} · ${s.count} frames`, detail: s.from ? `made from ${s.from}` : undefined,
    group: headed ? (s.source ? `${s.source} · footage` : game || "this game") : "",
  });
  return [
    ...own.map(row), ...footage.map(row),
    ...(onFootage ? [{ value: ADD_FOOTAGE, label: `+ add footage to ${game || "this game"}…`, action: true }] : []),
  ];
}

function SetBar({ step, state, game, replace, onReplace, onOpen, onNewSet, onAddNewer, newer, onImport, onThisSet, onFootage }) {
  const active = state.sets.find((s) => s.name === state.active);
  return html`<div class="setbar">
    <span class="setbar-label">frame set</span>
    <${SelectBox} className="setbar-select" label="frame set" value=${state.active || ""}
      options=${setOptions(state.sets, game, onFootage)}
      onChange=${(e) => (e.currentTarget.value === ADD_FOOTAGE ? onFootage() : onOpen(e.currentTarget.value))} />
    ${active && active.external && html`<span class="setbar-note">${active.source ? `footage from ${active.source}` : "a folder of frames, not built from renders"}</span>`}
    ${active && active.from && state.sets.some((s) => s.name === active.from) &&
      html`<button type="button" class="btn text small setbar-from" title=${`open ${active.from}, the set this one was made from; it was not changed`}
                   onClick=${() => onOpen(active.from)}>↩ from ${active.from}</button>`}
    <${NewerRenders} ids=${newer} set=${state.active} onAdd=${onAddNewer} onChoose=${onNewSet} />
    <span class="grow"></span>
    <${Switch} label="replace without asking"
      title="let every save overwrite what an earlier save wrote, without asking first"
      checked=${replace} onChange=${(e) => onReplace(e.currentTarget.checked)} />
    <${MenuButton} label="+ import…" title="frames from a folder, a video or your renders" items=${IMPORTS}
      onPick=${onImport} />
    <${MenuButton} label="this set ▾" title="copy, flip or remove the open set" items=${THIS_SET(state.active, !!(active && active.external), step)}
      disabled=${!state.active} onPick=${onThisSet} />
  </div>`;
}

export function BuildStage({ name, version, animationsAsk = 0, game, onSaved, onContinue, onNewSet, onStart, onManage, onFootage }) {
  const showBanner = useBanner();
  const [state, setState] = useState(null);
  // The loaded page and the step it is for: a page left over from the last step must not be
  // drawn on this step's stage (edit given pick's folder would ask the server for frames
  // that are not its own) while this step's code is still coming.
  const [loaded, setLoaded] = useState(null);
  const Page = loaded && loaded.name === name ? loaded.component : null;
  const [tick, setTick] = useState(0);
  const track = useProgress();
  const fresh = useRef(true);
  // Remembered like game export's replace (audit canvas 2026-10-23, 6A), not just for the session.
  const [replace, setReplace] = usePref("build.replace", false);
  // The import sheet, open on a source ("folder" or "video"), or null.
  const [importing, setImporting] = useState(null);
  // The mirrored-copy sheet, open or not.
  const [mirroring, setMirroring] = useState(false);
  // The edit-with-Qwen sheet, open or not.
  const [qwenEditing, setQwenEditing] = useState(false);
  // Raised to open the size dialog in edit from the set bar.
  const [sizeAsk, setSizeAsk] = useState(0);
  // The remove-set sheet: the set it is for, or null.
  const [removing, setRemoving] = useState(null);
  // A save the server refused because it would overwrite, waiting on the person.
  const [asking, setAsking] = useState(null);
  // A step the stage cannot undo, waiting on the person's yes (api.askFirst).
  const [confirming, setConfirming] = useState(null);
  // The likeness check on pick, kept here so the page being made again does not lose it.
  const like = useLikeness(state && state.active);

  useEffect(() => {
    let current = true;
    loadPage(name)
      .then((component) => { if (current) setLoaded({ name, component }); })
      .catch((e) => showBanner(e, true));
    return () => { current = false; };
  }, [name]);

  useEffect(() => {
    let current = true;
    // A set not seen yet is measured frame by frame on this call, so it is
    // watched; reloads after a save find it held and would only flash the strip.
    const watched = fresh.current;
    fresh.current = false;
    (watched
      ? track("measuring frames", (id) => api.build.state(id), { stage: "build" })
      : api.build.state())
      .then((data) => {
        if (!current) return;
        // A set was built before this page was opened (a restart forgets which
        // was open): open the newest rather than ask for what is obvious.
        if (data.active === null && data.sets.length > 0) {
          api.build.open(data.sets[0].name).then(() => { fresh.current = true; setTick((t) => t + 1); }).catch((e) => showBanner(e, true));
          return;
        }
        setState(data);
      })
      .catch((e) => { if (current) showBanner(e, true); });
    return () => { current = false; };
  }, [name, version, tick]);

  useEffect(() => {
    sendOverwrite(replace);
    return () => sendOverwrite(false);
  }, [replace]);

  // sprite-workbench's api.js asks this before giving up on a refused overwrite;
  // the save it holds is sent again, allowed to replace, if the answer is yes.
  useEffect(() => {
    window.SPRITE_ON_EXISTS = (message) =>
      new Promise((resolve) => setAsking({ message, resolve }));
    return () => { delete window.SPRITE_ON_EXISTS; };
  }, []);
  // ... and this before a step it cannot undo, such as removing an animation from the sheet.
  useEffect(() => {
    window.SPRITE_CONFIRM = (question) =>
      new Promise((resolve) => setConfirming({ ...question, resolve }));
    return () => { delete window.SPRITE_CONFIRM; };
  }, []);
  const confirmed = (yes) => {
    if (confirming) confirming.resolve(yes);
    setConfirming(null);
  };
  const answer = (yes) => {
    if (asking) asking.resolve(yes);
    setAsking(null);
  };

  // The kept renders the open set does not have; read again whenever the set changes.
  const [newer, setNewer] = useState([]);
  // The catalog character the open set belongs to and its standing height, for the pages that
  // compare frames with it. Read again when the set, or the catalog's heights, may have changed.
  const [standing, setStanding] = useState(null);
  useEffect(() => {
    let current = true;
    if (!state || !state.active) { setStanding(null); return undefined; }
    api.catalog.standing().then((s) => current && setStanding(s.character ? { name: s.character.name, height: s.height } : null))
      .catch(() => current && setStanding(null));
    return () => { current = false; };
  }, [state && state.active, tick]);
  // Frames added to the open set change what the page lists but not where it reads from,
  // so the page is made again.
  const [added, setAdded] = useState(0);
  useEffect(() => {
    let current = true;
    api.build.newer().then((d) => { if (current) setNewer(d.ids); }).catch(() => {});
    return () => { current = false; };
  }, [name, version, tick, state && state.active]);
  const addNewer = () =>
    api.build
      .make({ render_ids: newer, name: state.active, mode: "add" })
      .then((result) => {
        fresh.current = true;
        showBanner(`added ${newer.length} to ${result.name}: now ${result.frames.length} frames`);
        setAdded((n) => n + 1);
        setTick((t) => t + 1);
        if (onSaved) onSaved();
      })
      .catch((e) => showBanner(e, true));

  // Edit's "remove background", "resize" and "normalise": a new set made from the open one, opened in
  // its place; the open one stays as it was, the way back.
  const derive = (body) =>
    api.build.derive(body).then((built) => {
      fresh.current = true;
      const sized = built.resize
        ? ` at ${built.resize.to[0]}×${built.resize.to[1]}`
        : built.normalise
        ? ` at ${built.normalise.median} px tall (${built.normalise.scales.filter((s) => s != null).length} rescaled)`
        : "";
      const notes = built.notes && built.notes.length ? ` · ${built.notes.join("; ")}` : "";
      showBanner(`made ${built.name}${sized} from ${built.source.set}; ${built.source.set} is unchanged${notes}`);
      setTick((t) => t + 1);
      if (onSaved) onSaved();
      return built;
    });

  const importFrom = (door) => (door === "renders" ? onNewSet() : setImporting(door));

  // An unchanged copy, named after the set and the first free number.
  const duplicate = () => {
    const taken = new Set(state.sets.map((s) => s.name));
    let copy = `${state.active}-copy`;
    for (let n = 2; taken.has(copy); n++) copy = `${state.active}-copy-${n}`;
    api.build
      .duplicate({ name: copy })
      .then((built) => {
        fresh.current = true;
        showBanner(`made ${built.name}: a copy of ${built.source.set}; ${built.source.set} is unchanged`);
        setTick((t) => t + 1);
        if (onSaved) onSaved();
      })
      .catch((e) => showBanner(e, true));
  };
  const thisSet = (action) => {
    if (action === "duplicate") duplicate();
    else if (action === "mirror") setMirroring(true);
    else if (action === "qwen-edit") setQwenEditing(true);
    else if (action === "manage") onManage();
    else if (action === "remove") setRemoving(state.active);
    else if (action === "size") setSizeAsk((n) => n + 1);
    else if (action === "assign") assignSaved();
  };

  // The newest sheet or animation saved from the open set, offered to the catalog.
  const [assigning, setAssigning] = useState(null);
  const assignSaved = () =>
    api.library.list()
      .then((d) => {
        const kind = SAVED[name];
        const saved = d.entries.filter((e) => e.kind === kind && e.exists !== false && (e.provenance || {}).set === state.active)
          .sort((a, b) => String(b.created).localeCompare(String(a.created)))[0];
        if (saved) setAssigning(saved);
        else showBanner(`save the ${kind} first: nothing from ${state.active} is in the library yet`);
      })
      .catch((e) => showBanner(e, true));

  const open = (setName) =>
    api.build
      .open(setName)
      .then(() => { fresh.current = true; setTick((t) => t + 1); if (onSaved) onSaved(); })
      .catch((e) => showBanner(e, true));

  // The set bar's two menus, offered to the ctrl+K palette while a set is open.
  const activeSet = state && state.sets.find((s) => s.name === state.active);
  useCommands(state && state.active ? `on ${state.active}` : "frames", state && state.active
    ? [
      ...THIS_SET(state.active, !!(activeSet && activeSet.external), name)
        .filter((item) => item !== "divider")
        .map((item) => ({ id: item.id, label: item.label, detail: "this set ▾ · " + item.desc, disabled: item.disabled, run: () => thisSet(item.id) })),
      ...IMPORTS.map((item) => ({ id: "import:" + item.id, label: "import " + item.label, detail: "+ import… · " + item.desc, run: () => importFrom(item.id) })),
    ]
    : []);

  if (state === null) return html`<${Loading} />`;
  const taken = new Set(state.sets.map((s) => s.name));
  const sheet = importing && html`<${ImportSheet} source=${importing} sets=${taken}
    onClose=${() => setImporting(null)}
    onDone=${(result) => {
      setImporting(null);
      fresh.current = true;
      showBanner(`imported ${result.name}: ${plural(result.frames.length, "frame")}` +
        (result.notes.length ? ` · ${result.notes.join("; ")}` : ""));
      setTick((t) => t + 1);
      if (onSaved) onSaved();
      if (name !== "pick" && onStart) onStart("pick");
    }} />`;
  if (state.sets.length === 0) {
    // Nothing to build from yet: three ways to get frames, none of them needing the make half.
    return html`<${EmptyState} className="start-build" icon=${IconFilm} title="start with some frames"
      action=${html`<div class="start-doors">
        <button class="btn filled" onClick=${() => setImporting("folder")}>from a folder of images</button>
        <button class="btn filled" onClick=${() => setImporting("video")}>from a video</button>
        <button class="btn tonal" onClick=${onNewSet}>from your renders</button>
      </div>`}>Import a folder of images or a video, or build a set from the renders you kept.<//>
      ${sheet}`;
  }

  const stages = state.stages;
  const input = stages && stages[name] ? stages[name].input : "";
  // The page is made again when the frames it reads change, not only when the folder does:
  // a set written over under its name, or picks saved again, leave the path as it was, and a
  // page left mounted would go on showing (and addressing by position) the frames it opened on.
  const pageKey = `${name}:${input}:${stages && stages[name] ? stages[name].revision : ""}:${added}` +
    (name === "pack" ? `:${animationsAsk}` : "");
  return html`<div class="project">
    <${SetBar} step=${name} state=${state} game=${game} replace=${replace} onReplace=${setReplace}
      onOpen=${open} onNewSet=${onNewSet} newer=${newer} onAddNewer=${addNewer}
      onImport=${importFrom} onThisSet=${thisSet} onFootage=${onFootage} />
    ${asking && html`<${ReplaceAsk} message=${asking.message} onAnswer=${answer} />`}
    ${confirming && html`<${ConfirmDialog} title=${confirming.title} body=${confirming.body} action=${confirming.action || "remove"}
      onConfirm=${() => confirmed(true)} onClose=${() => confirmed(false)} />`}
    <div class="project build-scope">
      ${!stages || !(stages.pick.count || stages.pack.count)
        ? html`<div class="host-ui"><${EmptyState} icon=${IconFilm} title="no frames in this set">Import frames into it, or open another set.<//></div>`
        : Page && name === "pick"
        ? html`<${LikenessProvider} value=${like}><${Page} key=${pageKey} stage=${stages[name]}
            marks=${like.marks} only=${like.only} Toolbar=${HostLikenessBar} CellAction=${HostOpenIn} standing=${standing}
            onSaved=${() => { setTick((t) => t + 1); if (onSaved) onSaved(); }}
            onContinue=${onContinue} /><//>`
        : Page
        ? html`<${Page} key=${pageKey} stage=${stages[name]}
            onDerive=${name === "edit" ? derive : undefined}
            Normalise=${name === "edit" ? NormaliseDialog : undefined}
            MenuButton=${name === "edit" ? HostMenuButton : undefined}
            sizeAsk=${name === "edit" ? sizeAsk : undefined}
            Gallery=${name === "compose" ? HostGallery : undefined}
            onStep=${name === "compose" ? onStart : undefined}
            startView=${name === "pack" && animationsAsk > 0 ? "animations" : undefined}
            standing=${standing}
            onSaved=${() => { setTick((t) => t + 1); if (onSaved) onSaved(); }}
            onContinue=${onContinue} />`
        : html`<${Loading} />`}
    </div>
    ${sheet}
    ${removing && html`<${RemoveSheet} sets=${[{ name: removing }]} onClose=${() => setRemoving(null)}
      onDone=${([result]) => {
        setRemoving(null);
        fresh.current = true;
        showBanner(`removed ${result.name} and its picks, cutouts, sheet and animations`);
        setTick((t) => t + 1);
        if (onSaved) onSaved();
      }} />`}
    ${assigning && html`<${AssignDialog} entry=${assigning} onClose=${() => setAssigning(null)}
      onDone=${(slots) => { setAssigning(null); showBanner(`assigned to ${plural(slots.length, "slot")} in the catalog`); }} />`}
    ${qwenEditing && html`<${FrameEditSheet} set=${state.active} count=${(activeSet && activeSet.count) || 0} taken=${taken}
      onBanner=${showBanner} onClose=${() => setQwenEditing(false)}
      onMade=${(built) => {
        setQwenEditing(false);
        fresh.current = true;
        showBanner(`made ${built.name}: ${plural(built.frames.length, "frame")} edited from ${state.active}; ${state.active} is unchanged`);
        setTick((t) => t + 1);
        if (onSaved) onSaved();
      }} />`}
    ${mirroring && html`<${MirrorSheet} set=${state.active} taken=${taken}
      onClose=${() => setMirroring(false)}
      onDone=${(result) => {
        setMirroring(false);
        fresh.current = true;
        showBanner(`made ${result.name}: ${result.frames.length} frames mirrored from ${result.source.set}`);
        setTick((t) => t + 1);
        if (onSaved) onSaved();
      }} />`}
  </div>`;
}
