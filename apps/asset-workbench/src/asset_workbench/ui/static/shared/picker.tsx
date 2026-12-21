// The one way to choose pictures from what the workbench holds. Every picker is this body in a
// different place: a dialog's two panes (D18: the grid on the left, the picture pointed at and its
// prompt on the right; PickerDialog is the modal around it) or `inline` (in a drawer or a step). It brings
// the same pieces everywhere: where the pictures are (renders, library, frame sets, a file from
// disk) as tabs, the filter bar, the tile (ImageTile pick), the S / M / L size, the enlarge view,
// and the pane. A picker only says what it wants: single or several in click order, which
// pictures are refused, and what a click does. It only picks; the caller holds the choice.
//
// What a place holds and how a tab groups and words it is picker_model.ts's; the tabs, the grid
// and the tiles are picker_parts.tsx's; the file from disk is picker_disk.tsx's.

import type { ComponentChildren, JSX } from "preact";
import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogFoot } from "../ui/dialog_foot.js";
import * as api from "../lib/api.js";
import { Lightbox } from "./lightbox.js";
import type { LightboxItem, MarkChange } from "./lightbox.js";
import { NO_SCOPE, applyScope } from "./gallery_scope.js";
import { PickDetail, usePointed } from "./pickdetail.js";
import { TwoPane } from "../ui/two_pane.js";
import { usePanelId } from "../ui/tabs.js";
import { sourceOf } from "./sources.js";
import { thumbRef } from "./thumb.js";
import { tileClass, useTileSize } from "./tilesize.js";
import { useShown } from "../lib/show_parts.js";
import { applyFilter, NO_FILTER } from "./filter_bar.js";
import { groupsOf, ofLibrary, ofRenders, ofSets } from "./picker_model.js";
import type { CustomPlace, PickerItem } from "./picker_model.js";
import { PickerLines, PickerMain, PickerPlaces, PickerSources, PickerTop } from "./picker_parts.js";
import type { PickerView, SideEntry, Unread } from "./picker_parts.js";
import { imageFileOf } from "./picker_disk.js";
import { heldRenders } from "./renders.js";
import { useAnswer, useFileDrop } from "../lib/hooks.js";
import type { AnswerState } from "../lib/hooks.js";

export { nameOf } from "./picker_model.js";
export type { PickerItem } from "./picker_model.js";
export { readImageFile } from "./picker_disk.js";
export type { ReadFile } from "./picker_disk.js";

const NO_KEPT = new Set<string>();

// Lists a caller already holds, used instead of asking the server again.
type GivenPictures = { renders?: ReadonlyArray<Schema<"Render">> | null; library?: ReadonlyArray<Schema<"LibraryEntry">> | null };
type Held = { renders: PickerItem[] | null; library: PickerItem[] | null; frameset: PickerItem[] | null; all: PickerItem[] | null };

type Pictures = { held: Held; unread: Partial<Record<keyof Held, Unread>> };

// A read the picker asks only when it offers the place and the caller holds no list of its own.
const askIf = <T,>(asked: boolean, ask: () => Promise<T>) => () => (asked ? ask() : null);
const unreadOf = <T,>(read: AnswerState<T>): Unread | undefined => (read.error && !read.answer ? { error: read.error, retry: read.reload } : undefined);

// The pictures of each place the picker offers. A caller that already holds a list (the generate step's
// renders, the catalog's live library) passes it in `given`, and it is used instead of asking again.
// Each is null until it has loaded, and stays null when it could not be: `unread` says why, and the
// grid offers to try again.
function usePictures(places: ReadonlyArray<string>, given: GivenPictures = {}): Pictures {
  const renders = useAnswer(askIf(places.includes("renders") && !given.renders, () => heldRenders().then((answer) => answer.images)), []);
  const library = useAnswer(askIf(places.includes("library") && !given.library, () => api.library.list()
    .then((answer) => answer.entries.filter((entry) => entry.exists !== false))), []);
  const sets = useAnswer(askIf(places.includes("frameset"), () => api.catalog.framesets().then((answer) => ofSets(answer.projects))), []);
  const held: Held = {
    renders: given.renders ? ofRenders(given.renders) : renders.answer && ofRenders(renders.answer),
    library: given.library ? ofLibrary(given.library) : library.answer && ofLibrary(library.answer),
    frameset: sets.answer,
    all: null,
  };
  if (held.library && held.renders) held.all = [...held.library, ...held.renders];
  return { held, unread: { renders: unreadOf(renders), library: unreadOf(library), frameset: unreadOf(sets), all: unreadOf(renders) ?? unreadOf(library) } };
}

type UsePickerViewOptions = { places: ReadonlyArray<string>; pictures: Record<string, PickerItem[] | null>; first: string | null; place: string };

// Which place is open, its filter and scope, the tile size, the parts the tiles show and the
// picture enlarged. It opens on whichever place has something, unless the person already chose.
function usePickerView({ places, pictures, first, place }: UsePickerViewOptions) {
  const [tab, setTab] = useState(first || places[0]);
  const isTouched = useRef(false);
  const [filter, setFilter] = useState(NO_FILTER);
  const [scope, setScope] = useState(NO_SCOPE);
  const [open, setOpen] = useState<number | null>(null);
  const [size, setSize] = useTileSize(place, "global");
  const parts = useShown("tiles", "pickers").on;
  useEffect(() => {
    if (isTouched.current || first) return;
    const asked = places.filter((id) => id !== "disk");
    const loaded = asked.filter((id) => pictures[id] !== null);
    if (loaded.length !== asked.length) return;
    const withPictures = loaded.find((id) => (pictures[id] || []).length > 0);
    if (withPictures && (pictures[places[0]] || []).length === 0) setTab(withPictures);
  }, [pictures.renders, pictures.library, pictures.frameset]);
  const choose = (id: string) => { isTouched.current = true; setTab(id); setFilter(NO_FILTER); setScope(NO_SCOPE); setOpen(null); };
  return { tab, choose, filter, setFilter, scope, setScope, open, setOpen, size, setSize, parts };
}

// Whether the places show as tabs (or the side list): more than one, from disk aside in a dialog,
// where it is a button.
const hasTabs = (places: ReadonlyArray<string>, side: unknown, inline: boolean): boolean =>
  !!side || places.filter((id) => inline || id !== "disk").length > 1;

type PickerBodyProps = {
  places: ReadonlyArray<string>;
  given?: GivenPictures;
  keep?: ((item: PickerItem) => boolean) | null;
  refuse?: ((item: PickerItem) => string | null | undefined | false) | null;
  chosen?: ReadonlyArray<string>;
  multi?: boolean;
  onClick: (item: PickerItem, event: MouseEvent, shown: PickerItem[]) => void;
  onUse?: ((item: PickerItem) => void) | null;
  detail?: boolean;
  starredFirst?: boolean;
  recent?: ((tab: string, items: PickerItem[]) => PickerItem[]) | null;
  onTake?: ((file: File) => void) | null;
  onMark?: ((item: LightboxItem, change: MarkChange) => void) | null;
  useLabel?: string;
  heading?: string;
  place?: string;
  inline?: boolean;
  shelf?: boolean;
  noteOf?: ((item: PickerItem) => string | null) | null;
  onHold?: ((item: PickerItem) => (event: DragEvent) => void) | null;
  empty?: Record<string, string>;
  custom?: Record<string, CustomPlace>;
  side?: ReadonlyArray<SideEntry> | null;
  first?: string | null;
  aside?: ComponentChildren;
};

// A drop of image files on the left pane of a picker that offers "from disk" (D18): each file goes
// to `onTake`, as a paste's does; one picture's picker takes the first.
function usePaneDrop(onTake: ((file: File) => void) | null, multi: boolean, isOn: boolean) {
  return useFileDrop((files) => (multi ? files : files.slice(0, 1)).forEach((file) => onTake && onTake(file)), !isOn || !onTake);
}

// ---- the body ----------------------------------------------------------------------------------------
//
// A dialog's whole body, two panes (D18, approved 2026-12-19): on the left the bar as two plain lines,
// where from (the places as tabs; "disk" is a "from disk…" button that opens the system's window, and
// image files dropped on the pane are taken as from disk, as a paste is) and then search · filter ·
// view, the grid under them; on the right the picture pointed at or chosen and its prompt, then `aside`.
// Put it in a `Dialog size="tool"` (PickerDialog). `inline`, it is a short box in a drawer or a step:
// the tabs over the grid, and no right column.
//
//   places       which places, in order: "renders", "library", "frameset", "disk"
//   given        lists the caller already holds ({renders, library}), instead of asking the server
//   keep(item)   false hides an item (an animation is not a picture)
//   refuse(item) a reason, and the tile is greyed and cannot be chosen
//   chosen       the keys chosen, in order; `multi` numbers them
//   onClick(item, event)   a click on a tile; onUse(item) a double click or Enter, for pickers that
//                          choose first and use after
//   shelf        with `inline`, the shape of a shelf beside a canvas (shelf.tsx): the places are one
//                switch, among them "all" (the assets, then the renders), and the tiles one size
//   noteOf(item) a word more under a tile ("on this board"); onHold(item) its dragstart
//   detail       inline only: the pane beside the grid that reads the prompt of the picture pointed at
//   starredFirst the library tab leads with its starred
//   recent(tab, items)     items to offer again above the grid
//   onTake(file) a file from disk; onMark(item, change) the enlarge view may star a library entry
//   place        where the S / M / L size is remembered (a dialog and an inline picker differ)
//   custom       more places the caller fills: {id: {label, items}}, items as the picker's own
//                (`from`, `id`, `key`), null while they load
//   side         the places as a side list at the left of the left pane instead of tabs (references
//                canvas B2): ids, and {head} for a group's head
//   first        the place to open on, when not the first of `places`
//   aside        under the picture in the right column (what is picked, the dialog's error)
export function PickerBody(props: PickerBodyProps): JSX.Element {
  const { places, given, keep = null, chosen = [], multi = false, onClick, onUse = null, starredFirst = false, recent = null,
    onTake = null, onMark, useLabel, heading, place = "picker", inline = false, shelf = false, custom = {}, side = null, first = null, aside = null } = props;
  const { held, unread } = usePictures(places, given);
  const panel = usePanelId();
  const pictures: Record<string, PickerItem[] | null> = { ...held, ...Object.fromEntries(Object.entries(custom).map(([id, own]) => [id, own.items])) };
  const view = usePickerView({ places, pictures, first, place });
  const pointed = usePointed(Object.values(pictures).flat().filter((item): item is PickerItem => !!item));
  const [isDropOver, drop] = usePaneDrop(onTake, multi, !inline && places.includes("disk"));
  const kept = (items: PickerItem[]) => items.filter((item) => !keep || keep(item));
  const all = kept(pictures[view.tab] || []);
  const narrowed = view.tab === "renders" ? applyScope(all, view.scope, NO_KEPT) : all;
  const shown: PickerItem[] = applyFilter(narrowed, view.filter);
  const groups = groupsOf(view.tab, shown, starredFirst);
  const flat = groups.flatMap((group) => group.items);
  const picker: PickerView = {
    ...view, all, narrowed, shown, groups, chosen, multi, pointed,
    isLoading: pictures[view.tab] === null,
    unread: unread[view.tab as keyof Held] ?? null,
    panel: !shelf && hasTabs(places, side, inline) ? panel : null,
    lead: recent ? recent(view.tab, all) : [],
    counted: (id: string) => (pictures[id] ? ` ${kept(pictures[id] || []).length}` : ""),
    handleClick: (item: PickerItem, event: MouseEvent) => { pointed.clicked(item.key); onClick(item, event, flat); },
    enlarge: (item: PickerItem) => view.setOpen(flat.indexOf(item)),
    isDropOver,
  };
  const body = (
    <div class={"pkr " + tileClass(view.size) + (inline ? " inline" : "") + (shelf ? " on-shelf" : "")} {...(inline ? {} : drop)}
      onPaste={onTake ? (event) => { const file = imageFileOf(event); if (file) { event.preventDefault(); onTake(file); } } : undefined}
      onKeyDown={onUse ? (event) => {
        if (event.key === "Enter" && pointed.shown && (event.target as HTMLElement).closest(".ptile-pick")) { event.preventDefault(); onUse(pointed.shown); }
      } : undefined}>
      {shelf ? <PickerSources picker={picker} options={props} /> : inline ? <PickerTop picker={picker} options={props} /> : <PickerLines picker={picker} options={props} />}
      <PickerMain picker={picker} options={props} />
      {view.open !== null && <PickerLightbox items={flat} open={view.open} onOpen={view.setOpen} heading={heading} onMark={onMark} onUse={onUse} useLabel={useLabel} />}
    </div>
  );
  if (inline) return body;
  const main = side ? <div class="pkr-sided"><PickerPlaces picker={picker} options={props} />{body}</div> : body;
  return <TwoPane main={main} side={<><PickDetail img={pointed.shown} />{aside}</>} />;
}

type PickerLightboxProps = {
  items: PickerItem[];
  open: number;
  onOpen: (index: number | null) => void;
  heading?: string;
  onMark?: ((item: LightboxItem, change: MarkChange) => void) | null;
  onUse: ((item: PickerItem) => void) | null;
  useLabel?: string;
};

// The enlarge view over the tiles shown; a library entry can be starred there when the caller marks.
function PickerLightbox({ items, open, onOpen, heading, onMark, onUse, useLabel }: PickerLightboxProps): JSX.Element | null {
  const viewed = items.map((item) => ({
    ...item, src: sourceOf(item.from).imageUrl(thumbRef(item)), entryId: item.from === "library" ? item.id : undefined,
  }));
  if (viewed.length === 0) return null;
  return (
    <Lightbox items={viewed} index={Math.min(open, viewed.length - 1)}
      onIndex={onOpen} onClose={() => onOpen(null)} heading={heading} place="pickers"
      onMark={onMark && viewed.every((item) => item.entryId) ? onMark : undefined}
      onUse={onUse ? (item) => { onOpen(null); const used = items.find((one) => one.key === item.key); if (used) onUse(used); } : undefined}
      useLabel={useLabel} />
  );
}

// ---- the shells ------------------------------------------------------------------------------------

type PickerDialogProps = {
  title: string;
  label?: string;
  onClose: () => void;
  busy?: boolean;
  scrimClass?: string;
  children?: ComponentChildren;
};

// A modal around a picker (D18): a tool's size, its title, then `children`: the body (its two panes)
// and the dialog's DialogFoot. `label` names it when the title says more; `busy` holds it while the
// choice is sent; `scrimClass` reaches the Dialog for a picker stacked on another.
export function PickerDialog({ title, label, onClose, busy = false, scrimClass = "", children }: PickerDialogProps): JSX.Element {
  return (
    <Dialog size="tool" label={label || title} className="picker" scrimClass={scrimClass} locked={busy} onClose={onClose}>
      <DialogHeader title={title} onClose={onClose} />
      {children}
    </Dialog>
  );
}

type PickOneDialogProps = Omit<PickerBodyProps, "onClick" | "multi" | "inline"> & {
  title: string;
  onPick: (item: PickerItem) => void;
  onClose: () => void;
};

// One picture chosen in a modal: a click picks it, and the caller closes the dialog when it is
// done with it (at once, or once the picture is kept), so the foot is only cancel. The start
// image's picker (ImagePicker), match size's reference.
export function PickOneDialog({ title, onPick, onClose, ...body }: PickOneDialogProps): JSX.Element {
  return (
    <PickerDialog title={title} onClose={onClose}>
      <PickerBody {...body} onClick={(item) => onPick(item)} />
      <DialogFoot onCancel={onClose} />
    </PickerDialog>
  );
}
