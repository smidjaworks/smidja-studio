// Casting a character (voices canvas 2026-12-27): voices made from a description, or the built-in
// speakers, heard on the left; what they are made from on the right; the foot says what using the
// one picked comes to. Nothing changes until it is used, and the voice before can be taken back.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { t, tn } from "../../lib/i18n.js";
import { useAction } from "../../ui/action.js";
import { useBanner } from "../../ui/banner.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogError } from "../../ui/dialog_error.js";
import { DialogFoot } from "../../ui/dialog_foot.js";
import { TwoPane } from "../../ui/two_pane.js";
import { describedVoices, languageVoices, languagesLeft, outcomeOf, ownLine, commitWords } from "./cast_model.js";
import type { Language, Picked } from "./cast_model.js";
import { CastSide } from "./cast_side.js";
import type { Asked } from "./cast_side.js";
import { SpeakersTable, VoiceNow, VoiceTiles } from "./cast_voices.js";
import type { CastRow, Place } from "./model.js";
import type { Voices } from "./use_voices.js";

type CastDialogProps = { cast: CastRow; place: Place; voices: Voices; inLanguage?: boolean; onClose: () => void };

// What the dialog opens asking for: its voice's own words, or a language its lines wait for.
function firstAsked(cast: CastRow, left: Language[], inLanguage: boolean): Asked {
  const isInLanguage = inLanguage && left.length > 0;
  const source = isInLanguage ? "language" : cast.voice?.speaker ? "speaker" : "describe";
  return { source, description: cast.voice?.description ?? "", words: "", language: isInLanguage ? left[0] : "english", count: 3 };
}

// Asking for voices, and which are being made for this character.
function useMaking({ cast, place, voices }: CastDialogProps, asked: Asked) {
  const { busy, problem, run } = useAction({ inline: true });
  const job = voices.work.casting.get(cast.character_id) ?? null;
  const ask = (more: Partial<BodyOf<"castVoices">>): void => {
    void run(() => api.voices.cast({ character_id: cast.character_id, words: asked.words.trim(), language: asked.language, count: asked.count, ...more }), { onDone: voices.work.look });
  };
  const own = ownLine(place, cast);
  // With nothing typed a speaker says one of the character's own lines.
  const hear = (speaker: string): void => ask({ speaker, count: 1, ...(!asked.words.trim() && own && { words: own.words, language: own.language as Language }) });
  const make = (): void => ask(asked.source === "describe" ? { description: asked.description.trim() } : {});
  return { isBusy: busy || job !== null, problem, making: job && !job.speaker ? job.left : 0, saying: job?.speaker ?? null, make, hear };
}

// Using the one picked: said once it is done, with the way back.
function useChoosing({ cast, voices, onClose }: CastDialogProps) {
  const { busy, problem, run } = useAction({ inline: true });
  const showBanner = useBanner();
  const choose = (picked: Picked): void => {
    void run(() => api.voices.choose({ character_id: cast.character_id, ...picked }), { onDone: ({ stale }) => {
      const said = t("{name} has a new voice.", { name: cast.name });
      const back = { label: t("take it back"), onClick: () => { void voices.takeBack(cast.character_id); } };
      showBanner.done(stale ? `${said} ${tn(stale, "{n} line went stale.", "{n} lines went stale.")}` : said, { action: cast.voice ? back : null });
      voices.reload();
      onClose();
    } });
  };
  return { busy, problem, choose };
}

export function CastDialog(props: CastDialogProps): JSX.Element {
  const { cast, place, voices, inLanguage = false, onClose } = props;
  const left = languagesLeft(place, cast);
  const [asked, setAsked] = useState<Asked>(() => firstAsked(cast, left, inLanguage));
  const [picked, setPicked] = useState<Picked | null>(null);
  const making = useMaking(props, asked);
  const choosing = useChoosing(props);
  const onAsk = (change: Partial<Asked>): void => { setAsked((now: Asked) => ({ ...now, ...change })); if (change.source || (change.language && asked.source === "language")) setPicked(null); };
  const { source } = asked;
  const candidates = source === "describe" ? describedVoices(place, cast) : source === "language" ? languageVoices(place, cast, asked.language) : [];
  const isDown = voices.down !== null;
  const title = t("a voice for {name}", { name: cast.name });
  const main = (
    <>
      <VoiceNow cast={cast} place={place} isKept={picked === null} onKeep={() => setPicked(null)} />
      {source === "speaker"
        ? <SpeakersTable cast={cast} place={place} picked={picked} saying={making.saying} isHeld={making.isBusy || isDown} onPick={(speaker) => setPicked({ speaker })} onHear={making.hear} />
        : <VoiceTiles candidates={candidates} making={making.making} picked={picked} description={source === "describe" ? asked.description : cast.voice?.description ?? ""} onPick={(take) => setPicked({ take })} />}
    </>
  );
  return (
    <Dialog size="tool" label={title} onClose={onClose} locked={choosing.busy}>
      <DialogHeader title={title} onClose={onClose} />
      <TwoPane label={t("the voices to choose from")} main={main} side={<>
        <CastSide asked={asked} languages={place.languages} left={left} isDown={isDown} isMaking={making.making > 0} isHeld={making.isBusy || isDown} onAsk={onAsk} onMake={making.make} />
        <DialogError error={making.problem || choosing.problem} /></>} />
      <DialogFoot outcome={outcomeOf(place, cast, source, picked)} onCancel={onClose} busy={choosing.busy} disabled={!picked} commit={commitWords(picked, candidates)}
        onCommit={() => { if (picked) choosing.choose(picked); }} />
    </Dialog>
  );
}
