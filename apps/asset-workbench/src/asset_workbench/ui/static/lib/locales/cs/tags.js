// @ts-check
"use strict";

// The game's tags in Czech: the game place's tags tab (shared/tags_tab.tsx) and the tag box with
// describe's suggestions (shared/marks.tsx TagEditor). "tags", "all", "catalog", "assets",
// "prompts", "actions", "show", "rename", "remove…" and "cancel" are said
// elsewhere. One entry per line.

/** @type {Record<string, import("../../i18n.js").Words>} */
export default {
  // ---- the tags tab ----------------------------------------------------------------
  "reading the tags…": "čtu štítky…",
  "the tags could not be read": "štítky nejde přečíst",
  "search tags": "hledat štítky",
  "look alike": "podobné",
  "used once": "použité jednou",
  "new tag…": "nový štítek…",
  "no tags yet": "zatím žádné štítky",
  "Tag a picture, a prompt or a catalog item, or make one here.": "Označ štítkem obrázek, prompt nebo položku katalogu, nebo štítek vytvoř tady.",
  "no tag matches": "žádný štítek neodpovídá",
  "show every tag": "zobrazit všechny štítky",
  "tag": "štítek",
  "also written as": "píše se i jako",
  "renders": "rendery",
  "{tags} are used as their own tags": "{tags} se používají jako samostatné štítky",
  "{n} look alike": { one: "{n} podobný", few: "{n} podobné", other: "{n} podobných" },
  "merge {n} into {tag}": { one: "sloučit {n} do {tag}", few: "sloučit {n} do {tag}", other: "sloučit {n} do {tag}" },
  "not the same": "nejsou totéž",
  "rename…": "přejmenovat…",
  "merge into…": "sloučit do…",
  "show in assets →": "zobrazit v podkladech →",
  "A merge rewrites the tag on every character, asset, prompt and render, and keeps the old spelling under \"also written as\": typed later, it saves as the kept tag.": "Sloučení přepíše štítek na každé postavě, podkladu, promptu i renderu a staré psaní nechá pod „píše se i jako“: když ho později napíšeš, uloží se jako ponechaný štítek.",
  "{n} items": { one: "{n} položce", few: "{n} položkách", other: "{n} položkách" },
  "renamed {tag} to {to} on {items}": "{tag} přejmenován na {to} na {items}",
  "merged {tags} into {into} on {items}": "{tags} sloučeno do {into} na {items}",
  "{tag} is a tag of this game now": "{tag} je teď štítkem této hry",
  "{tags} stay apart": "{tags} zůstávají oddělené",
  "new tag": "nový štítek",
  "make tag": "vytvořit štítek",
  "rename {tag}": "přejmenovat {tag}",
  "new name": "nové jméno",
  "Taken off:": "Sejme se z:",
  "The pictures, prompts and catalog items stay; only the tag goes, with its old spellings and the auto-tag rules that add it.": "Obrázky, prompty a položky katalogu zůstanou; odejde jen štítek, s jeho starým psaním a pravidly, která ho přidávají.",
  "merge {tag} into…": "sloučit {tag} do…",
  "items tagged {tag} take the tag chosen · {tag} kept as an old spelling": "položky se štítkem {tag} dostanou vybraný štítek · {tag} zůstane jako starý zápis",
  "merge into": "sloučit do",
  "choose a tag": "vyber štítek",
  "merge": "sloučit",
  "removed {tag}": "{tag} odstraněn",

  // ---- the tag box and describe's suggestions ---------------------------------------
  "{n} of {max}": "{n} z {max}",
  "add a tag": "přidat štítek",
  "tag limit reached": "štítků je nejvíc, kolik smí být",
  "add a tag, press Enter": "přidej štítek, potvrď Enterem",
  "{typed} is written {tag} in this game": "{typed} se v této hře píše {tag}",
  "this game's tags": "štítky této hry",
  "suggested from this game's tags": "navrženo ze štítků této hry",
  "said as {words}: kept as {tags}": "řečeno jako {words}: ponecháno jako {tags}",
  "new to this game": "v této hře nové",
  "nothing more to suggest": "nic dalšího k navržení",
  "suggesting…": "navrhuji…",
  "suggest tags": "navrhnout štítky",
  "add the {n} from the list": { one: "přidat {n} ze seznamu", few: "přidat {n} ze seznamu", other: "přidat {n} ze seznamu" },
};
