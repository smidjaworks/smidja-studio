// Saved palettes, kept for every game (canvas 2026-11-16, LA), as the places that save into them
// or bring one in draw them: a palette named and saved (generate's fold, the board's swatches),
// an extract-palette file chosen and imported (generate's fold, settings › palettes), and a
// palette's colours as a row of dots. The list itself is lib/saved_palettes.ts's.

import type { JSX } from "preact";
import { useRef } from "../vendor/hooks.module.js";
import { useBanner } from "../ui/banner.js";
import { t } from "../lib/i18n.js";
import { importPalette, savePalette } from "../lib/saved_palettes.js";
import type { PaletteColour, SavedPalette } from "../lib/saved_palettes.js";
import { NameDialog } from "./name_dialog.js";

type SavePaletteDialogProps = {
  colours: PaletteColour[];
  madeFrom?: string;
  value?: string;
  onSaved?: (palette: SavedPalette) => void;
  onClose: () => void;
};

// The colours named and kept as a palette for every game; a name another palette has is refused.
export function SavePaletteDialog({ colours, madeFrom, value = "", onSaved, onClose }: SavePaletteDialogProps): JSX.Element {
  const showBanner = useBanner();
  const save = (name: string) => savePalette(name, colours, madeFrom).then((palette) => {
    showBanner.done(t("saved the palette {name}; every game offers it now", { name: palette.name }));
    onSaved?.(palette);
  });
  return <NameDialog title={t("save as a palette")} label={t("palette name")} value={value} yes={t("save")} onYes={save} onClose={onClose} />;
}

// A hidden chooser for an extract-palette JSON file (tools/palette-extractor) and the way to open
// it: `input` goes in the place's markup, `choose()` opens it. The palette imported is said in
// the banner and handed to `onImported`.
export function usePaletteImport(onImported?: (palette: SavedPalette) => void) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const showBanner = useBanner();
  const take = (file: File | undefined) => {
    if (!file) return;
    importPalette(file).then((palette) => {
      showBanner.done(t("imported the palette {name}", { name: palette.name }));
      onImported?.(palette);
    }).catch((error) => showBanner.error(error));
  };
  const input = <input ref={inputRef} type="file" accept=".json,application/json" hidden aria-label={t("a palette file to import")}
    onChange={(event) => { take(event.currentTarget.files?.[0]); event.currentTarget.value = ""; }} />;
  return { input, choose: () => inputRef.current?.click() };
}

// A palette's colours as a row of dots, a few of them.
export function PaletteDots({ palette, most = 12 }: { palette: SavedPalette; most?: number }): JSX.Element {
  return (
    <span class="look-dots" aria-hidden="true">
      {palette.colours.slice(0, most).map((colour, at) => <i key={at} style={`background:${colour.hex}`} title={colour.name ?? colour.hex}></i>)}
    </span>
  );
}
