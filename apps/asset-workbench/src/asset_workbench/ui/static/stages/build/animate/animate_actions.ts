// What animate's editor sends: "save to sheet" (the animation's timing kept in the atlas by name,
// where the engine exports read it), "write gif file" (a preview file of a saved one) and
// "remove from the sheet" (asked first).

import { useBanner } from "../../../ui/banner.js";
import { useAction } from "../../../ui/action.js";
import { folderName } from "../../../lib/format.js";
import * as api from "../api.js";
import { TIMING, byPosition, payload, pickFile, runsAt } from "./animate_model.js";
import type { Stored } from "./animate_model.js";
import type { AnimDraft } from "./animate_draft.js";
import { askRemove } from "./animate_remove.js";
import { t } from "../../../lib/i18n.js";

type Handlers = {
  onStored: (stored: Stored, name: string) => void;
  onRemoved: (stored: Stored) => void;
};

export function useEditorActions(d: AnimDraft, { onStored, onRemoved }: Handlers) {
  const showBanner = useBanner();
  const { busy, run } = useAction();
  const { item, knobs } = d;
  // The knobs the atlas keeps: the timing and the runs, as the server reads them.
  const timing = () => {
    const body: Record<string, unknown> = payload(knobs, byPosition(d.repeats, d.base), runsAt(d.runs.runs, d.base));
    return Object.fromEntries([...Object.keys(TIMING), "runs"].filter((k) => k in body).map((k) => [k, body[k]]));
  };
  const store = () => run(() => api.animate.save({ name: d.name.trim(), previous: item ? item.name : null, knobs: timing(), revision: d.sheet.revision }), {
    onDone: (data) => {
      d.setDirty(false);
      d.live.current!.dirty = false;
      showBanner(t("\"{name}\" saved on {sheet}", { name: data.name, sheet: folderName(data.sheet) }));
      onStored(data, data.name!); // a save always answers the name (the schema's AnimationsStored is remove's too)
    },
  });
  // The timing comes from the atlas; the defaults only fill the fields the server reads.
  const writeFile = () => item && run(() => api.animate.export({ name: item.name, knobs: payload({ ...TIMING, ...pickFile(knobs) }), revision: d.sheet.revision }), {
    onDone: (data) => showBanner.done(t("written to {file}", { file: data.output }) + (data.note ? ` (${data.note})` : "")),
  });
  const remove = async () => {
    if (!item || !await askRemove(item.name, d.sheet.animations)) return;
    run(() => api.animate.remove({ name: item.name, revision: d.sheet.revision }), {
      onDone: (data) => {
        d.live.current!.dirty = false;
        onRemoved(data);
      },
    });
  };
  return { store, writeFile, remove, busy };
}
