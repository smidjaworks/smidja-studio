// Opening the guide from anywhere on the page (design canvas 2026-11-16, TA + TC): a HelpTip's
// "read more in the guide →" or the palette's "open the guide" says which page and where on it,
// and the shell opens the guide drawer there (app/guide.ts). A place's "?" and F1 (canvas
// 2026-11-17, T2) ask for help *here*: the shell knows where that is (the place shown, its step)
// and which page tells of it. Like opening settings (lib/settings_link.ts), so no part has to be
// handed the shell's setter.
//
// The pages are the built guide, docs/guide/html/, served by the workbench under /guide/ as it
// is laid out (features/core/routes/guide.py): /guide/docs/<page>.html#<anchor>.
// tests/ui/test_guide_places.py holds every place named here to a page and heading that exist.

import { SETTINGS_PLACE, formatRoute, isPlace } from "./route.js";

export const OPEN_GUIDE_EVENT = "open-guide";
export const OPEN_GUIDE_HERE_EVENT = "open-guide-here";

// A place in the guide: a docs page by its file name without .html ("app-generate", "index"), and
// a heading's id on it ("send-it-as-a-picture"), as docs/guide/build.py writes them.
export type GuidePlace = { page: string; anchor?: string };
// A section of a page: what a "?" points at, and the key of its help line (lib/guide_help.ts).
export type GuideSection = { page: string; anchor: string };

export const GUIDE_HOME: GuidePlace = { page: "index" };
// The guide's runs, each with its video: where a newcomer starts.
export const GUIDE_RUNS: GuidePlace = { page: "guide" };

// The address the page is served at.
export function guideUrl(place: GuidePlace): string {
  return `/guide/docs/${place.page}.html` + (place.anchor ? `#${place.anchor}` : "");
}

// The place an address of the guide names ("/guide/docs/app-generate.html#seed-scope"), or null
// for one outside the docs.
export function placeOfUrl(url: string): GuidePlace | null {
  const found = /\/guide\/docs\/([\w-]+)\.html(?:#([\w-]+))?/.exec(url);
  if (!found) return null;
  return found[2] ? { page: found[1], anchor: found[2] } : { page: found[1] };
}

// Open the guide drawer at `place`.
export function openGuide(place: GuidePlace): void {
  window.dispatchEvent(new CustomEvent<GuidePlace>(OPEN_GUIDE_EVENT, { detail: place }));
}

// Open the guide drawer at the page of the place shown, at its step's section when one is known.
export function openGuideHere(): void {
  window.dispatchEvent(new Event(OPEN_GUIDE_HERE_EVENT));
}

// A step of a run names the place it happens in, and the guide's page carries a button for it
// ("open generate →", design canvas YatM3Zmo, A): go to that place with the guide kept beside it,
// in the drawer at `from`, where the reader was. A place switched off does nothing.
export function takeTo(place: string, from: GuidePlace | null): void {
  if (place !== SETTINGS_PLACE && !isPlace(place)) return;
  window.location.hash = formatRoute({ place });
  if (from) openGuide(from);
}
