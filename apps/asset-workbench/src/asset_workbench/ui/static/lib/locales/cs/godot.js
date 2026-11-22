// @ts-check
"use strict";

// A game in a Godot project in Czech (ADR 0006): the game place's Godot tab (shared/godot_tab.tsx,
// its words in shared/godot_model.ts), about's sync and move (shared/godot_about.tsx) and the open
// dialog's card (stages/open.tsx). "Godot", SpriteFrames and TileSet are names and stay. One entry
// per line.

/** @type {Record<string, import("../../i18n.js").Words>} */
export default {
  // ---- the tab ------------------------------------------------------------------------
  "Godot": "Godot",
  "the Godot project": "projekt Godotu",
  "Godot project": "projekt Godotu",
  "a Godot project": "projekt Godotu",
  "folders": "složky",
  "art folder": "složka s grafikou",
  "work folder": "pracovní složka",
  "Where sync writes the sheets, SpriteFrames, TileSets and levels: {ref}": "Kam synchronizace zapisuje listy, SpriteFrames, TileSety a úrovně: {ref}",
  "Renders, frames and the workbench's own state. It holds a .gdignore, so Godot skips it.": "Rendery, snímky a vlastní stav aplikace. Obsahuje .gdignore, takže ji Godot přeskočí.",
  "files shown": "zobrazené soubory",
  "what changes {n}": "co se změní {n}",
  "every file {n}": "všechny soubory {n}",
  "files to sync": "soubory k synchronizaci",
  "Nothing to write: every file is as the workbench has it.": "Není co zapsat: každý soubor je takový, jaký ho má aplikace.",
  "changed in Godot · kept": "změněno v Godotu · ponecháno",
  "atlas": "atlas",
  "manifest": "manifest",
  "last synced {when}": "naposledy synchronizováno {when}",
  "never synced": "ještě nesynchronizováno",
  "nothing to sync": "není co synchronizovat",
  "sync {n} files to Godot": { one: "synchronizovat {n} soubor do Godotu", few: "synchronizovat {n} soubory do Godotu", other: "synchronizovat {n} souborů do Godotu" },
  "synced {n} files to {game}": { one: "synchronizován {n} soubor do {game}", few: "synchronizovány {n} soubory do {game}", other: "synchronizováno {n} souborů do {game}" },
  "kept {n} changed in Godot": { one: "ponechán {n} změněný v Godotu", few: "ponechány {n} změněné v Godotu", other: "ponecháno {n} změněných v Godotu" },
  "could not read the Godot project": "projekt Godotu se nepodařilo přečíst",
  "reading the Godot project…": "čtu projekt Godotu…",
  "reading what a sync would write…": "čtu, co by synchronizace zapsala…",
  // ---- about ----------------------------------------------------------------------------
  "sync": "synchronizace",
  "sync to Godot": "synchronizovat do Godotu",
  "sync to Godot…": "synchronizovat do Godotu…",
  "sync {n} files": { one: "synchronizovat {n} soubor", few: "synchronizovat {n} soubory", other: "synchronizovat {n} souborů" },
  "Everything in the art folder is as the workbench has it.": "Vše ve složce s grafikou je takové, jaké to má aplikace.",
  "{n} files changed since the last sync.": { one: "{n} soubor se změnil od poslední synchronizace.", few: "{n} soubory se změnily od poslední synchronizace.", other: "{n} souborů se změnilo od poslední synchronizace." },
  "Move the game's work into a Godot project's smidja/, and sync its art there.": "Přesuň práci na hře do smidja/ v projektu Godotu a synchronizuj tam její grafiku.",
  "move into a Godot project…": "přesunout do projektu Godotu…",
  "move into a Godot project": "přesunout do projektu Godotu",
  "The folder holding project.godot. The game's work goes in smidja/ inside it, which Godot skips.": "Složka se souborem project.godot. Práce na hře půjde do smidja/ v ní, kterou Godot přeskočí.",
  "choose the Godot project: the folder holding project.godot": "vyber projekt Godotu: složku se souborem project.godot",
  "reading what would move…": "čtu, co by se přesunulo…",
  "goes to": "půjde do",
  "{size} moves into {work}": "{size} se přesune do {work}",
  "moved {name} into {folder}": "{name} přesunuta do {folder}",
  // ---- the open dialog ------------------------------------------------------------------
  "The game's work goes in smidja/ inside it, which Godot skips. Sync writes the art to res://art/.": "Práce na hře půjde do smidja/ v něm, kterou Godot přeskočí. Synchronizace zapíše grafiku do res://art/.",
  "keep renders and frames out of git (.gitignore)": "nedávat rendery a snímky do gitu (.gitignore)",
  "renders/ and frames/ live under smidja/ in the project; the workbench keeps its own state, prompts included, in smidja/.asset-workbench/": "renders/ a frames/ jsou ve smidja/ v projektu; aplikace si svůj stav, včetně promptů, drží v smidja/.asset-workbench/",
  // ---- the status panel's row (shared/godot_status.ts) ----------------------------------
  "{n} files to sync": { one: "{n} soubor k synchronizaci", few: "{n} soubory k synchronizaci", other: "{n} souborů k synchronizaci" },
  "in sync": "synchronizováno",
  "could not read what a sync would write: {reason}": "nepodařilo se zjistit, co by synchronizace zapsala: {reason}",
  "sync…": "synchronizovat…",
};
