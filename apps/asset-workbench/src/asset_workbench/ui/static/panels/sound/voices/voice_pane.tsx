// A character's voice in the pane (voices canvas 2026-12-27): heard, as it was described, how it
// was made and since when, whom else it speaks for, and the ways to change it.

import type { JSX } from "preact";
import * as api from "../../../lib/api.js";
import { dayText } from "../../../lib/format.js";
import { t, tc } from "../../../lib/i18n.js";
import { Avatar } from "../../../shared/catalog_status.js";
import { TrackLine } from "../../../shared/track_player.js";
import { DetailsPane, useDetailsPane } from "../../../ui/details_pane.js";
import type { Fact } from "../../../ui/facts.js";
import { languageWord, sampleOf, voiceWords } from "./model.js";
import type { CastRow, Place } from "./model.js";
import type { Voices } from "./use_voices.js";
import type { CastWays } from "./heads.js";

// The facts of a voice: how it was made, since when, in which languages, whose it is and for whom.
function factsOf(cast: CastRow, place: Place): (Fact | false)[] {
  const { voice, follows } = cast;
  if (!voice) return [];
  const others = place.cast.filter((each) => each.follows === cast.character_id).map((each) => each.name);
  const base = place.cast.find((each) => each.character_id === follows);
  return [
    [tc("voices", "made"), voice.speaker ? t("a built-in speaker") : t("from a description")],
    [t("since"), dayText(voice.since)],
    !voice.speaker && [t("speaks"), Object.keys(voice.samples).map(languageWord).join(", "), { wide: true }],
    !!base && [t("the voice of"), base.name, { wide: true }],
    others.length > 0 && [t("also speaks for"), others.join(", "), { wide: true }],
  ];
}

type VoicePaneProps = { cast: CastRow; place: Place; voices: Voices; ways: CastWays };

export function VoicePane({ cast, place, voices, ways }: VoicePaneProps): JSX.Element {
  const [isOpen, toggle] = useDetailsPane("voices.pane");
  const { character_id: id, name, voice, before } = cast;
  const sample = sampleOf(place, cast);
  return (
    <DetailsPane label={t("voice")} open={isOpen} onFold={toggle} className="line-pane"
      title={<><Avatar name={name} size="s" /><span class="grow">{name}</span><span class={"st " + (voice ? "done" : "missing")}>{voice ? tc("voices", "cast") : t("no voice")}</span></>}
      more={<>{sample && <TrackLine key={sample} id={"pane:" + id} src={api.voices.takeUrl(sample)} label={name} grow />}
        <p class="hint voice-words">{voice ? voiceWords(voice) : t("Describe a voice, hear a few and pick one, or take a built-in speaker. Its lines can be recorded then.")}</p></>}
      facts={factsOf(cast, place)}
      actions={<><button type="button" class={"btn small " + (voice ? "tonal" : "filled")} onClick={() => ways.onCast(id)}>{voice ? t("change the voice…") : t("cast…")}</button>
        {before && <button type="button" class="btn text small" disabled={voices.busy} onClick={() => { void voices.takeBack(id); }}>{t("back to the voice before")}</button>}
        {ways.onCatalog && <button type="button" class="btn text small" onClick={() => ways.onCatalog?.(id)}>{t("in the catalog →")}</button>}</>} />
  );
}
