// Recolour as the edit stage holds it (the colours tab draws it, panel_colours.tsx): the colour
// work (shared/colour_work.ts) on the open set's groups as the server keeps them, and the look
// shown on the canvas as it would be (shared/colour_paint.ts). Nothing here changes a frame;
// "on this set" and the new set are colour_acts.ts.

import { useMemo, useRef } from "../../../vendor/hooks.module.js";
import * as api from "../../../lib/api.js";
import { useProgress } from "../../../state/progress.js";
import { useColourWork } from "../../../shared/colour_work.js";
import type { ColourSource, ColourWork } from "../../../shared/colour_work.js";
import { overOf } from "../../../shared/colour_paint.js";
import type { EditorState } from "./editor_state.js";
import { t } from "../../../lib/i18n.js";

export type { Look } from "../../../shared/colour_work.js";

// The work, and `stamp`, which changes with what is laid over the canvas.
export type Colours = ColourWork & { stamp: string };

// What is laid over the canvas, written where the canvas reads it; its stamp.
function useOver(s: EditorState, work: ColourWork): string {
  const { table, lit, isPreviewing, isBefore, sorter, paint } = work;
  const place = table && lit ? table.groups.findIndex((group) => group.id === lit) : -1;
  const shown = isPreviewing && !isBefore ? paint : null;
  const over = useMemo(
    () => (sorter && (shown || place >= 0) ? overOf(shown, place >= 0 ? { sorter, place } : null) : null),
    [sorter, shown, place],
  );
  const count = useRef(0);
  if (s.over.current !== over) count.current++;
  s.over.current = over;
  return String(count.current);
}

// The open set's groups and looks, on the server. The hand work is kept before a find: the
// server reads the frames with it laid on.
function useSetSource(s: EditorState, keepWork: () => Promise<void>): ColourSource {
  const track = useProgress();
  return {
    groups: () => api.recolour.groups().then((kept) => kept.table),
    find: () => keepWork()
      .then(() => track(t("finding the colours"), (id: string) => api.recolour.find(id), { stage: "edit" }))
      .then((found: Answer<"findColourGroups">) => ("table" in found ? found.table : null)),
    change: (table) => api.recolour.keep(table).then((kept) => kept.table),
    looks: () => api.recolour.looks().then((kept) => kept.looks),
    keepLook: (look) => api.recolour.keepLook(look),
    forgetLook: (name) => api.recolour.forgetLook(name).then((left) => left.looks),
    failed: (error) => s.showBanner.error(error as Error), // what an api call throws
  };
}

export function useColours(s: EditorState, keepWork: () => Promise<void>): Colours {
  const work = useColourWork(useSetSource(s, keepWork));
  const stamp = useOver(s, work);
  return {
    ...work, stamp,
    keepLook: (name) => work.keepLook(name).then((kept) => {
      if (kept) s.showBanner.done(t("kept the look {name}", { name: kept }));
      return kept;
    }),
  };
}
