// Compose's source drawer: where a layer's pictures come from. Four tabs -- the animations of
// the project's saved sheets (played at their own timing), the host's gallery (a component the
// host passes in, since the gallery is not this library's), the project's frame sets with their
// first frame shown, and files from disk -- and one button that adds the layer. It only
// collects the choice; the stage turns it into a layer (and uploads pictures first).

import type { ComponentType, JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { useFileInput } from "../../ui/file_input.js";
import { dragsFiles } from "../../lib/hooks.js";
import { EmptyState } from "../../ui/empty.js";
import { IconFilm } from "../../ui/icons.js";
import * as api from "./api.js";
import { FrameStrip } from "./compose_strip.js";
import { sourceLabel } from "./compose_model.js";
import type { ComposeData, ComposeSet } from "./compose_model.js";
import { Select } from "../../ui/select.js";
import { TabPanel, Tabs, usePanelId } from "../../ui/tabs.js";
import { t, tn } from "../../lib/i18n.js";

const tabs = (): [string, string][] => [["sheets", t("sheets")], ["gallery", t("assets")], ["sets", t("frame sets")], ["file", t("file")]];

// A picture picked for a layer: from the gallery (a URL) or from disk (a File).
export type PicturePick = { key: string; label: string; src: string | File };
// What the drawer adds: a sheet animation, a frame set (a window of it), or pictures.
export type LayerSource =
  | { kind: "animation"; name: string; point: string }
  | { kind: "set"; name: string; use: number[] | null; point: string }
  | { kind: "images"; pictures: PicturePick[]; point: string };
// The host's gallery tab: the pictures picked, by key, and a pick toggled.
export type GalleryTab = ComponentType<{ picked: Set<string>; onToggle: (pick: PicturePick) => void }>;

// The image files in a drop or a file input, as picks the drawer lists.
export const filesOf = (list: FileList | File[]): PicturePick[] =>
  [...list].filter((file) => file.type.startsWith("image/")).map((file) => ({ key: `f:${file.name}:${file.size}`, label: file.name, src: file }));

// "6 · 10 fps", "1 · still": a sheet animation's frames and pace, as its row says them.
export function pace({ count, ms }: { count: number; ms?: number }): string {
  if (count < 2 || !ms) return `${count} · still`;
  return `${count} · ${Math.round((count * 10000) / ms) / 10} fps`;
}

type SourceDrawerProps = {
  data: ComposeData; sheet: string; Gallery?: GalleryTab | null; replacing: boolean;
  onAdd: (source: LayerSource) => void; onClose: () => void;
};

// What is picked in the drawer: the tab, the pictures, the set or animation, its window, the point.
function useSourcePicks(data: ComposeData, hasGallery: boolean) {
  const animations = data.sets.filter((entry) => entry.kind === "animation");
  const sets = data.sets.filter((entry) => entry.kind !== "animation");
  const [tab, setTab] = useState(animations.length ? "sheets" : hasGallery ? "gallery" : "sets");
  const [pictures, setPictures] = useState<PicturePick[]>([]);
  const [chosen, setChosen] = useState<string | null>(null);
  const [range, setRange] = useState<number[] | null>(null);
  const [point, setPoint] = useState(data.base.points.includes("hand") ? "hand" : data.base.points[0] || "");
  const toggle = (pick: PicturePick) =>
    setPictures((now) => (now.some((p) => p.key === pick.key) ? now.filter((p) => p.key !== pick.key) : [...now, pick]));
  const addFiles = (list: FileList | File[]) =>
    setPictures((now) => [...now, ...filesOf(list).filter((file) => !now.some((p) => p.key === file.key))]);
  const set = sets.find((entry) => entry.name === chosen) || null;
  const animation = animations.find((entry) => entry.name === chosen) || null;
  return { animations, sets, tab, setTab, pictures, toggle, addFiles, chosen, setChosen, range, setRange, point, setPoint, set, animation };
}

type Picks = ReturnType<typeof useSourcePicks>;

// Pictures win over a set when both were picked on the way; the footer says which it will use.
function summaryOf({ tab, animation, set, range, pictures }: Picks, sheet: string): string {
  if (tab === "sheets") {
    return animation ? t("{name}: its own frames and timing, over the base", { name: sourceLabel(animation.name, sheet) }) : t("pick a sheet animation");
  }
  if (tab === "sets") {
    if (!set) return t("pick a frame set");
    return range
      ? t("{name}, frames {first}–{last} of {count}", { name: set.name, first: range[0] + 1, last: range[1] + 1, count: set.count })
      : t("{name}, all {count} frames", { name: set.name, count: set.count });
  }
  return pictures.length
    ? tn(pictures.length, "{n} picture: one layer, frames in this order", "{n} pictures: one layer, frames in this order")
    : t("pick one or more pictures");
}

// The source the picks make, or null while there is none to add.
function sourceOf({ tab, animation, set, range, pictures, point }: Picks): LayerSource | null {
  if (tab === "sheets") return animation ? { kind: "animation", name: animation.name, point } : null;
  if (tab === "sets") return set ? { kind: "set", name: set.name, use: range, point } : null;
  return pictures.length > 0 ? { kind: "images", pictures, point } : null;
}

export function SourceDrawer({ data, sheet, Gallery, replacing, onAdd, onClose }: SourceDrawerProps): JSX.Element {
  const picks = useSourcePicks(data, !!Gallery);
  const [isOver, setOver] = useState(false);
  const { tab, setTab, pictures, toggle, addFiles } = picks;
  const files = useFileInput(addFiles, { accept: "image/*", multiple: true, label: t("choose image files") });
  const source = sourceOf(picks);
  const panel = usePanelId();
  return (
    <div class="cs-drawer" role="region" aria-label={replacing ? t("replace the source") : t("add a layer")}
        onDragOver={(e) => { if (dragsFiles(e)) { e.preventDefault(); setOver(true); } }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => { e.preventDefault(); setOver(false); setTab("file"); addFiles(e.dataTransfer!.files); }}>
      <div class="cs-head"><b>{replacing ? t("replace the source") : t("add a layer")}</b>
        <button type="button" class="btn text small" onClick={onClose}>{t("close")}</button></div>
      <Tabs label={t("where the pictures come from")} className="cs-tabs" value={tab} tabs={tabs().filter(([key]) => key !== "gallery" || Gallery)} onChange={setTab} panel={panel} />
      <TabPanel panel={panel} value={tab}>
      {tab === "sheets" && <SheetsTab picks={picks} sheet={sheet} />}
      {tab === "gallery" && Gallery && <Gallery picked={new Set(pictures.map((p) => p.key))} onToggle={toggle} />}
      {tab === "sets" && <SetsTab picks={picks} />}
      {tab === "file" && <div class={"cs-drop" + (isOver ? " over" : "")}>
        <button type="button" class="btn tonal small" onClick={files.choose}>{t("choose files…")}</button>
        {files.input}
        <span class="note">{t("or drop them anywhere on this panel")}</span>
      </div>}
      </TabPanel>
      {(tab === "gallery" || tab === "file") && pictures.length > 0 && <div class="cs-picked" role="group" aria-label={t("picked pictures")}>
        {pictures.map((p, i) => <button key={p.key} type="button" class="cs-pic" title={t("{name} — click to leave it out", { name: p.label })}
            onClick={() => toggle(p)}><span class="tl-num">{i + 1}</span><span class="cs-name">{p.label}</span></button>)}
      </div>}
      <div class="cs-foot">
        <span class="note">{summaryOf(picks, sheet)}</span>
        {!replacing && <Select label={t("ride")} title={t("the point of the base it rides")} value={picks.point}
          options={data.base.points.length ? data.base.points : [picks.point || "hand"]} onChange={(e) => picks.setPoint(e.currentTarget.value)} />}
        <button type="button" class="btn filled" disabled={!source} onClick={() => { if (source) onAdd(source); }}>{replacing ? t("replace") : t("add layer")}</button>
      </div>
    </div>
  );
}

// The sheet animations, grouped by the sheet they are on.
function SheetsTab({ picks, sheet }: { picks: Picks; sheet: string }): JSX.Element {
  const { animations, chosen, setChosen } = picks;
  const owners = [...new Set(animations.map((entry) => entry.sheet))];
  return (
    <div class="cs-anims" role="listbox" aria-label={t("sheet animations")}>
      {animations.length === 0 ? <EmptyState inline icon={IconFilm} title={t("no sheet animations yet")}>{t("Make one on a set's sheet, and it will be here.")}</EmptyState> : null}
      {owners.map((owner) => <div key={owner} class="cs-group stack gap-4" role="group" aria-label={owner || sheet}>
        <span class="cs-owner">{owner || sheet}</span>
        {animations.filter((entry) => entry.sheet === owner).map((entry) => <AnimationOption key={entry.name} entry={entry}
          isChosen={entry.name === chosen} onChoose={() => setChosen(entry.name)} />)}
      </div>)}
    </div>
  );
}

type AnimationOptionProps = { entry: ComposeSet; isChosen: boolean; onChoose: () => void };

function AnimationOption({ entry, isChosen, onChoose }: AnimationOptionProps): JSX.Element {
  return (
    <button type="button" role="option"
        aria-selected={isChosen} class={"cs-anim" + (isChosen ? " on" : "")} onClick={onChoose}>
      <img src={api.compose.layerUrl(entry.name, 0)} alt="" loading="lazy" draggable={false} />
      <span class="cs-name">{entry.animation}</span>
      <span class="count">{pace(entry)}</span>
    </button>
  );
}

// The project's other frame sets, each with its first frame, and the chosen one's window.
function SetsTab({ picks }: { picks: Picks }): JSX.Element {
  const { sets, set, chosen, setChosen, range, setRange } = picks;
  return (
    <>
      <div class="cs-sets">
        {sets.length === 0 ? <EmptyState inline icon={IconFilm} title={t("no other frame set")}>{t("Make or import one, and it will be here.")}</EmptyState> : null}
        {sets.map((entry) => <button key={entry.name} type="button" class={"cs-tile" + (entry.name === chosen ? " on" : "")}
            aria-pressed={entry.name === chosen} onClick={() => { setChosen(entry.name); setRange(null); }}>
          <img src={api.compose.layerUrl(entry.name, 0)} alt="" loading="lazy" draggable={false} />
          <span class="cs-name">{sourceLabel(entry.name)}</span>
          <span class="count">{tn(entry.count, "{n} frame", "{n} frames")}{entry.points.length ? ` · ${entry.points.join(", ")}` : ""}</span>
        </button>)}
      </div>
      {set && set.count > 1 && <FrameStrip set={set.name} count={set.count}
          range={range || [0, set.count - 1]} onRange={(first, last) => setRange(first === 0 && last === set.count - 1 ? null : [first, last])} />}
    </>
  );
}
