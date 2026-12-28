// The voice a character speaks with, in its details (voices canvas 2026-12-27): heard and said in
// words, with the way to the voices side of the sound place, where it is cast and its lines are recorded.

import type { JSX } from "preact";
import * as api from "../../lib/api.js";
import { useAnswer } from "../../lib/hooks.js";
import { t, tn } from "../../lib/i18n.js";
import { soundHref } from "../../lib/sound_sides.js";
import { TrackLine } from "../../shared/track_player.js";
import { sampleOf, voiceWords } from "../../shared/voice_words.js";
import type { Character } from "./state.js";

export function CharacterVoice({ character }: { character: Character }): JSX.Element | null {
  const [place] = useAnswer(() => api.voices.place(), [character.id]);
  const cast = place?.cast.find((each) => each.character_id === character.id);
  if (!place || !cast) return null;
  const sample = sampleOf(place, cast);
  const lines = place.lines.filter((line) => line.character_id === character.id).length;
  const open = (params: Record<string, string>): void => { location.hash = soundHref("voices", params); };
  return (
    <div class="cat-section"><div class="cat-row"><h3>{t("voice")}</h3>
      {sample && <TrackLine id={"catalog:" + character.id} src={api.voices.takeUrl(sample)} label={character.name} />}
      <span class="hint grow">{cast.voice ? voiceWords(cast.voice) : t("no voice yet")}</span>
      {lines > 0 && <button type="button" class="btn text small" onClick={() => open({ who: character.id })}>{tn(lines, "{n} line →", "{n} lines →")}</button>}
      <button type="button" class="btn tonal small" onClick={() => open({ voice: character.id })}>{t("in voices →")}</button></div></div>
  );
}
