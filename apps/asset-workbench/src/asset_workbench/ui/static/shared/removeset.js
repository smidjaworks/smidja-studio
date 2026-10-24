"use strict";

// "Remove set…": says what would go before it goes. The counts come from the footprint routes
// when the sheet opens; nothing is deleted until the red button (RemoveDialog, canvas 2026-10-24, 1A). The set bar asks it for the
// open set of the open project; the frame sets place asks it for any number of sets, each in
// its own project, open or not.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { useBanner } from "../ui/banner.js";
import { bytesText } from "../lib/format.js";
import * as api from "../lib/api.js";
import { RemoveDialog } from "./remove_dialog.js";

const ROWS = [
  ["frames", "frames"],
  ["picks", "picks"],
  ["cutouts", "cutouts"],
  ["sheets", "sprite sheet"],
  ["animations", "animation"],
];

// A set is the open project's when it names no `project` (its folder).
const footprint = ({ name, project }) => (project ? api.framesets.footprint(project, name) : api.build.footprint(name));
const removeOne = ({ name, project }) => (project ? api.framesets.remove(project, name) : api.build.remove(name));

// `sets` are `{name, project?}` to remove, `onDone(results)` hears what was deleted, one answer per set.
// The question is the shared RemoveDialog's, with the footprint as what goes with it.
export function RemoveSheet({ sets, onClose, onDone }) {
  const showBanner = useBanner();
  const [found, setFound] = useState(null);
  const key = sets.map((s) => `${s.project || ""}/${s.name}`).join("\n");

  useEffect(() => {
    let current = true;
    Promise.all(sets.map(footprint))
      .then((all) => { if (current) setFound(all); })
      .catch((e) => { if (current) { showBanner(e, true); onClose(); } });
    return () => { current = false; };
  }, [key]);

  const remove = async () => {
    const results = [];
    try {
      for (const set of sets) results.push(await removeOne(set));
    } catch (e) {
      showBanner(e, true);
    }
    // Whatever went is gone even when a later one failed, so the page hears of it either way.
    if (results.length) onDone(results);
  };
  const total = (field) => found.reduce((sum, f) => sum + f[field], 0);
  // Sets made from these that stay: the ones going too are not among them.
  const going = new Set(sets.map((s) => s.name));
  const children = found ? [...new Set(found.flatMap((f) => f.made_from))].filter((n) => !going.has(n)) : [];
  const one = sets.length === 1;
  return html`<${RemoveDialog} what=${one ? sets[0].name : `${sets.length} frame sets`}
    action=${one ? "remove set" : `remove ${sets.length} sets`}
    lead=${`Goes with ${one ? "it" : "them"}${found ? ` (${bytesText(total("bytes"))})` : ""}:`}
    goes=${found ? ROWS.map(([field, label]) => [label, total(field)]) : null}
    stays=${`Sheets and animations already saved to the library stay. ${children.length > 0
      ? `${children.join(", ")} ${children.length === 1 ? "was" : "were"} made from ${one ? "this set" : "these"} and keep${children.length === 1 ? "s" : ""} working; the “↩ from” button goes away. `
      : ""}The renders the frames came from are not touched.`}
    onConfirm=${remove} onClose=${onClose} />`;
}
