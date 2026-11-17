// Opening the guide from anywhere on the page (design canvas 2026-11-16, TA + TC): a HelpTip's
// "read more in the guide →" or the palette's "open the guide" says which page and where on it,
// and the shell opens the guide drawer there (app/guide.ts). Like opening settings
// (lib/settings_link.ts), so no part has to be handed the shell's setter.
//
// The pages are the built guide, docs/guide/html/, served by the workbench under /guide/ as it
// is laid out (features/core/routes/guide.py): /guide/docs/<page>.html#<anchor>.
// tests/ui/test_guide_places.py holds every place named here to a page and heading that exist.

export const OPEN_GUIDE_EVENT = "open-guide";

// A place in the guide: a docs page by its file name without .html ("app-generate", "index"), and
// a heading's id on it ("send-it-as-a-picture"), as docs/guide/build.py writes them.
export type GuidePlace = { page: string; anchor?: string };
// A section of a page: what a "?" points at, and the key of its help line (lib/guide_help.ts).
export type GuideSection = { page: string; anchor: string };

export const GUIDE_HOME: GuidePlace = { page: "index" };

// The address the page is served at.
export function guideUrl(place: GuidePlace): string {
  return `/guide/docs/${place.page}.html` + (place.anchor ? `#${place.anchor}` : "");
}

// Open the guide drawer at `place`.
export function openGuide(place: GuidePlace): void {
  window.dispatchEvent(new CustomEvent<GuidePlace>(OPEN_GUIDE_EVENT, { detail: place }));
}
