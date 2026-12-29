// Export game assets: the catalog's finished animations, packed and written into the game's folder,
// with the sounds in use and the recorded lines. D11 (approved 2026-12-19), a tool in two panes: what
// will be written is on the left, a tab for the sheets (sheets.tsx), one for what is heard (sounds.tsx;
// sounds in the game export canvas 2026-12-29, A) and one for each list the export keeps, assets.json
// and sounds.json. Where and how are the column on the right (side.tsx): the engine, the game folder,
// what to do with files changed in the game, what else goes, and under *more* the id the game loads a
// sheet by and the variations. A row the plan holds back (a sheet whose height drifts, a line whose
// words changed) is unticked and says so, and can be ticked to go anyway. With a folder chosen, the *in
// the game* column says what each row's files are there (the plan's `write`): new, an update of what was
// written last, or changed in the game since (or never written by the workbench); a changed file is kept
// unless the user says replace, and what is the same is not written again. The server does the planning
// and the writing (features/catalog/exports/game.py, sounds.py).
// A character's variations (variations canvas 2026-11-17, N2) each get a folder of their own under the
// base's, `{variation}` in the id pattern, or are left out ("the base only"); a type a variation follows
// is written again as a copy of the base's sheet when "write what one follows" is ticked, and else the
// manifest names it. A row shows its variation's portrait, and a copy says it is the base's.
// The catalog's export menu opens it, and the sound place on its sounds.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { t, tn } from "../../lib/i18n.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogFoot } from "../../ui/dialog_foot.js";
import { TabPanel, Tabs, usePanelId } from "../../ui/tabs.js";
import { counted } from "../../ui/toggles.js";
import { TwoPane } from "../../ui/two_pane.js";
import { soundsWord } from "../game_words.js";
import { countsText } from "./said.js";
import { SheetsTab } from "./sheets.js";
import { GameSide } from "./side.js";
import { SoundsTab } from "./sounds.js";
import { useGameExport } from "./use_export.js";
import type { Exporting } from "./use_export.js";

type TabId = "sheets" | "sounds" | "assets.json" | "sounds.json";
type GameExportProps = { onClose: () => void; start?: "sheets" | "sounds" };

// The foot's sentence: what the export changes in the game's folder, or that nothing outside it is written.
function footOf({ plan, body }: Exporting): string {
  const counts = plan?.counts;
  return counts && body.folder
    ? t("{new} new · {update} to update · {changed} changed in the game; what is the same is not written again",
      { new: counts.new, update: counts.update, changed: counts.changed })
    : t("nothing outside the game's folder is written");
}

export function GameExport({ onClose, start = "sheets" }: GameExportProps): JSX.Element {
  const exporting = useGameExport(onClose);
  const { chosen, busy, body } = exporting;
  const sheets = chosen.only?.length ?? 0;
  const sounds = chosen.only_sounds?.length ?? 0;
  return (
    <Dialog size="tool" label={t("export game assets")} locked={busy} onClose={onClose}>
      <DialogHeader onClose={onClose} title={t("export game assets")} />
      <TwoPane label={t("what will be written")} main={<GameMain exporting={exporting} start={start} />} side={<GameSide exporting={exporting} />} />
      <DialogFoot outcome={footOf(exporting)} onCancel={onClose}
        commit={sounds > 0 ? t("export {what}", { what: countsText(sheets, sounds) }) : tn(sheets, "export {n} sheet", "export {n} sheets")}
        busy={busy} disabled={!body.folder || sheets + sounds === 0} onCommit={exporting.go} />
    </Dialog>
  );
}

type GameMainProps = { exporting: Exporting; start: TabId };

// The left pane: what will be written, a tab for each kind of it, or a list the export keeps.
function GameMain({ exporting, start }: GameMainProps): JSX.Element {
  const [asked, setAsked] = useState<TabId>(start);
  const panel = usePanelId();
  const { plan, sounds } = exporting;
  const heard: [TabId, Children][] = [["sounds", counted(soundsWord(sounds.hasLines), plan?.sounds?.rows.length ?? "")]];
  const tabs: [TabId, Children][] = [["sheets", counted(t("sheets"), plan ? plan.rows.length : "")], ...(sounds.isShown ? heard : []),
    ["assets.json", "assets.json"], ...(sounds.isShown ? [["sounds.json", "sounds.json"] as [TabId, Children]] : [])];
  // The sounds' tabs go when the sounds do.
  const tab = tabs.some(([id]) => id === asked) ? asked : "sheets";
  return (
    <>
      <Tabs label={t("what the export writes")} value={tab} onChange={(id) => setAsked(id as TabId)} panel={panel} tabs={tabs} />
      <TabPanel panel={panel} value={tab}>
        {tab === "sheets" && <SheetsTab exporting={exporting} />}
        {tab === "sounds" && <SoundsTab exporting={exporting} />}
        {tab === "assets.json" && <pre class="cat-preview game-manifest">{plan ? plan.manifest : ""}</pre>}
        {tab === "sounds.json" && <pre class="cat-preview game-manifest">{plan?.sounds?.manifest ?? ""}</pre>}
      </TabPanel>
    </>
  );
}
