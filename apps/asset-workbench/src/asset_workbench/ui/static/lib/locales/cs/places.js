// @ts-check
"use strict";

// The game's own places in Czech: the game place and its tabs (panels/game.tsx, disk.tsx,
// game_about.tsx), the frame sets place (panels/frame_sets*.ts*) and the prompts place
// (panels/prompts_place.tsx, prompts_browser.tsx). A frame set is "sada snímků", footage
// "záběry", to prune "pročistit". One entry per line.

/** @type {Record<string, import("../../i18n.js").Words>} */
export default {
  // ---- the game place ----
  "about": "o hře",
  "disk": "disk",
  "footage sources": "zdroje záběrů",
  "no game open": "není otevřená žádná hra",
  "Open a game to see its disk, pipelines and footage.": "Otevři hru a uvidíš její disk, pipeline a záběry.",
  "the game": "hra",
  "the game's settings": "nastavení hry",
  "what it is made of, and what it takes on disk": "z čeho se skládá a kolik zabírá na disku",

  // ---- the disk tab ----
  "a folder": "složka",
  "caches the stages keep": "mezipaměti, které si kroky drží",
  "can be made again": "dá se vytvořit znovu",
  "disk use by source and frame set": "využití disku podle zdroje a sady snímků",
  "disk|none": "nic",
  "Every folder here is a source; pruning would lose work.": "Každá složka tady je zdroj; pročištění by přišlo o práci.",
  "freed {size} from {n} projects": { one: "uvolněno {size} z {n} projektu", few: "uvolněno {size} ze {n} projektů", other: "uvolněno {size} z {n} projektů" },
  "measuring the folders…": "měřím složky…",
  "nothing on disk yet": "na disku zatím nic není",
  "nothing to free": "není co uvolnit",
  "nothing to make again": "nic se nedá vytvořit znovu",
  "prune {size}…": "pročistit {size}…",
  "prune…": "pročistit…",
  "source / set": "zdroj / sada",
  "The game's frames, picks, cutouts and sheets show here with the room they take.": "Snímky, výběry, výřezy a listy hry se tu ukážou i s místem, které zabírají.",
  "total": "celkem",
  "Up to {size} can be made again. Sets other sets were made from are listed, never ticked for you.": "Až {size} se dá vytvořit znovu. Sady, ze kterých vznikly jiné sady, jsou uvedené, ale nikdy se samy nezaškrtnou.",
  "what this game takes, and what can be made again": "co tato hra zabírá a co se dá vytvořit znovu",
  "what {game} takes, and what can be made again": "co zabírá {game} a co se dá vytvořit znovu",
  "{n} sources": { one: "{n} zdroj", few: "{n} zdroje", other: "{n} zdrojů" },
  "{size} source, not ticked": "{size} zdroj, nezaškrtnuto",

  // ---- the frame sets place ----
  "about this frame set": "o této sadě snímků",
  "all sources": "všechny zdroje",
  "back to {name}": "zpět na {name}",
  "Build one from kept renders in assets, import a folder or a video, or add footage to the game from its tab.": "Postav ji z ponechaných renderů v podkladech, importuj složku nebo video, nebo přidej hře záběry na její záložce.",
  "everything in this game": "vše v této hře",
  "everything in {game}": "vše v {game}",
  "largest first": "největší první",
  "made from another": "vzniklé z jiné",
  "made from {name}": "vzniklo z {name}",
  "no frame sets from this source": "z tohoto zdroje nejsou žádné sady snímků",
  "no frame sets yet": "zatím žádné sady snímků",
  "no set matches": "žádná sada neodpovídá",
  "no set matches “{query}”": "„{query}“ neodpovídá žádná sada",
  "Pick all sources.": "Vyber všechny zdroje.",
  "removed {n} sets and what was built from them": { one: "odebrána {n} sada a co se z ní postavilo", few: "odebrány {n} sady a co se z nich postavilo", other: "odebráno {n} sad a co se z nich postavilo" },
  "search a name, source or the set it was made from": "hledat jméno, zdroj nebo sadu, ze které vznikla",
  "search frame sets": "hledat sady snímků",
  "selected frame sets": "vybrané sady snímků",
  "show every frame": "ukázat všechny snímky",
  "show frames": "ukázat snímky",
  "show frames, open in pick, or remove": "ukázat snímky, otevřít ve výběru, nebo odebrat",
  "The search and the filter above hide every set.": "Hledání a filtr výše skrývají všechny sady.",
  "the main folder": "hlavní složka",
  "the sets of this game, from every source": "sady této hry ze všech zdrojů",
  "the sets of {game}, from every source": "sady hry {game} ze všech zdrojů",
  "which sets": "které sady",
  "{name}: show frames, open in pick or remove": "{name}: ukázat snímky, otevřít ve výběru nebo odebrat",

  // ---- the prompts place ----
  "a variation of another saved prompt": "obměna jiného uloženého promptu",
  "copy the prompt": "zkopírovat prompt",
  "edit the text": "upravit text",
  "edit; the old text is kept as a version": "upravit; starý text zůstane jako verze",
  "make it a prompt of its own": "udělat z něj samostatný prompt",
  "no prompt picked": "není vybraný žádný prompt",
  "no variations": "žádné obměny",
  "One text so far. Editing keeps the old one here.": "Zatím jediný text. Úprava tu ponechá ten starý.",
  "Pick a saved prompt to see its text, versions and variations.": "Vyber uložený prompt a uvidíš jeho text, verze a obměny.",
  "saved in this game": "uloženo v této hře",
  "saved in {game}": "uloženo v {game}",
  "saved prompt {name}": "uložený prompt {name}",
  "saved {when}": "uloženo {when}",
  "styles {n}": "styly {n}",
  "variations": "obměny",
  "what to show": "co ukázat",
  "Write variations of it on the prompts step, or file another saved prompt here.": "Napiš jeho obměny v kroku promptů, nebo sem zařaď jiný uložený prompt.",
  "{n} saved": "uloženo {n}",

  // ---- elsewhere in the shell ----
  "describing": "popisování",
  "results": "výsledky",
  "splitting": "rozdělování",
};
