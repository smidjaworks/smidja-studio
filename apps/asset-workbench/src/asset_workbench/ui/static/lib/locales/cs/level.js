// @ts-check
"use strict";

// The level's export in Czech: the dialog (panels/level/export.tsx) and the head's export button
// (panels/level/editor_parts.tsx). An engine's name (Godot, Tiled, JSON) stays as it is. "cancel",
// "file", "size", "state" and "new" are other modules'. One entry per line.

/** @type {Record<string, import("../../i18n.js").Words>} */
export default {
  // ---- the head ---------------------------------------------------------------------
  "export…": "exportovat…",
  "export to {engine}…": "exportovat do {engine}…",
  "live · {engine}": "živě · {engine}",
  // ---- the dialog -------------------------------------------------------------------
  "export level": "exportovat úroveň",
  "export level to": "exportovat úroveň do",
  "engine": "engine",
  "a scene, TileSets and SpriteFrames in its project": "scéna, TileSety a SpriteFrames v jeho projektu",
  "a .tmx map, which most engines import": "mapa .tmx, kterou umí načíst většina enginů",
  "the level itself, for a game that reads it": "samotná úroveň, pro hru, která ji čte",
  "game folder": "složka hry",
  "A Godot 4.3 or newer project: the folder holding project.godot.": "Projekt Godot 4.3 nebo novější: složka s project.godot.",
  "Any folder that is there. Nothing outside it is written.": "Jakákoli existující složka. Mimo ni se nic nezapíše.",
  "choose the game's folder: the one holding project.godot": "vyber složku hry: tu s project.godot",
  "choose the game's folder": "vyber složku hry",
  "Choose the game's folder first.": "Nejdřív vyber složku hry.",
  "the scene": "scéna",
  "the map": "mapa",
  "the level file": "soubor úrovně",
  "live link": "živé propojení",
  "write every save into the game": "zapisovat každé uložení do hry",
  "With the link on, each save of this level is written straight into the game as {engine} reads it. A file changed there since it was written is never written over.": "Se zapnutým propojením se každé uložení této úrovně zapíše rovnou do hry tak, jak ji čte {engine}. Soubor, který se tam od zápisu změnil, se nikdy nepřepíše.",
  "what will be written": "co se zapíše",
  "files to write": "soubory k zápisu",
  "{n} files": { one: "{n} soubor", few: "{n} soubory", other: "{n} souborů" },
  "{new} new · {update} to update · {unchanged} unchanged": "{new} nových · {update} k aktualizaci · {unchanged} beze změny",
  "update": "aktualizace",
  "unchanged": "beze změny",
  "changed in Godot": "změněno v Godotu",
  "changed since written": "změněno od zápisu",
  "needs the game's folder": "chce složku hry",
  "reading the level…": "čtu úroveň…",
  "{n} files changed since the workbench wrote them: writing replaces what was added there.": { one: "{n} soubor se změnil od chvíle, kdy ho workbench zapsal: zápis nahradí, co se tam přidalo.", few: "{n} soubory se změnily od chvíle, kdy je workbench zapsal: zápis nahradí, co se tam přidalo.", other: "{n} souborů se změnilo od chvíle, kdy je workbench zapsal: zápis nahradí, co se tam přidalo." },
  "files changed since written": "soubory změněné od zápisu",
  "keep Godot's": "ponechat z Godotu",
  "keep the game's": "ponechat ze hry",
  "replace": "nahradit",
  "not going": "nepůjde",
  "Godot 4.3 or newer: Parallax2D and TileMapLayer": "Godot 4.3 nebo novější: Parallax2D a TileMapLayer",
  "Tiled 1.10 or newer: a .tmx map with its tilesets inside": "Tiled 1.10 nebo novější: mapa .tmx s tilesety uvnitř",
  "plain JSON, valid against the level model's JSON Schema": "čistý JSON, platný podle JSON Schema modelu úrovně",
  "nothing to write": "nic k zápisu",
  "export {n} files": { one: "exportovat {n} soubor", few: "exportovat {n} soubory", other: "exportovat {n} souborů" },
  "wrote {n} files to {folder}": { one: "zapsán {n} soubor do {folder}", few: "zapsány {n} soubory do {folder}", other: "zapsáno {n} souborů do {folder}" },
  "live: every save of this level is written into {folder}": "živě: každé uložení této úrovně se zapíše do {folder}",
  "the live link is off": "živé propojení je vypnuté",
};
