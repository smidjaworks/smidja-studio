// Making from the board (board.tsx, make.tsx, canvas M): the make dialog open (prompts or the
// catalog), each made thing kept on what it was made from as a link, a scope's colours handed to
// generate as its palette, and its pictures described as notes.

import { useState } from "../../vendor/hooks.module.js";
import { useBanner } from "../../ui/banner.js";
import { useProgress } from "../../state/progress.js";
import { t } from "../../lib/i18n.js";
import { coloursOf, pictureUrl } from "./model.js";
import type { MadeLink } from "./model.js";
import { reading } from "./kinds.js";
import { describePictures, handPalette } from "./make.js";
import type { GenerateTabs } from "./make.js";
import { paletteOf } from "./making.js";
import type { Scope } from "./making.js";
import { describedNotes, withItems, withMade } from "./board_model.js";
import type { DocState } from "./board_doc.js";

// What a make leaves in the catalog: its chip opens it there.
export const IN_CATALOG = new Set(["character", "asset", "background"]);

// A make dialog: what it makes, of which scope.
export type Making = { what: "prompts" | "catalog"; scope: Scope };

export type MakingOptions = {
  docs: DocState;
  tabs: GenerateTabs | null;
  onTabs?: (answer: GenerateTabs) => void;
  onOpenTab?: (id: string) => void;
};

// "palette for generate": a scope's swatches' colours, else its first pictures' colours.
function coloursFor(docs: DocState, scope: Scope): Promise<string[]> {
  const colours = paletteOf(docs.current(), scope);
  if (colours.length) return Promise.resolve(colours);
  const pictures = reading(scope.things, "pictures");
  return Promise.all(pictures.slice(0, 4).map((p) => coloursOf(pictureUrl(p, 200)))).then((all) => [...new Set(all.flat())].slice(0, 16));
}

export function useBoardMaking({ docs, tabs, onTabs, onOpenTab }: MakingOptions) {
  const showBanner = useBanner();
  const track = useProgress();
  const [making, setMaking] = useState<Making | null>(null);
  const keepMade = (scope: Scope, link: MadeLink) => docs.change((doc) => withMade(doc, scope.owners, link));
  const made = (scope: Scope) => (link: MadeLink, answer: GenerateTabs | null = null, thenOpen = false) => {
    setMaking(null);
    keepMade(scope, link);
    if (answer && onTabs) onTabs(answer);
    if (IN_CATALOG.has(link.kind)) showBanner.done(t("made {name}; it is in the catalog", { name: link.name ?? "" }));
    else if (thenOpen && onOpenTab && link.tab) onOpenTab(link.tab);
    else showBanner.done(t("wrote {what}; they wait in generate", { what: link.label }));
  };
  const giveColours = (scope: Scope) => coloursFor(docs, scope).then((list) => {
    if (!list.length) { showBanner.error(t("there are no colours here: add a swatch or a picture")); return; }
    const link = handPalette(tabs, list);
    keepMade(scope, link);
    showBanner(t("{n} colours are the palette of generate's tab {tab} now, switched on", { n: list.length, tab: link.tab ?? "" }));
  }).catch((e) => showBanner.error(e));
  // "describe the pictures": what the describe pipeline sees, as a note under each picture.
  const describeAll = (scope: Scope) => {
    const pictures = reading(scope.things, "pictures");
    describePictures(track, pictures).then((said) => {
      const notes = describedNotes(pictures, said);
      if (notes.length) docs.change((doc) => withItems(doc, notes));
    }).catch((e: Error & { cancelled?: boolean }) => { if (!e.cancelled) showBanner.error(e); });
  };
  return { making, setMaking, made, giveColours, describeAll };
}

export type MakingControls = ReturnType<typeof useBoardMaking>;
