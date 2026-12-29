// The game export's state: its choices, the plan they make with the rows ticked, and the export.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import { useAnswer, PLAN_DELAY } from "../../lib/hooks.js";
import { useBanner } from "../../ui/banner.js";
import { usePref } from "../../lib/prefs.js";
import * as api from "../../lib/api.js";
import { useAction } from "../../ui/action.js";
import { EXPORT_PREF, soundsGo } from "../export_options.js";
import { useFolder } from "../folder_browser.js";
import { startFolder } from "../godot_model.js";
import { bodyOf, DEFAULTS, isKept, keyOf } from "./options.js";
import type { Body, Conflicts, Options, Plan, SheetRow, SoundRow, Ticks } from "./options.js";
import { wroteText } from "./said.js";
import { soundTabOf } from "./sound_model.js";

type Chosen = { only: string[] | null; only_sounds: string[] | null };

// The plan again after a pause, as a path or a pattern is typed; the ticks the user changed from
// what the plan suggested go with it to the preview.
function usePlan(body: Body, ticks: Ticks) {
  const showBanner = useBanner();
  const isTicked = (row: SheetRow | SoundRow): boolean => (ticks[keyOf(row)] ?? row.on) && row.exportable;
  // The rows ticked, null for a list the plan has not made: the server then ticks what it suggests.
  const chosenOf = (plan: Plan | null): Chosen => ({
    only: plan && plan.rows.filter(isTicked).map(keyOf), only_sounds: plan?.sounds?.rows.filter(isTicked).map(keyOf) ?? null,
  });
  // The first plan suggests the ticks; each one after is asked with the rows ticked on the last,
  // and again whenever those change (a tick, or rows a new plan brought), so its counts and
  // manifests are always of the rows ticked.
  const [chosenKey, setChosenKey] = useState("");
  const [plan] = useAnswer<Plan>((held) => api.catalog.gamePlan({ ...body, ...chosenOf(held) }),
    [JSON.stringify(body), chosenKey], { delay: (held) => (held ? PLAN_DELAY : 0), empty: null, onError: (error) => showBanner.error(error) });
  const chosen = chosenOf(plan);
  const ticked = JSON.stringify(chosen);
  useEffect(() => setChosenKey(ticked), [ticked]);
  return { plan, chosen, isTicked };
}

// The remembered choices. What was remembered before a choice was added takes the new choice's default.
// A game in a Godot project opens on its art folder unless the folder kept is inside the project already.
function useOptions() {
  const [stored, setStored] = usePref(EXPORT_PREF, DEFAULTS, { valid: isKept });
  const [opened] = useState(() => startFolder(stored.folder || "", "art"));
  const [isFolderChosen, setFolderChosen] = useState(false);
  const [sounds, setSounds] = useState(soundsGo);
  const options: Options = { ...DEFAULTS, ...stored, sounds, folder: isFolderChosen ? stored.folder || "" : opened };
  const set = (patch: Partial<Options>): void => {
    if (patch.folder !== undefined) setFolderChosen(true);
    if (patch.sounds !== undefined) setSounds(patch.sounds);
    setStored({ ...options, ...patch });
  };
  return { options, set };
}

// The dialog's choices, the plan they make, and the export.
export function useGameExport(onClose: () => void) {
  const { options, set } = useOptions();
  const [ticks, setTicks] = useState<Ticks>({});
  const [conflicts, setConflicts] = useState<Conflicts>("keep");
  const { busy, problem, run } = useAction({ inline: true });
  const where = useFolder("folder", { value: options.folder, onChange: (folder) => set({ folder }) });
  const body = bodyOf(options);
  const planned = usePlan(body, ticks);
  const { plan, chosen } = planned;
  const go = () => run(() => api.catalog.gameExport({ ...body, ...chosen, conflicts }), { say: (done) => wroteText(done, body.folder), onDone: onClose });
  const tick = (row: SheetRow | SoundRow, isOn: boolean): void => setTicks({ ...ticks, [keyOf(row)]: isOn });
  return { options, set, ticks, tick, conflicts, setConflicts, busy, problem, where, body, go, sounds: soundTabOf(plan, options.sounds), onClose, ...planned };
}

export type Exporting = ReturnType<typeof useGameExport>;
