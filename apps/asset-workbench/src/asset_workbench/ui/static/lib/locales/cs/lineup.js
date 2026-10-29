// @ts-check
"use strict";

// The catalog's line-up in Czech (stages/catalog/lineup.js): the height check and every animation.
// One entry per line.

/** @type {Record<string, import("../../i18n.js").Words>} */
export default {
  // ---- head and tools --------------------------------------------------------------
  "line-up": "sestava",
  "does every character stand as tall as it should, and move at the same pace": "je každá postava tak vysoká, jak má být, a hýbe se stejným tempem",
  "every animation, every character, one floor per animation": "každá animace, každá postava, jedna podlaha na animaci",
  "view": "pohled",
  "one animation": "jedna animace",
  "every animation": "každá animace",
  "animation": "animace",
  "facing": "směr",
  "order": "řazení",
  "by height": "podle výšky",
  "by name": "podle jména",
  "by role": "podle role",
  "size": "velikost",
  "true scale": "skutečná velikost",
  "same height": "stejná výška",
  "all": "všechny",
  "{n} off": { one: "{n} mimo", few: "{n} mimo", other: "{n} mimo" },
  "nothing off": "nic mimo",
  "no animation files yet": "zatím žádné soubory animací",
  "Save one from animate, or assign one from the library or a character's reel.": "Ulož nějakou z animace, nebo ji přiřaď z knihovny či z přehrávky postavy.",
  // ---- the height check ------------------------------------------------------------
  "no {type} yet": "zatím bez {type}",
  "no file yet": "zatím bez souboru",
  "assign…": "přiřadit…",
  "{side}, mirrored": "{side}, zrcadleně",
  "only {side}": "jen {side}",
  "{what}: open the player": "{what}: otevřít přehrávač",
  "set to stand {n} px": "nastaveno na výšku {n} px",
  "{name} stands {n} px now": "{name} je teď vysoká {n} px",
  "heights and pace": "výšky a tempo",
  "stands": "stojí",
  "set": "nastaveno",
  "frames": "snímky",
  "not set": "nenastaveno",
  "set from file": "nastavit ze souboru",
  "set {name}'s standing height from the file": "nastavit výšku postavy {name} ze souboru",
  "Middle pace is {fps} fps; one 2 or more away is marked.": "Prostřední tempo je {fps} fps; to, co se liší o 2 a víc, je označené.",
  "Stands is the opaque height of the file in its pixels; set is the character's standing height, marked when more than a tenth away. Set from file writes the measured height as the character's.": "Stojí je neprůhledná výška souboru v jeho pixelech; nastaveno je výška postavy, označená, když se liší o víc než desetinu. Nastavit ze souboru zapíše změřenou výšku jako výšku postavy.",
  "A character stands on the floor by its lowest opaque pixel. A click opens the player.": "Postava stojí na podlaze svým nejnižším neprůhledným pixelem. Kliknutí otevře přehrávač.",
  // ---- every animation -------------------------------------------------------------
  "The cast requires no animation yet: give its characters a template.": "Sestava zatím nevyžaduje žádnou animaci: dej jejím postavám šablonu.",
  "{role} · set {n} px": "{role} · nastaveno {n} px",
  "{k} of {n}": "{k} z {n}",
  "{what}: open the slot": "{what}: otevřít slot",
  "required": "vyžadováno",
  "not in template": "není v šabloně",
  "One floor per animation type in the cast's templates, at one zoom: a walk shorter than its own idle, or an imp that runs twice as fast as the rest, stands out down a column or across a row. A dashed cell is not made; a click opens the slot.": "Jedna podlaha na každý typ animace ze šablon sestavy, v jednom přiblížení: chůze nižší než vlastní stání nebo skřítek, který běží dvakrát rychleji než ostatní, vyčnívá ve sloupci či v řádku. Čárkovaná buňka ještě není hotová; kliknutí otevře slot.",
};
