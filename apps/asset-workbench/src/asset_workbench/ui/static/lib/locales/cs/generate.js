// @ts-check
"use strict";

// Generate in Czech: the run tabs (stages/generate_tabs.js) and the render step's new words and pictures (stages/generate.js, generate_sources.js). "blank", "duplicate {name}", "rename…",
// "rename {name}", "rename" and "close" are the board's and the shell's words. One entry per line.

/** @type {Record<string, import("../../i18n.js").Words>} */
export default {
  "no pipeline yet": "zatím bez pipeline",
  "this tab": "tato záložka",
  "pipeline, how, prompts": "pipeline, nastavení, prompty",
  "choose a pipeline first": "nejdřív vyberte pipeline",
  "every pipeline…": "všechny pipeline…",
  "the pipeline dialog": "dialog pipeline",
  "reopen {name}": "znovu otevřít {name}",
  "{name}: renders with {task} ({file}); double-click to rename": "{name}: vykresluje přes {task} ({file}); dvojklikem přejmenujete",
  "{name}: no pipeline chosen yet; double-click to rename": "{name}: zatím bez pipeline; dvojklikem přejmenujete",
  "waiting": "čeká",
  "close this tab; its renders stay in assets": "zavřít tuto záložku; její rendery zůstanou v podkladech",
  "new tab": "nová záložka",
  "open another tab: a run setup of its own": "otevřít další záložku: vlastní nastavení běhu",
  "the line": "fronta",
  "the tab {name}": "záložka {name}",
  "tab name": "jméno záložky",
  "what and how to render": "co a jak vykreslit",
  "change in pipeline": "změnit v kroku pipeline",
  "optional parameters": "volitelné parametry",
  "the workflow's saved values": "uložené hodnoty workflow",
  "{n} changed": { one: "{n} změněn", few: "{n} změněny", other: "{n} změněno" },
  "these come from the loaded workflow; change one to override its saved value (steps, cfg, sampler, negative prompt)": "pocházejí z načteného workflow; změnou jednoho přepíšete jeho uloženou hodnotu (steps, cfg, sampler, negativní prompt)",
  // ---- the render step's pictures (stages/generate.js, generate_sources.js) ----
  "picture to edit": "obrázek k úpravě",
  "reference": "reference",
  "reference · image {n} in the prompt": "reference · obrázek {n} v promptu",
  "take out": "vyjmout",
  "+ add a reference picture": "+ přidat referenční obrázek",
  "this pipeline takes {n} more · without them the render uses only the picture to edit": { one: "tato pipeline vezme ještě {n} · bez něj render použije jen obrázek k úpravě", few: "tato pipeline vezme ještě {n} · bez nich render použije jen obrázek k úpravě", other: "tato pipeline vezme ještě {n} · bez nich render použije jen obrázek k úpravě" },
};
