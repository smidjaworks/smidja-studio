// @ts-check
"use strict";

// Czech: the server's refusals by code, and the page's sentences by their English, one module
// per part of the page (docs/spec/i18n.md). lib/i18n.js loads this when Czech is chosen.

import board from "./cs/board.js";
import catalogMake from "./cs/catalog_make.js";
import catalogPlay from "./cs/catalog_play.js";
import catalogSides from "./cs/catalog_sides.js";
import compose from "./cs/compose.js";
import edit from "./cs/edit.js";
import editTransform from "./cs/edit_transform.js";
import errors from "./cs/errors.js";
import gallery from "./cs/gallery.js";
import lane from "./cs/lane.js";
import level from "./cs/level.js";
import lineup from "./cs/lineup.js";
import moves from "./cs/moves.js";
import generate from "./cs/generate.js";
import prompts from "./cs/prompts.js";
import rotate from "./cs/rotate.js";
import sheet from "./cs/sheet.js";
import build from "./cs/build.js";
import editStep from "./cs/edit_step.js";
import catalog from "./cs/catalog.js";
import shell from "./cs/shell.js";
import story from "./cs/story.js";
import tags from "./cs/tags.js";
import updates from "./cs/updates.js";

/** @type {import("../i18n.js").Catalog} */
export default {
  errors,
  ui: { ...shell, ...board, ...catalogMake, ...catalogPlay, ...rotate, ...moves, ...edit, ...editTransform, ...generate, ...prompts, ...gallery, ...updates, ...lineup, ...catalogSides, ...story, ...lane, ...tags, ...compose, ...level, ...sheet, ...build, ...editStep, ...catalog },
};
