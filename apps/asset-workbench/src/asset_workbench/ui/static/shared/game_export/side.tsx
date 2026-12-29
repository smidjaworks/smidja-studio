// The right column of the game export: where and how, in the order it is decided: the engine, the
// folder, files changed in the game, what else goes, and the id pattern and the variations under *more*.

import type { JSX } from "preact";
import { t, tc, tn, tw, w } from "../../lib/i18n.js";
import { ChipGroup } from "../../ui/chip.js";
import { DialogError } from "../../ui/dialog_error.js";
import { Captioned, TextField } from "../../ui/fields.js";
import { MoreFold } from "../../ui/fold_section.js";
import { Check, checkedOf, Segmented } from "../../ui/toggles.js";
import { useEngines } from "../engines.js";
import { ID_PATTERN } from "../export_options.js";
import { ConflictChoice } from "../exportdialog.js";
import { FolderField } from "../folder_browser.js";
import { FIRST_ENGINES, inWords, PLAIN, VARIATIONS } from "./options.js";
import type { Options } from "./options.js";
import type { Exporting } from "./use_export.js";

// What each engine writes beside a sheet's png and atlas, the hint under its chip; an engine not
// named here has none.
const SHEET_WRITES: Record<string, string> = {
  godot: w("each sheet as a SpriteFrames resource"),
  unity: w("each sheet with the .png.meta Unity slices it by"),
  plain: w("the sheets and their atlas JSON, for any engine"),
};

// What an engine writes, for the hint under the chips: Godot has a file of its own for a sound too.
const engineWrites = (id: string, hasSounds: boolean): string => {
  if (hasSounds && id === "godot") return t("each sheet as a SpriteFrames resource, each sound as one that picks among its takes");
  return SHEET_WRITES[id] ? tw(SHEET_WRITES[id]) : "";
};

// Which folder of the game's to choose, where any other would take the files and show nothing.
const folderHint = (id: string): string | null => (id === "unity" ? t("A folder under the project's Assets/: Unity imports nothing outside it.") : null);

export function GameSide({ exporting }: { exporting: Exporting }): JSX.Element {
  const { options, set, where, sounds } = exporting;
  const engines = useEngines("sheet", { first: FIRST_ENGINES, after: [PLAIN] });
  return (
    <>
      <Captioned label={t("engine")}>
        {/* a chip's value is one of the engines the server listed */}
        <ChipGroup className="handoff-choices" label={t("engine")} value={options.engine} options={inWords(engines)} onChange={(engine) => set({ engine: engine as Options["engine"] })} />
        <span class="hint">{engineWrites(options.engine, sounds.isShown)}</span>
      </Captioned>
      <FolderField folder={where} label={t("game folder")} hint={folderHint(options.engine)} />
      <ChangedField exporting={exporting} />
      <Captioned label={t("also")}>
        <Check label={t("frame data: pivots, boxes, points")} checked={options.frame_data}
          onChange={(e) => set({ frame_data: checkedOf(e) })} />
        <Check label={t("assets.json manifest")} checked={options.manifest}
          onChange={(e) => set({ manifest: checkedOf(e) })} />
        {sounds.isOffered && <Check label={sounds.hasLines ? t("sounds and lines, with sounds.json") : t("sounds, with sounds.json")} checked={!!options.sounds}
          onChange={(e) => set({ sounds: checkedOf(e) })} />}
      </Captioned>
      <MoreFold summary={options.pattern}>
        <TextField label={t("id pattern")} value={options.pattern} placeholder={ID_PATTERN}
          onInput={(e) => set({ pattern: e.currentTarget.value })} />
        <span class="hint">{"{character} {variation} {animation} {direction} · " + t("the id the game loads a sheet by")}</span>
        <VariationsField options={options} set={set} />
      </MoreFold>
      <DialogError error={exporting.problem} />
    </>
  );
}

// Files changed in the game's folder since the workbench wrote them: keep the game's, or replace.
function ChangedField({ exporting }: { exporting: Exporting }): JSX.Element | null {
  const changed = exporting.plan?.counts ? exporting.plan.counts.changed : 0;
  if (changed === 0) return null;
  return (
    <div class="stack gap-6">
      <ConflictChoice keep={t("keep the game's")} value={exporting.conflicts} onChange={exporting.setConflicts} />
      <span class="hint warn">{tn(changed, "{n} file in the game's folder changed since the workbench wrote it, or was never written by it.",
        "{n} files in the game's folder changed since the workbench wrote them, or were never written by it.")}</span>
    </div>
  );
}

type VariationsFieldProps = { options: Options; set: (patch: Partial<Options>) => void };

// Each variation in a folder of its own, or the bases alone; and whether what one follows is copied.
function VariationsField({ options, set }: VariationsFieldProps): JSX.Element {
  return (
    <>
      <span class="field-cap">{tc("catalog", "variations")}</span>
      <Segmented wide label={tc("catalog", "variations")} value={options.variations} options={inWords(VARIATIONS)} onChange={(variations) => set({ variations })} />
      <Check label={t("write what one follows from the base too")} checked={!!options.write_followed} disabled={options.variations === "base_only"}
        onChange={(e) => set({ write_followed: checkedOf(e) })} />
      <span class="hint">{options.write_followed
        ? t("a copy of the base's sheet goes in each variation's folder, under the same animation names")
        : t("assets.json says which animations a variation takes from the base")}</span>
    </>
  );
}
