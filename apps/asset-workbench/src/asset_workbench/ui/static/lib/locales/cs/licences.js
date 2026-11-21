// @ts-check
"use strict";

// The model licences in Czech: the game place's licences tab (shared/licences_tab.tsx, its words
// in shared/licences_model.ts) and where the studio is (settings › appearance). "show", "needs a
// look", "made from", "actions", "copied", "could not copy", "pictures", "sound" and "{n} renders"
// are said elsewhere. One entry per line.

/** @type {Record<string, import("../../i18n.js").Words>} */
export default {
  // ---- the tab ------------------------------------------------------------------------
  "licences": "licence",
  "commercial ok": "komerčně v pořádku",
  "with a condition": "s podmínkou",
  "model not known": "neznámý model",
  "not for games you sell": "ne pro hry na prodej",
  "not in the EU": "ne v EU",
  "not where you are": "ne tam, kde jsi",
  "{name} is no longer here, so its models are not known": "{name} už tu není, takže jeho modely nejsou známé",
  "{file}: not a model the app knows": "{file}: model, který aplikace nezná",
  "{n} made with models marked commercial ok": { one: "{n} od modelu označeného komerčně v pořádku", few: "{n} od modelů označených komerčně v pořádku", other: "{n} od modelů označených komerčně v pořádku" },
  "{n} with a condition (below)": { one: "{n} s podmínkou (níže)", few: "{n} s podmínkou (níže)", other: "{n} s podmínkou (níže)" },
  "{n} no model made": { one: "{n} nevytvořil žádný model", few: "{n} nevytvořil žádný model", other: "{n} nevytvořil žádný model" },
  "{n} more files are clear: {parts}": { one: "{n} další soubor je v pořádku: {parts}", few: "{n} další soubory jsou v pořádku: {parts}", other: "{n} dalších souborů je v pořádku: {parts}" },
  "animation frames from clips": "snímky animací z klipů",
  "The game's {what} were made with AI models ({models}) and edited by hand. The game makes nothing with AI while it is played.": "Herní {what} vznikly pomocí AI modelů ({models}) a byly upraveny ručně. Hra během hraní nic pomocí AI nevytváří.",
  "Made with {name}.": "Vytvořeno pomocí {name}.",
  "no model made it": "nevytvořil ho žádný model",
  "show its set →": "ukázat jeho sadu →",
  "files in the game's folder": "soubory ve složce hry",
  "in the game's folder": "ve složce hry",
  "made with": "vytvořeno pomocí",
  "credits": "titulky",
  "Steam AI disclosure": "prohlášení o AI pro Steam",
  "no model asks for a credit": "žádný model nechce být uveden",
  "copy credits": "kopírovat titulky",
  "copy disclosure": "kopírovat prohlášení",
  "every file": "každý soubor",
  "read for a studio in the EU": "posouzeno pro studio v EU",
  "read for a studio outside the EU": "posouzeno pro studio mimo EU",
  "change in settings": "změnit v nastavení",
  "{n} files in the game's folder were made with models that are not licensed for a game you sell here, or that the app does not know. Redo them, or read those models' licences.": {
    one: "{n} soubor ve složce hry vytvořil model, jehož licence tady nedovoluje hru prodávat, nebo který aplikace nezná. Udělej ho znovu, nebo si přečti licenci toho modelu.",
    few: "{n} soubory ve složce hry vytvořily modely, jejichž licence tady nedovolují hru prodávat, nebo které aplikace nezná. Udělej je znovu, nebo si přečti licence těch modelů.",
    other: "{n} souborů ve složce hry vytvořily modely, jejichž licence tady nedovolují hru prodávat, nebo které aplikace nezná. Udělej je znovu, nebo si přečti licence těch modelů.",
  },
  "what each file was made from, by its history · licences read on {date}, a summary and not legal advice · the guide's Models and licences says more": "z čeho každý soubor vznikl, podle jeho historie · licence čteny {date}, shrnutí, ne právní rada · víc říká stránka návodu Modely a licence",
  "nothing exported to the game yet": "do hry zatím nic exportováno",
  "This tab reads the game's folder the game export last wrote to. Export the catalog's sheets into the game first.": "Tato karta čte složku hry, do které naposledy zapisoval export hry. Nejdřív exportuj listy katalogu do hry.",
  "could not read the game's folder": "složku hry nešlo přečíst",
  "reading the game's folder…": "čtu složku hry…",
  "no sheets in the game's folder": "ve složce hry nejsou žádné listy",
  "The game export has not written a sheet into {folder} yet.": "Export hry do {folder} zatím nezapsal žádný list.",
  // ---- settings › appearance ----------------------------------------------------------
  "where your studio is": "kde je tvoje studio",
  "some model licences leave the EU out; game › licences reads this": "některé licence modelů EU vynechávají; hra › licence se podle toho řídí",
  "in the EU": "v EU",
  "elsewhere": "jinde",
};
