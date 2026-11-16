// Saved palettes, kept for every game (canvas 2026-11-16, LA): the server's list held for the page,
// so the colour box (ui/color_box.tsx) shows it at once as it opens and every place that saves,
// renames, removes or imports one tells the others. The server keeps them in the home's
// palettes.json (services/saved_palettes.py).

import { useEffect, useState } from "../vendor/hooks.module.js";
import * as api from "./api.js";

export type SavedPalette = Schema<"SavedPalette">;
export type PaletteColour = Schema<"PaletteColourBody">;

let held: SavedPalette[] = [];
const listeners = new Set<(palettes: SavedPalette[]) => void>();

const keep = (palettes: SavedPalette[]): SavedPalette[] => {
  held = palettes;
  listeners.forEach((listener) => listener(held));
  return held;
};

// The palettes as last read; empty until the first read.
export const heldPalettes = (): SavedPalette[] => held;

// The server's list, read again; a failed read keeps what was held.
export function loadPalettes(): Promise<SavedPalette[]> {
  return api.palettes.list().then((answer) => keep(answer.palettes)).catch(() => held);
}

// Hears every change to the list; returns the unsubscribe.
export function onPalettes(listener: (palettes: SavedPalette[]) => void): () => void {
  listeners.add(listener);
  return () => { listeners.delete(listener); };
}

// The list for a component: read once as it mounts, then kept up with every change.
export function useSavedPalettes(): SavedPalette[] {
  const [palettes, setPalettes] = useState<SavedPalette[]>(held);
  useEffect(() => {
    const stop = onPalettes(setPalettes);
    loadPalettes();
    return stop;
  }, []);
  return palettes;
}

const changed = <T>(answer: T): Promise<T> => loadPalettes().then(() => answer);

// A new palette of these colours, named; `madeFrom` says where they came from, in words.
export const savePalette = (name: string, colours: PaletteColour[], madeFrom?: string): Promise<SavedPalette> =>
  api.palettes.save({ name, colours, made_from: madeFrom ?? null }).then(changed);

export const renamePalette = (id: string, name: string): Promise<SavedPalette> => api.palettes.rename(id, name).then(changed);

export const removePalette = (id: string): Promise<unknown> => api.palettes.remove(id).then(changed);

// A file's bytes as base64, as the server takes an upload.
function base64Of(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",")[1] ?? "");
    reader.onerror = () => reject(reader.error ?? new Error(file.name));
    reader.readAsDataURL(file);
  });
}

// An extract-palette JSON file (tools/palette-extractor) imported as a palette.
export const importPalette = (file: File): Promise<SavedPalette> =>
  base64Of(file).then((data) => api.palettes.import(file.name, data)).then(changed);

// The colours as hexes, for a place that holds only those.
export const hexesOf = (palette: SavedPalette): string[] => palette.colours.map((colour) => colour.hex);
