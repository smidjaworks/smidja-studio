// "recolour · new set…" (canvas 2026-11-13, F2): the look in hand, or one the game keeps, laid on
// this set and on any of the sets made from the same source, each as a new linked set named
// `<set>-<look>`; with the sheets packed as their sources were, and the character's variant in the
// catalog, when asked. The look is named here and kept with the game as the sets are made.

import type { JSX } from "preact";
import { useEffect, useMemo, useState } from "../../../vendor/hooks.module.js";
import * as api from "../../../lib/api.js";
import { Dialog, DialogHeader } from "../../../ui/dialog.js";
import { DialogError } from "../../../ui/dialog_error.js";
import { DialogFoot } from "../../../ui/dialog_foot.js";
import { FormRow, FormRows } from "../../../ui/form_rows.js";
import { useAction } from "../../../ui/action.js";
import { TextField } from "../../../ui/fields.js";
import { Check, checkedOf } from "../../../ui/toggles.js";
import { toggled } from "../../../lib/collections.js";
import { fullRect, makeCanvas } from "./pixels.js";
import { recolourerOf, sorterOf } from "../../../shared/colour_math.js";
import { overOf } from "../../../shared/colour_paint.js";
import type { Colours, Look } from "./colours.js";
import { t, tn } from "../../../lib/i18n.js";

type Plan = Answer<"recolourPlan">;
type Worn = Pick<Look, "groups" | "table">;
export type MakeOptions = { pack: boolean; variant: boolean };

// A look's name as a set's name holds it (sprite_workbench/colours.py suffix).
const slugOf = (name: string): string => name.replace(/[^A-Za-z0-9_.-]+/g, "-").replace(/^[-._ ]+|[-._ ]+$/g, "") || "look";

// The frame on the canvas as `look` would leave it, as a picture for a tile.
function tileOf(display: ImageData | null, look: Worn): string {
  if (!display) return "";
  const paint = recolourerOf(look.table, look.groups, sorterOf(look.table));
  const canvas = makeCanvas(display.width, display.height);
  canvas.getContext("2d")!.putImageData(paint ? overOf(paint, null)(display, fullRect(display)) : display, 0, 0); // a fresh canvas has a 2d context
  return canvas.toDataURL("image/png");
}

type TileProps = { label: string; look: Worn; display: ImageData | null; isOn: boolean; onPick: () => void };

// A look as a tile: the frame in its colours, and its name.
function LookTile({ label, look, display, isOn, onPick }: TileProps): JSX.Element {
  const picture = useMemo(() => tileOf(display, look), [display, look.groups, look.table]);
  return (
    <button type="button" class={"look-tile" + (isOn ? " on" : "")} aria-pressed={isOn} onClick={onPick}>
      <span class="look-tile-art">{picture && <img src={picture} alt="" draggable={false} />}</span>
      <span class="look-tile-name">{label}</span>
    </button>
  );
}

type TilesProps = { colours: Colours; display: ImageData | null; onName: (name: string) => void };

// The look in hand first, then the looks the game keeps; picking a kept one wears it.
function LookTiles({ colours, display, onName }: TilesProps): JSX.Element {
  const { looks, worn } = colours;
  const inHand = { groups: colours.moved, table: colours.table! }; // the dialog opens only with groups
  return (
    <div class="look-tiles" role="group" aria-label={t("looks")}>
      {!worn && <LookTile label={t("as on the canvas")} look={inHand} display={display} isOn onPick={() => {}} />}
      {looks.map((look) =>
        <LookTile key={look.name} label={look.name} look={look} display={display} isOn={worn === look.name}
          onPick={() => { colours.wear(look); onName(look.name); }} />)}
    </div>
  );
}

type SetsProps = { plan: Plan; chosen: Set<string>; slug: string; onToggle: (name: string) => void };

// Which sets: the open one always, its siblings as ticked.
function SetList({ plan, chosen, slug, onToggle }: SetsProps): JSX.Element {
  return (
    <ul class="recolour-sets" aria-label={t("sets to recolour")}>
      {plan.sets.map((set) => {
        const isOpen = set.name === plan.set;
        return (
          <li key={set.name} class="recolour-set">
            <Check label={set.name} checked={isOpen || chosen.has(set.name)} disabled={isOpen} onChange={() => onToggle(set.name)} />
            <span class="hint">{tn(set.count, "{n} frame", "{n} frames")}{set.sheet ? " · " + t("has a sheet") : ""}</span>
            <span class="mono recolour-new">→ {set.name}-{slug}</span>
          </li>
        );
      })}
    </ul>
  );
}

type RecolourDialogProps = {
  colours: Colours; display: ImageData | null; busy: boolean;
  onClose: () => void; onMake: (name: string, sets: string[], options: MakeOptions) => Promise<void>;
};

// The plan read once, the name, the sets ticked and the two options.
function useRecolourAsk(colours: Colours) {
  const [plan, setPlan] = useState<Plan | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [name, setName] = useState(colours.worn || "");
  const [chosen, setChosen] = useState<Set<string>>(() => new Set());
  const [options, setOptions] = useState<MakeOptions>({ pack: false, variant: false });
  useEffect(() => {
    api.recolour.plan().then(setPlan).catch(setError);
  }, []);
  const sets = plan ? plan.sets.filter((set) => set.name === plan.set || chosen.has(set.name)) : [];
  return { plan, error, name, setName, sets, chosen, toggle: (set: string) => setChosen((was) => toggled(was, set)), options, setOptions };
}

type Ask = ReturnType<typeof useRecolourAsk>;
type OptionsProps = { ask: Ask; plan: Plan };

// What the yes makes besides the sets: ticks, as a picture's recolour and the render options have.
function MakeOptionChecks({ ask, plan }: OptionsProps): JSX.Element {
  const { options, setOptions, sets, name } = ask;
  const sheets = sets.filter((set) => set.sheet).length;
  const character = plan.character;
  return (
    <div class="recolour-switches stack gap-6">
      <Check label={t("pack the sheets too")} disabled={!sheets} checked={options.pack && sheets > 0}
        title={sheets ? t("each new set is packed as its source's sheet was, its animations with it") : t("none of these sets has a saved sheet")}
        onChange={(event) => setOptions({ ...options, pack: checkedOf(event) })} />
      <Check label={character ? t("a variation in the catalog: {name}", { name: `${character.name} · ${name.trim() || "…"}` }) : t("a variation in the catalog")}
        disabled={!character} checked={options.variant && !!character}
        title={character ? t("a character made as a variation of {name}, its animations pointing at the new sets", { name: character.name }) : t("no catalog character uses these sets")}
        onChange={(event) => setOptions({ ...options, variant: checkedOf(event) })} />
    </div>
  );
}

export function RecolourDialog({ colours, display, busy: isHostBusy, onClose, onMake }: RecolourDialogProps): JSX.Element {
  const ask = useRecolourAsk(colours);
  const action = useAction({ inline: true });
  const busy = isHostBusy || action.busy;
  const { plan, name, sets } = ask;
  const frames = sets.reduce((sum, set) => sum + set.count, 0);
  const isReady = !!plan && !!name.trim() && !!colours.paint && !busy;
  const make = () => action.run(() => onMake(name.trim(), sets.map((set) => set.name), ask.options));
  return (
    <Dialog label={t("recolour as new sets")} size="rows" locked={busy} onClose={onClose}>
      <DialogHeader onClose={onClose} title={t("recolour as new sets")} />
      <FormRows>
        <FormRow label={t("look")} wide><LookTiles colours={colours} display={display} onName={ask.setName} /></FormRow>
        <FormRow label={t("look name")}>
          <TextField bare label={t("look name")} placeholder={t("name the look")} value={name} onInput={(event) => ask.setName(event.currentTarget.value)} />
        </FormRow>
        {plan && <FormRow label={t("frame sets")} wide><SetList plan={plan} chosen={ask.chosen} slug={slugOf(name.trim())} onToggle={ask.toggle} /></FormRow>}
        {plan && <FormRow label={t("also")}><MakeOptionChecks ask={ask} plan={plan} /></FormRow>}
        <DialogError error={action.problem || ask.error} />
      </FormRows>
      <DialogFoot outcome={`${tn(sets.length, "{n} new set", "{n} new sets")} · ${tn(frames, "{n} frame", "{n} frames")} · ${t("the originals stay")}`}
        onCancel={onClose} commit={tn(sets.length, "recolour {n} set", "recolour {n} sets")} disabled={!isReady} busy={busy}
        busyLabel={t("recolouring…")} onCommit={make} />
    </Dialog>
  );
}
