// Making from the board (board.tsx, make.tsx, canvas M): the make dialog open (prompts, the
// catalog, or the sentence writer with what it reads and whether those are being ticked on the
// board), each made thing kept on what it was made from as a link, a scope's colours handed to
// generate as its palette, its pictures described as notes, and the writer's notes placed.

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
import type { Started } from "./sentence_dialog.js";
import { describedNotes, placedSentence, withItems, withMade } from "./board_model.js";
import type { DocState, Selection } from "./board_doc.js";
import type { ViewState } from "./board_view.js";

// What a make leaves in the catalog: its chip opens it there.
export const IN_CATALOG = new Set(["character", "asset", "background"]);

// A make dialog: { what: "prompts" | "catalog", scope }, or { what: "sentence", reads, picking }:
// the ids the writer reads, and whether they are being ticked on the board (the dialog folded).
export type Making =
  | { what: "prompts" | "catalog"; scope: Scope }
  | { what: "sentence"; reads: ReadonlySet<string>; picking: boolean };

export type MakingOptions = {
  docs: DocState;
  sel: Selection;
  views: ViewState;
  tabs: GenerateTabs | null;
  isSentenceFirst: boolean;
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

// The sentence writer's dialog: opened on what is selected, what it reads, and their ticking.
function useSentenceMaking(sel: Selection, isSentenceFirst: boolean) {
  const [making, setMaking] = useState<Making | null>(() => (isSentenceFirst ? { what: "sentence", reads: new Set(), picking: false } : null));
  // "start from a sentence…": the writer reads what is selected, unless it is changed in the dialog.
  const startSentence = () => setMaking({ what: "sentence", reads: new Set(sel.selection), picking: false });
  const sentenceReads = (reads: ReadonlySet<string>) => setMaking((was) => (was?.what === "sentence" ? { ...was, reads } : was));
  const sentencePicking = (picking: boolean) => setMaking((was) => (was?.what === "sentence" ? { ...was, picking } : was));
  return { making, setMaking, startSentence, sentenceReads, sentencePicking };
}

export function useBoardMaking({ docs, sel, views, tabs, isSentenceFirst, onTabs, onOpenTab }: MakingOptions) {
  const showBanner = useBanner();
  const track = useProgress();
  const sentence = useSentenceMaking(sel, isSentenceFirst);
  const keepMade = (scope: Scope, link: MadeLink) => docs.change((doc) => withMade(doc, scope.owners, link));
  const made = (scope: Scope) => (link: MadeLink, answer: GenerateTabs | null = null, thenOpen = false) => {
    sentence.setMaking(null);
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
  // "start from a sentence": the writer's notes three to a row, its palette under them, all selected.
  const started = (wrote: Started) => {
    sentence.setMaking(null);
    const placed = placedSentence(views.centreOfView(), wrote);
    docs.change((doc) => withItems(doc, placed));
    sel.select(new Set(placed.map((it) => it.id)));
  };
  return { ...sentence, made, giveColours, describeAll, started };
}

export type MakingControls = ReturnType<typeof useBoardMaking>;
