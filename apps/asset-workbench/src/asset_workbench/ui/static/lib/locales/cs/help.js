// @ts-check
"use strict";

// A setting's help in Czech (ui/help_tip.tsx, its words where a "?" is used) and the guide in the
// app (panels/guide_drawer.tsx, the palette's "open the guide"). One entry per line.

/** @type {Record<string, import("../../i18n.js").Words>} */
export default {
  // ---- HelpTip and the guide drawer ------------------------------------------
  "read more in the guide →": "víc v průvodci →",
  "about {setting}": "o nastavení {setting}",
  "guide": "průvodce",
  "the guide": "průvodce",
  "open in a window": "otevřít v okně",
  "close the guide": "zavřít průvodce",
  "open the guide": "otevřít průvodce",
  "the docs and the guide, in a drawer": "dokumentace a průvodce v postranním panelu",
  // ---- generate: the seeds and the palette -----------------------------------
  "How the seed changes from one image to the next: increment adds one, fixed keeps it, random draws a new one.": "Jak se seed mění od jednoho obrázku k dalšímu: increment přičte jedničku, fixed ho drží, random vylosuje nový.",
  "How often the seed changes: for every image, once for each prompt, or once for the whole run.": "Jak často se seed mění: u každého obrázku, jednou pro každý prompt, nebo jednou pro celý běh.",
  "Adds the colours to the end of every prompt as words. It works with every pipeline; a model may follow it loosely.": "Přidá barvy slovy na konec každého promptu. Funguje s každou pipeline; model se jimi ale může řídit volně.",
  "Sends a strip of the colours as the picture the pipeline reads. Only a pipeline with a source picture titled “palette” takes it.": "Pošle pruh barev jako obrázek, který pipeline čte. Vezme ho jen pipeline se zdrojovým obrázkem nazvaným „palette“.",
  "This pipeline has none: choose another, or write it into the prompt.": "Tato pipeline žádný nemá: vyber jinou, nebo ji napiš do promptu.",
  "After the render, every pixel moves to its nearest palette colour: exact colours, at the cost of smooth shading. The render as it was is kept beside it.": "Po renderu se každý pixel posune na nejbližší barvu palety: barvy přesně, za cenu plynulého stínování. Původní render zůstane vedle.",
  // ---- render options and the clip's canvas ----------------------------------
  "start from its seed": "začít od jeho seedu",
  "snap to its colours": "přichytit k jeho barvám",
  "skip the prompt enhancer": "přeskočit vylepšovač promptu",
  "The first result starts from the seed the picture was made with, and the others follow it, so the results stay closest to the picture.": "První výsledek začne od seedu, se kterým obrázek vznikl, a další ho následují, takže výsledky zůstanou obrázku nejblíž.",
  "Every result is moved to the source picture's colours, so it keeps them exactly, at the cost of smooth shading.": "Každý výsledek se převede do barev zdrojového obrázku, takže je drží přesně, za cenu plynulého stínování.",
  "This pipeline has a model rewrite the instruction before every picture. Skipped, your words go as they are, and it is faster.": "Tahle pipeline nechá model před každým obrázkem přepsat pokyn. Když ho přeskočíš, tvoje slova jdou tak, jak jsou, a je to rychlejší.",
  "Each clip is rendered at the canvas's size. Give the character room to reach or jump; the picture is never scaled or cut.": "Každý klip se renderuje ve velikosti plátna. Dej postavě místo, kam sáhnout nebo skočit; obrázek se nikdy nezmenšuje ani neořezává.",
};
