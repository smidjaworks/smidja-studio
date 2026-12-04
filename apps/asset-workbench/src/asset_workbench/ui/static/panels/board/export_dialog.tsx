// "export the board" (board fixes canvas 2026-11-14, H3b): what leaves and in which form, said
// before anything is written. The head's *export…* opens it for the board shown, a tab's menu for
// that tab's board. The formats are the server's (exports/board/); what a file is called is
// board_others.ts's, as is the export itself. The format is chips with one hint for the one chosen
// (desktop look canvas 2026-12-04, G); its extension is in the file's name in the foot.
//
//   <BoardExportDialog name="ideas" leaves="13 things · 3 groups" onExport={(format) => …} onClose />

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { t, tw, w } from "../../lib/i18n.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { ChipGroup } from "../../ui/chip.js";
import { Captioned } from "../../ui/fields.js";
import { exportFile } from "./board_others.js";

// Each format: its name, what its file holds and the file's extension.
const FORMATS = [
  { id: "smidjaboard", title: w("a board file"), ext: ".smidjaboard",
    body: w("its things, relations and pictures under their own names; it can be brought back into any game") },
  { id: "board", title: w("a board zip"), ext: ".zip", body: w("the same, as a plain zip") },
  { id: "markdown", title: w("markdown"), ext: ".zip",
    body: w("board.md and its pictures, to read anywhere: groups in reading order, notes as written, the relations listed") },
];

// The formats as chips, by their names.
const chips = (): [string, string][] => FORMATS.map((format) => [format.id, tw(format.title)]);

type BoardExportDialogProps = {
  // The board's name, and what goes with it as far as the page knows ("13 things · 3 groups").
  name: string;
  leaves: string;
  onExport: (format: string) => void;
  onClose: () => void;
};

export function BoardExportDialog({ name, leaves, onExport, onClose }: BoardExportDialogProps): JSX.Element {
  const [format, setFormat] = useState(FORMATS[0].id);
  const chosen = FORMATS.find((each) => each.id === format) ?? FORMATS[0];
  return (
    <Dialog size="form" className="bd-export" label={t("export the board")} onClose={onClose}>
      <DialogHeader title={t("export the board")} onClose={onClose} />
      <div class="dialog-body form-col">
        <p class="bd-export-what"><b>{name}</b> <span class="hint">{leaves}</span></p>
        <Captioned label={t("format")}>
          <ChipGroup className="handoff-choices" label={t("format")} value={format} onChange={setFormat} options={chips()} />
          <span class="hint">{tw(chosen.body)}</span></Captioned>
      </div>
      <div class="dialog-footer bd-export-foot">
        <span class="hint mono bd-export-file">{exportFile(name, format)}</span>
        <button type="button" class="btn text" onClick={onClose}>{t("cancel")}</button>
        <button type="button" class="btn filled" onClick={() => { onExport(format); onClose(); }}>{t("export")}</button>
      </div>
    </Dialog>
  );
}
