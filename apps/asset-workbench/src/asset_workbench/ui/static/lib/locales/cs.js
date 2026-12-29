// @ts-check
"use strict";

// Czech: the server's refusals by code, and the page's sentences by their English, one module
// per part of the page (docs/spec/i18n.md). lib/i18n.js loads this when Czech is chosen.
//
// The key is the English sentence itself, as the code writes it (t("remove set")); there is no
// English file and no message ids. This is the gettext way (GNU gettext's msgid, Django's
// gettext, Qt's tr(), WordPress's __()), chosen so the code reads as plain English and the
// English can never be missing. A plural is { one, few, other } (CLDR's categories, as ICU and
// gettext's ngettext use them), keyed by the English "other" form, like gettext's msgid_plural.
// A word one place says differently (tc("level", "play")) is keyed "level|play", like gettext's
// msgctxt. The Czech says "ty" (vyber, napiš), never "vy", the errors too.
// Changing an English sentence changes its key: move its Czech with it (tests/ui/test_i18n.py
// fails on a sentence with no Czech and on Czech nothing asks for). The keys are one flat list;
// the files under cs/ only split it by the area that first needed a sentence. Another language
// would be a sibling of this file and its folder.

import board from "./cs/board.js";
import catalogMake from "./cs/catalog_make.js";
import catalogPlay from "./cs/catalog_play.js";
import catalogSides from "./cs/catalog_sides.js";
import catalogRelations from "./cs/catalog_relations.js";
import compose from "./cs/compose.js";
import edit from "./cs/edit.js";
import editColours from "./cs/edit_colours.js";
import editStrays from "./cs/edit_strays.js";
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
import variant from "./cs/variant.js";
import sheet from "./cs/sheet.js";
import build from "./cs/build.js";
import editStep from "./cs/edit_step.js";
import catalog from "./cs/catalog.js";
import shared from "./cs/shared.js";
import levelEditor from "./cs/level_editor.js";
import promptsStep from "./cs/prompts_step.js";
import generateStep from "./cs/generate_step.js";
import places from "./cs/places.js";
import recipes from "./cs/recipes.js";
import shell from "./cs/shell.js";
import story from "./cs/story.js";
import tags from "./cs/tags.js";
import licences from "./cs/licences.js";
import godot from "./cs/godot.js";
import gameSounds from "./cs/game_sounds.js";
import updates from "./cs/updates.js";
import sound from "./cs/sound.js";
import help from "./cs/help.js";
import pictureEdit from "./cs/picture_edit.js";

/** @type {import("../i18n.js").Catalog} */
export default {
  errors,
  ui: { ...shell, ...board, ...catalogMake, ...catalogPlay, ...rotate, ...moves, ...edit, ...editTransform, ...editStrays, ...editColours, ...generate, ...prompts, ...gallery, ...updates, ...lineup, ...catalogSides, ...catalogRelations, ...story, ...lane, ...tags, ...licences, ...godot, ...compose, ...level, ...sheet, ...build, ...editStep, ...catalog, ...shared, ...levelEditor, ...promptsStep, ...generateStep, ...places, ...recipes, ...variant, ...help, ...pictureEdit, ...sound, ...gameSounds },
};
