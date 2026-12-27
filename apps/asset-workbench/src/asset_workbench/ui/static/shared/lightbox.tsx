// The enlarge view: one render at full size beside what it was rendered with. A clip
// plays in a <video> and a track in an <audio>, with the same panel beside them.
// `Lightbox` takes ready items; `RenderLightbox` looks a render's items up by id,
// for the places that only know ids (the job panel).
//
// One viewer for every asset (assets canvas 2026-10-31, 7B): details (make from this, then folds for
// file, metadata, tags, prompt, negative prompt, parameters), history, made from and more like this. A place that names itself
// (`place`) shows the sections it chose (lib/show_parts.js), changed from the eye in the head;
// a section with nothing to say is left out rather than shown empty. The details tab is
// lightbox_details.tsx's.

import type { JSX } from "preact";
import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { t, w } from "../lib/i18n.js";
import { useSelfPress } from "../lib/hooks.js";
import { ROWS, useShown } from "../lib/show_parts.js";
import { TabPanel, Tabs, usePanelId } from "../ui/tabs.js";
import { useBanner } from "../ui/banner.js";
import { mediaOf, unitOf } from "./pipeline_kind.js";
import { Media } from "./media.js";
import { playerKey } from "./player_keys.js";
import { History } from "./history.js";
import * as api from "../lib/api.js";
import { useKeys, isOnControl } from "../lib/keys.js";
import { defineKeys, handle } from "../lib/keymap.js";
import { clamp } from "../lib/format.js";
import { StageNav, useViewerKeys, ViewerShell } from "./viewer_shell.js";
import { ViewerPage } from "./viewer_page.js";
import { indexById } from "../lib/collections.js";
import { tagsOf } from "./filter_bar.js";
import { useMarked } from "./marks.js";
import { DetailsTab, MoreCard } from "./lightbox_details.js";
import { useViewerFolds } from "./viewer_folds.js";
import type { ViewerFolds } from "./viewer_folds.js";
import type { MoreTo } from "./lightbox_details.js";
import { useRendersOf } from "./renders.js";
import type { HeldRender } from "./renders.js";
import { LightboxFoot, LightboxTools, ShowSectionsMenu } from "./lightbox_tools.js";
import type { LightboxItem, MarkChange, SuggestTarget } from "./lightbox_details.js";
import type { ClipBuildRange } from "./clip_player.js";
import type { MakeOffer } from "./make_block.js";
import { TurnStage } from "./lightbox_turn.js";
import { CompareStage, CompareSwitch, useViewerCompare } from "./lightbox_compare.js";
import type { CompareTarget, ViewerCompare } from "./lightbox_compare.js";
import type { TurnTarget } from "./use_turn.js";
import type { OpenTarget } from "./open_in.js";
import type { ItemAction } from "./item_menu.js";

export type { LightboxItem, MarkChange } from "./lightbox_details.js";

// The lightbox's own keys, in the viewer scope (viewer_shell.tsx has the shared ones).
defineKeys("viewer", {
  use: { keys: ["enter"], label: t("use"), fixed: true },
  keep: { keys: ["k"], label: t("keep") },
  remove: { keys: ["delete", "backspace"], label: t("remove") },
  star: { keys: ["s"], label: t("star") },
  more: { keys: ["m"], label: t("more like this") },
  tags: { keys: ["t"], label: t("tags") },
  compare: { keys: ["c"], label: w("before / after"), when: w("a picture made from another") },
});

// Every section, for a viewer no place named (the job panel's).
const EVERY = new Set<string>(ROWS.viewer.map(([id]) => id));

// What a place adds when the viewer is a page in its window (viewer_page.tsx): the picture's name,
// its views and the head's actions, what stands under the picture, the bar at the foot, and what
// makes one more of it (`why` it cannot be, or null).
export type LightboxPage = { title: string; views?: Children; actions?: Children; under?: Children; foot?: Children; again?: { why: string | null; open: () => void } | null };

// The item a history is of.
type HistoryTarget = { kind: string; id: string; project?: string | null };


// `T` is the caller's item: what each callback is handed back is one of `items`, as given.
type LightboxProps<T extends LightboxItem = LightboxItem> = {
  items: T[];
  index: number;
  onIndex: (index: number) => void;
  onClose: () => void;
  onKeep?: ((item: T) => void) | null;
  kept?: boolean;
  onMark?: ((item: T, change: MarkChange) => void) | null;
  onUse?: ((item: T) => void) | null;
  onMore?: ((item: T) => void) | null;
  // Where "more like this" puts the row: the pipeline that made it, and the tab.
  moreTo?: ((item: T) => MoreTo | null) | null;
  onDelete?: ((item: T) => void) | null;
  historyOf?: ((item: T) => HistoryTarget) | null;
  madeFromOf?: ((item: T) => CompareTarget | null) | null;
  editorOf?: ((item: T) => OpenTarget | null) | null;
  alsoOf?: ((item: T) => ItemAction[]) | null;
  makeOf?: ((item: T) => MakeOffer | null) | null;
  turnOf?: ((item: T) => TurnTarget | null) | null;
  knownTags?: string[];
  suggestOf?: ((item: T) => SuggestTarget) | null;
  useLabel?: string;
  heading?: string;
  onBuildClip?: ((item: T, range: ClipBuildRange) => void) | null;
  onFrameSaved?: ((image: unknown, frame: number) => void) | null;
  place?: string | null;
  page?: LightboxPage | null;
};

// m and t switch to the tab their control is on (t opens the tags' fold too); focus it once
// that tab has painted.
function useTabFocus(folds: ViewerFolds) {
  const [tab, setTab] = useState("details");
  const tagInput = useRef<HTMLInputElement | null>(null);
  const moreButton = useRef<HTMLButtonElement | null>(null);
  const isFocusingMore = useRef(false);
  const isFocusingTag = useRef(false);
  useEffect(() => {
    if (isFocusingMore.current && tab === "more" && moreButton.current) moreButton.current.focus();
    if (isFocusingTag.current && tab === "details" && tagInput.current) tagInput.current.focus();
    isFocusingMore.current = isFocusingTag.current = false;
  }, [tab, folds.isOpen("tags")]);
  const showMore = () => {
    isFocusingMore.current = true;
    setTab("more");
    if (moreButton.current) moreButton.current.focus();
  };
  const showTags = () => {
    setTab("details");
    folds.setOpen("tags", true);
    if (tagInput.current) tagInput.current.focus();
    else isFocusingTag.current = true;
  };
  return { tab, setTab, tagInput, moreButton, showMore, showTags };
}

type TabFocus = ReturnType<typeof useTabFocus>;

// Space and Enter press the button that has the focus; every other key is still the player's.
const pressesControl = (event: KeyboardEvent, key: string): boolean => (key === " " || key === "enter") && isOnControl(event);

// A modal layer: a dialog under the viewer (a picker) hears nothing, Escape included. Typing
// a tag does not step images or toggle the star; Escape still closes.
function useLightboxKeys(props: LightboxProps, item: LightboxItem | undefined, go: (delta: number) => void, focus: TabFocus, compare: ViewerCompare) {
  const { onClose, onUse, onKeep, onDelete, onMark, onMore } = props;
  const own = handle("viewer", {
    // Enter on a focused button already presses it.
    use: (event: KeyboardEvent) => (onUse && item && !isOnControl(event) ? onUse(item) : false),
    keep: () => (onKeep && item ? onKeep(item) : false),
    remove: (event: KeyboardEvent) => { if (!onDelete || !item) return false; event.preventDefault(); onDelete(item); },
    star: () => (onMark && item ? onMark(item, { starred: !item.starred }) : false),
    more: (event: KeyboardEvent) => { if (!onMore) return false; event.preventDefault(); focus.showMore(); },
    tags: (event: KeyboardEvent) => { if (!onMark) return false; event.preventDefault(); focus.showTags(); },
    compare: () => compare.toggle(),
  });
  useViewerKeys({ onClose, step: go, active: !!item, inPlace: !!props.page, onUp: (_event, key) => { if (key === " ") compare.hold(false); }, keys: (event, key) => {
    // Held on a picture's page, space shows what it was made from.
    if (props.page && key === " " && compare.source && !isOnControl(event)) { event.preventDefault(); compare.hold(true); return true; }
    // The player on the stage first: space plays; a clip's , . [ ] step and set its range.
    if (!pressesControl(event, key) && playerKey(event, key)) return true;
    return own(event, key);
  } });
}

// One part of the panel at a time; a tab the caller gave no way to fill is not offered.
function tabsOf({ historyOf, onMore }: LightboxProps, shown: Set<string>): [string, string][] {
  return [["details", t("details")],
    ...(historyOf && shown.has("history") ? [["history", t("history")] as [string, string]] : []),
    ...(historyOf && shown.has("made_from") ? [["made_from", t("made from")] as [string, string]] : []),
    ...(onMore && shown.has("more") ? [["more", t("more like this")] as [string, string]] : [])];
}

// The switch for a picture made from another, on the strip under it.
const switchOf = (compare: ViewerCompare) => (compare.source ? <CompareSwitch compare={compare} /> : null);

type LightboxStageProps = { item: LightboxItem; props: LightboxProps; compare: ViewerCompare };

function LightboxStage({ item, props, compare }: LightboxStageProps): JSX.Element {
  const { items, index, onIndex, onClose, onBuildClip, onFrameSaved } = props;
  const showBanner = useBanner();
  const turning = props.turnOf ? props.turnOf(item) : null;
  const src = item.fullSrc || item.src;
  const compared = <CompareStage src={src} compare={compare} />;
  const stagePress = useSelfPress(onClose);
  return (
    <div class="lbx-stage" {...(props.page ? {} : stagePress)}>
      {turning ? <TurnStage key={item.id} item={item} target={turning} compared={compare.shown !== "this" ? compared : null} extra={switchOf(compare)} />
        : compare.shown !== "this" ? compared : <Media item={item} src={src} className="lbx-img" song={true}
        clip={{ onBuild: onBuildClip && ((_clip, range) => onBuildClip(item, range)), onSaved: onFrameSaved,
          onError: (error) => showBanner.error(error) }} />}
      {!turning && compare.source && <div class="turn-strip" onClick={(event) => event.stopPropagation()}>{switchOf(compare)}</div>}
      <StageNav index={index} last={items.length - 1} onGo={(at) => onIndex(at)} />
    </div>
  );
}

// What the still on the stage was made from is asked of: the item its history names, or the
// caller's own way when it has no history tab (a render's viewer); a clip or a track has none.
function compareTarget(item: LightboxItem | undefined, { historyOf, madeFromOf }: LightboxProps): CompareTarget | null {
  if (!item || mediaOf(item) !== "image") return null;
  return historyOf ? historyOf(item) : madeFromOf ? madeFromOf(item) : null;
}

// items: [{src, fullSrc, prompt, seed, params, starred, tags}], index into it.
// onKeep/kept are passed only by the stage that owns a keep selection (the
// gallery), and onMark(item, change) by one that can star and tag; knownTags are
// the tags used elsewhere, offered when adding one. suggestOf(item) names a picture for describe's
// tag suggestions ({render_id} or {library_id}); without it the tags have no "suggest tags".
// onUse(item) adds a button (labelled useLabel) and Enter, for a picker that opens the viewer to choose;
// heading replaces the "image" in the title ("portrait of Fox Girl · 1 of 8").
// historyOf(item) names the item for its history ({kind, id, project?}); without it the panel has none.
// editorOf(item) names the image for opening in another program ({kind, id}, or null); without it there is no such button.
// alsoOf(item) adds the workbench's own actions to its ⋯ menu (shared/item_menu.tsx), before remove….
// makeOf(item) says what the item can become ({subjects, context, onCatalog, onEdit},
// shared/make_list.tsx): the "change it · make from it" block at the top of the details tab
// (make_block.tsx); one picked closes the viewer first.
// madeFromOf(item) names a still for its before / after when there is no historyOf; with either, a
// still made from another picture gets the switch on its stage (lightbox_compare.tsx).
// turnOf(item) names a still picture for the quick turn on the stage ({id, label, replaceWhy,
// onKept, onEditor}, use_turn.ts), or null; without it the picture has no turn strip.
// onDelete(item) adds a delete button and the Delete key; the caller asks first and does the work.
// onBuildClip(item, {start, end}) and onFrameSaved(image) give a clip's player its decode frames…
// and save this frame buttons
// (shared/clip_player.tsx).
// page makes it a page in the place's window instead of a viewer over it (viewer_page.tsx).
// place names the place it opens in ("assets", "pickers"): its sections are that place's choice,
// with the eye in the head to change them; without one every section is shown.
function LightboxOf(props: LightboxProps): JSX.Element | null {
  const { items, index, onIndex, onClose, onKeep, kept, onMark, onUse, heading = "", useLabel = t("use this"), place = null, page = null } = props;
  const item = items[index];
  const shownHere = useShown("viewer", place || "assets");
  const shown: Set<string> = place ? shownHere.on : EVERY;
  const folds = useViewerFolds();
  const focus = useTabFocus(folds);
  const panelId = usePanelId();
  const compare = useViewerCompare(compareTarget(item, props));
  useLightboxKeys(props, item, (delta) => onIndex(clamp(index + delta, 0, items.length - 1)), focus, compare);
  if (!item) return null;
  const tabs = tabsOf(props, shown);
  const shownTab = tabs.some(([id]) => id === focus.tab) ? focus.tab : "details";
  const menu = place && <ShowSectionsMenu shown={shown} shownHere={shownHere} without={page ? ["make"] : []} />;
  const count = t("{n} of {count}", { n: index + 1, count: items.length });
  const stage = <LightboxStage item={item} props={props} compare={compare} />;
  const tools = <LightboxTools item={item} menu={menu} onMark={onMark} editorOf={props.editorOf} alsoOf={props.alsoOf} onDelete={props.onDelete} />;
  const strip = tabs.length > 1 && <Tabs label={t("image details")} tabs={tabs} value={shownTab} onChange={focus.setTab} panel={panelId} />;
  const body = <LightboxPanel props={props} item={item} tab={shownTab} shown={shown} focus={focus} folds={folds} />;
  const panel = strip ? <TabPanel panel={panelId} value={shownTab}>{body}</TabPanel> : body;
  if (page) {
    return <ViewerPage label={t("image details")} title={page.title} count={count} views={page.views} tools={tools} actions={page.actions}
      main={<>{stage}{page.under}</>} foot={page.foot} side={panel} tabs={strip} onBack={onClose} />;
  }
  return (
    <ViewerShell label={t("image details")} main={stage} onClose={onClose} tools={tools} tabs={strip}
      foot={(onUse || (onKeep && !onMark)) && <LightboxFoot item={item} useLabel={useLabel} isKept={!!kept} onUse={onUse} onKeep={onMark ? null : onKeep} />}
      title={`${heading || unitOf(mediaOf(item), 1)} ${heading ? "· " : ""}${count}`}>
      {panel}
    </ViewerShell>
  );
}

export function Lightbox<T extends LightboxItem>(props: LightboxProps<T>): JSX.Element | null {
  // Inside, an item is a LightboxItem: every callback is only ever handed one of `items`, which
  // are T, so the caller's callbacks take what they were given.
  return <LightboxOf {...(props as unknown as LightboxProps)} />;
}

type LightboxPanelProps = { props: LightboxProps; item: LightboxItem; tab: string; shown: Set<string>; focus: TabFocus; folds: ViewerFolds };

// The tab shown. On a page the bar and the views make things of the picture, so the details have
// no "make from this", and keep is in the head.
function LightboxPanel({ props, item, tab, shown, focus, folds }: LightboxPanelProps): JSX.Element | null {
  const { historyOf, onMore, onMark, knownTags = [], suggestOf = null, page = null } = props;
  if (tab === "history" && historyOf) return <History key={item.id} {...historyOf(item)} />;
  if (tab === "made_from" && historyOf) return <History key={item.id + ":back"} {...historyOf(item)} part="back" />;
  if (tab === "more" && onMore) return <MoreCard item={item} to={props.moreTo?.(item) ?? null} onMore={onMore} buttonRef={focus.moreButton} />;
  return <DetailsTab item={item} shown={shown} tagInput={focus.tagInput} knownTags={knownTags} suggestOf={suggestOf}
    isKept={!!props.kept} onKeep={page ? null : props.onKeep} onMark={onMark} again={page?.again}
    make={!page && props.makeOf ? props.makeOf(item) : null} onMakePicked={props.onClose}
    folds={folds} revealTarget={props.editorOf ? props.editorOf(item) : null} />;
}

type RenderLightboxProps = { ids: string[]; id: string; onClose: () => void };

// A render's images by id, in the order given. Fetches their details when opened,
// since the job panel only carries ids; when they cannot be read, the banner says why and the
// viewer says they are gone.
export function RenderLightbox({ ids, id, onClose }: RenderLightboxProps): JSX.Element | null {
  const renders = useRendersOf(ids);
  const all = renders.error ? [] : renders.answer;
  // The one shown by its id: a place in `ids` is another picture's once one before it is gone.
  const [shownId, setShownId] = useState(id);
  const marked = useMarked(all || [], renders.setAnswer, api.generate.mark, useBanner());
  if (all == null) return null;
  const byId = indexById(all);
  const items = ids.filter((each) => byId.has(each)).map((each) => ({ ...(byId.get(each) as HeldRender), src: api.generate.imageUrl(each) }));
  const at = items.findIndex((item) => item.id === shownId);
  // Removed since, or trimmed past the newest 500; say so rather than show a neighbour.
  if (at < 0) return <Gone onClose={onClose} />;
  return (
    <Lightbox items={items} index={at}
      onIndex={(next) => setShownId(items[next].id)} onClose={onClose}
      onMark={(item, change) => marked.apply([item.id], change)}
      madeFromOf={(item) => ({ kind: "render", id: item.id })}
      knownTags={[...new Set(all.flatMap(tagsOf))] as string[]} />
  );
}

function Gone({ onClose }: { onClose: () => void }): JSX.Element {
  useKeys((_event, key) => key === "escape" && (onClose(), true), { modal: true, typing: "escape" });
  return (
    <div class="lbx-scrim" role="dialog" aria-modal="true" aria-label={t("image details")} onClick={onClose}>
      <div class="lbx-gone" role="status">{t("these images are gone: deleted, or no longer on the disk.")}</div></div>
  );
}
