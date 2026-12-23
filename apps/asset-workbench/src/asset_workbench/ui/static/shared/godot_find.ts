// A file from the Godot project dropped on the game's Godot tab: what made it, said in a toast that
// opens it (canvas 2026-12-22, C1). The file's own ids say it (GET /catalog/made-by.json is the same
// by path, which the palette asks).

import * as api from "../lib/api.js";
import { base64Of } from "../lib/base64.js";
import { usePlaceDrop } from "../lib/hooks.js";
import { t } from "../lib/i18n.js";
import { useBanner } from "../ui/banner.js";
import type { OpenHit } from "./godot_model.js";

// How many files are dragged over the tab (null while none is), and the handlers for its element.
// Of several dropped, the first is asked.
export function useFindDropped(onOpenHit: OpenHit): ReturnType<typeof usePlaceDrop> {
  const banner = useBanner();
  const find = ([file]: File[]): void => {
    base64Of(file).then((data) => api.catalog.madeByFile(file.name, data)).then(({ hits: [hit] }) => {
      if (hit) banner.done(t("{file} comes from {name}", { file: file.name, name: hit.label }), { action: { label: t("open"), onClick: () => onOpenHit(hit) } });
      else banner.warn(t("{file} does not say what made it. Try its path in the search.", { file: file.name }));
    }).catch((error) => banner.error(error));
  };
  return usePlaceDrop(find);
}
