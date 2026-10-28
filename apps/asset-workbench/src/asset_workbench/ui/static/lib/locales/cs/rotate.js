// @ts-check
"use strict";

// Rotate in Czech: the compass of sides, the picks and the turnaround (shared/rotate_dialog.js),
// and the library's rotate… and make character….
// One entry per line.

/** @type {Record<string, import("../../i18n.js").Words>} */
export default {
  // ---- asking ----------------------------------------------------------------------
  "rotate {name}": "otočit {name}",
  "directions": "směry",
  "the picture to rotate": "obrázek k otočení",
  "this picture · {side}": "tento obrázek · {side}",
  "the picture already faces this way": "obrázek už je otočený tímto směrem",
  "{side} (this)": "{side} (tento)",
  "this picture faces": "tento obrázek je otočený",
  "{side} · what to ask for": "{side} · o co požádat",
  "{side} view": "pohled {side}",
  "Choose the sides to render on the compass; the one chosen last shows what it asks for here.": "Na kompasu vyber strany k vykreslení; u naposledy vybrané se tu ukáže, o co žádá.",
  "other": "jiný",
  "other direction": "jiný směr",
  "e.g. seen from above, looking down": "např. viděná shora, s pohledem dolů",
  "needs a pipeline that takes a picture": "chce pipeline, která bere obrázek",
  "pipelines": "pipeline",
  "Import an edit workflow, one with a Load Image node, like Qwen-Image edit.": "Importuj workflow pro úpravy s uzlem Load Image, třeba Qwen-Image edit.",
  "seeds each": "seedů na směr",
  "snap to this picture's colours ({n})": "přichytit k barvám tohoto obrázku ({n})",
  "no direction chosen": "není vybraný žádný směr",
  "{n} directions": { one: "{n} směr", few: "{n} směry", other: "{n} směrů" },
  "{n} seeds": { one: "{n} seed", few: "{n} seedy", other: "{n} seedů" },
  "{n} renders": { one: "{n} render", few: "{n} rendery", other: "{n} renderů" },
  "render {n} directions": { one: "vykreslit {n} směr", few: "vykreslit {n} směry", other: "vykreslit {n} směrů" },
  "start from this picture's seed ({seed})": "začít od seedu tohoto obrázku ({seed})",
  "the other seeds follow it": "další seedy jdou po něm",
  "too high to count on from": "příliš vysoký na to, aby se od něj dalo počítat dál",
  "skip the prompt enhancer (faster)": "přeskočit vylepšovač promptu (rychlejší)",
  "the instruction goes to the model as written": "pokyn jde modelu tak, jak je napsaný",
  "starting…": "spouštím…",
  "{name} · {side} view": "{name} · pohled {side}",
  // ---- picking ---------------------------------------------------------------------
  "the turnaround": "otočka",
  "The views not picked stay in the gallery, labelled {name} · their side. The renders go on if you close this.": "Nevybrané pohledy zůstanou v galerii se štítkem {name} · jejich strana. Když tohle zavřeš, rendery běží dál.",
  "new frame set": "nová sada snímků",
  "with this picture as {side}": "s tímto obrázkem jako {side}",
  "{picked} / {asked} picked": "vybráno {picked} / {asked}",
  "pick a view first": "nejdřív vyber pohled",
  "make frame set →": "vytvořit sadu snímků →",
  "add {n} to {name}'s references": "přidat {n} k referencím {name}",
  "done": "hotovo",
  "did not run: {why}": "neproběhlo: {why}",
  "picked": "vybráno",
  "click the view to use": "klikni na pohled, který použít",
  "{done} of {total}": "{done} z {total}",
  "this view was asked before a reload; its renders are in the gallery": "o tento pohled se žádalo před znovunačtením; jeho rendery jsou v galerii",
  "built {name}": "vytvořeno {name}",
  "added {n} references to {name}": { one: "{n} reference přidána k {name}", few: "{n} reference přidány k {name}", other: "{n} referencí přidáno k {name}" },
  // ---- from the library (panels/library.js) --------------------------------------------
  "rotate…": "otočit…",
  "rotate takes a picture": "otočit jde jen obrázek",
  "make character…": "vytvořit postavu…",
  "a character is made from pictures": "postava se tvoří z obrázků",
  "{n} left out: {why}": { one: "{n} vynechán: {why}", few: "{n} vynechány: {why}", other: "{n} vynecháno: {why}" },
};
