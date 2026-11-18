// What the atlas the save would write says, checked against the sheet: every box inside it, the
// frames in the order they were packed, and how many were trimmed (and so are put back at their
// offsets). It heads the data view; it was the play view's line before play went (TODO 2026-11-18:
// the saved sheet's animations are its real playing).

import type { JSX } from "preact";
import type { Layout } from "./pack_model.js";
import { t } from "../../../lib/i18n.js";

type Verdict = { inside: number; ordered: boolean; trimmed: number; ok: boolean };

function check({ sheet, frames }: Layout): Verdict {
  const inside = frames.filter((f) => f.x >= 0 && f.y >= 0 && f.x + f.w <= sheet.width && f.y + f.h <= sheet.height);
  const ordered = frames.every((f, i) => f.index === i);
  const trimmed = frames.filter((f) => f.w !== f.source.w || f.h !== f.source.h).length;
  return { inside: inside.length, ordered, trimmed, ok: inside.length === frames.length && ordered };
}

function verdictText(verdict: Verdict, count: number): string {
  if (!verdict.ok) {
    return t("{inside} of {count} boxes lie inside the sheet", { inside: verdict.inside, count }) +
      (verdict.ordered ? "" : t("; the frames are out of order"));
  }
  return t("{count} of {count} frames found in the atlas, in packing order", { count }) +
    (verdict.trimmed ? t(", {n} trimmed and put back at their offsets", { n: verdict.trimmed }) : "");
}

export function AtlasCheck({ layout }: { layout: Layout }): JSX.Element {
  const verdict = check(layout);
  return <div class={"sheet-check " + (verdict.ok ? "ok" : "bad")}>{verdictText(verdict, layout.frames.length)}</div>;
}
