// Small shared hooks: a debounce, a server answer that follows its inputs, the dialogs a place has
// open, a popover closed by a press outside it, a press on a scrim itself, a check run again when the tab comes back, rows
// dragged into another order, files dropped from the desktop or pasted, the theme and dark mode, an
// element's size, whether something has scrolled away under a fixed header, and a long list drawn
// a batch at a time.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { isBoolean, pref, setPref } from "./prefs.js";
import { w } from "./i18n.js";
import { isTyping } from "./keys.js";
import { hasLeft } from "./pointer.js";

type ElementRef<E extends Element = Element> = { current: E | null };

// The value of the latest draw, for what outlives one (a listener, a timer), so a fresh closure is
// safe to pass every render.
export function useLatest<T>(value: T): { current: T } {
  const latest = useRef(value);
  latest.current = value;
  return latest;
}

// A call the page wants soon but not on every keystroke. The latest callback
// is the one that fires, so a closure over fresh state is safe to pass every
// render.
export function useDebounced<Args extends unknown[]>(callback: (...args: Args) => void, ms: number): (...args: Args) => void {
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const latest = useLatest(callback);
  return (...args: Args) => {
    clearTimeout(timer.current);
    timer.current = setTimeout(() => latest.current(...args), ms);
  };
}

type TypedQuery = { typed: string; setTyped: (text: string) => void; q: string; searchNow: (text: string) => void };

// A search box's words as typed, and `q`, the trimmed words asked a pause (`ms`) after the typing
// stops; `searchNow` sets both at once (a search started from elsewhere).
export function useTypedQuery(ms = 250): TypedQuery {
  const [typed, setTyped] = useState("");
  const [q, setQ] = useState("");
  useEffect(() => {
    const timer = setTimeout(() => setQ(typed.trim()), ms);
    return () => clearTimeout(timer);
  }, [typed, ms]);
  const searchNow = (text: string): void => { setTyped(text); setQ(text); };
  return { typed, setTyped, q, searchNow };
}

// Requests that must land in the order the user made them: each one is sent only once the one
// before it has answered, failed or not, so a quick second save cannot overtake the first.
export function useInOrder(): <T>(send: () => Promise<T>) => Promise<T> {
  const last = useRef<Promise<unknown>>(Promise.resolve());
  return <T>(send: () => Promise<T>): Promise<T> => {
    const sent = last.current.then(send, send);
    last.current = sent.catch(() => undefined);
    return sent;
  };
}

// Asks of which only the newest counts (a preview asked again as a knob turns): `begin()` at each
// ask answers `isLatest()`, true until another ask begins, so a slow answer to an older ask is
// dropped rather than drawn over a newer one.
export function useLatestAsk(): () => () => boolean {
  const asked = useRef(0);
  return () => {
    const mine = ++asked.current;
    return () => mine === asked.current;
  };
}

// ---- a server answer that follows its inputs ----

type AnswerOptions<T> = {
  delay?: number | ((held: T | null) => number);
  onError?: ((error: Error) => void) | null;
  onErrorShown?: ((error: Error) => void) | null;
  initial?: T | null;
  empty?: T | null;
};
// The answer, its setter and `reload`, as a tuple (`const [rows, setRows, reload] = …`), with the
// same and whether an ask is in flight (`loading`) and how the last one failed (`error`) as
// fields, for a caller that draws those (`const runs = useAnswer(…); runs.loading`).
export type AnswerState<T> = [T | null, StateSetter<T | null>, () => void] & {
  answer: T | null;
  setAnswer: StateSetter<T | null>;
  reload: () => void;
  loading: boolean;
  error: Error | null;
};
type AskStatus = { loading: boolean; error: Error | null };

type Ask<T> = (held: T | null) => Promise<T> | null | undefined | false;

// Asks once now, or after `delay` ms; the cleanup drops an answer to an ask a newer one replaced.
function askAndListen<T>(ask: Ask<T>, options: AnswerOptions<T>, held: T | null,
  setAnswer: StateSetter<T | null>, setStatus: StateSetter<AskStatus>): () => void {
  const { onError = null, onErrorShown = null, empty } = options;
  const delay = typeof options.delay === "function" ? options.delay(held) : options.delay ?? 0;
  let isCurrent = true;
  const clears = empty !== undefined;
  const run = (): void => {
    const asking = ask(held);
    if (!asking) { if (clears) setAnswer(empty); setStatus({ loading: false, error: null }); return; }
    setStatus({ loading: true, error: null });
    asking.then((value) => {
      if (!isCurrent) return;
      setAnswer(value);
      setStatus({ loading: false, error: null });
    }).catch((error: Error) => {
      if (!isCurrent) return;
      if (clears) setAnswer(empty);
      setStatus({ loading: false, error });
      if (onError) onError(error);
      if (onErrorShown && held !== null) onErrorShown(error);
    });
  };
  const timer = delay ? setTimeout(run, delay) : undefined;
  if (!delay) run();
  return () => {
    isCurrent = false;
    clearTimeout(timer);
  };
}

// How long an ask waits for quiet (`delay`), in ms: a search box's words, and a dry run of an
// export, which reads the whole game each time.
export const SEARCH_DELAY = 150;
export const PLAN_DELAY = 350;

// What `ask()` answers, asked again whenever `deps` change: after `delay` ms of quiet when one is
// given (a search being typed), and an answer to an older ask is dropped, so a slow one never
// overwrites a newer one. `ask` may return null to ask nothing this time (the answer stays).
// Returns [answer, setAnswer, reload] (and see AnswerState); `initial` until the first answer;
// `onError` hears a failure; `onErrorShown` only one over an answer already shown (a place says a
// failed first read itself, `CouldNotLoad` in ui/empty.tsx, and toasts a later one); `reload()`
// asks again now (after a change the page made itself).
// `empty`, when given, is the answer while nothing is asked and after a failure, so nothing an
// older input answered lingers. `ask` and a `delay` given as a function hear the answer held now,
// for an ask that builds on it (a plan asked again with the rows it ticked; a pause only once
// there is an answer to show meanwhile).
export function useAnswer<T>(ask: Ask<T>, deps: ReadonlyArray<unknown>,
  options: AnswerOptions<T> = {}): AnswerState<T> {
  const [answer, setAnswer] = useState<T | null>(options.initial ?? null);
  const [status, setStatus] = useState<AskStatus>({ loading: true, error: null });
  const [askCount, setAskCount] = useState(0);
  useEffect(() => askAndListen(ask, options, answer, setAnswer, setStatus), [...deps, askCount]);
  const reload = (): void => setAskCount((count: number) => count + 1);
  return Object.assign([answer, setAnswer, reload] as [T | null, StateSetter<T | null>, () => void],
    { answer, setAnswer, reload, loading: status.loading, error: status.error });
}

// A read that failed, for the place to say (`CouldNotLoad` in ui/empty.tsx) and to ask again.
export type Unread = { error: Error; retry: () => void };
export const unreadOf = ({ error, reload }: { error: Error | null; reload: () => void }): Unread | undefined =>
  (error ? { error, retry: reload } : undefined);

// ---- what is open of the dialogs a place opens ----

// `is.x` is what the dialog `x` is open on (its rows, its set), absent while it is shut.
export type Opened<Shape extends object> = {
  is: Partial<Shape>;
  open: <K extends keyof Shape>(key: K, on: Shape[K]) => void;
  close: (key: keyof Shape) => void;
};

// The dialogs a place opens, each on what it was opened for, held as one: `open("building",
// rows)`, `is.building`, `close("building")`. `Shape` names each dialog and what it is opened on.
export function useOpen<Shape extends object>(): Opened<Shape> {
  const [is, setIs] = useState<Partial<Shape>>({});
  const open = <K extends keyof Shape>(key: K, on: Shape[K]): void => setIs((now) => ({ ...now, [key]: on }));
  const close = (key: keyof Shape): void => setIs((now) => {
    const shut = { ...now };
    delete shut[key];
    return shut;
  });
  return { is, open, close };
}

// `onAway()` on a press anywhere but inside the element `ref` holds, while `active` (a popover is
// open). Listened on pointerdown, so a press that opens something else closes this first, and the
// newest `onAway` is the one called.
export function useClickAway(ref: ElementRef, onAway: () => void, active = true): void {
  const latest = useLatest(onAway);
  useEffect(() => {
    if (!active) return undefined;
    const handleAway = (event: Event): void => {
      const element = ref.current;
      if (!(element && event.target instanceof Node && element.contains(event.target))) latest.current();
    };
    document.addEventListener("pointerdown", handleAway);
    return () => document.removeEventListener("pointerdown", handleAway);
  }, [active]);
}

type SelfPress = { onPointerDownCapture: (event: PointerEvent) => void; onClick: (event: MouseEvent) => void };

// `onPress()` on a click of the element itself, not of what it holds, that also began on it: the
// scrim of a dialog or a viewer, a stage's margin. A drag that starts inside (text being selected)
// and is let go outside is a click of the scrim to the browser, and is not one here. Spread on the
// element; heard on the way down, so a part that keeps its own press from bubbling is told too.
export function useSelfPress(onPress: () => void): SelfPress {
  const hasBegunHere = useRef(false);
  return {
    onPointerDownCapture: (event) => { hasBegunHere.current = event.target === event.currentTarget; },
    onClick: (event) => {
      const isWhole = hasBegunHere.current && event.target === event.currentTarget;
      hasBegunHere.current = false;
      if (isWhole) onPress();
    },
  };
}

// `check()` again when the tab is shown after being hidden: a health poll that paused while the
// page was away asks at once instead of waiting out its timer.
export function useRecheckOnVisible(check: () => void): void {
  useEffect(() => {
    const handleShown = (): void => { if (!document.hidden) check(); };
    document.addEventListener("visibilitychange", handleShown);
    return () => document.removeEventListener("visibilitychange", handleShown);
  }, [check]);
}

// `read()` over and over: `ms` after each answer (`turn` counts them, so a failed read still sets
// the next one), not while the tab is hidden, and at once when it shows again. Give the same
// `read` every render (useCallback): a new one starts the wait again.
export function usePolling(read: () => void, turn: number, ms: number, isOn = true): void {
  useEffect(() => {
    if (!isOn || document.hidden) return undefined;
    const timer = setTimeout(() => read(), ms);
    return () => clearTimeout(timer);
  }, [turn, isOn, read]); // `ms` is taken as it was after the last read
  useRecheckOnVisible(read);
}

// ---- rows dragged into another order ----

export type ReorderRow = {
  over: boolean;
  start: (event: DragEvent) => void;
  hover: (event: DragEvent) => void;
  drop: (event: DragEvent) => void;
  end: () => void;
};
type ReorderDrag = { group: string; from: number; over: number };

// Rows dragged into another order within one group (the HTML drag events): `onDrop(group, from, to)`
// takes positions in the order shown. Answers `drag(group, at)` for each row: `over` says the row is
// the drop target, and `start`, `hover`, `drop`, `end` go on its onDragStart, onDragOver, onDrop
// and onDragEnd.
export function useReorderDrag(onDrop: (group: string, from: number, to: number) => void): (group: string, at: number) => ReorderRow {
  const [dragging, setDragging] = useState<ReorderDrag | null>(null);
  return (group, at) => ({
    over: !!dragging && dragging.group === group && dragging.over === at && dragging.from !== at,
    start: (event) => {
      if (event.dataTransfer) { event.dataTransfer.effectAllowed = "move"; event.dataTransfer.setData("text/plain", String(at)); }
      setDragging({ group, from: at, over: at });
    },
    hover: (event) => {
      if (dragging?.group !== group) return;
      event.preventDefault();
      if (dragging.over !== at) setDragging({ ...dragging, over: at });
    },
    drop: (event) => {
      event.preventDefault();
      if (dragging?.group === group && dragging.from !== at) onDrop(group, dragging.from, at);
      setDragging(null);
    },
    end: () => setDragging(null),
  });
}

// ---- files dropped from the desktop ----

// What a drop or a paste carries: a DragEvent's dataTransfer, a ClipboardEvent's clipboardData.
type CarriesFiles = { dataTransfer?: DataTransfer | null; clipboardData?: DataTransfer | null };

// Every file a drop or a paste carries, in the order given.
export const filesOf = (event: CarriesFiles): File[] => [...((event.clipboardData || event.dataTransfer)?.files || [])];

export const isImageFile = (file: File): boolean => file.type.startsWith("image/");

// Every image file a drop or a paste carries, in the order given.
export const imageFilesOf = (event: CarriesFiles): File[] => filesOf(event).filter(isImageFile);

// Whether a drag carries files at all (their types are hidden until the drop).
export const dragsFiles = (event: { dataTransfer?: DataTransfer | null }): boolean =>
  [...(event.dataTransfer?.types || [])].includes("Files");

type PasteOptions = {
  active?: boolean;
  of?: (event: ClipboardEvent) => File[];
  unless?: () => boolean;
};

// Files pasted on the page while nothing that takes text has the focus and nothing else took the
// paste (a picker's own paste comes first): `take` hears what `of` reads off it (its images, by
// default), when that is anything. Heard while `active` and not `unless()` (a dialog over the
// place); the newest `take` is the one called.
export function usePastedFiles(take: (files: File[]) => void, { active = true, of = imageFilesOf, unless }: PasteOptions = {}): void {
  const latest = useLatest({ take, unless });
  useEffect(() => {
    if (!active) return undefined;
    const handlePaste = (event: ClipboardEvent): void => {
      if (event.defaultPrevented || isTyping(event) || latest.current.unless?.()) return;
      const files = of(event);
      if (!files.length) return;
      event.preventDefault();
      latest.current.take(files);
    };
    document.addEventListener("paste", handlePaste);
    return () => document.removeEventListener("paste", handlePaste);
  }, [active, of]);
}

type FileDropHandlers = {
  onDragOver: (event: DragEvent) => void;
  onDragLeave: (event: DragEvent) => void;
  onDrop: (event: DragEvent) => void;
};

// How many files a drag carries; their names and kinds are hidden until the drop.
const draggedCount = (event: DragEvent): number => [...(event.dataTransfer?.items || [])].filter((item) => item.kind === "file").length;

// A drop target's state and handlers: how many files are dragged above it (null while none is),
// and `onFiles` hearing what `take` reads off a drop, when that is anything.
function useDrop(onFiles: (files: File[]) => void, disabled: boolean | undefined, take: (event: DragEvent) => File[]): [number | null, FileDropHandlers] {
  const [over, setOver] = useState<number | null>(null);
  const handlers: FileDropHandlers = {
    onDragOver: (event) => {
      if (disabled || !dragsFiles(event)) return;
      event.preventDefault();
      event.stopPropagation();
      setOver(draggedCount(event));
    },
    onDragLeave: (event) => {
      if (hasLeft(event, event.currentTarget as Element | null)) setOver(null);
    },
    onDrop: (event) => {
      if (disabled || !dragsFiles(event)) return;
      event.preventDefault();
      event.stopPropagation();
      setOver(null);
      const files = take(event);
      if (files.length) onFiles(files);
    },
  };
  return [over, handlers];
}

// Where image files may be dropped: `over` while a drag of files is above it, and the handlers
// to spread on the element. `onFiles` hears the images a drop carried, when it carried any.
export function useFileDrop(onFiles: (files: File[]) => void, disabled?: boolean): [boolean, FileDropHandlers] {
  const [over, handlers] = useDrop(onFiles, disabled, imageFilesOf);
  return [over !== null, handlers];
}

const OVER_A_PLACE = '[role="dialog"], [role="alertdialog"]';

// A whole place as the drop target (ui/drop_veil.tsx draws the veil): how many files are dragged
// over it, null while none is, and the handlers for the place's element. `onFiles` hears every
// file dropped, whatever it is: the place says which it takes.
// A drag over a dialog open on the place is the dialog's, not the place's.
export function usePlaceDrop(onFiles: (files: File[]) => void, disabled?: boolean): [number | null, FileDropHandlers] {
  const [over, handlers] = useDrop(onFiles, disabled, filesOf);
  const onPlace = (handle: (event: DragEvent) => void) => (event: DragEvent): void => {
    if (!(event.target as Element | null)?.closest?.(OVER_A_PLACE)) handle(event);
  };
  return [over, { ...handlers, onDragOver: onPlace(handlers.onDragOver), onDrop: onPlace(handlers.onDrop) }];
}

// ---- an element's size ----

export type ElementSize = { width: number; height: number };

// The client size of the element `ref` holds, followed as it changes (a panel resized beside it,
// not only the window); 0 by 0 until measured. Watched again when `deps` change (an element drawn
// later, a measure that depends on them).
export function useElementSize(ref: ElementRef<HTMLElement>, deps: ReadonlyArray<unknown> = []): ElementSize {
  const [size, setSize] = useState<ElementSize>({ width: 0, height: 0 });
  useEffect(() => {
    const element = ref.current;
    if (!element || typeof ResizeObserver === "undefined") return undefined;
    const measure = (): void => setSize({ width: element.clientWidth, height: element.clientHeight });
    measure();
    const watch = new ResizeObserver(measure);
    watch.observe(element);
    return () => watch.disconnect();
  }, deps);
  return size;
}

// ---- what has scrolled out of view, and a long list drawn in batches ----

// The nearest ancestor that scrolls, which an IntersectionObserver watches against.
export function scroller(element: Element | null | undefined): HTMLElement | null {
  let root = element ? element.parentElement : null;
  while (root && !/(auto|scroll)/.test(getComputedStyle(root).overflowY)) root = root.parentElement;
  return root || null;
}

// The tile `selector` finds in the row `row` scrolled to whenever `at` changes, along the row only:
// not scrollIntoView, so the page itself stays put and a menu open over it (which closes on a
// scroll) stays open. The animate strips keep the frame playing in view this way.
export function useScrollAlong(row: ElementRef<HTMLElement>, selector: string, at: unknown): void {
  useEffect(() => {
    const el = row.current;
    const tile = el && el.querySelector<HTMLElement>(selector);
    if (!el || !tile) return;
    const left = tile.offsetLeft - 8;
    const right = tile.offsetLeft + tile.offsetWidth + 8;
    if (left < el.scrollLeft) el.scrollLeft = left;
    else if (right > el.scrollLeft + el.clientWidth) el.scrollLeft = right - el.clientWidth;
  }, [at]);
}

// A list's picked row brought into view when the pick changes, and when the list opens on one (a
// link with ?job= or ?line=): the element the answered ref is put on is searched for `selector`.
export function useScrolledTo(selector: string, picked: string | null): { current: HTMLDivElement | null } {
  const box = useRef<HTMLDivElement | null>(null);
  useEffect(() => {
    if (picked) box.current?.querySelector(selector)?.scrollIntoView({ block: "nearest" });
  }, [picked]);
  return box;
}

// How many of a long list are drawn at a time.
export const PROGRESSIVE_STEP = 96;
type Progressive = { limit: number; more: () => void; sentinelRef: { current: HTMLElement | null }; held: number };

// A long list drawn `step` at a time: `limit` is how many to draw, `more()` adds a batch,
// and the element `sentinelRef` is put on (after the last one drawn) adds the next batch
// on its own when it scrolls near the bottom of the view. Everything that works on the
// whole list -- filters, counts, keep shown -- still has it; only drawing is held back.
export function useProgressive(count: number, step = PROGRESSIVE_STEP): Progressive {
  const [limit, setLimit] = useState(step);
  const sentinelRef = useRef<HTMLElement | null>(null);
  const more = (): void => setLimit((now: number) => now + step);
  useNearEnd(sentinelRef, more, limit < count, [limit, count]);
  return { limit, more, sentinelRef, held: Math.max(0, count - limit) };
}

// `more()` whenever the element `ref` holds (a sentinel after the last item drawn) scrolls within
// 600px of the bottom of its scrolling container, while `active`. Watched again when `deps`
// change (every render when none are given), so a batch that left it in view asks for the next.
export function useNearEnd(ref: ElementRef, more: () => void, active: boolean, deps?: ReadonlyArray<unknown>): void {
  useEffect(() => {
    const element = ref.current;
    if (!active || !element || typeof IntersectionObserver === "undefined") return undefined;
    const watch = new IntersectionObserver(([entry]) => { if (entry.isIntersecting) more(); },
      { root: scroller(element), rootMargin: "0px 0px 600px 0px" });
    watch.observe(element);
    return () => watch.disconnect();
  }, deps);
}

// ---- what is near the view ----

// How far beyond its container's view (above and below) an element still counts as near: a
// screen or two, so what scrolls in is drawn before it shows.
const NEAR_PX = 1200;

// One IntersectionObserver per scrolling container, shared by every element watched in it (a grid
// of a thousand tiles is one observer, not a thousand); `heard` says each element's answer to it.
type NearWatch = { observer: IntersectionObserver; heard: Map<Element, (isNear: boolean) => void> };
const nearWatches = new WeakMap<object, NearWatch>();

function nearWatchOf(root: HTMLElement | null): NearWatch {
  const key: object = root || document;
  const known = nearWatches.get(key);
  if (known) return known;
  const heard = new Map<Element, (isNear: boolean) => void>();
  const observer = new IntersectionObserver((entries) => {
    for (const entry of entries) heard.get(entry.target)?.(entry.isIntersecting);
  }, { root, rootMargin: `${NEAR_PX}px 0px` });
  const made = { observer, heard };
  nearWatches.set(key, made);
  return made;
}

// Whether the element `ref` holds is on screen or within a screen or two of it, in its scrolling
// container; followed as it scrolls. A long grid draws its heavy parts (a tile's picture) only
// while near, so a thousand tiles scrolled past hold no pictures (TODO 2026-11-18); the element
// itself stays, at its size, so the scroll height and every tile's place are kept. True until
// the first answer, and always where the browser cannot tell.
export function useNearView(ref: ElementRef): boolean {
  const [isNear, setNear] = useState(true);
  useEffect(() => {
    const element = ref.current;
    if (!element || typeof IntersectionObserver === "undefined") return undefined;
    const watch = nearWatchOf(scroller(element));
    watch.heard.set(element, setNear);
    watch.observer.observe(element);
    return () => {
      watch.observer.unobserve(element);
      watch.heard.delete(element);
    };
  }, []);
  return isNear;
}

// ---- the theme ----

// The look is two choices: the everyday theme, picked in settings (plum dusk or light), and
// dark mode, the title bar's switch, which shows the dark theme over it while on.
// <html data-theme> carries the one painted: "dusk", "light" or "dark".
export type Everyday = "dusk" | "light";
export type Look = { everyday: Everyday; dark: boolean };
type Theme = Look & { theme: string; toggleDark: () => void; setEveryday: (everyday: Everyday) => void };

export const THEMES: [Everyday, string][] = [["dusk", w("plum dusk")], ["light", w("light")]];
const THEME_KEY = "asset-workbench:theme";
const EVERYDAY_PREF = "theme";
const DARK_PREF = "dark_mode";

const painted = ({ everyday, dark }: Look): string => (dark ? "dark" : everyday);

// Until the server's choices are read, what index.html painted from this port's storage.
const shown = typeof document !== "undefined" ? document.documentElement.dataset.theme : "dusk";
let look: Look = { everyday: shown === "light" ? "light" : "dusk", dark: shown === "dark" };
const watchers = new Set<(look: Look) => void>();

function paintTheme(): void {
  const theme = painted(look);
  document.documentElement.dataset.theme = theme;
  try {
    // index.html reads this before the stylesheet paints; the server's copy is the truth.
    localStorage.setItem(THEME_KEY, theme);
  } catch (error) {
    /* storage can be blocked; the switch still applies for this load */
  }
  watchers.forEach((watch) => watch(look));
}

// The look chosen last, wherever the page was served from: index.html painted what this
// port's storage held, which a new port does not have. Before plum dusk, "theme" was
// "dark" or "light", so a saved dark with no dark-mode choice is dark mode on.
export function applyRememberedTheme(): void {
  const saved = pref<string | null>(EVERYDAY_PREF, null);
  look = {
    everyday: saved === "light" ? "light" : "dusk",
    dark: pref(DARK_PREF, saved === "dark", isBoolean),
  };
  if (painted(look) !== document.documentElement.dataset.theme) paintTheme();
}

// The look and its two setters, shared by the title bar and settings. Picking an everyday
// theme shows it, so it turns dark mode off.
export function useTheme(): Theme {
  const [now, setNow] = useState<Look>(look);
  useEffect(() => {
    watchers.add(setNow);
    setNow(look);
    return () => { watchers.delete(setNow); };
  }, []);
  const toggleDark = (): void => {
    look = { ...look, dark: !look.dark };
    setPref(DARK_PREF, look.dark, { scope: "global" });
    paintTheme();
  };
  const setEveryday = (everyday: Everyday): void => {
    look = { everyday, dark: false };
    setPref(EVERYDAY_PREF, everyday, { scope: "global" });
    setPref(DARK_PREF, false, { scope: "global" });
    paintTheme();
  };
  return { ...now, theme: painted(now), toggleDark, setEveryday };
}
