// What import draws on the assets place apart from its button in the head: the file chooser's
// hidden input, the veil while files are dragged over the place, and the list of files first
// (use_import.ts holds what they do).

import type { JSX } from "preact";
import { joined } from "../../lib/format.js";
import { t, tn } from "../../lib/i18n.js";
import { DropVeil } from "../../ui/drop_veil.js";
import { ImportDialog } from "./import_dialog.js";
import { takesText } from "./import_model.js";
import type { KindId } from "./import_model.js";
import type { Import } from "./use_import.js";

// The veil's line: how many files (when the drag says), what is taken, and where they are kept.
function veilHint(dragged: number, kinds: KindId[], game: string | null | undefined): string {
  return joined(
    dragged > 0 && tn(dragged, "{n} file", "{n} files"),
    takesText(kinds),
    t("they are kept in {game}", { game: game || t("this game") }),
  );
}

type ImportPartsProps = { importing: Import; dragged: number | null; game: string | null | undefined; onError: (error: unknown) => void };

export function ImportParts({ importing, dragged, game, onError }: ImportPartsProps): JSX.Element {
  const { kinds } = importing.ways;
  return (
    <>
      {dragged !== null && <DropVeil title={t("drop to import into assets")} hint={veilHint(dragged, kinds, game)} />}
      {importing.fileInput}
      {importing.listing && <ImportDialog files={importing.listing} kinds={kinds} onImport={importing.importNow}
        onError={onError} onClose={importing.closeList} />}
    </>
  );
}
