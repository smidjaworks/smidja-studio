// @ts-check
"use strict";

// A character's sides in Czech (stages/catalog/sides.tsx) and how the game is seen
// (panels/game_about.tsx). One entry per line.

/** @type {Record<string, import("../../i18n.js").Words>} */
export default {
  // ---- game › about ----------------------------------------------------------------
  "how the game is seen": "jak je hra viděna",
  "Side view is a platformer's camera: characters face left and right. Top-down and isometric look from above, so a character faces 4 or 8 ways. The catalog's sides page lays a character out by it.": "Pohled z boku je kamera plošinovky: postavy se otáčejí doleva a doprava. Pohled shora a izometrický se dívají shora, takže postava hledí 4 nebo 8 směry. Strana katalogu se stranami podle toho postavu rozloží.",
  "side view": "z boku",
  "top-down": "shora",
  "isometric": "izometrický",

  // ---- sides -----------------------------------------------------------------------
  "seen from above": "viděno shora",
  "{n} sides missing": { one: "chybí {n} strana", few: "chybí {n} strany", other: "chybí {n} stran" },
  "open the slot, whose drawer makes the missing sides from one it has": "otevřít slot; jeho panel udělá chybějící strany z té, kterou má",
  "make the missing sides…": "udělat chybějící strany…",
  "every side": "každá strana",
  "missing": "chybí",
  "made": "hotovo",
  "A side view: the character faces left and right on one floor, on one clock. Set how the game is seen under game › about. A click opens the player.": "Pohled z boku: postava hledí doleva a doprava na jedné podlaze, v jednom taktu. Jak je hra viděna, se nastavuje v hra › o hře. Kliknutí otevře přehrávač.",
  "Every side the character faces, placed where it faces, on one clock. Set how the game is seen under game › about. A click opens the player.": "Každá strana, kterou postava hledí, umístěná tam, kam hledí, v jednom taktu. Jak je hra viděna, se nastavuje v hra › o hře. Kliknutí otevře přehrávač.",
  "{name} has no portrait in assets": "{name} nemá portrét v podkladech",
  "its moves are made from its portrait: a clip of each move, then one sheet": "pohyby se dělají z portrétu: klip každého pohybu, pak jeden list",
  "{name}'s sides": "strany postavy {name}",
  "the sides of": "strany",
  "its sides are made from its portrait: ask for the places its directions need": "strany se dělají z portrétu: požádej o místa, která potřebují její směry",
  "reading its portrait…": "čtu její portrét…",
};
