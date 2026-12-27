// "If the name is taken" (dialog consistency canvas 2026-11-18, 3A): one ChipGroup, *add to it ·
// replace it · new name*, in the same place wherever a set is made (build sprites, import frames,
// a mirrored copy, frame edit's results), so it is found before the yes is pressed. Replacing a set
// takes what the build steps made of its old frames with it: its versions, its cutouts and the hand
// work edit keeps beside them (the server drops them, Studio._reset_set). The chips say so under
// them once *replace it* is chosen on a taken name, with the counts from the footprint route; the
// choice is the answer, nothing is asked a second time. The name itself is asked the same way
// everywhere too (`useSetName`, `SetNameField`): suggested until typed, free or taken beside it.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { ChipGroup } from "../ui/chip.js";
import { Captioned, TextField } from "../ui/fields.js";
import { useBanner } from "../ui/banner.js";
import { FormRow } from "../ui/form_rows.js";
import { useAnswer } from "../lib/hooks.js";
import * as api from "../lib/api.js";
import { t, tn, tw, w } from "../lib/i18n.js";

type SetMode = "new" | "add" | "replace";
type Footprint = Answer<"frameSetFootprint">;

const MODES: [SetMode, string][] = [["add", w("add to it")], ["replace", w("replace it")], ["new", w("new name")]];

// The longest name a frame set or a sheet takes (the server's frameset.py, `_NAME`).
export const SET_NAME_MAX = 64;

// What replacing `found` takes with it, in words; "" when nothing was made of its frames.
function goesLine(found: Footprint): string {
  const parts = [
    found.versions > 0 && tn(found.versions, "{n} version", "{n} versions"),
    found.cutouts > 0 && tn(found.cutouts, "{n} cutout", "{n} cutouts"),
    found.hand_work > 0 && tn(found.hand_work, "hand work on {n} frame", "hand work on {n} frames"),
  ].filter(Boolean);
  return parts.length ? t("Replacing {name} drops what was made of its frames: {what}.", { name: found.name, what: parts.join(", ") }) : "";
}

// What replacing the taken name drops, read once *replace it* is chosen; "" otherwise.
function useGoesLine(set: SetNameState): string {
  const isReplacing = set.isTaken && set.mode === "replace";
  const [found] = useAnswer(() => (isReplacing ? api.build.footprint(set.clean) : null), [isReplacing, set.clean], { empty: null });
  return isReplacing && found ? goesLine(found) : "";
}

// The chips, and under them what a replace drops.
export function IfTaken({ set }: { set: SetNameState }): JSX.Element {
  return <Captioned label={t("if the name is taken")}><IfTakenChips set={set} /></Captioned>;
}

// The same without its caption, for a form's row that says "if the name is taken" on its left.
function IfTakenChips({ set }: { set: SetNameState }): JSX.Element {
  const goes = useGoesLine(set);
  return (
    <>
      <ModeChips mode={set.mode} onMode={set.setMode} />
      {goes && <span class="hint warn if-taken-goes">{goes}</span>}
    </>
  );
}

// The two as a form's rows (ui/form_rows.tsx): the name with "free" or "taken" as its hint, and
// what a taken name does.
export function SetNameRow({ set, label, title }: SetNameFieldProps): JSX.Element {
  return (
    <FormRow label={label} hint={<TakenHint set={set} />}>
      <TextField bare label={label} title={title} value={set.name} maxLength={SET_NAME_MAX}
        onInput={(event) => set.type(event.currentTarget.value)} />
    </FormRow>
  );
}

export function IfTakenRow({ set }: { set: SetNameState }): JSX.Element {
  return (
    <FormRow label={t("if the name is taken")}>
      <IfTakenChips set={set} />
    </FormRow>
  );
}

function ModeChips({ mode, onMode }: { mode: SetMode; onMode: (mode: SetMode) => void }): JSX.Element {
  return <ChipGroup className="handoff-choices" label={t("if the name is taken")} value={mode} onChange={onMode}
    options={MODES.map(([id, label]) => [id, tw(label)])} />;
}

// The chips alone, for a bar that has no room for a caption: it shows them only while the name is
// taken (shared/build_bar.tsx), and *replace it* says what it drops in its title.
export function TakenChips({ set }: { set: SetNameState }): JSX.Element {
  const goes = useGoesLine(set);
  return <span class="ask-taken" title={goes || undefined}><ModeChips mode={set.mode} onMode={set.setMode} />
    {goes && <span class="hint warn" role="status">{t("drops what was made of it")}</span>}</span>;
}

// A mode's word, as its chip says it (*add to it*, *replace it*, *new name*).
export const modeWord = (mode: SetMode): string => tw(MODES.find(([id]) => id === mode)?.[1] ?? mode);

// The yes of a dialog that makes the set under its name: make it, add to it, or replace it.
export function setCommitWords(set: SetNameState): string {
  const name = set.clean;
  if (!name) return t("make it");
  if (set.sent === "replace") return t("replace {name}", { name });
  return set.sent === "add" ? t("add to {name}", { name }) : t("make {name}", { name });
}

// Where `n` frames go by the mode sent: added to the set, in its place, or in a new one.
export function setOutcome(set: SetNameState, n: number): string {
  const name = set.clean;
  if (set.sent === "add") return tn(n, "{n} frame added to {name}", "{n} frames added to {name}", { name });
  if (set.sent === "replace") return tn(n, "{n} frame in place of {name}", "{n} frames in place of {name}", { name });
  return tn(n, "{n} frame in a new set", "{n} frames in a new set");
}

// The mode a make sends: the one chosen while the name is taken, else a new set.
const modeFor = (isTaken: boolean, mode: SetMode): SetMode => (isTaken ? mode : "new");

// ---- the name a set is made under ----

// A name not taken yet: `base`, then `base-2`, `base-3`…
export function freeName(base: string, taken: ReadonlySet<string>): string {
  let name = base;
  for (let n = 2; taken.has(name); n++) name = `${base}-${n}`;
  return name;
}

// The names of the game's frame sets.
export async function takenNames(): Promise<Set<string>> {
  return new Set((await api.build.sets()).sets.map((set) => set.name));
}

// `given` is the names already taken when the host knows them (else they are read); `suggest` is
// the name offered until one is typed: a string, or one made from the taken names (shown once read);
// `kept`, for a dialog that keeps what is typed as it closes, the name typed before and where to keep one.
type UseSetNameOptions = {
  given?: ReadonlySet<string> | null; suggest: string | ((taken: ReadonlySet<string>) => string);
  kept?: { name: string | null; keep: (typed: string) => void } | null;
};

export type SetNameState = {
  taken: ReadonlySet<string> | null; name: string; clean: string; isNamed: boolean; type: (typed: string) => void;
  isTaken: boolean; mode: SetMode; setMode: (mode: SetMode) => void; sent: SetMode; needsChoice: boolean;
};

// The names taken: the host's, or the game's sets read once (a failed read is said, and then no
// name counts as taken).
function useTakenNames(given: ReadonlySet<string> | null | undefined): ReadonlySet<string> | null {
  const showBanner = useBanner();
  const listed = useAnswer(() => (given ? null : takenNames()), [], { onError: showBanner.error });
  if (given) return given;
  return listed.answer ?? (listed.error ? new Set() : null);
}

// A set's name as a dialog asks it: the suggested one until typed, whether it is taken, and the
// mode chosen for a taken name (`sent` is what a make sends; `needsChoice` while a taken name is
// still on *new name*).
export function useSetName({ given, suggest, kept = null }: UseSetNameOptions): SetNameState {
  const taken = useTakenNames(given);
  const [typed, setTyped] = useState<string | null>(kept?.name ?? null);
  const [mode, setMode] = useState<SetMode>("new");
  const type = (next: string): void => { setTyped(next); kept?.keep(next); };
  const suggested = typeof suggest === "string" ? suggest : taken ? suggest(taken) : "";
  const name = typed ?? suggested;
  const clean = name.trim();
  const isTaken = !!taken && !!clean && taken.has(clean);
  return {
    taken, name, clean, isNamed: typed !== null, type, isTaken, mode, setMode,
    sent: modeFor(isTaken, mode), needsChoice: isTaken && mode === "new",
  };
}

// What the foot says while a taken name waits on *new name*.
export const takenLine = (set: SetNameState): string => (set.needsChoice ? t("that name is taken: pick add or replace, or another name") : "");

// "free" or "taken" beside the name's caption, once the taken names are known and a name is typed.
export function TakenHint({ set }: { set: SetNameState }): JSX.Element {
  const word = set.taken === null || !set.clean ? "" : set.isTaken ? t("taken") : t("free");
  return <span class={"handoff-free" + (set.isTaken ? " taken" : "")}>{word}</span>;
}

type SetNameFieldProps = { set: SetNameState; label: string; title?: string };

// The name's field, captioned with whether it is free.
export function SetNameField({ set, label, title }: SetNameFieldProps): JSX.Element {
  return (
    <Captioned label={<>{label}{" "}<TakenHint set={set} /></>}>
      <TextField bare label={label} title={title} value={set.name} maxLength={SET_NAME_MAX}
        onInput={(event) => set.type(event.currentTarget.value)} />
    </Captioned>
  );
}
