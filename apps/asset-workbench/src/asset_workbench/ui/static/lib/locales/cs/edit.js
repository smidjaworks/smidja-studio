// @ts-check
"use strict";

// "Edit with a pipeline…" on renders in Czech (shared/edit_pictures.js), and the instructions
// every edit starts from (shared/edit_render.tsx). The pipeline's words are rotate's.
// One entry per line.

/** @type {Record<string, import("../../i18n.js").Words>} */
export default {
  // ---- the instructions to start from ----------------------------------------------
  "seen from behind": "zezadu",
  "seen from the front": "zepředu",
  "3/4 view": "pohled 3/4",
  "change what it holds…": "změnit, co drží…",
  "recolour…": "přebarvit…",
  "change a colour…": "změnit barvu…",
  "remove…": "odstranit…",
  "fix hands": "opravit ruce",
  // ---- asking ----------------------------------------------------------------------
  "edit {n} renders with a pipeline": { one: "upravit {n} render pipelinou", few: "upravit {n} rendery pipelinou", other: "upravit {n} renderů pipelinou" },
  "what goes in": "co jde dovnitř",
  "the render": "render",
  "and {n} more": "a dalších {n}",
  "the renders stay as they are; what comes back is new": "rendery zůstanou, jak jsou; co se vrátí, je nové",
  "takes {n} pictures": { one: "bere {n} obrázek", few: "bere {n} obrázky", other: "bere {n} obrázků" },
  "pictures": "obrázky",
  "← the render": "← render",
  "instruction": "pokyn",
  "the same character holding a staff, same outfit and colours…": "stejná postava s holí v ruce, stejné oblečení a barvy…",
  "presets": "předvolby",
  "seeds": "seedy",
  "seeds per render": "seedů na render",
  "start from its seed ({seed})": "začít od jeho seedu ({seed})",
  "snap to its colours ({n}, from the first picture)": "přichytit k jeho barvám ({n}, z prvního obrázku)",
  "{n} renders on the render line": { one: "{n} render ve frontě renderů", few: "{n} rendery ve frontě renderů", other: "{n} renderů ve frontě renderů" },
  "kept in assets as edits, linked to what they were made from": "zůstanou v podkladech jako úpravy, propojené s tím, z čeho vznikly",
  "choose a pipeline and write an instruction": "vyber pipeline a napiš pokyn",
  "render {n}": "vykreslit {n}",
  // ---- rendering -------------------------------------------------------------------
  "editing {what}": "upravuji {what}",
  "the edit did not run: {why}": "úprava neproběhla: {why}",
  "{n} results": { one: "{n} výsledek", few: "{n} výsledky", other: "{n} výsledků" },
  "{made}, {lost} not made · in assets as edits": "{made}, {lost} nevzniklo · v podkladech jako úpravy",
  "{made} · in assets as edits": "{made} · v podkladech jako úpravy",
  "{done} of {total} · on the render line; closing this leaves it running": "{done} z {total} · ve frontě renderů; zavřením to poběží dál",
};
