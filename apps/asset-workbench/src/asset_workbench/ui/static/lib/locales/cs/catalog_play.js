// @ts-check
"use strict";

// Playing the catalog's animations in Czech: a character's reel (stages/catalog/reel.tsx) and the
// ways on from the player of a slot (stages/catalog/slot_player.tsx).
// One entry per line.

/** @type {Record<string, import("../../i18n.js").Words>} */
export default {
  // ---- the reel -----------------------------------------------------------------------
  "mirror a missing side": "zrcadlit chybějící stranu",
  "{n} off: {list}": { one: "{n} mimo: {list}", few: "{n} mimo: {list}", other: "{n} mimo: {list}" },
  "{type} stands {n} px": "{type} stojí {n} px",
  "one direction": "jeden směr",
  "{name}: open the player": "{name}: otevřít přehrávač",
  "{side}, mirrored": "{side}, zrcadleně",
  "set to stand {n} px": "nastaveno na výšku {n} px",
  "not made": "nevytvořeno",
  "nothing linked": "nic nepropojeno",
  "required": "povinné",
  "no file": "bez souboru",
  "assign a sheet…": "přiřadit list…",
  "open the player": "otevřít přehrávač",
  "It requires no animation yet: give it a template under details.": "Zatím nevyžaduje žádnou animaci: dej jí šablonu v podrobnostech.",
  "edit its frames": "upravit její snímky",
  "{n} px under {type}": "o {n} px nižší než {type}",
  "{n} px over {type}": "o {n} px vyšší než {type}",
  "{n} px under its set height": "o {n} px nižší než nastavená výška",
  "{n} px over its set height": "o {n} px vyšší než nastavená výška",
  "nothing plays here yet": "zatím tu nic nehraje",
  "Assign a sheet to one of the animations.": "Přiřaď list některé z animací.",

  // ---- the ways on --------------------------------------------------------------------
  "open the slot": "otevřít slot",
  "assign another file…": "přiřadit jiný soubor…",
  "edit its frames →": "upravit její snímky →",
  "pick its frames →": "vybrat její snímky →",
  "open {set} in edit": "otevřít {set} v úpravách",
  "open its animations": "otevřít její animace",
  "open in the scene →": "otevřít ve scéně →",
  "open in {step} →": "otevřít v kroku {step} →",
  "the editor": "úpravy",
  "open its sheet's set in the scene step, with this animation as the base": "otevřít sadu jejího listu v kroku scény, s touto animací jako základem",
  "only an animation file: a scene rides an animation of a sheet": "jen soubor animace: scéna stojí na animaci listu",
  "the frame set its sheet was made from is not known": "sada snímků, ze které byl její list udělán, není známá",

  // ---- the play control under every picture (shared/anim_play.js Transport) -----------
  "a frame back": "o snímek zpět",
  "a frame on": "o snímek dál",
  "play": "přehrát",
  "pause": "pozastavit",
  // ---- a scene's composed file playing (stages/catalog/scene_player.tsx) ----------------
  "view…": "zobrazit…",
  "open the set it was composed in, in the scene step": "otevřít sadu, ve které vznikla, v kroku scény",
  "no composed file or slot yet: give the scene a layer that is a slot": "zatím žádný složený soubor ani slot: dej scéně vrstvu, která je slotem",
};
