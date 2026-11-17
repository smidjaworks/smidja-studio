// @ts-check
"use strict";

// Ties between catalog characters in Czech (stages/catalog/relations.tsx, relations_view.tsx,
// relation_forms.tsx, relation_graph.tsx, relation_model.ts). One entry per line.

/** @type {Record<string, import("../../i18n.js").Words>} */
export default {
  // ---- kinds and their groups ------------------------------------------------------
  "family": "rodina",
  "serves": "slouží",
  "friends": "přátelé",
  "mentors": "mentoři",
  "rivals and enemies": "rivalové a nepřátelé",

  // ---- a tie in words --------------------------------------------------------------
  "both ways · {words}": "oběma směry · {words}",
  "{from} is {to}'s {words}": "{from} je pro {to}: {words}",
  "both ways": "oběma směry",
  "tie|one way": "jedním směrem",
  "which way": "kterým směrem",
  "tie": "pouto",
  "the tie": "pouto",
  "the tie between {from} and {to}": "pouto mezi {from} a {to}",
  "removed the tie": "pouto odebráno",
  "tied {from} and {to}": "{from} a {to} svázáni",
  "{to} is {from}'s, instead": "naopak: {to} je pro {from}",

  // ---- the forms -------------------------------------------------------------------
  "to": "k",
  "choose a character": "vyber postavu",
  "{name} is their": "{name} je pro ni",
  "mother, sister, rival since the frost festival": "matka, sestra, rivalka od mrazivé slavnosti",
  "a tie kept in the catalog": "pouto uložené v katalogu",
  "note · markdown": "poznámka · markdown",

  // ---- the relations tab -----------------------------------------------------------
  "open the tie": "otevřít pouto",
  "not two characters yet": "zatím nejsou dvě postavy",
  "Make two characters, then tie them here or in a character's relations view.": "Udělej dvě postavy a pak je svaž tady nebo v pohledu vztahy u postavy.",
  "the relations map": "mapa vztahů",
  "Pick a tie's chip to change it, or a card to open the character.": "Vyber štítek pouta a uprav ho, nebo kartu a otevři postavu.",
  "{n} ties": { one: "{n} pouto", few: "{n} pouta", other: "{n} pout" },
  "forget where the cards were dragged and lay them out again": "zapomenout, kam byly karty přetaženy, a rozložit je znovu",
  "relate two…": "svázat dvě…",

  // ---- a character's relations -----------------------------------------------------
  "{name}'s ties": "pouta postavy {name}",
  "no ties yet": "zatím žádná pouta",
  "Relate {name} to another character: family, a friend, a rival, a mentor.": "Svaž postavu {name} s jinou: rodina, přítel, rival, mentor.",
  "the tie's menu": "nabídka pouta",
  "edit in the relations map": "upravit v mapě vztahů",
  "the ties, drawn": "pouta nakreslená",
  "open the whole map in catalog › relations →": "otevřít celou mapu v katalog › vztahy →",

  // ---- removing a character --------------------------------------------------------
  "ties to other characters": "pouta s jinými postavami",
};
