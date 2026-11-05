// Where each prompt row stands against its renders (row_render.tsx draws it): rendered with
// these words, edited since, never rendered, or skipped. Pure.

import { w } from "../lib/i18n.js";

export type Coverage = Answer<"getCoverage">;
export type RenderState = "current" | "edited" | "never" | "skipped";

// One row as the list holds it: its words, and whether it was culled.
export type PromptRow = { prompt: string; culled?: boolean | null };

// `slot` is the row's number among the rendered ones (null when skipped); `takes` its newest
// renders; `earlier` how many were made with earlier words.
export type RowState = { slot: number | null; state: RenderState; takes: string[]; earlier: number };

// What a row's state is called, for the states that have a word.
// Marked words, drawn with tw().
export const STATE_TEXT: Partial<Record<RenderState, string>> = { current: w("rendered"), edited: w("edited, not rendered"), never: w("never rendered") };

// Where each row stands. Rows are the list as the page shows it; a culled or blank
// row is not rendered, so the numbers a render uses count only the others. A row
// whose words were edited since the server last heard them counts as edited, so the
// state is right before "apply edits" is pressed.
export function rowStates(rows: ReadonlyArray<PromptRow>, coverage: Coverage | null | undefined): RowState[] {
  const served = coverage ? coverage.prompts : [];
  let slot = -1;
  return rows.map((row) => {
    if (row.culled || !row.prompt.trim()) return { slot: null, state: "skipped", takes: [], earlier: 0 };
    slot += 1;
    const known = served[slot];
    if (!known) return { slot, state: "never", takes: [], earlier: 0 };
    if (known.text === row.prompt) return { slot, state: known.state, takes: known.takes, earlier: known.earlier };
    // Edited here and not yet applied: it has renders only if its number does.
    const had = known.count + known.earlier;
    return { slot, state: had > 0 ? "edited" : "never", takes: [], earlier: had };
  });
}
