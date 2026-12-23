// @ts-check
"use strict";

// The layers strip in Czech (stages/build/layers_strip.js, edit's and compose's), and compose's
// layers as the strip shows them (canvas 5B: stages/build/compose.js). One entry per line.

/** @type {Record<string, import("../../i18n.js").Words>} */
export default {
  // ---- the strip ---------------------------------------------------------------------
  "layers": "vrstvy",
  "show the layers": "ukázat vrstvy",
  "fold the layers": "sbalit vrstvy",
  "layer name": "název vrstvy",
  "lock: {hint}": "zamknout: {hint}",
  "locked: {hint}": "zamčeno: {hint}",
  "lock {name}": "zamknout {name}",
  "hide {name}": "skrýt {name}",
  "show {name}": "ukázat {name}",
  "hide (alt+click: show only this)": "skrýt (alt+klik: ukázat jen tuto)",
  "show (alt+click: show only this)": "ukázat (alt+klik: ukázat jen tuto)",
  "opacity": "krytí",
  "more layer actions": "další akce s vrstvou",
  // ---- compose's rows ----------------------------------------------------------------
  "base": "základ",
  "the base: a layer above it stands in front, below it behind": "základ: vrstva nad ním stojí vpředu, pod ním vzadu",
  "its set is gone": "její sada zmizela",
  "under the base": "pod základem",
  "on {point}": "na bodu {point}",
  "add a layer": "přidat vrstvu",
  "add a layer…": "přidat vrstvu…",
  "+ layer": "+ vrstva",
  "+ shadow": "+ stín",
  "the base has its shadow": "základ už stín má",
  "a soft shadow drawn under the base's feet, no picture needed": "měkký stín pod nohama základu, bez obrázku",
  "not moved on the preview": "náhled s ní nepohne",
  "how much of {name} shows, on every frame without a key of its own": "kolik je z {name} vidět, na každém snímku bez vlastního klíče",
  "drag a row above or below the base · right-click for more": "přetáhni řádek nad nebo pod základ · pravé tlačítko pro víc",
  // ---- a row's menu ------------------------------------------------------------------
  "layer menu": "nabídka vrstvy",
  "{name} menu": "nabídka {name}",
  "replace the picture…": "vyměnit obrázek…",
  "bring to the front": "dát úplně dopředu",
  "send behind the base": "poslat za základ",
  "show only this": "ukázat jen tuto",
  "show all layers": "ukázat všechny vrstvy",
  "alt+click": "alt+klik",
  // ---- the preview -------------------------------------------------------------------
  "{name} selected": "vybráno: {name}",
  "showing only {name}": "jen {name}",
  "show all": "ukázat vše",
  "{name} is locked: unlock it in the layers to move it here": "{name} je zamčená: odemkni ji ve vrstvách, ať s ní tu pohneš",
  "blend|add": "přičíst",
  "between keys|hold": "držet",
  "linear": "lineárně",
  "ease": "pozvolna",
  "frame|first": "první",
  "frame|last": "poslední",
  "frame|middle": "prostřední",
  "order|front": "vpředu",
  "{n} · still": "{n} · bez pohybu",
  // ---- after the save: add to the catalog as a scene (stages/build/compose_scene.tsx) ----
  "on {sheet} ›": "na {sheet} ›",
};
