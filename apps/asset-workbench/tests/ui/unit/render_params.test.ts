// What a run sends of the pipeline's optional parameters (shared/render_params.tsx), and which of
// the workflow's other values it shows. The fields drawn are tests/e2e/make/'s.

import assert from "node:assert/strict";
import { test } from "node:test";
import { paramOverrides, splitMore } from "../../../src/asset_workbench/ui/static/shared/render_params.js";
import type { MoreField } from "../../../src/asset_workbench/ui/static/shared/added_params.js";
import type { RenderField } from "../../../src/asset_workbench/ui/static/shared/render_params.js";

const field = (node: string, widget: string, kind: string, value: unknown) =>
  ({ node, widget, kind, value, label: widget, also: [] }) as unknown as RenderField & MoreField;

test("a text emptied is sent empty, a number left empty is not sent", () => {
  const changed = [field("7", "text", "text", "blurry"), field("3", "cfg", "float", 4)];
  assert.deepEqual(paramOverrides(changed, { "7::text": "", "3::cfg": "" }), { 7: { text: "" } });
  assert.deepEqual(paramOverrides(changed, { "7::text": "grain", "3::cfg": "2.5" }), { 7: { text: "grain" }, 3: { cfg: 2.5 } });
});

test("a value an asset came with is shown until it is put away, and can be added again", () => {
  const more = [field("5", "shift", "float", 3), field("6", "guidance", "float", 1)];
  const names = (fields: MoreField[]): string[] => fields.map((one) => one.widget);
  const shown = { hidden: new Set<string>(), keys: [], start: { 5: { shift: 4 } }, away: [] };
  assert.deepEqual(names(splitMore(more, shown).added), ["shift"]);
  const away = splitMore(more, { ...shown, away: ["5::shift"] });
  assert.deepEqual([names(away.added), names(away.addable)], [[], ["shift", "guidance"]]);
  assert.deepEqual(names(splitMore(more, { ...shown, away: ["5::shift"], keys: ["5::shift"] }).added), ["shift"]);
});
