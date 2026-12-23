// Saved palettes, kept for every game (canvas 2026-11-16, LA): the server's list held for the page,
// so the colour box (ui/color_box.tsx) shows it at once as it opens and every place that saves,
// renames, removes or imports one tells the others. The server keeps them in the home's
// palettes.json (services/saved_palettes.py).

import * as api from "./api.js";
import { base64Of } from "./base64.js";
import { heldList } from "./held_list.js";

export type SavedPalette = Schema<"SavedPalette">;
export type PaletteColour = Schema<"PaletteColourBody">;

const palettes = heldList<SavedPalette>(() => api.palettes.list().then((answer) => answer.palettes));
export const heldPalettes = palettes.held;
export const loadPalettes = palettes.load;
export const useSavedPalettes = palettes.use;

// A new palette of these colours, named; `madeFrom` says where they came from, in words.
export const savePalette = (name: string, colours: PaletteColour[], madeFrom?: string): Promise<SavedPalette> =>
  api.palettes.save({ name, colours, made_from: madeFrom ?? null }).then(palettes.changed);

export const renamePalette = (id: string, name: string): Promise<SavedPalette> => api.palettes.rename(id, name).then(palettes.changed);

export const removePalette = (id: string): Promise<unknown> => api.palettes.remove(id).then(palettes.changed);

// An extract-palette JSON file (tools/palette-extractor) imported as a palette.
export const importPalette = (file: File): Promise<SavedPalette> =>
  base64Of(file).then((data) => api.palettes.import(file.name, data)).then(palettes.changed);

// The colours as hexes, for a place that holds only those.
export const hexesOf = (palette: SavedPalette): string[] => palette.colours.map((colour) => colour.hex);
