// The opening cover (index.html's #boot): the window's one loading sign while a game opens, the
// anvil in the exact middle of the window with the words, the bar and the count hung under it, so it
// never moves (canvas "One loading sign", A, 2026-12-29). It is there from the start, going on from
// the desktop window's splash, and comes back as another game is opened. It goes once nothing holds it
// (the start's read, an opening's request) and no place under it still reads (`Loading`, ui/empty.tsx,
// says what each has read, and the cover shows it). index.html takes it away at once on an error.

import { useEffect } from "../vendor/hooks.module.js";

const FADE_MS = 400; // past the .25s fade, for a window where no transitionend comes
// How long nothing must be reading before it goes: one place's read ends a draw before the next begins.
const SETTLE_MS = 120;
// With nothing new for this long the cover gives way, and what is under it says itself what it waits for.
const STALL_MS = 10_000;

// What a place under the cover says of its read: a percent (null while not known) and a count.
export type Reading = { percent?: number | null; note?: string | null };

const COVER = "boot";
const cover = (): HTMLElement | null => document.querySelector(`#${COVER}:not(.gone)`);

// What the cover waits for: whoever holds it, and the places reading under it.
const START = {};
const holders = new Set<object>([START]);
const readings = new Map<object, Reading>();
let settling = 0;
let stalling = 0;
// Told when the cover gives way with something still holding it.
const onStall = new Map<object, () => void>();

function endCover(isAtOnce = false): void {
  window.clearTimeout(settling);
  window.clearTimeout(stalling);
  document.querySelector(".shell-body")?.removeAttribute("inert");
  const shown = cover();
  if (!shown) return;
  if (isAtOnce) { shown.remove(); return; }
  shown.classList.add("gone");
  window.setTimeout(() => shown.remove(), FADE_MS);
}

function giveWay(): void {
  const told = [...onStall.values()];
  endCover();
  for (const tell of told) tell();
}

function drawReading(shown: HTMLElement): void {
  const { percent, note } = [...readings.values()].pop() ?? {};
  const bar = shown.querySelector<HTMLElement>(".progress-bar");
  const count = shown.querySelector<HTMLElement>(".boot-note");
  if (bar) {
    bar.hidden = percent == null;
    if (bar.firstElementChild) (bar.firstElementChild as HTMLElement).style.width = `${percent ?? 0}%`;
  }
  if (count) count.textContent = note ?? "";
}

// Looked at whenever a hold or a read begins, moves on or ends.
function look(): void {
  const shown = cover();
  if (!shown) return;
  drawReading(shown);
  window.clearTimeout(settling);
  window.clearTimeout(stalling);
  if (!holders.size && !readings.size) settling = window.setTimeout(endCover, SETTLE_MS);
  // The start has nothing under it to show until the server has answered.
  else if (!holders.has(START)) stalling = window.setTimeout(giveWay, STALL_MS);
}

function write(words: string): void {
  const text = cover()?.querySelector(".boot-text");
  if (text) text.textContent = words;
}

// index.html's cover, drawn again.
function drawCover(words: string): void {
  if (!cover()) {
    document.getElementById(COVER)?.remove();
    const drawn = document.createElement("div");
    drawn.id = COVER;
    drawn.className = "boot";
    drawn.setAttribute("role", "status");
    drawn.innerHTML = '<span class="anvil" aria-hidden="true"></span><div class="boot-words"><span class="boot-text"></span>'
      + '<span class="progress-bar" hidden><span></span></span><span class="boot-note"></span></div>';
    document.body.append(drawn);
  }
  // What is under it cannot be seen, so nothing there takes a click or a key (the title bar's buttons do).
  document.querySelector(".shell-body")?.setAttribute("inert", "");
  write(words);
}

// The cover over a place that is about to read: it goes once that has. One already there keeps its words.
export function coverPlace(words: string): void {
  if (!cover()) drawCover(words);
  look();
}

// The cover while a page is on its way to be loaded whole in this window.
export function coverUntilLeft(words: string): void {
  const leaving = {};
  holders.add(leaving);
  onStall.set(leaving, () => { holders.delete(leaving); onStall.delete(leaving); });
  drawCover(words);
  look();
}

// `work` under the cover from the click, which goes on over the place it opens until that has read;
// at once when it fails, for its caller's words. `fallBack` says the work otherwise when it takes
// too long for a cover, and answers how to take that away.
export function openingWhile<T>(words: string, work: Promise<T>, fallBack?: () => () => void): Promise<T> {
  const opening = {};
  let takeBack: (() => void) | undefined;
  holders.add(opening);
  drawCover(words);
  onStall.set(opening, () => { takeBack = fallBack?.(); });
  look();
  const settle = (): void => { holders.delete(opening); onStall.delete(opening); takeBack?.(); };
  work.then(() => { settle(); look(); }, () => { settle(); endCover(true); });
  return work;
}

// A place's read, for the cover over it: `read(…)` as it goes on, `end()` when it is done.
export function coveredReading(): { read: (now: Reading) => void; end: () => void } {
  const key = {};
  return {
    read: (now) => { readings.set(key, now); look(); },
    end: () => { readings.delete(key); look(); },
  };
}

// Ends the start's hold the first time `isReady` is true; `words` say what opens, once known.
export function useBootEnd(isReady: boolean, words: string | null): void {
  useEffect(() => {
    if (!isReady || !holders.has(START)) return;
    if (words) write(words);
    holders.delete(START);
    look();
  }, [isReady]);
}

const OPENING_KEY = "asset-workbench:opening"; // read by index.html, before any module

// What each game's opening is called, kept for the next page that loads one: it shows the words
// before it can ask the server or the language for them.
export function rememberOpenings(words: Record<string, string>): void {
  try { localStorage.setItem(OPENING_KEY, JSON.stringify(words)); } catch { /* no storage: the words come later */ }
}
