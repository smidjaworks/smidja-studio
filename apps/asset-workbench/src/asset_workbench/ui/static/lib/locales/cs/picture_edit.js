// @ts-check
"use strict";

// One picture changed by hand, in Czech (TODO canvas 2026-11-16 (2), VB + EA): the viewer's
// "change it · make from it" block (shared/make_block.tsx), the quick turn strip on its picture
// (shared/turn_strip.tsx, shared/use_turn.ts, shared/turn_model.ts) and the edit page of one
// picture. A turn is "otočit", a flip "převrátit", a crop "oříznout". One entry per line.

/** @type {Record<string, import("../../i18n.js").Words>} */
export default {
  // ---- the viewer's block ----------------------------------------------------------
  "change it · make from it": "změnit · udělat z toho",
  "change it": "změnit",
  "make from it": "udělat z toho",
  "send to": "poslat do",
  "edit…": "upravit…",
  "every way to change it or make from it": "všechny způsoby, jak to změnit nebo z toho něco udělat",
  // ---- the quick turn ------------------------------------------------------------
  "turn left": "otočit doleva",
  "turn right": "otočit doprava",
  "flip left to right": "převrátit zleva doprava",
  "flip upside down": "převrátit vzhůru nohama",
  "keep the crop": "ponechat ořez",
  "give up the crop": "zahodit ořez",
  "a crop is drawn": "když se kreslí ořez",
  "crop: drag a box on the picture": "oříznout: táhni rámeček přes obrázek",
  "turned left": "otočeno doleva",
  "turned right": "otočeno doprava",
  "flipped left to right": "převráceno zleva doprava",
  "flipped upside down": "převráceno vzhůru nohama",
  "cropped to {size}": "oříznuto na {size}",
  "back as it was": "zase jako předtím",
  "replace this one…": "nahradit tenhle…",
  "save as a new asset": "uložit jako nový asset",
  "open in the editor →": "otevřít v editoru →",
  "kept as a new asset": "ponecháno jako nový asset",
  "replaced; the picture it showed waits in dropped": "nahrazeno; obrázek, který ukazoval, čeká mezi zahozenými",
  "The changed picture takes its place: its tags, its star and whatever uses it (the catalog, a board, a level) show it from now on. The picture it shows now is not lost: it is kept as “{name} · before”, dropped, to restore from dropped.": "Změněný obrázek zaujme jeho místo: jeho štítky, hvězdička i všechno, co ho používá (katalog, nástěnka, úroveň), od teď ukazují ten nový. Obrázek, který ukazuje teď, se neztratí: zůstane jako „{name} · before“ mezi zahozenými, odkud ho jde obnovit.",
  // ---- the edit page of one picture ----------------------------------------------------
  "the picture could not be opened": "obrázek nejde otevřít",
  "the picture has no frame to edit": "obrázek nemá snímek k úpravě",
  "opening the picture…": "otevírám obrázek…",
  "cropped to {size} as it is kept": "při uložení se ořízne na {size}",
  "no crop": "bez ořezu",
  "only a kept asset is replaced; keep it first, or save as a new asset": "nahradit jde jen ponechaný asset; nejdřív ho ponech, nebo ulož jako nový asset",
};
