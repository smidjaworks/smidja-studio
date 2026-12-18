// Making from the board (board.tsx, make.tsx, canvas M): the make dialog open (the catalog's;
// the prompts dialog is a session dialog, opened here), each made thing kept on what it was made from as a link, a scope's colours handed to
// generate as its palette, and its pictures described as notes.

import { useState } from "../../vendor/hooks.module.js";
import { useBanner } from "../../ui/banner.js";
import { useProgress } from "../../state/progress.js";
import { t, tn } from "../../lib/i18n.js";
import { coloursOf, pictureUrl } from "./model.js";
import type { MadeLink } from "./model.js";
import { reading } from "./kinds.js";
import { describePictures, handPalette } from "./make.js";
import type { GenerateTabs } from "./make.js";
import { paletteOf, partsOf, scopeName } from "./making.js";
import type { Scope } from "./making.js";
import type { CastRead } from "./cast.js";
import { describedNotes, withItems, withMade } from "./board_model.js";
import type { DocState } from "./board_doc.js";
import { openBoardPrompts } from "./prompts_dialog.js";
import type { Workflow } from "../../shared/pipelines_model.js";

// What a make leaves in the catalog: its chip opens it there.
export const IN_CATALOG = new Set(["character", "asset", "background"]);

// A make dialog: what it makes, of which scope (the catalog's, or a saved palette named).
export type Making = { what: "catalog" | "saved-palette"; scope: Scope };

export type MakingOptions = {
  boardId: string;
  workflows: ReadonlyArray<Workflow>;
  docs: DocState;
  // The board's catalog, which make… reads a character's card from (kinds.tsx, `readsAs`).
  cast: CastRead;
  tabs: GenerateTabs | null;
  onTabs?: (answer: GenerateTabs) => void;
  onOpenTab?: (id: string) => void;
};

// "palette for generate": a scope's swatches' colours, else its first pictures' colours.
function coloursFor(docs: DocState, scope: Scope, cast: CastRead): Promise<string[]> {
  const colours = paletteOf(docs.current(), scope, cast);
  if (colours.length) return Promise.resolve(colours);
  const pictures = reading(scope.things, "pictures", cast);
  return Promise.all(pictures.slice(0, 4).map((p) => coloursOf(pictureUrl(p, 200)))).then((all) => [...new Set(all.flat())].slice(0, 16));
}

export function useBoardMaking({ boardId, workflows, docs, cast, tabs, onTabs, onOpenTab }: MakingOptions) {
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
  // "prompts…": its dialog is the shell's (app/session_dialogs.tsx), so the writer may outlive
  // this place. Written, the link is kept on what it was made from; done, the tab opens or a toast says so.
  const openPrompts = (scope: Scope): void => {
    const key = `${boardId}:${scope.group?.id || scope.things.map((thing) => thing.id).join(",")}`;
    openBoardPrompts(key, { name: scopeName(scope), things: scope.things.length, parts: partsOf(docs.current(), scope, cast) }, {
      tabs, workflows,
      onWritten: (link, answer) => { keepMade(scope, link); if (onTabs) onTabs(answer); },
      onFinish: (link, thenOpen) => {
        if (thenOpen && onOpenTab && link.tab) onOpenTab(link.tab);
        else showBanner.done(t("wrote {what}; they wait in generate", { what: link.label }));
      },
    });
  };
  const giveColours = (scope: Scope) => coloursFor(docs, scope, cast).then((list) => {
    if (!list.length) { showBanner.error(t("there are no colours here: add a swatch or a picture")); return; }
    const link = handPalette(tabs, list);
    keepMade(scope, link);
    showBanner(tn(list.length, "{n} colour is the palette of generate's tab {tab} now, switched on", "{n} colours are the palette of generate's tab {tab} now, switched on", { tab: link.tab ?? "" }));
  }).catch((e) => showBanner.error(e));
  // "describe the pictures": what the describe pipeline sees, as a note under each picture.
  const describeAll = (scope: Scope) => {
    const pictures = reading(scope.things, "pictures", cast);
    describePictures(track, pictures).then((said) => {
      const notes = describedNotes(pictures, said);
      if (notes.length) docs.change((doc) => withItems(doc, notes));
    }).catch((e: Error & { cancelled?: boolean }) => { if (!e.cancelled) showBanner.error(e); });
  };
  return { making, setMaking, made, openPrompts, giveColours, describeAll };
}

export type MakingControls = ReturnType<typeof useBoardMaking>;
