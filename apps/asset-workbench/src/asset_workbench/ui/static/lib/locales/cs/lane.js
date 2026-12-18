// @ts-check
"use strict";

// The clip lane in Czech (stages/build/clip_lane.js, canvas C7) and the line on the clip's
// import sheet that starts it. "{n} frames", "waiting", "done" and "close" are the shell's.
// One entry per line.

/** @type {Record<string, import("../../i18n.js").Words>} */
export default {
  // ---- the import sheet ------------------------------------------------------------
  "then": "potom",
  "on to a sheet: pick, remove background, pack": "až na list: vybrat, odstranit pozadí, zabalit",
  "each step with the knobs it was last left on; it stops at the first one that needs you": "každý krok s nastavením, jak v něm naposledy zůstalo; zastaví se u prvního, který tě potřebuje",
  "extract and run on": "vytáhnout a pokračovat",

  // ---- the lane ----------------------------------------------------------------------
  "clip to sheet": "z klipu na list",
  "extract frames": "vytáhnout snímky",
  "pick the frames that stand out": "vybrat snímky, které vyčnívají",
  "remove background": "odstranit pozadí",
  "pack the sheet": "zabalit list",
  "running": "běží",
  "stopped": "zastaveno",
  "only {n} frames stand out: pick them by hand": { one: "vyčnívá jen {n} snímek: vyber je ručně", few: "vyčnívají jen {n} snímky: vyber je ručně", other: "vyčnívá jen {n} snímků: vyber je ručně" },
  "{picked} of {count}": "{picked} z {count}",
  "{method} · the method used last · {name}": "{method} · naposledy použitá metoda · {name}",
  "heights differ by {spread}%: look before packing": "výšky se liší o {spread} %: před zabalením se podívej",
  "written to {sheet}": "zapsáno do {sheet}",
  "it stops at the first step that needs you": "zastaví se u prvního kroku, který tě potřebuje",
  "it stopped where it needs you": "zastavilo se tam, kde tě potřebuje",
  "every step went through": "prošly všechny kroky",
  "open pick →": "otevřít výběr →",
  "open edit →": "otevřít úpravy →",
  "open the sheet →": "otevřít list →",
  "running…": "běží…",
};
