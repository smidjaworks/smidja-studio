// Settings › palettes (canvas 2026-11-16, LA): the saved palettes kept for every game, where they
// are managed. A row per palette (its colours as dots, its name, how many and where they came
// from) with rename and remove; "import palette…" in the head takes an extract-palette JSON.
// Generate's palette fold, the colour box and the board's swatches use and fill the same list
// (lib/saved_palettes.ts).

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { SettingGroup, SettingRow } from "../ui/setting_row.js";
import { EmptyState } from "../ui/empty.js";
import { NameDialog } from "../shared/name_dialog.js";
import { RemoveDialog } from "../shared/remove_dialog.js";
import { PaletteDots, usePaletteImport } from "../shared/saved_palettes.js";
import { joined } from "../lib/format.js";
import { removePalette, renamePalette, useSavedPalettes } from "../lib/saved_palettes.js";
import type { SavedPalette } from "../lib/saved_palettes.js";
import { t, tn, tw, w } from "../lib/i18n.js";

type Asked = { what: "rename" | "remove"; palette: SavedPalette };

// Where a palette came from, as it was saved (the board's swatches, generate's palette fold, an
// extract-palette file the server imported): the known ones in the page's words, another as it is.
const MADE_FROM: Record<string, string> = { "board swatches": w("board swatches"), generate: w("generate") };
const EXTRACTED = /^extract-palette: (.+)$/;

function madeFromWords(madeFrom: string | null | undefined): string {
  if (!madeFrom) return "";
  if (MADE_FROM[madeFrom]) return tw(MADE_FROM[madeFrom]);
  const file = EXTRACTED.exec(madeFrom)?.[1];
  return file ? t("extract-palette: {file}", { file }) : madeFrom;
}

// How many colours, and where they came from.
const hintOf = (palette: SavedPalette): string =>
  joined(tn(palette.colours.length, "{n} colour", "{n} colours"), madeFromWords(palette.made_from));

function PaletteRow({ palette, onAsk }: { palette: SavedPalette; onAsk: (asked: Asked) => void }): JSX.Element {
  return (
    <SettingRow label={<><PaletteDots palette={palette} /> {palette.name}</>} hint={hintOf(palette)}>
      <button type="button" class="btn text small" aria-label={t("rename {name}", { name: palette.name })}
        onClick={() => onAsk({ what: "rename", palette })}>{t("rename…")}</button>
      <button type="button" class="btn text small" aria-label={t("remove {name}", { name: palette.name })}
        onClick={() => onAsk({ what: "remove", palette })}>{t("remove…")}</button>
    </SettingRow>
  );
}

// The rename or remove asked about one palette.
function PaletteQuestion({ asked, onClose }: { asked: Asked; onClose: () => void }): JSX.Element {
  const { palette } = asked;
  if (asked.what === "rename") {
    return <NameDialog title={t("rename the palette")} label={t("palette name")} value={palette.name} yes={t("rename")}
      onYes={(name) => renamePalette(palette.id, name)} onClose={onClose} />;
  }
  return <RemoveDialog what={palette.name} kind={t("palette")} stays={t("what was made with its colours keeps them")}
    onConfirm={() => removePalette(palette.id)} onClose={onClose} />;
}

// The section's page: what an "import palette…" brings in, and every palette with its rename and remove.
export function PalettesSection({ head }: { head: (tools: JSX.Element) => JSX.Element }): JSX.Element {
  const palettes = useSavedPalettes();
  const [asked, setAsked] = useState<Asked | null>(null);
  const importing = usePaletteImport();
  const tools = <button type="button" class="btn small text" title={t("a .json extract-palette wrote")} onClick={importing.choose}>{t("import palette…")}</button>;
  return (
    <>
      {head(tools)}
      {importing.input}
      {palettes.length
        ? <SettingGroup label={t("saved palettes")}>{palettes.map((palette) => <PaletteRow key={palette.id} palette={palette} onAsk={setAsked} />)}</SettingGroup>
        : <EmptyState inline title={t("no saved palettes yet")}>{t("save one from generate's palette or a board's swatches, or import one extract-palette wrote")}</EmptyState>}
      {asked && <PaletteQuestion asked={asked} onClose={() => setAsked(null)} />}
    </>
  );
}
