// What animate's editor sends: "save to sheet" (the animation's timing kept in the atlas by name,
// where the engine exports read it), "write gif file" (a preview file of a saved one) and
// "remove from the sheet" (asked first).

import { useBanner } from "../../../ui/banner.js";
import { folderName } from "../../../lib/format.js";
import * as api from "../api.js";
import { TIMING, byPosition, payload, pickFile, runsAt } from "./animate_model.js";
import type { SheetAnimation } from "./animate_model.js";
import type { AnimDraft } from "./animate_draft.js";
import { removeAsk } from "./animate_remove.js";
import { t } from "../../../lib/i18n.js";

type Handlers = {
  onStored: (animations: SheetAnimation[], name: string) => void;
  onRemoved: (animations: SheetAnimation[]) => void;
};

export function useEditorActions(d: AnimDraft, { onStored, onRemoved }: Handlers) {
  const showBanner = useBanner();
  const { item, knobs } = d;
  // The knobs the atlas keeps: the timing and the runs, as the server reads them.
  const timing = () => {
    const body: Record<string, unknown> = payload(knobs, byPosition(d.repeats, d.base), runsAt(d.runs.runs, d.base));
    return Object.fromEntries([...Object.keys(TIMING), "runs"].filter((k) => k in body).map((k) => [k, body[k]]));
  };
  return {
    store: async () => {
      try {
        const data = await api.animate.save({ name: d.name.trim(), previous: item ? item.name : null, knobs: timing() });
        d.setDirty(false);
        d.live.current!.dirty = false;
        showBanner(t("\"{name}\" saved on {sheet}", { name: data.name, sheet: folderName(data.sheet) }));
        onStored(data.animations, data.name!); // a save always answers the name (the schema's AnimationsStored is remove's too)
      } catch (error) {
        showBanner.error(error as Error);
      }
    },
    writeFile: async () => {
      if (!item) return;
      try {
        // The timing comes from the atlas; the defaults only fill the fields the server reads.
        const data = await api.animate.export({ name: item.name, knobs: payload({ ...TIMING, ...pickFile(knobs) }) });
        showBanner.done(t("written to {file}", { file: data.output }) + (data.note ? ` (${data.note})` : ""));
      } catch (error) {
        showBanner.error(error as Error);
      }
    },
    remove: async () => {
      if (!item) return;
      const yes = await api.askFirst({ title: t("remove “{name}” from the sheet?", { name: item.name }),
        action: t("remove “{name}”", { name: item.name }), danger: true, remove: removeAsk(item.name, d.sheet.animations) });
      if (!yes) return;
      try {
        const data = await api.animate.remove({ name: item.name });
        d.live.current!.dirty = false;
        onRemoved(data.animations);
      } catch (error) {
        showBanner.error(error as Error);
      }
    },
  };
}
