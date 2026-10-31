// @ts-check
"use strict";

// Edit's transform in Czech (canvas 2026-10-30, 11A + 11B): the tool and its options bar
// (stages/build/edit/tools/transform.js), what it does (transforming.js), its dialog
// (transform_dialog.js) and its entries in the right-click menus (menus.js). One entry per line.

/** @type {Record<string, import("../../i18n.js").Words>} */
export default {
  // ---- the tool and its options bar ------------------------------------------------
  "transform": "transformace",
  "drag to turn freely (shift: 15° steps) · enter applies · esc cancels": "tažením otočíte volně (shift: po 15°) · enter použije · esc zruší",
  "flip across": "převrátit vodorovně",
  "flip down": "převrátit svisle",
  "turn left 90°": "otočit doleva o 90°",
  "turn right 90°": "otočit doprava o 90°",
  "turn 180°": "otočit o 180°",
  "turn {angle}°": "otočit o {angle}°",
  "angle": "úhel",
  "apply": "použít",
  "edges": "okraje",
  "grow canvas": "zvětšit plátno",
  "crop": "oříznout",
  "pixels": "pixely",
  "nearest": "nejbližší",
  "smooth": "hladké",
  "apply to": "použít na",
  "this frame": "tento snímek",
  "selection": "výběr",
  "every frame": "každý snímek",
  // ---- what it does ----------------------------------------------------------------
  "select some pixels first, or turn the whole frame": "nejdřív vyberte nějaké pixely, nebo otočte celý snímek",
  "canvas grown to {width}×{height}": "plátno zvětšeno na {width}×{height}",
  "frame {n} is turned; remove the background before turning it": "snímek {n} je otočený; pozadí odstraňte před otočením",
  // ---- the dialog ------------------------------------------------------------------
  "transform every frame": "transformovat každý snímek",
  "turn by…": "otočit o…",
  "what": "co",
  "turn": "otočit",
  "flip": "převrátit",
  "angle, clockwise": "úhel, po směru hodin",
  "a frame that grows grows every frame of the set with it, so they stay one size": "když se snímek zvětší, zvětší se s ním všechny snímky sady, aby zůstaly stejně velké",
  // ---- the menus -------------------------------------------------------------------
  "on every frame…": "na každém snímku…",
  "flip the {n} checked frames": { one: "převrátit {n} zaškrtnutý snímek", few: "převrátit {n} zaškrtnuté snímky", other: "převrátit {n} zaškrtnutých snímků" },
  "turn the {n} checked frames…": { one: "otočit {n} zaškrtnutý snímek…", few: "otočit {n} zaškrtnuté snímky…", other: "otočit {n} zaškrtnutých snímků…" },
  "flip this frame": "převrátit tento snímek",
  "turn this frame…": "otočit tento snímek…",
};
