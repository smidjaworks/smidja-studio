// Compare: two to four renders side by side, opened from assets' bulk bar and from a maker's
// results (shared/edit_tiles.tsx, which only looks: no keep and no star are passed).
// "side by side" gives each its own column with keep and star, its seed, and its
// prompt with the words the others do not share marked. "overlaid" lays two pictures over
// each other -- a slider, a flicker, or their difference -- for variants too close to tell
// apart side by side; B steps through the rest of the selection.

import type { JSX } from "preact";
import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { Segmented } from "../ui/toggles.js";
import { Slider } from "../ui/slider.js";
import { KeyHints } from "../ui/key_hints.js";
import { IconCheck } from "../ui/icons.js";
import { isPicture } from "./pipeline_kind.js";
import { Media } from "./media.js";
import type { MediaItem } from "./media.js";
import * as api from "../lib/api.js";
import { usePref } from "../lib/prefs.js";
import { isTyping } from "../lib/keys.js";
import { defineKeys, handle, useKeymap } from "../lib/keymap.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { clamp } from "../lib/format.js";
import { indexById } from "../lib/collections.js";
import { StarButton } from "./star_button.js";
import { t, tc, tn, tw, w } from "../lib/i18n.js";

// The compare view's keys (lib/keymap.ts): the columns' first, the flicker's pause, and Escape.
defineKeys("compare", {
  focus: { keys: ["arrowleft", "arrowright"], label: w("focus a column"), fixed: true },
  keep: { keys: ["k"], label: w("keep") },
  star: { keys: ["s"], label: w("star") },
  drop: { keys: ["x"], label: w("drop it from the comparison") },
  pause: { keys: ["space"], label: w("pause the flicker") },
  close: { keys: ["escape"], label: w("back to assets, selection kept"), fixed: true },
});

const COMPARE_MIN = 2;
const COMPARE_MAX = 4;

// A render compared: its picture or clip, its prompt and seed, and its star.
export type CompareItem = MediaItem & { id: string; prompt?: string | null; seed?: number | null; starred?: boolean | null; src?: string };
type Kept = ReadonlySet<string>;
type OnKeep = (item: CompareItem, keep: boolean) => void;
type OnStar = (item: CompareItem) => void;
// Nothing kept: a comparison that only looks.
const NONE: Kept = new Set();

// A prompt cut into words and what lies between them, each word marked when some other
// prompt in the comparison lacks it. Case and punctuation do not count as a difference.
const norm = (word: string): string => word.toLowerCase().replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, "");
function promptParts(prompt: string | null | undefined, others: ReadonlyArray<string | null | undefined>): Array<{ text: string; isDifferent: boolean }> {
  const sets = others.map((text) => new Set((text || "").split(/\s+/).map(norm).filter(Boolean)));
  return (prompt || "").split(/(\s+)/).filter((part) => part !== "").map((part) => {
    const word = norm(part);
    return { text: part, isDifferent: !!word && sets.some((set) => !set.has(word)) };
  });
}

function Prompt({ item, items }: { item: CompareItem; items: ReadonlyArray<CompareItem> }): JSX.Element {
  const others = items.filter((other) => other.id !== item.id).map((other) => other.prompt);
  return <p class="cmp-prompt">{promptParts(item.prompt, others).map((part, i) =>
    part.isDifferent ? <mark key={i}>{part.text}</mark> : part.text)}</p>;
}

function KeepButton({ isKept, onClick, label }: { isKept: boolean; onClick: () => void; label?: string }): JSX.Element {
  return <button type="button" class={"btn small " + (isKept ? "tonal on" : "filled")} aria-pressed={isKept}
    onClick={onClick}>{isKept ? <><IconCheck size="sm" /> {t("kept")}</> : label || t("keep")}</button>;
}

const srcOf = (item: CompareItem): string => item.src || api.generate.imageUrl(item.id);

type ColumnsProps = {
  items: CompareItem[]; focus: number; onFocus: (at: number) => void; kept: Kept;
  onKeep: OnKeep | null; onStar: OnStar | null; onDrop: (item: CompareItem) => void;
};

// A column's name: its number, and its seed when it has one.
const columnName = (item: CompareItem, n: number): string =>
  (item.seed != null ? t("render {n}, seed {seed}", { n, seed: item.seed }) : tc("compare", "render {n}", { n }));

// An overlay side's tag: "A · seed 42", or just "A" for a picture with no seed (one imported).
const sideTag = (side: "A" | "B", item: CompareItem): string =>
  (item.seed != null ? (side === "A" ? t("A · seed {seed}", { seed: item.seed }) : t("B · seed {seed}", { seed: item.seed })) : side);

function Columns({ items, focus, onFocus, kept, onKeep, onStar, onDrop }: ColumnsProps): JSX.Element {
  return <div class="cmp-cols" style={`grid-template-columns: repeat(${items.length}, minmax(0, 1fr))`}>
    {items.map((item, i) => <section key={item.id} class={"cmp-col" + (i === focus ? " focus" : "")}
      aria-label={columnName(item, i + 1)} onClick={() => onFocus(i)}>
      <div class="cmp-media"><Media item={item} src={srcOf(item)} className="cmp-img" /></div>
      <Prompt item={item} items={items} />
      <div class="cmp-actions">
        {item.seed != null && <span class="mono hint">{t("seed {seed}", { seed: item.seed })}</span>}
        <span class="grow"></span>
        {onStar && <StarButton inline on={!!item.starred} label={tc("compare", "render {n}", { n: i + 1 })} onClick={() => onStar(item)} />}
        {items.length > COMPARE_MIN && <button type="button" class="btn text small"
          onClick={(event) => { event.stopPropagation(); onDrop(item); }}>{t("remove")}</button>}
        {onKeep && <KeepButton isKept={kept.has(item.id)} onClick={() => onKeep(item, !kept.has(item.id))} />}
      </div>
    </section>)}
  </div>;
}

type View = "slider" | "flicker" | "difference";
// Each view: its id, its name and what it shows.
const VIEWS: Array<[View, string, string]> = [
  ["slider", w("slider"), w("drag the line: A on the left, B on the right")],
  ["flicker", w("flicker"), w("A and B swap twice a second; space pauses")],
  ["difference", w("difference"), w("where A and B differ is lit, the rest is dark")],
];

// The overlay's view, the slider's split, which render is B, and the flicker (space pauses it).
function useOverlay(items: CompareItem[]) {
  const [view, setView] = usePref<View>("compare.view", "slider", { valid: (value) => VIEWS.some(([id]) => id === value) });
  const [split, setSplit] = useState(50);
  const [bAt, setBAt] = useState(1);
  const [isBShown, setBShown] = useState(false);
  const [isPaused, setPaused] = useState(false);
  const box = useRef<HTMLDivElement | null>(null);
  useEffect(() => {
    if (view !== "flicker" || isPaused) return undefined;
    const timer = setInterval(() => setBShown((isOn) => !isOn), 500);
    return () => clearInterval(timer);
  }, [view, isPaused]);
  useKeymap("compare", {
    pause: (event) => {
      if (view !== "flicker") return false;
      event.preventDefault();
      setPaused((now) => !now);
    },
  });
  // A press holds the pointer, so the drag goes on past the picture's edge.
  const drag = (event: PointerEvent) => {
    if (!box.current || (event.type === "pointermove" && event.buttons !== 1)) return;
    if (event.type === "pointerdown") box.current.setPointerCapture(event.pointerId);
    const rect = box.current.getBoundingClientRect();
    setSplit(Math.round(clamp(((event.clientX - rect.left) / rect.width) * 100, 0, 100)));
  };
  return { view, setView, split, setSplit, isBShown, isPaused, box, drag, a: items[0], other: items[Math.min(bAt, items.length - 1)],
    nextB: () => setBAt((at) => (at + 1 < items.length ? at + 1 : 1)) };
}

type Overlaid = ReturnType<typeof useOverlay>;

// A under B: the slider's clip, the flicker's swap, or their difference, with what shows where.
function Stack({ overlay }: { overlay: Overlaid }): JSX.Element {
  const { view, split, isBShown, a, other, box, drag } = overlay;
  const onDrag = view === "slider" ? drag : undefined;
  return <div class={"cmp-stack " + view} ref={box} onPointerDown={onDrag} onPointerMove={onDrag}>
    <img class="cmp-layer" src={srcOf(a)} alt={"A: " + (a.prompt || "")} />
    {view === "slider" && <><img class="cmp-layer" src={srcOf(other)} alt={"B: " + (other.prompt || "")}
      style={`clip-path: inset(0 0 0 ${split}%)`} />
      <div class="cmp-split" style={`left: ${split}%`}></div></>}
    {view === "flicker" && isBShown && <img class="cmp-layer" src={srcOf(other)} alt={"B: " + (other.prompt || "")} />}
    {view === "difference" && <img class="cmp-layer diff" src={srcOf(other)} alt={"B: " + (other.prompt || "")} />}
    <span class="cmp-tag a">{sideTag("A", a)}</span>
    <span class="cmp-tag b">{view === "flicker" ? t("{side} showing", { side: isBShown ? "B" : "A" }) : sideTag("B", other)}</span>
  </div>;
}

type OverlayProps = { items: CompareItem[]; kept: Kept; onKeep: OnKeep | null };

function Overlay({ items, kept, onKeep }: OverlayProps): JSX.Element {
  const overlay = useOverlay(items);
  const { view, a, other, split } = overlay;
  return <div class="cmp-overlay">
    <Stack overlay={overlay} />
    <div class="cmp-side">
      <Segmented label={t("overlay view")} value={view} onChange={overlay.setView} options={VIEWS.map(([id, name]) => [id, tw(name)])} />
      <p class="hint">{tw(VIEWS.find(([id]) => id === view)?.[2] ?? "")}{view === "flicker" && overlay.isPaused ? " " + t("(paused)") : ""}</p>
      {view === "slider" && <Slider layout="row" label={tc("compare", "split")} title={t("split between A and B")}
        min="0" max="100" value={split} unit="%" onInput={(event) => overlay.setSplit(Number(event.currentTarget.value))} />}
      {([["A", a], ["B", other]] as const).map(([name, item]) => <div class="cmp-card" key={name}>
        <b>{name}</b> {item.seed != null && <span class="mono hint">{t("seed {seed}", { seed: item.seed })}</span>}
        <Prompt item={item} items={[a, other]} />
      </div>)}
      <div class="cmp-actions">
        {onKeep && <KeepButton isKept={kept.has(a.id)} label={t("keep A")} onClick={() => onKeep(a, !kept.has(a.id))} />}
        {onKeep && <KeepButton isKept={kept.has(other.id)} label={t("keep B")} onClick={() => onKeep(other, !kept.has(other.id))} />}
        <span class="grow"></span>
        {items.length > 2 && <button type="button" class="btn tonal small" onClick={overlay.nextB}>{t("next B")}</button>}
      </div>
    </div>
  </div>;
}

type CompareViewProps = { items: CompareItem[]; kept?: Kept; onKeep?: OnKeep | null; onStar?: OnStar | null; onClose: () => void };

// The comparison's members in its own order, the column in focus, and its keys. The Dialog is a
// modal layer: the gallery under it hears nothing; Escape closes even from a field.
function useCompare({ items: initial, kept = NONE, onKeep = null, onStar = null }: CompareViewProps) {
  const [ids, setIds] = useState(() => initial.slice(0, COMPARE_MAX).map((item) => item.id));
  const [chosenMode, setMode] = usePref("compare.mode", "columns", { valid: (value) => value === "columns" || value === "overlay" });
  const [focus, setFocus] = useState(0);
  // The latest marks come in through `initial`; the comparison keeps its own order and members.
  const byId = indexById(initial);
  const items = ids.map((id) => byId.get(id)).filter((item): item is CompareItem => !!item);
  const isPictures = items.every(isPicture);
  // Overlaid was remembered from pictures; clips are only ever side by side.
  const mode = isPictures ? chosenMode : "columns";
  const drop = (item: CompareItem) => {
    setIds((now) => (now.length > COMPARE_MIN ? now.filter((id) => id !== item.id) : now));
    setFocus((at) => clamp(at, 0, items.length - 2));
  };
  const focused = items[focus];
  const own = handle("compare", {
    focus: (_event, key) => setFocus((at) => (key === "arrowleft" ? Math.max(0, at - 1) : Math.min(items.length - 1, at + 1))),
    keep: () => (focused && onKeep ? onKeep(focused, !kept.has(focused.id)) : false),
    star: () => (focused && onStar ? onStar(focused) : false),
    drop: () => (focused ? drop(focused) : false),
  });
  const handleKey = (event: KeyboardEvent, key: string) => {
    if (key === "escape" || isTyping(event)) return false;
    if (event.ctrlKey || event.metaKey || event.altKey || mode !== "columns") return false;
    return own(event, key);
  };
  return { items, isPictures, mode, setMode, focus, setFocus, drop, handleKey };
}

// items: the renders to compare (2 to 4); kept: the gallery's kept ids; onKeep(item, keep)
// and onStar(item) change them where the gallery would. Without them it only shows.
export function CompareView(props: CompareViewProps): JSX.Element {
  const { kept = NONE, onKeep = null, onStar = null, onClose } = props;
  const columnKeys = ["focus", onKeep && "keep", onStar && "star", "drop", "close"].filter((key): key is string => !!key);
  const { items, isPictures, mode, setMode, focus, setFocus, drop, handleKey } = useCompare(props);
  const title = tn(items.length, "compare {n} render", "compare {n} renders");
  return <Dialog label={title} scrimClass="cmp-scrim" className="cmp-shell" onClose={onClose} onKey={handleKey}>
    <DialogHeader title={title} onClose={onClose}>
      <span class="grow"></span>
      <Segmented label={t("compare as")} value={mode} onChange={setMode} options={[["columns", t("side by side")],
        { value: "overlay", label: t("overlaid"), disabled: !isPictures, title: !isPictures ? t("only pictures can be laid over each other") : "" }]} />
    </DialogHeader>
    {mode === "columns"
      ? <Columns items={items} focus={focus} onFocus={setFocus} kept={kept} onKeep={onKeep} onStar={onStar} onDrop={drop} />
      : <Overlay items={items} kept={kept} onKeep={onKeep} />}
    <KeyHints className="cmp-keys" scope="compare" only={mode === "columns" ? columnKeys : ["pause", "close"]} />
  </Dialog>;
}
