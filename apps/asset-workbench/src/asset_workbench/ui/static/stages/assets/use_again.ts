// Again, new seed (in the window canvas 2026-12-16, row b): one key and no question. One more of the
// asset goes on the line at once, asked as it was with another seed (POST /generate/again), its tile
// beside the first; the note that says so can take it back.

import * as api from "../../lib/api.js";
import { t } from "../../lib/i18n.js";
import { randomSeed } from "../../lib/seeds.js";
import { assetWhat } from "../../shared/asset_tile.js";
import { isInLine } from "../../state/progress_model.js";
import { forgetAsk, noteAsk } from "./beside.js";
import type { Entry } from "./assets_model.js";
import type { AssetsList } from "./use_assets_list.js";

const UNDO_MS = 10000; // how long the note stays, to take it back

// Off the line while it waits, stopped at once while it renders; made already, it is an asset as
// any other, and the note says so.
async function takeBack(id: string, list: AssetsList): Promise<void> {
  const line = await api.renders.line();
  const entry = line.entries.find((one) => one.id === id);
  if (!entry || !isInLine(entry)) { list.showBanner.info(t("it had rendered already; it waits to review")); return; }
  if (entry.state === "running") await api.renders.stopOne(id, true);
  else await api.renders.remove(id);
  forgetAsk(id);
}

export function useAgain(list: AssetsList): (item: Entry) => Promise<void> {
  return async (item) => {
    try {
      const { render } = await api.generate.again({ library: item.id, seed: randomSeed() });
      noteAsk({ id: render.id, sources: [item.id], total: 1 });
      list.showBanner.info(t("{what} again, with a new seed", { what: assetWhat(item) }), { ms: UNDO_MS,
        action: { label: t("undo"), onClick: () => { takeBack(render.id, list).catch(list.fail); } } });
    } catch (error) { list.fail(error); }
  };
}
