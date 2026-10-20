"use strict";

// Gallery stage: keep or discard each rendered image, then save the keepers
// into the library (which has its own view, opened from the title bar). The
// renders can be starred and tagged, filtered by those marks, and marked in
// bulk; a star is "I like this", separate from "keep", which means "save it".

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { useBanner } from "../ui/banner.js";
import { IconArrowRight } from "../ui/icons.js";
import { ImageTile } from "../shared/imagetile.js";
import { Lightbox } from "../shared/lightbox.js";
import { offerPrompt } from "../state/prompt_offer.js";
import { OpenIn } from "../shared/open_in.js";
import { dropHashParam, setHashParams, useHashParam } from "../lib/route.js";
import { Marks, MarksBulk, NO_FILTER, NoMatch, merged, tagsOf, useMarked } from "../shared/marks.js";
import { BuildSheet } from "../shared/handoff.js";
import { MakeCharacter } from "../shared/character_dialog.js";
import { ImportSheet } from "./build/framesource.js";
import { ExportDialog } from "../shared/exportdialog.js";
import { ConfirmDialog } from "../shared/confirm.js";
import { KEPT, NO_SCOPE, SORTS, ScopeBar, applyScope, groupByPrompt, isScoped, sortImages } from "../shared/gallery_scope.js";
import { Segmented, SelectBox as Dropdown } from "../ui/components.js";
import { saveBlob } from "../lib/download.js";
import { useProgress } from "../state/progress.js";
import { isPicture, mediaOf } from "../shared/pipeline_kind.js";
import { LookGroups, lookGroups, useLooks } from "./gallery_looks.js";
import { SweepGroups, hasSweeps, sweepGroups } from "./gallery_sweeps.js";
import { tileInRow } from "../lib/gridnav.js";
import { useOutOfView, useProgressive } from "../lib/hooks.js";
import { SlimFilters } from "./gallery_top.js";
import { CompareView } from "./gallery_compare.js";
import * as api from "../lib/api.js";
import { pref, setPref, usePref } from "../lib/prefs.js";

const KEYS = [
  ["← ↑ ↓ →", "move"],
  ["k", "keep"],
  ["s", "star"],
  ["x", "select"],
  ["del", "delete"],
  ["click", "select"],
  ["shift-click", "select a range"],
  ["enter", "details"],
  ["esc", "clear selection"],
];

// What the keys do, under the grid; they work whenever nothing is being typed.
function KeyHints() {
  return html`<div class="key-hints" aria-label="keyboard shortcuts">
    ${KEYS.map(([key, what]) => html`<span key=${key}><kbd>${key}</kbd> ${what}</span>`)}
  </div>`;
}

const BATCH = 96;
const LAYOUTS = [["grid", "grid"], ["prompt", "by prompt"], ["look", "by look"], ["sweep", "by sweep"]];
const KEPT_PREF = "gallery.kept";

// The look groups with only the drawn renders in them; a group with none drawn yet waits.
function drawnLooks(laid, isDrawn) {
  return {
    groups: laid.groups.map((g) => ({ ...g, items: g.items.filter(isDrawn) })),
    ungrouped: laid.ungrouped.filter(isDrawn),
  };
}

export function GalleryStage({ onChanged, onOpenLibrary, onBuilt, onToPrompts, onCharacter }) {
  const showBanner = useBanner();
  const track = useProgress();
  const [images, setImages] = useState([]);
  // The renders the "build sprites" sheet is open for, or null.
  const [building, setBuilding] = useState(null);
  // The clip "build sprites" is extracting frames from, or null.
  const [extracting, setExtracting] = useState(null);
  // The renders "make character" is open for, or null.
  const [characterFor, setCharacterFor] = useState(null);
  const [kept, setKept] = useState(() => new Set());
  const [libraryCount, setLibraryCount] = useState(0);
  const [open, setOpenState] = useState(null); // index into the shown renders
  // The open image is in the address (?image=<id>), so a reload or a pasted link reopens it and Back closes it.
  const imageParam = useHashParam("image");
  const setOpen = (index) => {
    if (index === null && dropHashParam("image")) return; // the address changes, and the viewer follows it
    setOpenState(index);
    if (index === null) return;
    const id = ordered[Math.min(index, ordered.length - 1)]?.id;
    setHashParams({ image: id ?? null }, { push: open === null && id != null });
  };
  // The renders the export dialog is open for, or null.
  const [exporting, setExporting] = useState(null);
  // The ids of the renders being compared, or null.
  const [comparing, setComparing] = useState(null);
  // The renders the "delete?" question is open for, or null.
  const [deleting, setDeleting] = useState(null);
  // Of the scope, only kept / not kept is remembered: the pipelines and runs are this list's own.
  const [scope, setScopeNow] = useState(() => ({
    ...NO_SCOPE, kept: pref(KEPT_PREF, NO_SCOPE.kept, (k) => KEPT.some(([id]) => id === k)),
  }));
  const setScope = (next) => {
    setScopeNow(next);
    if (next.kept !== scope.kept) setPref(KEPT_PREF, next.kept);
  };
  // Each picture's border check (services/backgrounds.py), by id, and the busy ones.
  const [backgrounds, setBackgrounds] = useState({});
  const busy = new Set(Object.keys(backgrounds).filter((id) => backgrounds[id].busy));
  const [sort, setSort] = usePref("gallery.sort", "rendered", { valid: (s) => SORTS.some(([id]) => id === s) });
  const scoped = sortImages(applyScope(images, scope, kept, busy), sort, kept);
  const renders = useMarked(scoped, setImages, api.generate.mark, showBanner);
  // "By prompt" lays the same renders out under the prompt that made them. Earlier takes
  // (from words the prompt had before an edit) stay folded until asked for, and only the
  // tiles on screen are in the order the keyboard and the viewer step through. "By look"
  // lays them out in the groups the describe pipeline sorted them into (gallery_looks.js).
  const [layout, setLayout] = usePref("gallery.layout", "grid", { valid: (l) => LAYOUTS.some(([id]) => id === l) });
  const byPrompt = layout === "prompt";
  const [unfolded, setUnfolded] = useState(() => new Set());
  // A grouping tags renders; the tags it moved are merged in so tiles and filters show them.
  const looks = useLooks((changed) => setImages((current) => merged(current, changed)));
  const groups = byPrompt ? groupByPrompt(renders.shown) : null;
  const sweeps = layout === "sweep" && hasSweeps(renders.shown) ? sweepGroups(renders.shown) : null;
  const laid = layout === "look" ? lookGroups(looks.looks, renders.shown) : null;
  const ordered = groups
    ? groups.flatMap((g) => (unfolded.has(g.index) ? [...g.items, ...g.earlier] : g.items))
    : sweeps
    ? [...sweeps.groups.flatMap((g) => g.items), ...sweeps.ungrouped]
    : laid
    ? [...laid.groups.flatMap((g) => g.items), ...laid.ungrouped]
    : renders.shown;

  const loadLibraryCount = () =>
    api.library.list().then((d) => setLibraryCount(d.entries.length)).catch(() => {});

  // The borders are measured once per render on the server; asked again when the renders change.
  const imageIds = images.map((img) => img.id).join(",");
  useEffect(() => {
    if (!imageIds) return;
    api.generate.backgrounds().then((d) => setBackgrounds(d.backgrounds)).catch(() => {});
  }, [imageIds]);

  useEffect(() => {
    // The server remembers what was kept, so a reload shows it too.
    api.generate.images()
      .then((d) => { setImages(d.images); setKept(new Set(d.kept || [])); })
      .catch((e) => showBanner(e, true));
    loadLibraryCount();
  }, []);

  const toggle = (id) => {
    const next = !kept.has(id);
    api.gallery
      .keep(id, next)
      .then(() =>
        setKept((set) => {
          const copy = new Set(set);
          next ? copy.add(id) : copy.delete(id);
          return copy;
        })
      )
      .catch((e) => showBanner(e, true));
  };

  // Keep, or discard, a group in one call. "Keep shown" follows the filter, so
  // starring a few and keeping only those is one click.
  const setKeptFor = (items, keep) => {
    const ids = items.map((i) => i.id);
    api.gallery
      .keepAll(ids, keep)
      .then(() =>
        setKept((set) => {
          const copy = new Set(set);
          for (const id of ids) keep ? copy.add(id) : copy.delete(id);
          return copy;
        })
      )
      .catch((e) => showBanner(e, true));
  };

  // More images from one image's prompt: the prompt goes to the prompts step as a row of the
  // person's own, and the render is launched from that row.
  const moreLike = (img, count) => {
    if (!img.prompt) { showBanner("this image has no recorded prompt to render again", true); return; }
    offerPrompt({ label: `More like seed ${img.seed}`, prompt: img.prompt, count });
    onToPrompts();
  };

  // A cursor for the keyboard: arrows move it, k / s / x / Enter act on its tile.
  const [cursor, setCursorState] = useState(null);
  // The ref is current the moment a key is handled, so keys typed faster than a
  // render (an arrow then k) still act on the tile the arrow moved to.
  const cursorAt = useRef(null);
  const setCursor = (next) => {
    cursorAt.current = typeof next === "function" ? next(cursorAt.current) : next;
    setCursorState(cursorAt.current);
  };
  const grid = useRef(null);
  // The selection as of the last render, for the same reason: a click then Delete takes both clicks.
  const selectedNow = useRef([]);
  selectedNow.current = renders.bulk.items;
  // Drawn a batch at a time in the order the layout shows them; the filters, the counts and
  // "keep shown" still have every render, and the keys and the viewer reach past the batch.
  const batches = useProgressive(ordered.length, BATCH);
  const drawn = new Set(ordered.slice(0, batches.limit).map((img) => img.id));
  const isDrawn = (img) => drawn.has(img.id);
  // The header stays at the top of the work area; once the filter bars have scrolled away
  // under it, a slim row of the filters in force (and the selection bar) folds in below it.
  const topRef = useRef(null);
  const filtersRef = useRef(null);
  const scrolledAway = useOutOfView(filtersRef, topRef, images.length > 0);
  // Typing in the slim search can narrow the tiles until the page no longer scrolls and the
  // full bars come back into view; the row stays while it has the focus, not to vanish mid-word.
  const [slimFocus, setSlimFocus] = useState(false);
  const folded = scrolledAway || slimFocus;
  const dialogOpen = open !== null || building !== null || extracting !== null || exporting !== null || comparing !== null
    || deleting !== null;
  useEffect(() => {
    if (dialogOpen) return undefined;
    const onKey = (event) => {
      const target = event.target;
      if (target && /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName)) return;
      if (event.ctrlKey || event.metaKey || event.altKey) return;
      const shown = ordered;
      if (event.key === "Escape") {
        renders.bulk.onClear();
        setCursor(null);
        return;
      }
      if (shown.length === 0) return;
      // Delete takes the selection when there is one, else the tile under the cursor.
      if (event.key === "Delete" || event.key === "Backspace") {
        const chosen = selectedNow.current.length ? selectedNow.current
          : cursorAt.current === null ? [] : [shown[Math.min(cursorAt.current, shown.length - 1)]];
        if (chosen.length) { event.preventDefault(); setDeleting(chosen); }
        return;
      }
      const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
      if (step !== undefined) {
        event.preventDefault();
        setCursor((at) => (at === null ? 0 : Math.min(shown.length - 1, Math.max(0, at + step))));
        return;
      }
      // Up and down go to the tile drawn above or below, since a group starts its own row.
      const dir = { ArrowUp: -1, ArrowDown: 1 }[event.key];
      if (dir !== undefined) {
        event.preventDefault();
        const from = cursorAt.current === null || !grid.current ? null
          : grid.current.querySelector(`[data-at="${cursorAt.current}"]`);
        if (!from) { setCursor(0); return; }
        const to = tileInRow(grid.current.querySelectorAll("[data-at]"), from, dir);
        if (to) setCursor(Number(to.dataset.at));
        else if (dir > 0 && batches.held > 0) batches.more(); // past the last row drawn: draw the next batch
        return;
      }
      const at = cursorAt.current;
      const img = at === null ? null : shown[Math.min(at, shown.length - 1)];
      if (!img) return;
      const key = event.key.toLowerCase();
      // A focused button already handles Space and Enter itself.
      const onButton = target && /^(BUTTON|A)$/.test(target.tagName);
      if (key === "k" || (key === " " && !onButton)) { event.preventDefault(); toggle(img.id); }
      else if (key === "s") renders.apply([img.id], { starred: !img.starred });
      else if (key === "x") renders.toggleSelected(img.id);
      else if (key === "enter" && !onButton) setOpen(Math.min(at, shown.length - 1));
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  });

  // A cursor moved past the tiles drawn (right along the last row) draws the next batch.
  useEffect(() => {
    if (cursor !== null && cursor >= batches.limit) batches.more();
  }, [cursor, batches.limit]);

  // Keep the cursor tile in view as it moves.
  useEffect(() => {
    if (cursor === null || !grid.current) return;
    const tile = grid.current.querySelector(`[data-at="${cursor}"]`);
    if (tile && tile.scrollIntoView) tile.scrollIntoView({ block: "nearest" });
  }, [cursor]);

  const save = () =>
    api.gallery
      .save()
      .then((r) => {
        const notes = (r.notes || []).join("; ");
        showBanner(
          `saved ${r.saved} image${r.saved === 1 ? "" : "s"}` +
            (r.library ? ` to ${r.library}` : "") +
            (notes ? ` · ${notes}` : "")
        );
        onChanged && onChanged();
        return loadLibraryCount();
      })
      .catch((e) => showBanner(e, true));

  const noun = (n) => `${n} image${n === 1 ? "" : "s"}`;

  // Gone for good: out of the list, the kept set, the selection and the viewer, and off the disk.
  const deleteRenders = (chosen) => {
    const ids = chosen.map((img) => img.id);
    return api.generate
      .remove(ids)
      .then((r) => {
        setImages((current) => current.filter((img) => !ids.includes(img.id)));
        setKept((set) => new Set([...set].filter((id) => !ids.includes(id))));
        renders.deselect(ids);
        const rest = ordered.filter((img) => !ids.includes(img.id));
        setCursor((c) => (c === null || !rest.length ? null : Math.min(c, rest.length - 1)));
        // The viewer moves on to the render that took the deleted one's place.
        if (open !== null && !rest.length) setOpen(null);
        else if (open !== null) {
          const next = Math.min(open, rest.length - 1);
          setOpenState(next);
          setHashParams({ image: rest[next].id });
        }
        const stuck = r.left || [];
        showBanner(`deleted ${r.deleted} render${r.deleted === 1 ? "" : "s"}` +
          (stuck.length ? ` · ${stuck.length} file${stuck.length === 1 ? "" : "s"} could not be deleted: ${stuck.join(", ")}` : ""),
          stuck.length > 0);
        return true;
      })
      .catch((e) => { showBanner(e, true); return false; });
  };
  // Each way out reports through the banner and says whether it worked, so the
  // dialog stays open (with the folder typed in it) when it did not.
  const exportZip = (chosen) =>
    api.generate
      .exportZip(chosen.map((img) => img.id))
      .then((blob) => {
        saveBlob(blob, "renders.zip");
        showBanner(`exported ${noun(chosen.length)} as renders.zip`);
        return true;
      })
      .catch((e) => { showBanner(e, true); return false; });
  const exportFolder = (chosen, folder) =>
    api.generate
      .exportFolder(chosen.map((img) => img.id), folder)
      .then((r) => {
        showBanner(`copied ${noun(r.written)} to ${r.folder}` + (r.renamed ? ` · ${r.renamed} renumbered, the old ones kept` : ""));
        return true;
      })
      .catch((e) => { showBanner(e, true); return false; });

  const exportContact = (chosen, knobs) =>
    api.generate
      .exportContact(chosen.map((img) => img.id), knobs)
      .then((blob) => {
        saveBlob(blob, "contact-sheet.png");
        const pictures = chosen.filter(isPicture).length;
        const left = chosen.length - pictures;
        showBanner(`saved contact-sheet.png with ${noun(pictures)}` + (left ? ` · ${left} clips or tracks left out` : ""));
        return true;
      })
      .catch((e) => { showBanner(e, true); return false; });

  // A frame set is made of pictures, or of one clip's frames: a clip chosen on its own is
  // decoded, and whatever cannot join the set is left out, with the banner saying so.
  const toBuild = (chosen) => {
    const pictures = chosen.filter(isPicture);
    const clips = chosen.filter((item) => mediaOf(item) === "video");
    if (!pictures.length && clips.length === 1) {
      if (chosen.length > 1) showBanner(`${chosen.length - 1} left out: a track has no frames`);
      setExtracting(clips[0]);
      return true;
    }
    const left = chosen.length - pictures.length;
    const why = clips.length
      ? "a frame set is made of pictures; choose a clip on its own to extract its frames"
      : "a frame set is made of pictures; a track has no frames";
    if (left) showBanner(pictures.length ? `${left} left out: ${why}` : why);
    if (pictures.length) setBuilding(pictures);
    return pictures.length > 0;
  };

  // A character is drawn from pictures: a clip or a track chosen with them is left out, said in the banner.
  const toCharacter = (chosen) => {
    const pictures = chosen.filter(isPicture);
    const left = chosen.length - pictures.length;
    if (left) showBanner(pictures.length ? `${left} left out: a character is made from pictures` : "a character is made from pictures");
    if (pictures.length) setCharacterFor(pictures);
    return pictures.length > 0;
  };
  // What the open-in menu adds for these renders.
  const alsoFor = (chosen) => (chosen.every(isPicture) && onCharacter
    ? [{ id: "character", label: "make character…", onPick: () => toCharacter(chosen) }] : []);

  // The viewer steps through what the filter shows, so a starred-only view
  // opens onto starred images only.
  const lightboxItems = open === null
    ? []
    : ordered.map((img) => ({ ...img, src: api.generate.imageUrl(img.id) }));
  const at = Math.min(open ?? 0, lightboxItems.length - 1);

  const orderKey = ordered.map((img) => img.id).join(",");
  const openId = open === null ? null : ordered[at]?.id ?? null;
  useEffect(() => {
    if (imageParam === openId) return;
    if (imageParam === null) { setOpenState(null); return; }
    const index = ordered.findIndex((img) => img.id === imageParam);
    if (index >= 0) setOpenState(index);
  }, [imageParam, orderKey]); // the order too: a re-sort keeps the length but moves the image

  const toggleEarlier = (index) =>
    setUnfolded((set) => {
      const next = new Set(set);
      next.has(index) ? next.delete(index) : next.add(index);
      return next;
    });

  // Clicking a tile selects it for the bulk bar, and shift-click takes
  // the range from the tile clicked last; keeping is the caption's own button (and k), so
  // a click never keeps something by surprise. The keyboard cursor follows the click.
  const lastClicked = useRef(null);
  const clickTile = (event, img, at) => {
    const from = lastClicked.current === null ? -1 : ordered.findIndex((i) => i.id === lastClicked.current);
    if (event.shiftKey && from >= 0) {
      const [lo, hi] = from < at ? [from, at] : [at, from];
      renders.selectMany(ordered.slice(lo, hi + 1).map((i) => i.id));
    } else {
      renders.toggleSelected(img.id);
    }
    lastClicked.current = img.id;
    setCursor(at);
  };

  // One render, with its place in what is on screen so the keyboard cursor and the viewer agree.
  const tile = (img, at) => html`<${ImageTile} key=${img.id} item=${img} src=${api.generate.thumbUrl(img.id, 320)} at=${at}
    kept=${kept.has(img.id)} selected=${renders.selected.has(img.id)} cursor=${at === cursor}
    onClick=${(e) => clickTile(e, img, at)}
    overlay=${busy.has(img.id) && html`<span class="busy-badge"
      title=${`busy background: ${Math.round(backgrounds[img.id].off * 100)}% of the border is off its main colour, so edit's sampled key will leave some of it`}>busy bg</span>`}
    onStar=${() => renders.apply([img.id], { starred: !img.starred })}
    onOpen=${() => setOpen(ordered.indexOf(img))}
    onDelete=${() => setDeleting([img])}
    tools=${html`<${OpenIn} target=${{ kind: "render", id: img.id }} also=${alsoFor([img])}
      remove=${{ label: "delete", onPick: () => setDeleting([img]) }} />`}
    onKeep=${() => toggle(img.id)} />`;

  // The selection bar: in the fixed header while the filters are scrolled away, else under them.
  const bulkBar = html`<${MarksBulk} marked=${renders}
    onExport=${setExporting}
    onCompare=${(chosen) => setComparing(chosen.map((img) => img.id))}
    onKeep=${(chosen) => setKeptFor(chosen, true)}
    onDiscard=${(chosen) => setKeptFor(chosen, false)}
    onDelete=${setDeleting}
    onCharacter=${onCharacter ? toCharacter : undefined}
    onBuild=${onBuilt ? (chosen) => toBuild(chosen) : undefined} />`;
  const backToFilters = () => {
    // Back at the full bars the row folds away, so it lets go of the focus it was holding.
    if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
    setSlimFocus(false);
    const area = filtersRef.current && filtersRef.current.closest(".work-main");
    if (area) area.scrollTo({ top: 0, behavior: "smooth" });
  };

  return html`
    <div class="stage gallery-stage">
      <div class=${"gallery-top" + (folded ? " stuck" : "")} ref=${topRef}>
      <div class="stage-head">
        <span class="stage-title">review renders</span>
        <span class="count">${kept.size} kept</span>
        <span class="grow"></span>
        <div class="actions">
          <div class="gallery-sort"><span class="hint">sort</span>
            <${Dropdown} label="sort" value=${sort} onChange=${(e) => setSort(e.currentTarget.value)} options=${SORTS} /></div>
          <${Segmented} label="layout" value=${layout} onChange=${setLayout} options=${hasSweeps(images) || layout === "sweep" ? LAYOUTS : LAYOUTS.filter(([id]) => id !== "sweep")} />
          <button class="btn tonal" onClick=${() => setKeptFor(renders.shown, true)}
            disabled=${renders.shown.length === 0}>keep shown (${renders.shown.length})</button>
          <button class="btn filled" onClick=${save} disabled=${kept.size === 0}>save kept</button>
        </div>
      </div>
      ${folded && html`<div class="gallery-top-more"
        onFocusIn=${() => setSlimFocus(true)}
        onFocusOut=${(e) => { if (!e.currentTarget.contains(e.relatedTarget)) setSlimFocus(false); }}>
        <${SlimFilters} scope=${scope} setScope=${setScope} filter=${renders.filter} setFilter=${renders.setFilter}
          shown=${renders.shown.length} total=${images.length} onAll=${backToFilters} />
        ${bulkBar}
      </div>`}
      </div>
      <div class="stage-body">
        ${images.length === 0
          ? html`<div class="muted">Nothing rendered yet. Generate some images first.</div>`
          : html`<div ref=${filtersRef}>
              <${ScopeBar} images=${images} kept=${kept} scope=${scope} onChange=${setScope} busy=${busy} />
              <${Marks} marked=${renders} items=${scoped} searchable=${true} bulk=${false} />
            </div>
            ${!folded && bulkBar}
            ${renders.shown.length === 0
              ? html`<${NoMatch} filter=${renders.filter} total=${images.length} narrowing=${isScoped(scope)}
                  onClear=${() => { renders.setFilter(NO_FILTER); setScope(NO_SCOPE); }} />`
              : html`<div ref=${grid}>
              ${sweeps
                ? html`<${SweepGroups} laid=${sweeps} isDrawn=${isDrawn} tile=${tile} ordered=${ordered} />`
                : laid
                ? html`<${LookGroups} state=${looks} shown=${renders.shown} laid=${drawnLooks(laid, isDrawn)} tile=${tile} ordered=${ordered}
                    selected=${renders.selected} onClear=${renders.bulk.onClear}
                    onKeep=${(items) => setKeptFor(items, true)} onBuild=${onBuilt ? toBuild : undefined}
                    onCharacter=${onCharacter ? toCharacter : undefined} />`
                : groups
                ? groups.filter((g) => g.items.some(isDrawn) || g.earlier.some(isDrawn)).map((g) => html`<section class="prompt-group" key=${g.index ?? "none"}>
                    <div class="group-head">
                      <span class="group-num">${g.index === null ? "no prompt" : `prompt ${g.index + 1}`}</span>
                      <span class="group-text">${g.prompt}</span>
                      <span class="hint">${g.items.length} image${g.items.length === 1 ? "" : "s"}</span>
                      ${g.index !== null && html`<button type="button" class="btn text small"
                        onClick=${() => moreLike(g.items[g.items.length - 1], 4)}>render 4 more</button>`}
                    </div>
                    <div class="gallery-grid">${g.items.filter(isDrawn).map((img) => tile(img, ordered.indexOf(img)))}</div>
                    ${g.earlier.length > 0 && html`<button type="button" class="group-earlier"
                      aria-expanded=${unfolded.has(g.index)} onClick=${() => toggleEarlier(g.index)}>
                      ${unfolded.has(g.index) ? "▾" : "▸"} earlier take, before the prompt was edited · ${g.earlier.length}
                      image${g.earlier.length === 1 ? "" : "s"}</button>`}
                    ${unfolded.has(g.index) && g.earlier.length > 0 &&
                      html`<div class="gallery-grid">${g.earlier.filter(isDrawn).map((img) => tile(img, ordered.indexOf(img)))}</div>`}
                  </section>`)
                : html`<div class="gallery-grid">${renders.shown.filter(isDrawn).map((img, at) => tile(img, at))}</div>`}
              ${batches.held > 0 && html`<div class="lib-more" ref=${batches.sentinelRef}>
                <span class="hint">showing ${drawn.size} of ${ordered.length}</span>
                <button class="btn tonal" onClick=${batches.more}>show ${Math.min(BATCH, batches.held)} more</button>
              </div>`}
            </div>
            <${KeyHints} />`}`}
      </div>

      ${onOpenLibrary && libraryCount > 0 && html`<div class="gallery-foot">
        <span>${libraryCount} image${libraryCount === 1 ? "" : "s"} in the library</span>
        <button type="button" class="rl-open" onClick=${onOpenLibrary}>
          open the library <${IconArrowRight} size=${11} /></button>
      </div>`}
      ${exporting && html`<${ExportDialog} count=${exporting.length} onClose=${() => setExporting(null)}
        onZip=${() => exportZip(exporting)} onFolder=${(folder) => exportFolder(exporting, folder)}
        onContact=${(knobs) => exportContact(exporting, knobs)}
        onBuild=${onBuilt ? () => toBuild(exporting) : undefined} />`}
      ${comparing && html`<${CompareView} items=${images.filter((img) => comparing.includes(img.id))}
        kept=${kept} onClose=${() => setComparing(null)}
        onKeep=${(img, keep) => setKeptFor([img], keep)}
        onStar=${(img) => renders.apply([img.id], { starred: !img.starred })} />`}
      ${deleting && html`<${ConfirmDialog}
        title=${deleting.length === 1 ? "delete this render?" : `delete ${deleting.length} renders?`}
        body=${"The file" + (deleting.length === 1 ? " is" : "s are") + " deleted from the project's renders folder. " +
          "Copies already saved to the library stay."}
        action="delete" onConfirm=${() => deleteRenders(deleting)} onClose=${() => setDeleting(null)} />`}
      ${building && html`<${BuildSheet} images=${building} onClose=${() => setBuilding(null)}
        onBuilt=${(result, then) => { setBuilding(null); onBuilt(result, then); }} />`}
      ${characterFor && html`<${MakeCharacter} images=${characterFor} onClose=${() => setCharacterFor(null)}
        onMade=${(made) => { setCharacterFor(null); onCharacter(made); }} />`}
      ${extracting && html`<${ImportSheet} render=${extracting} onClose=${() => setExtracting(null)}
        onDone=${(result) => { setExtracting(null); onBuilt(result, "pick"); }} />`}
      ${open !== null && lightboxItems.length > 0 && html`<${Lightbox}
        items=${lightboxItems} index=${at}
        onIndex=${setOpen} onClose=${() => setOpen(null)}
        onKeep=${(img) => toggle(img.id)} kept=${kept.has(lightboxItems[at].id)}
        onMore=${moreLike}
        onDelete=${(img) => setDeleting([img])}
        historyOf=${(img) => ({ kind: "render", id: img.id })}
        editorOf=${(img) => ({ kind: "render", id: img.id })}
        alsoOf=${(img) => alsoFor([img])}
        onMark=${(item, change) => renders.apply([item.id], change)}
        knownTags=${[...new Set(images.flatMap(tagsOf))]} />`}
    </div>
  `;
}
