// @ts-check
"use strict";

// The sounds and the recorded lines of a game in Czech, where they leave for the game: the game
// export's dialog (shared/game_export/), what its rows and a sync say of them (shared/game_words.ts,
// shared/godot_model.ts) and the way there from the sound place. One entry per line.

/** @type {Record<string, import("../../i18n.js").Words>} */
export default {
  // ---- the dialog -----------------------------------------------------------------------
  "sounds and lines": "zvuky a repliky",
  "sounds and lines, with sounds.json": "zvuky a repliky, se sounds.json",
  "sounds, with sounds.json": "zvuky, se sounds.json",
  "sounds and lines to export": "zvuky a repliky k exportu",
  "each sheet as a SpriteFrames resource, each sound as one that picks among its takes": "každý list jako zdroj SpriteFrames, každý zvuk jako zdroj, který vybírá ze svých pokusů",
  "approved sheets and the sounds in use, into the game's folder": "schválené listy a používané zvuky, do složky hry",
  "export {what}": "exportovat {what}",
  "wrote {what} to {folder}": "do {folder} zapsáno: {what}",
  "{n} sounds not written again": { one: "{n} zvuk se znovu nezapsal", few: "{n} zvuky se znovu nezapsaly", other: "{n} zvuků se znovu nezapsalo" },
  "{n} with takes and none picked": { one: "{n} má pokusy, ale žádný vybraný", few: "{n} mají pokusy, ale žádný vybraný", other: "{n} má pokusy, ale žádný vybraný" },
  "pick in sound": "vybrat ve zvuku",
  "nothing is picked yet": "zatím nic není vybráno",
  "{n} have takes, and none of them is in use. The game gets the takes in use.": { one: "{n} má pokusy a žádný se nepoužívá. Do hry jdou používané pokusy.", few: "{n} mají pokusy a žádný se nepoužívá. Do hry jdou používané pokusy.", other: "{n} má pokusy a žádný se nepoužívá. Do hry jdou používané pokusy." },
  "nothing to hear yet": "zatím není co slyšet",
  "The game gets the sounds and the lines whose takes are in use.": "Do hry jdou zvuky a repliky, jejichž pokusy se používají.",
  "{name}, outside dialogs": "{name}, mimo dialogy",
  // ---- a row ------------------------------------------------------------------------------
  "“{words}”": "„{words}“",
  "sound|by name": "jménem",
  "from frame {n}": "od snímku {n}",
  "{when}, loops": "{when}, ve smyčce",
  "older words": "starší popis",
  "past the end": "za koncem",
  "{n} takes are gone": { one: "{n} pokus chybí", few: "{n} pokusy chybí", other: "{n} pokusů chybí" },
  "its words changed": "změnila se slova",
  "its voice changed": "změnil se hlas",
  "how it is said changed": "změnil se přednes",
  "recorded before a change": "nahráno před změnou",
  "starts on frame {n}, and its animation has {frames}": "začíná na snímku {n} a animace jich má {frames}",
  "made from another description, or for another length": "vyrobeno z jiného popisu nebo pro jinou délku",
  "{n} of its takes are gone from the assets": { one: "{n} z jeho pokusů v podkladech chybí", few: "{n} z jeho pokusů v podkladech chybí", other: "{n} z jeho pokusů v podkladech chybí" },
  "{what} changed since it was recorded": "od nahrání se změnilo: {what}",
  "its words": "slova",
  "how it is said": "přednes",
  // ---- the Godot tab ----------------------------------------------------------------------
  "What is in use goes along, to sounds/ and voices/ in the art folder. The game export has the same choice.": "Co se používá, jde s nimi, do sounds/ a voices/ ve složce s grafikou. Export hry má tutéž volbu.",
  "every sound": "všechny zvuky",
  "export|sound": "zvuk",
  "export|line": "replika",
  "export|lines": "repliky",
  "export|take": "pokus",
  // ---- the way there from the sound place ---------------------------------------------------
  "the sounds in use and the recorded lines, into the game's folder": "používané zvuky a nahrané repliky, do složky hry",
  "the sounds in use and the recorded lines, into the Godot project": "používané zvuky a nahrané repliky, do projektu Godotu",
};
