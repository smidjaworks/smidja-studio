// @ts-check
"use strict";

// Edit's transform in Czech (canvas 2026-10-30, 11A + 11B): the tool and its options bar
// (stages/build/edit/tools/transform.js), what it does (transforming.js), its dialog
// (transform_dialog.js), its entries in the right-click menus (menus.js) and "crop…"
// (crop_dialog.tsx). One entry per line.

/** @type {Record<string, import("../../i18n.js").Words>} */
export default {
  // ---- the tool and its options bar ------------------------------------------------
  "transform": "transformace",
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
  "crop {name}": "oříznout {name}",
  "pixels": "pixely",
  "nearest": "nejbližší",
  "smooth": "hladké",
  "apply to": "použít na",
  "this frame": "tento snímek",
  "selection": "výběr",
  "every frame": "každý snímek",
  // ---- what it does ----------------------------------------------------------------
  "select some pixels first, or turn the whole frame": "nejdřív vyber nějaké pixely, nebo otoč celý snímek",
  "canvas grown to {width}×{height}": "plátno zvětšeno na {width}×{height}",
  "frame {n} is turned; remove the background before turning it": "snímek {n} je otočený; pozadí odstraň před otočením",
  // ---- the dialog ------------------------------------------------------------------
  "transform every frame": "transformovat každý snímek",
  "turn by…": "otočit o…",
  "what": "co",
  "turn": "otočit",
  "flip": "převrátit",
  "angle, clockwise": "úhel, po směru hodin",
  "turn {n} frames": { one: "otočit {n} snímek", few: "otočit {n} snímky", other: "otočit {n} snímků" },
  "flip {n} frames": { one: "převrátit {n} snímek", few: "převrátit {n} snímky", other: "převrátit {n} snímků" },
  "a frame that grows grows every frame of the set with it, so they stay one size": "když se snímek zvětší, zvětší se s ním všechny snímky sady, aby zůstaly stejně velké",
  // ---- the menus -------------------------------------------------------------------
  "on every frame…": "na každém snímku…",
  "flip the {n} checked frames": { one: "převrátit {n} zaškrtnutý snímek", few: "převrátit {n} zaškrtnuté snímky", other: "převrátit {n} zaškrtnutých snímků" },
  "turn the {n} checked frames…": { one: "otočit {n} zaškrtnutý snímek…", few: "otočit {n} zaškrtnuté snímky…", other: "otočit {n} zaškrtnutých snímků…" },
  "flip this frame": "převrátit tento snímek",
  "turn this frame…": "otočit tento snímek…",
  // ---- crop… (stages/build/edit/crop_dialog.tsx), from the frame menu and the size tab ---
  "crop…": "oříznout…",
  "one box, found around the character": "jeden obdélník, nalezený kolem postavy",
  "cut the frames to one box, found around the character": "ořízne snímky na jeden obdélník, nalezený kolem postavy",
  "frame {n} of {count} · the box every frame takes": "snímek {n} z {count} · obdélník, který dostane každý snímek",
  "it starts on the character; drag the box or a handle to change it. Dashed: where the character stands on the other frames.": "začíná na postavě; změníš ho tažením obdélníku nebo úchytu. Čárkovaně: kde stojí postava na ostatních snímcích.",
  "the frame shown": "zobrazený snímek",
  "find the box": "najít obdélník",
  "find the character": "najít postavu",
  "measured on each frame, as edit's character size is, even before the background is removed; one box holds them all": "měří se na každém snímku stejně jako velikost postavy v úpravách, i před odstraněním pozadí; jeden obdélník pojme všechny",
  "everything that shows": "vše, co je vidět",
  "the box of every pixel that is not see-through, stray specks too": "obdélník všech pixelů, které nejsou průhledné, i zatoulaných teček",
  "your own box": "vlastní obdélník",
  "drag it on the frame; the fields below show it in pixels": "natáhni ho na snímku; pole níže ho ukazují v pixelech",
  "one frame: its own box · several: one box that holds each": "jeden snímek: jeho vlastní obdélník · více: jeden obdélník, který pojme každý",
  "room around it": "místo kolem",
  "box in pixels": "obdélník v pixelech",
  "W×H at X, Y": "Š×V na X, Y",
  "width × height at x, y, in the frame's pixels": "šířka × výška na x, y, v pixelech snímku",
  "after the crop": "po oříznutí",
  "box size": "velikost obdélníku",
  "a set keeps one size: only when every frame is cropped": "sada má jednu velikost: jen když se ořízne každý snímek",
  "scale back": "zvětšit zpět",
  "the set takes the box size, {box} · anchors and hand work move with it": "sada dostane velikost obdélníku, {box} · kotvy a ruční práce se posunou s ním",
  "the crop is scaled back to {size} · anchors and hand work move with it": "výřez se zvětší zpět na {size} · kotvy a ruční práce se posunou s ním",
  "the crop is centred in {size} · anchors and hand work move with it": "výřez se vycentruje v {size} · kotvy a ruční práce se posunou s ním",
  "finding the box…": "hledám obdélník…",
  "crop {n} frames": { one: "oříznout {n} snímek", few: "oříznout {n} snímky", other: "oříznout {n} snímků" },
  "crop {n} frames · replace v{v}": { one: "oříznout {n} snímek · nahradit v{v}", few: "oříznout {n} snímky · nahradit v{v}", other: "oříznout {n} snímků · nahradit v{v}" },
  "crop {n} frames · save v{v}": { one: "oříznout {n} snímek · uložit v{v}", few: "oříznout {n} snímky · uložit v{v}", other: "oříznout {n} snímků · uložit v{v}" },
  "{n} frames · v{v} goes, its number is not used again": { one: "{n} snímek · v{v} zmizí, jeho číslo se znovu nepoužije", few: "{n} snímky · v{v} zmizí, jeho číslo se znovu nepoužije", other: "{n} snímků · v{v} zmizí, jeho číslo se znovu nepoužije" },
  "{n} frames · a new version, v{v} stays as it is": { one: "{n} snímek · nová verze, v{v} zůstane, jak je", few: "{n} snímky · nová verze, v{v} zůstane, jak je", other: "{n} snímků · nová verze, v{v} zůstane, jak je" },
};
