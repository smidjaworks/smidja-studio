"use strict";

// Gallery stage: keep each rendered image you want, then save the keepers
// into the library (which has its own view, opened from the title bar). The
// renders can be starred and tagged, filtered by those marks, and marked in
// bulk; a star is "I like this", separate from "keep", which means "save it".

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { useBanner } from "../ui/banner.js";
import { IconArrowRight, IconChevronDown, IconChevronRight, IconImage } from "../ui/icons.js";
import { EmptyState } from "../ui/empty.js";
import { AssetTile } from "../shared/asset_tile.js";
import { toggleTrack } from "../shared/track_player.js";
import { Lightbox } from "../shared/lightbox.js";
import { offerPrompt } from "../state/prompt_offer.js";
import { dropHashParam, setHashParams, useHashParam } from "../lib/route.js";
import { Marks, MarksBulk, NO_FILTER, NoMatch, merged, tagsOf, useMarked } from "../shared/marks.js";
import { BuildSheet } from "../shared/handoff.js";
import { MakeDialog, fromRenders } from "../shared/make_dialog.js";
import { RotateDialog } from "../shared/rotate_dialog.js";
import { EditPicturesDialog } from "../shared/edit_pictures.js";
import { ImportSheet } from "./build/framesource.js";
import { ExportDialog } from "../shared/exportdialog.js";
import { RemoveDialog } from "../shared/remove_dialog.js";
import { KEPT, NO_SCOPE, SORTS, ScopeBar, applyScope, groupByPrompt, isScoped, pipelineOf, sortImages, tabOf } from "../shared/gallery_scope.js";
import { pipelineTitle, tabNames } from "./generate_tabs.js";
import { Segmented } from "../ui/toggles.js";
import { KeyHints } from "../ui/key_hints.js";
import { SelectBox as Dropdown } from "../ui/select.js";
import { saveBlob } from "../lib/download.js";
import { useJob, useProgress } from "../state/progress.js";
import { ProgressBar } from "../shared/jobpanel.js";
import { useAction } from "../ui/action.js";
import { isPicture, mediaOf } from "../shared/pipeline_kind.js";
import { LookGroups, lookGroups, useLooks } from "./gallery_looks.js";
import { SweepGroups, hasSweeps, sweepGroups } from "./gallery_sweeps.js";
import { gridActions, useGridCursor } from "../lib/gridcursor.js";
import { defineKeys } from "../lib/keymap.js";
import { useOutOfView, useProgressive } from "../lib/hooks.js";
import { SlimFilters } from "./gallery_top.js";
import { CompareView } from "./gallery_compare.js";
import * as api from "../lib/api.js";
import { pref, setPref, usePref } from "../lib/prefs.js";
import { TILE_SIZE_ACTIONS, TileSize, tileClass, tileSizeActions, useTileSize } from "../shared/tilesize.js";
import { plural } from "../lib/format.js";

// The gallery's keys (lib/keymap.js): the grid cursor's around its own.
defineKeys("gallery", gridActions({
  keep: { keys: ["k", "space"], label: "keep" },
  star: { keys: ["s"], label: "star" },
  select: { keys: ["x"], label: "select" },
  play: { keys: ["p"], label: "play a track" },
  remove: { keys: ["delete", "backspace"], label: "remove" },
  details: { keys: ["enter"], label: "details", fixed: true },
  ...TILE_SIZE_ACTIONS,
}));
const GESTURES = [["click", "select"], ["shift-click", "select a range"]];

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

export function GalleryStage({ tabs, workflows = [], onChanged, onOpenLibrary, onBuilt, onToPrompts, onCatalog }) {
  const showBanner = useBanner();
  const track = useProgress();
  // Saving the kept renders: one at a time (the button waits for it), followed image by image.
  const saving = useAction();
  const { job: saveJob } = useJob("save");
  const [images, setImages] = useState([]);
  // The renders the "build sprites" sheet is open for, or null.
  const [building, setBuilding] = useState(null);
  // The clip "build sprites" is extracting frames from, or null.
  const [extracting, setExtracting] = useState(null);
  // The renders "add to the catalog" is open for, or null.
  const [makingFor, setMakingFor] = useState(null);
  // The renders "edit with a pipeline" is open for, or null.
  const [editing, setEditing] = useState(null);
  // The render "rotate" is open for, or null.
  const [rotating, setRotating] = useState(null);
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
  const [tiles, setTiles] = useTileSize("gallery");
  // The generate tabs the renders came from, open or closed, by name: a filter while there is more
  // than one (canvas 2026-10-24, F).
  const tabNamed = tabs ? tabNames([...tabs.tabs, ...tabs.closed], workflows) : {};
  const tabIds = [...new Set([...(tabs ? tabs.tabs.map((t) => t.id) : []), ...images.map(tabOf)])];
  const tabList = tabIds.length > 1
    ? tabIds.map((id) => ({ id, name: tabNamed[id] ? tabNamed[id].name : `tab ${id}` }))
    : [];
  // Each tile wears the pipeline that made it (`qwen image · text to image`), not its tab, while
  // the renders came from more than one: a tab is renamed or changes pipeline, a render does not.
  const madeWith = (img) => pipelineOf(img) && pipelineTitle(workflows, pipelineOf(img));
  const badged = new Set(images.map(madeWith).filter(Boolean)).size > 1;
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
    api.library.search("", { limit: 1 }).then((d) => setLibraryCount(d.total)).catch(() => {});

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
      .catch((e) => showBanner.error(e));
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
      .catch((e) => showBanner.error(e));
  };

  // Keep, or un-keep, a group in one call. "Keep shown" follows the filter, so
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
      .catch((e) => showBanner.error(e));
  };

  // More images from one image's prompt: the prompt goes to the prompts step as a row of the
  // person's own, and the render is launched from that row.
  const moreLike = (img) => {
    if (!img.prompt) { showBanner.error("this image has no recorded prompt to render again"); return; }
    offerPrompt({ label: `More like seed ${img.seed}`, prompt: img.prompt });
    onToPrompts();
  };

  // The selection as of the last render, so keys typed faster than a render still see it: a click then Delete takes both clicks.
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
  // A cursor for the keyboard (lib/gridcursor.js): arrows move it, the gallery's actions act on its tile.
  // A focused button already handles Space and Enter itself.
  const onButton = (event) => !!event.target && /^(BUTTON|A)$/.test(event.target.tagName);
  const under = (at) => (at === null ? null : ordered[at]);
  const { cursor, setCursor, gridRef: grid } = useGridCursor({
    count: ordered.length, active: !dialogOpen, batches, onEscape: renders.bulk.onClear, scope: "gallery",
    on: {
      ...tileSizeActions(tiles, setTiles),
      // Delete takes the selection when there is one, else the tile under the cursor.
      remove: (event, at) => {
        const chosen = selectedNow.current.length ? selectedNow.current : at === null ? [] : [ordered[at]];
        if (!chosen.length) return false;
        event.preventDefault();
        setDeleting(chosen);
      },
      keep: (event, at) => {
        const img = under(at);
        if (!img || (event.key === " " && onButton(event))) return false;
        event.preventDefault();
        toggle(img.id);
      },
      star: (event, at) => { const img = under(at); if (!img) return false; renders.apply([img.id], { starred: !img.starred }); },
      select: (event, at) => { const img = under(at); if (!img) return false; renders.toggleSelected(img.id); },
      play: (event, at) => { const img = under(at); if (!img) return false; toggleTrack(img.id); },
      details: (event, at) => { if (!under(at) || onButton(event)) return false; setOpen(at); },
    },
  });

  const save = () =>
    saving.run(() => track("saving to the library", (id) => api.gallery.save(id), { stage: "save" }), {
      say: (r) => {
        const notes = (r.notes || []).join("; ");
        return `saved ${plural(r.saved, "image")}` +
          (r.library ? ` to ${r.library}` : "") + (notes ? ` · ${notes}` : "");
      },
      onDone: () => {
        onChanged && onChanged();
        loadLibraryCount();
      },
    });
  const savingNow = saving.busy && saveJob && saveJob.running ? saveJob : null;

  const noun = (n) => `${plural(n, "image")}`;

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
        showBanner(`deleted ${plural(r.deleted, "render")}` +
          (stuck.length ? ` · ${plural(stuck.length, "file")} could not be deleted: ${stuck.join(", ")}` : ""),
          { kind: stuck.length ? "error" : "done" });
        return true;
      })
      .catch((e) => { showBanner.error(e); return false; });
  };
  // Each way out reports through the banner and says whether it worked, so the
  // dialog stays open (with the folder typed in it) when it did not.
  const exportZip = (chosen) =>
    api.generate
      .exportZip(chosen.map((img) => img.id))
      .then((blob) => {
        saveBlob(blob, "renders.zip");
        showBanner.done(`exported ${noun(chosen.length)} as renders.zip`);
        return true;
      })
      .catch((e) => { showBanner.error(e); return false; });
  const exportFolder = (chosen, folder) =>
    api.generate
      .exportFolder(chosen.map((img) => img.id), folder)
      .then((r) => {
        showBanner.done(`copied ${noun(r.written)} to ${r.folder}` + (r.renamed ? ` · ${r.renamed} renumbered, the old ones kept` : ""));
        return true;
      })
      .catch((e) => { showBanner.error(e); return false; });

  const exportContact = (chosen, knobs) =>
    api.generate
      .exportContact(chosen.map((img) => img.id), knobs)
      .then((blob) => {
        saveBlob(blob, "contact-sheet.png");
        const pictures = chosen.filter(isPicture).length;
        const left = chosen.length - pictures;
        showBanner.done(`saved contact-sheet.png with ${noun(pictures)}` + (left ? ` · ${left} clips or tracks left out` : ""));
        return true;
      })
      .catch((e) => { showBanner.error(e); return false; });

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

  // The catalog takes pictures: a clip or a track chosen with them is left out, said in the banner.
  const toCatalog = (chosen) => {
    const pictures = chosen.filter(isPicture);
    const left = chosen.length - pictures.length;
    if (left) showBanner(pictures.length ? `${left} left out: the catalog takes pictures` : "the catalog takes pictures");
    if (pictures.length) setMakingFor(pictures);
    return pictures.length > 0;
  };
  // Edit takes pictures, as the catalog does: a clip or a track chosen with them is left out.
  const toEdit = (chosen) => {
    const pictures = chosen.filter(isPicture);
    const left = chosen.length - pictures.length;
    if (left) showBanner(pictures.length ? `${left} left out: an edit takes pictures` : "an edit takes pictures");
    if (pictures.length) setEditing(pictures);
    return pictures.length > 0;
  };
  // The workbench's own actions on these renders, in each one's ItemMenu: edit them with a
  // pipeline (an instruction), rotate one picture (its other sides), then add them to the catalog.
  const alsoFor = (chosen) => [
    ...(chosen.every(isPicture) ? [{ id: "edit", label: "edit with a pipeline…", onPick: () => toEdit(chosen) }] : []),
    ...(chosen.length === 1 && isPicture(chosen[0]) ? [{ id: "rotate", label: "rotate…", onPick: () => setRotating(chosen[0]) }] : []),
    ...(chosen.every(isPicture) && onCatalog ? [{ id: "catalog", label: "add to the catalog…", onPick: () => toCatalog(chosen) }] : []),
  ];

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
  const tile = (img, at) => html`<${AssetTile} key=${img.id} item=${img} src=${api.generate.thumbUrl(img.id, 320)} at=${at}
    playSrc=${api.generate.imageUrl(img.id)}
    kept=${kept.has(img.id)} selected=${renders.selected.has(img.id)} cursor=${at === cursor}
    onClick=${(e) => clickTile(e, img, at)}
    overlay=${html`${badged && madeWith(img) && html`<span class="pipeline-badge">${madeWith(img)}</span>`}
      ${busy.has(img.id) && html`<span class="busy-badge"
      title=${`busy background: ${Math.round(backgrounds[img.id].off * 100)}% of the border is off its main colour, so edit's sampled key will leave some of it`}>busy bg</span>`}`}
    onStar=${() => renders.apply([img.id], { starred: !img.starred })}
    onOpen=${() => setOpen(ordered.indexOf(img))}
    target=${{ kind: "render", id: img.id }} menu=${alsoFor([img])} onRemove=${() => setDeleting([img])}
    onKeep=${() => toggle(img.id)} />`;

  // The selection bar floats over the grid, docked above the key hints, so selecting never moves a tile.
  const bulkBar = html`<${MarksBulk} marked=${renders}
    onExport=${setExporting}
    onCompare=${(chosen) => setComparing(chosen.map((img) => img.id))}
    allKept=${renders.bulk.items.length > 0 && renders.bulk.items.every((img) => kept.has(img.id))}
    onKeep=${(chosen) => setKeptFor(chosen, !chosen.every((img) => kept.has(img.id)))}
    onDelete=${setDeleting}
    onCatalog=${onCatalog ? toCatalog : undefined}
    onRotate=${(img) => (isPicture(img) ? setRotating(img) : showBanner("rotate takes a picture"))}
    onEdit=${toEdit}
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
          <${TileSize} value=${tiles} onChange=${setTiles} />
          <${Segmented} label="layout" value=${layout} onChange=${setLayout} options=${hasSweeps(images) || layout === "sweep" ? LAYOUTS : LAYOUTS.filter(([id]) => id !== "sweep")} />
          <button class="btn tonal" onClick=${() => setKeptFor(renders.shown, true)}
            disabled=${renders.shown.length === 0}>keep shown (${renders.shown.length})</button>
          <button class="btn filled" onClick=${save} disabled=${kept.size === 0 || saving.busy}>${
            !saving.busy ? "save kept"
              : savingNow && savingNow.total ? `saving ${savingNow.done} of ${savingNow.total}…` : "saving…"}</button>
        </div>
      </div>
      ${savingNow && html`<div class="save-progress"><${ProgressBar} job=${savingNow} /></div>`}
      ${folded && html`<div class="gallery-top-more"
        onFocusIn=${() => setSlimFocus(true)}
        onFocusOut=${(e) => { if (!e.currentTarget.contains(e.relatedTarget)) setSlimFocus(false); }}>
        <${SlimFilters} scope=${scope} setScope=${setScope} filter=${renders.filter} setFilter=${renders.setFilter}
          shown=${renders.shown.length} total=${images.length} onAll=${backToFilters} />
      </div>`}
      </div>
      <div class="stage-body">
        ${images.length === 0
          ? html`<${EmptyState} icon=${IconImage} title="nothing rendered yet">Generate some images first.<//>`
          : html`<div ref=${filtersRef}>
              <${ScopeBar} images=${images} kept=${kept} scope=${scope} onChange=${setScope} busy=${busy} tabs=${tabList} />
              <${Marks} marked=${renders} items=${scoped} searchable=${true} bulk=${false} />
            </div>
            ${renders.shown.length === 0
              ? html`${bulkBar}<${NoMatch} filter=${renders.filter} total=${images.length} narrowing=${isScoped(scope)}
                  onClear=${() => { renders.setFilter(NO_FILTER); setScope(NO_SCOPE); }} />`
              : html`<div ref=${grid} class=${tileClass(tiles)}>
              ${sweeps
                ? html`<${SweepGroups} laid=${sweeps} isDrawn=${isDrawn} tile=${tile} ordered=${ordered} />`
                : laid
                ? html`<${LookGroups} state=${looks} shown=${renders.shown} laid=${drawnLooks(laid, isDrawn)} tile=${tile} ordered=${ordered}
                    selected=${renders.selected} onClear=${renders.bulk.onClear}
                    onKeep=${(items) => setKeptFor(items, true)} onBuild=${onBuilt ? toBuild : undefined}
                    onCatalog=${onCatalog ? toCatalog : undefined} />`
                : groups
                ? groups.filter((g) => g.items.some(isDrawn) || g.earlier.some(isDrawn)).map((g) => html`<section class="prompt-group" key=${g.index ?? "none"}>
                    <div class="group-head">
                      <span class="group-num">${g.index === null ? "no prompt" : `prompt ${g.index + 1}`}</span>
                      <span class="group-text">${g.prompt}</span>
                      <span class="hint">${plural(g.items.length, "image")}</span>
                      ${g.index !== null && html`<button type="button" class="btn text small"
                        onClick=${() => moreLike(g.items[g.items.length - 1])}>more like this</button>`}
                    </div>
                    <div class="gallery-grid">${g.items.filter(isDrawn).map((img) => tile(img, ordered.indexOf(img)))}</div>
                    ${g.earlier.length > 0 && html`<button type="button" class="group-earlier"
                      aria-expanded=${unfolded.has(g.index)} onClick=${() => toggleEarlier(g.index)}>
                      ${unfolded.has(g.index) ? html`<${IconChevronDown} size="sm" />` : html`<${IconChevronRight} size="sm" />`} earlier take, before the prompt was edited · ${g.earlier.length}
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
            <${KeyHints} scope="gallery" keys=${GESTURES} dock=${bulkBar} />`}`}
      </div>

      ${onOpenLibrary && libraryCount > 0 && html`<div class="gallery-foot">
        <span>${plural(libraryCount, "image")} in the library</span>
        <button type="button" class="rl-open" onClick=${onOpenLibrary}>
          open the library <${IconArrowRight} size="xs" /></button>
      </div>`}
      ${exporting && html`<${ExportDialog} count=${exporting.length} onClose=${() => setExporting(null)}
        onZip=${() => exportZip(exporting)} onFolder=${(folder) => exportFolder(exporting, folder)}
        onContact=${(knobs) => exportContact(exporting, knobs)}
        onBuild=${onBuilt ? () => toBuild(exporting) : undefined} />`}
      ${comparing && html`<${CompareView} items=${images.filter((img) => comparing.includes(img.id))}
        kept=${kept} onClose=${() => setComparing(null)}
        onKeep=${(img, keep) => setKeptFor([img], keep)}
        onStar=${(img) => renders.apply([img.id], { starred: !img.starred })} />`}
      ${deleting && html`<${RemoveDialog}
        what=${deleting.length === 1 ? "this render" : `${deleting.length} renders`}
        action=${deleting.length === 1 ? "remove render" : `remove ${deleting.length} renders`}
        stays=${"The file" + (deleting.length === 1 ? " is" : "s are") + " deleted from the game's renders folder. " +
          "Copies already saved to the library stay."}
        onConfirm=${() => deleteRenders(deleting)} onClose=${() => setDeleting(null)} />`}
      ${building && html`<${BuildSheet} images=${building} onClose=${() => setBuilding(null)}
        onBuilt=${(result, then) => { setBuilding(null); onBuilt(result, then); }} />`}
      ${makingFor && html`<${MakeDialog} pictures=${fromRenders(makingFor)} onClose=${() => setMakingFor(null)}
        onMade=${(made) => { setMakingFor(null); onCatalog(made); }} />`}
      ${editing && html`<${EditPicturesDialog} pictures=${editing} onClose=${() => setEditing(null)} />`}
      ${rotating && html`<${RotateDialog} onClose=${() => setRotating(null)}
        source=${{ key: rotating.id, name: rotating.label || `seed ${rotating.seed ?? ""}`.trim(), render: rotating.id, seed: rotating.seed ?? null,
          thumb: api.generate.thumbUrl(rotating.id, 320), step: rotating.label ? `seed ${rotating.seed ?? ""}`.trim() : "" }} />`}
      ${extracting && html`<${ImportSheet} render=${extracting} onClose=${() => setExtracting(null)}
        onDone=${(result, stage = "pick") => { setExtracting(null); onBuilt(result, stage); }} />`}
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
        onBuildClip=${(img, range) => { setOpen(null); setExtracting({ ...img, range }); }}
        onFrameSaved=${(image, frame) => {
          setImages((current) => [...current, image]);
          showBanner.done(`saved frame ${frame + 1} to the gallery`);
        }}
        knownTags=${[...new Set(images.flatMap(tagsOf))]} />`}
    </div>
  `;
}
