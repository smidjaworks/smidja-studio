// The sheet place's head (build places rethink canvas 2026-11-17): which sheet is open, from the
// game's sheets by name, and "+ new sheet…", a sheet of its own name started from the open set.
// Opening a sheet opens the set it is packed from (services/sheets.py); `onOpened` reads the
// build state again.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { SelectBox } from "../../ui/select.js";
import { useBanner, workingWhile } from "../../ui/banner.js";
import * as api from "../../lib/api.js";
import { useAnswer } from "../../lib/hooks.js";
import { NameDialog } from "../../shared/name_dialog.js";
import { t, tn } from "../../lib/i18n.js";

type SheetRow = Schema<"SheetRow">;
const NEW_SHEET = "+new-sheet";

const optionOf = (row: SheetRow) => ({
  value: row.name,
  label: row.packed ? `${row.name} · ${tn(row.frames, "{n} frame", "{n} frames")}` : t("{name} · not packed yet", { name: row.name }),
  detail: row.sets.join(", "),
});

type SheetOpenerProps = { set: string | null; sheet: string | null; onOpened: () => void };

export function SheetOpener({ set, sheet, onOpened }: SheetOpenerProps): JSX.Element {
  const showBanner = useBanner();
  const [isNaming, setNaming] = useState(false);
  const [list] = useAnswer(() => api.build.sheets(), [set ?? "", sheet ?? ""], { onError: showBanner.error });
  const open = (name: string) => workingWhile(showBanner, t("opening {name}…", { name }), api.build.openSheet(name)).then(onOpened).catch(showBanner.error);
  const make = (name: string) => api.build.newSheet(name, set ?? "").then((answer) => { onOpened(); return answer; });
  const rows = list ? list.sheets : [];
  const shown = sheet ?? set ?? "";
  const options = [
    ...(rows.some((row) => row.name === shown) ? [] : [{ value: shown, label: t("{name} · not packed yet", { name: shown }) }]),
    ...rows.map(optionOf),
    ...(set ? [{ value: NEW_SHEET, label: t("+ new sheet from {set}…", { set }), action: true }] : []),
  ];
  return (
    <>
      <span class="setbar-label">{t("sheet")}</span>
      <SelectBox className="setbar-select" size="sm" label={t("sheet")} value={shown} options={options}
        onChange={(e) => (e.currentTarget.value === NEW_SHEET ? setNaming(true) : open(e.currentTarget.value))} />
      {isNaming && <NameDialog title={t("new sheet from {set}", { set: set ?? "" })} suggested label={t("sheet name")} max={64}
        value={`${set}-sheet`} yes={t("start the sheet")} onYes={make} onClose={() => setNaming(false)} />}
    </>
  );
}
