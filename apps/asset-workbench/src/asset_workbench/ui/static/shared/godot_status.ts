// The status panel's row for a game inside its Godot project (state/status_sources.ts; canvas
// 2026-11-21, S3 + 2A): how many files a sync would write, read when the game opens, after a sync
// or a new art folder, every two minutes and when the tab is shown again. Behind, it is a look
// the icon counts; its action opens game › Godot, where the plan is and the sync. Any other game
// has no row.

import { useCallback, useEffect, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { joined } from "../lib/format.js";
import { errorText, t, tn } from "../lib/i18n.js";
import { useRecheckOnVisible } from "../lib/hooks.js";
import { registerStatusFeed } from "../state/status_sources.js";
import type { StatusSource } from "../state/status_sources.js";
import { followGodot, godotFolders, leftOut, syncedLine, writes } from "./godot_model.js";
import type { SyncPlan } from "./godot_model.js";

const READ_MS = 120000;
const GODOT_TAB = "#/game?tab=godot";

type PlanRead = { folder: string | null; plan: SyncPlan | null; error: string | null };
const NOTHING: PlanRead = { folder: null, plan: null, error: null };

// Bumped each time the open Godot game, its art folder or what a sync would write changes.
function useGodotChanges(): number {
  const [count, setCount] = useState(0);
  useEffect(() => followGodot(() => setCount((n) => n + 1)), []);
  return count;
}

// What a sync of the open Godot game would write, read again on each change and every two minutes.
function useGodotPlan(): PlanRead {
  const changes = useGodotChanges();
  const [read, setRead] = useState<PlanRead>(NOTHING);
  const folder = godotFolders()?.folder ?? null;
  const ask = useCallback(() => {
    if (!folder || document.hidden) return;
    const still = () => godotFolders()?.folder === folder;
    api.catalog.godot.plan()
      .then((plan) => { if (still()) setRead({ folder, plan, error: null }); })
      .catch((error) => { if (still()) setRead({ folder, plan: null, error: errorText(error) }); });
  }, [folder]);
  useEffect(() => {
    ask();
    const timer = window.setInterval(ask, READ_MS);
    return () => window.clearInterval(timer);
  }, [ask, changes]);
  useRecheckOnVisible(ask);
  return folder && read.folder === folder ? read : { ...NOTHING, folder };
}

function godotLine({ plan, error }: PlanRead): string {
  if (error) return t("could not read what a sync would write: {reason}", { reason: error });
  if (!plan) return t("reading what a sync would write…");
  const n = writes(plan);
  const out = leftOut(plan);
  // With something left out the game is not "in sync", whatever its files say.
  const head = n ? tn(n, "{n} file to sync", "{n} files to sync") : out ? "" : t("in sync");
  return joined(head, out, syncedLine(plan.synced));
}

function godotTone({ plan, error }: PlanRead): StatusSource["tone"] {
  if (error || !plan) return "unknown";
  // A sheet left out is to be put right; a level's picture (an unpainted layer) may just not be made yet.
  return writes(plan) || plan.held.some((one) => one.said) ? "warn" : "ok";
}

function useGodotFeed(): StatusSource[] {
  const read = useGodotPlan();
  if (!read.folder) return [];
  return [{
    id: "godot", group: "game", name: "Godot", tone: godotTone(read), line: godotLine(read),
    isChecking: !read.plan && !read.error,
    action: { label: t("sync…"), run: () => { window.location.hash = GODOT_TAB; }, leaves: true },
  }];
}

registerStatusFeed(useGodotFeed);
