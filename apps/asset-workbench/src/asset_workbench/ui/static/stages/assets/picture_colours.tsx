// A picture's colours (in the window canvas 2026-12-16, row p): the recolour dialog's work
// (shared/recolour_picture.tsx) on the page, the picture changing as a group is dragged. The bar
// takes a step back, shows the picture as it is while held, and saves what it looks like as a copy.

import type { JSX } from "preact";
import { tn, t } from "../../lib/i18n.js";
import { AskFrame } from "../../shared/ask_bar.js";
import { useColourUndo } from "../../shared/colour_undo.js";
import { editPicture } from "../../shared/make_list.js";
import { RecolourPane, useRecolour } from "../../shared/recolour_picture.js";
import { RecolourView } from "../../shared/recolour_view.js";
import { ViewerPage } from "../../shared/viewer_page.js";
import type { PageFrame } from "../../shared/viewer_page.js";
import { makeSubject, pictureSource } from "./assets_model.js";
import type { Entry } from "./assets_model.js";
import type { AssetsList } from "./use_assets_list.js";

// Held by the pointer or by space or Enter, let go wherever it is.
function holds(hold: (isHeld: boolean) => void) {
  const isPress = (event: KeyboardEvent) => event.key === " " || event.key === "Enter";
  return {
    onPointerDown: () => hold(true), onPointerUp: () => hold(false), onPointerLeave: () => hold(false), onBlur: () => hold(false),
    onKeyDown: (event: KeyboardEvent) => { if (isPress(event)) { event.preventDefault(); hold(true); } },
    onKeyUp: (event: KeyboardEvent) => { if (isPress(event)) hold(false); },
  };
}

type ColoursViewProps = { list: AssetsList; item: Entry; frame: PageFrame };

export function ColoursView({ list, item, frame }: ColoursViewProps): JSX.Element {
  const isHere = list.isHere(item);
  const recolour = useRecolour({ source: pictureSource(item, isHere), onMade: () => { colours.rest(); list.changed(); list.pages.reload(); } });
  const { colours, action } = recolour;
  const { canUndo, undo } = useColourUndo(colours);
  const moved = Object.keys(colours.moved).length;
  return <ViewerPage {...frame} sideLabel={t("its colours")}
    main={<RecolourView url={recolour.url} colours={colours} mode={colours.isBefore ? "before" : "after"} onMode={null} />}
    side={<RecolourPane recolour={recolour} />}
    foot={<AskFrame pictures={[editPicture(makeSubject(item, isHere))]} onBack={null} label={t("what to do with the colours")}>
      <span class="ask-on">{moved ? tn(moved, "{n} colour changed", "{n} colours changed") : t("click a colour and change it")}</span>
      <span class="grow"></span>
      <button type="button" class="btn text" disabled={!canUndo || action.busy} onClick={undo}>{t("undo")}</button>
      <button type="button" class="btn text" disabled={!moved} {...holds(colours.setBefore)}>{t("hold to see before")}</button>
      <button type="button" class="btn filled" disabled={!recolour.isReady || action.busy} aria-busy={action.busy} onClick={recolour.keep}>{action.busy ? t("saving…") : t("save a copy")}</button>
    </AskFrame>} />;
}
