// A saved sheet's named animations: the list the atlas carries on the left, and the one chosen
// played on the right, at build-animation's timing knobs. Nothing is encoded to show it -- the
// page plays the sheet's frames (cut out at their boxes) at the durations the atlas will store.
// "save to sheet" stores the animation in the atlas by name, where the engine exports read it;
// a gif, apng or webp of it is a separate, optional preview file. The strip under the player is
// the whole sheet: a frame is in the animation or not, and an included frame's repeat count is
// set on its tile, the same knob --repeat spells on the command line. An animation may be a
// flip of another (run_left of run): it keeps its source's frames and timing, mirrored, and the
// server puts the mirrored copies on the sheet when it is saved (see animate.py).
// A run (sheet grid + section loops canvas, L3) plays a stretch of frames several times over;
// one run may play until the game says, and the save then keeps the animation in three parts
// (name_start, name_loop, name_end), which the list shows as one row.
// Under the player, "what plays" (sheet canvas S7, animate_seq.tsx) draws the plan as a timeline
// or as the pictures grouped by pass.
//
// This module is the view's entry: the sheet read, the list (animate_list.tsx) and the editor
// chosen (animate_editor.tsx, or animate_flip.tsx for a flip). What an animation is, and the
// steps to and from what the server reads, are animate_model.ts's.

import type { JSX } from "preact";
import { useEffect, useState } from "../../../vendor/hooks.module.js";
import { EmptyState, Loading } from "../../../ui/empty.js";
import { useBanner } from "../../../ui/banner.js";
import { useAnswer } from "../../../lib/hooks.js";
import { moved } from "../../../lib/collections.js";
import * as api from "../api.js";
import { AnimationList } from "./animate_list.js";
import { AnimationEditor } from "./animate_editor.js";
import { FlipEditor } from "./animate_flip.js";
import { useHeldDrafts } from "./animate_held.js";
import { grouped, opened, NEW, NEW_FLIP } from "./animate_model.js";
import type { SheetState, Stored } from "./animate_model.js";
import "../stage_keys.js";
import { t } from "../../../lib/i18n.js";

// Compose times its drawn frames with the same knobs.
export { DEFAULTS, payload } from "./animate_model.js";

type SheetAnimationsProps = { version: string | null; onSaved?: () => void; onPack?: () => void };

// The sheet as last read, kept as the page changes it; on each read, the animation chosen stays
// while the sheet still has it, else the first (or a new one).
function useSheet(version: string | null) {
  const showBanner = useBanner();
  const [read] = useAnswer<SheetState>(() => api.animate.state(), [version], { onError: (error) => showBanner.error(error) });
  const [sheet, setSheet] = useState<SheetState | null>(null);
  const [chosen, setChosen] = useState<string | null>(null); // a name, NEW, or NEW_FLIP (of `flipping`)
  useEffect(() => {
    if (!read) return;
    setSheet(read);
    const rows = grouped(read.animations);
    setChosen((now) => (now && (now === NEW || rows.some((a) => a.name === now))
      ? now : rows.length ? rows[0].name : NEW));
  }, [read]);
  return { sheet, setSheet, chosen, setChosen };
}

// What the view holds beside the sheet: the flip being made, the drafts by animation, and a count
// that makes the editor anew when an animation is opened.
function useSheetView(version: string | null) {
  const sheet = useSheet(version);
  const [flipping, setFlipping] = useState<string | null>(null);
  const [fresh, setFresh] = useState(0);
  // Held for the session, so a reload does not lose them (animate_held.ts).
  const [drafts, setDrafts] = useHeldDrafts(sheet.sheet, () => setFresh((n) => n + 1));
  return { ...sheet, flipping, setFlipping, drafts, setDrafts, fresh, setFresh, showBanner: useBanner() };
}

type SheetView = ReturnType<typeof useSheetView>;

// What the list and the editors do to the sheet: open, store, remove, copy, reorder.
function sheetActions(view: SheetView, sheet: SheetState, onSaved?: () => void) {
  const { setSheet, chosen, setChosen, setDrafts, setFresh } = view;
  const rows = grouped(sheet.animations);
  const names = [...new Set([...rows.map((a) => a.name), ...sheet.animations.map((a) => a.name)])];
  const item = rows.find((a) => a.name === chosen) || null;
  const open = (key: string) => { setChosen(key); setFresh((n) => n + 1); };
  const draftKey = item ? item.name : NEW;
  // A flip stored or taken out writes the sheet's picture again: the next write names the new one.
  const withStored = ({ animations, revision }: Stored) => setSheet({ ...sheet, animations, revision });
  const forget = (...keys: string[]) => setDrafts((now) => {
    const next = { ...now };
    for (const key of keys) delete next[key];
    return next;
  });
  const copy = () => {
    if (!item) return;
    const from = opened(item, sheet.count, sheet.sets);
    let n = 2;
    while (names.includes(`${item.name}-${n}`)) n += 1;
    setDrafts((now) => ({ ...now, [NEW]: { ...from, name: `${item.name}-${n}`, dirty: true } }));
    open(NEW);
  };
  // A flip keeps no draft: it has nothing to lose but its name and which way it mirrors.
  const storedFlip = (saved: Stored, name: string) => {
    withStored(saved);
    setChosen(name);
    if (onSaved) onSaved();
  };
  return {
    rows, names, item, open, draftKey, copy,
    stored: (saved: Stored, name: string) => {
      forget(draftKey, name);
      storedFlip(saved, name);
    },
    removed: (left: Stored) => {
      withStored(left);
      forget(draftKey);
      open(left.animations.length ? grouped(left.animations)[0].name : NEW);
    },
    storedFlip,
    reorderRows: (from: number, to: number) => reorderRows(view, sheet, rows.map((a) => a.name), [from, to], onSaved),
  };
}

// The list dragged into another order: the atlas keeps it, the engine files follow. The list
// shows the new order at once, and goes back if the server says no.
async function reorderRows(view: SheetView, sheet: SheetState, listed: string[], [from, to]: [number, number], onSaved?: () => void) {
  const { setSheet, showBanner } = view;
  const order = moved(listed, from, to);
  const place = new Map(order.map((n, i) => [n, i]));
  const before = sheet.animations;
  // every animation of the sheet is in the list, by its own name or the one it is part of
  setSheet({ ...sheet, animations: [...before].sort((a, b) => place.get(a.part_of || a.name)! - place.get(b.part_of || b.name)!) });
  try {
    const data = await api.animate.order(order, sheet.revision);
    setSheet((now) => now && { ...now, animations: data.animations, revision: data.revision });
    if (onSaved) onSaved();
  } catch (error) {
    setSheet((now) => now && { ...now, animations: before });
    showBanner.error(error as Error);
  }
}

// The sheet's animations: the list, and the one chosen in the editor. `version` is the sheet's
// revision as the host last read it: it changes when the sheet's picture is written again, so
// its frames and animations are read anew.
export function SheetAnimations({ version, onSaved, onPack }: SheetAnimationsProps): JSX.Element {
  const view = useSheetView(version);
  const { sheet, chosen, flipping, setFlipping, drafts, setDrafts, fresh } = view;
  if (!sheet) return <Loading slot className="stage-slot">{t("reading the sheet…")}</Loading>;
  if (!sheet.sheet) {
    return <EmptyState needs title={t("animations are made on a sheet")}
      action={onPack && <button type="button" class="btn filled" onClick={onPack}>{t("back to the sheet")}</button>}>{t("This set has no saved sheet yet. Save the sheet first; every animation then plays the sheet's own frames, trimmed and snapped the way the game gets them.")}</EmptyState>;
  }
  const { rows, names, item, open, draftKey, copy, stored, removed, storedFlip, reorderRows: onMove } = sheetActions(view, sheet, onSaved);
  return (
    <div class="anim-split">
      <AnimationList sheet={sheet} rows={rows} item={item} chosen={chosen} flipping={flipping} drafts={drafts}
        onOpen={open} onMove={onMove} onCopy={copy} onFlip={() => { if (item) { setFlipping(item.name); open(NEW_FLIP); } }} />
      {chosen === NEW_FLIP || (item && item.flip_of)
        ? <FlipEditor key={`${version}:${chosen}:${fresh}`} sheet={sheet} item={chosen === NEW_FLIP ? null : item}
            of={flipping} names={names} onStored={storedFlip} onRemoved={removed} />
        : <AnimationEditor key={`${version}:${draftKey}:${fresh}`} sheet={sheet} item={item}
            start={drafts[draftKey] || null} names={names}
            onStored={stored} onRemoved={removed} onDraft={(draft) => setDrafts((now) => ({ ...now, [draftKey]: draft }))} />}
    </div>
  );
}
