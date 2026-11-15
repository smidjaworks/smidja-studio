// What every move of make moves shares, the left column of its first step (moves_ask.tsx; make
// from canvas 2026-11-15, 3B): the picture and the way it faces, the character said in every
// move, the ticks that keep a clip a sprite, what no clip should show, and keeping all of it as
// the game's moves setup.

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { Check, Segmented } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { TextArea } from "../../ui/fields.js";
import { Thumb } from "../../shared/thumb.js";
import { t, tw } from "../../lib/i18n.js";
import { FACES, KEEPS } from "./moves_model.js";
import type { SaidFrom } from "./moves_model.js";
import { catalogWords, isSetupKept, keepSetup, sourcePrompt } from "./moves_said.js";
import type { Moves } from "./moves.js";
import type { Ask } from "./moves_ask.js";

// The character's words: where they can be read from, and the reading.
export function useSaid(moves: Moves) {
  const { source, character, catalog, session, update, showBanner } = moves;
  const [isReading, setReading] = useState(false);
  const described = catalogWords(catalog, source, character);
  const readPrompt = () => {
    setReading(true);
    sourcePrompt(source).then((text) => update({ said: { from: "prompt", text } }))
      .catch((error) => showBanner.error(error)).finally(() => setReading(false));
  };
  // The game's setup says the picture's prompt: it is read as the dialog starts.
  useEffect(() => {
    if (session.rows && session.phase === "ask" && session.said.from === "prompt" && !session.said.text) readPrompt();
  }, [!!session.rows]);
  return {
    described, isReading,
    sayFrom: (from: SaidFrom) => (from === "prompt" ? readPrompt() : update({ said: { from, text: from === "catalog" ? described : "" } })),
    write: (text: string) => update({ said: { from: text ? "own" : "none", text } }),
  };
}

export type SaidWords = ReturnType<typeof useSaid>;
type StepProps = { moves: Moves; ask: Ask };

// The character, said in every move: read from the picture's prompt or the catalog, or
// written; whatever it holds can be changed.
function SaidField({ moves, ask }: StepProps): JSX.Element {
  const { said } = moves.session;
  const { described, isReading, sayFrom, write } = ask.said;
  const label = t("the character, said in every move");
  return (
    <div class="moves-said" role="group" aria-label={label}>
      <span class="fedit-cap">{label}</span>
      <TextArea bare rows={3} label={label} value={said.text} disabled={isReading}
        placeholder={isReading ? t("reading its prompt…") : t("nothing is said of it: the picture shows it")}
        onInput={(e) => write(e.currentTarget.value)} />
      <Segmented wide label={t("where the character's words come from")} value={said.from} onChange={sayFrom} disabled={isReading}
        options={[
          { value: "prompt", label: t("from its prompt"), title: t("the prompt this picture was made with") },
          { value: "catalog", label: t("from the catalog"), disabled: !described,
            title: described ? t("the character's description in the catalog") : t("no catalog character with a description is behind this picture") },
          { value: "none", label: t("none") },
        ]} />
      {said.from === "prompt" && !said.text && !isReading && <span class="hint">{t("this picture has no prompt of its own")}</span>}
    </div>
  );
}

// The ticks every move's words end with.
function Keeps({ moves }: { moves: Moves }): JSX.Element {
  const { session, update } = moves;
  return (
    <div class="moves-keeps" role="group" aria-label={t("for sprites, added to every move")}>
      <span class="fedit-cap">{t("for sprites, added to every move")}</span>
      {KEEPS.map((keep) => <Check key={keep.id} label={tw(keep.label)} checked={session.keeps[keep.id] !== false}
        // Check's change comes from its checkbox
        onChange={(e) => { const isOn = (e.currentTarget as HTMLInputElement).checked; update((now) => ({ keeps: { ...now.keeps, [keep.id]: isOn } })); }} />)}
    </div>
  );
}

// What no clip should show (a pipeline with a negative prompt only): a render option of make moves.
export function UnwantedField({ moves, ask }: StepProps): JSX.Element | null {
  const { session, update } = moves;
  const label = t("not wanted, in every move");
  if (!ask.negative) return null;
  return (
    <div class="rot-field moves-unwanted"><span class="fedit-cap">{label}</span>
      <TextArea bare rows={2} label={label} value={session.unwanted} placeholder={ask.negative.value}
        onInput={(e) => update({ unwanted: e.currentTarget.value })} /></div>
  );
}

// The setup kept for the next character.
function KeepSetup({ moves }: { moves: StepProps["moves"] }): JSX.Element {
  const { session } = moves;
  const [, setKeptCount] = useState(0);
  const isKept = isSetupKept(session);
  return (
    <div class="moves-unwanted">
      <button type="button" class="btn text small" disabled={isKept}
        title={t("the next character's moves start from these: where its words come from, the ticks, what is not wanted")}
        onClick={() => { keepSetup(session); setKeptCount((count: number) => count + 1); }}>
        {isKept ? t("kept as the game's moves setup") : t("keep these as the game's moves setup")}</button>
    </div>
  );
}

export function AskShared({ moves, ask }: StepProps): JSX.Element {
  const { source, session } = moves;
  return (
    <div class="fedit-in moves-shared">
      <span class="fedit-cap">{t("every move starts from")}</span>
      <div class="moves-source"><Thumb src={source.thumb} alt={t("the picture every move starts from")} lazy={false} /></div>
      <div class="rot-field"><span class="rot-cap">{t("this picture faces")}</span>
        <SelectBox label={t("this picture faces")} value={session.faces}
          options={FACES.map((face) => ({ value: face.value, label: tw(face.label) }))}
          onChange={(e) => ask.faceTo(e.currentTarget.value)} /></div>
      <span class="hint">{t("the other way is a mirrored copy, made on the sheet step")}</span>
      <SaidField moves={moves} ask={ask} />
      <Keeps moves={moves} />
      <KeepSetup moves={moves} />
    </div>
  );
}
