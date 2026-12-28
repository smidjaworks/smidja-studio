// What a voice is made from, on the right of the casting dialog: words for how it sounds, or a
// built-in speaker, or the voice it has in another language; what it says to be heard by; and,
// folded, how many are made at once and in which language.

import type { JSX } from "preact";
import { t, tn } from "../../../lib/i18n.js";
import { MoreFold } from "../../../ui/fold_section.js";
import { Captioned, TextArea } from "../../../ui/fields.js";
import { IconMic } from "../../../ui/icons.js";
import { SelectBox } from "../../../ui/select.js";
import { ServiceNotice } from "../../../ui/service_notice.js";
import { Segmented } from "../../../ui/toggles.js";
import type { Language, Source } from "./cast_model.js";
import { languageWord } from "./model.js";

// What is asked for, as it is typed.
export type Asked = { source: Source; description: string; words: string; language: Language; count: number };

const MOST_DESCRIPTION = 1000;
const MOST_WORDS = 400;
const MOST_VOICES = 6;

type CastSideProps = {
  asked: Asked;
  languages: ReadonlyArray<string>;
  // The languages its voice can still be heard in; none for a character with no voice.
  left: Language[];
  isDown: boolean;
  isMaking: boolean;
  isHeld: boolean;
  onAsk: (change: Partial<Asked>) => void;
  onMake: () => void;
};

const languageOptions = (languages: ReadonlyArray<string>) => languages.map((value) => ({ value, label: languageWord(value) }));

function WordsField({ asked, onAsk }: Pick<CastSideProps, "asked" | "onAsk">): JSX.Element {
  return (
    <Captioned label={t("what it says")}>
      <TextArea bare className="notes-box" rows={3} label={t("what it says")} value={asked.words} maxLength={MOST_WORDS} placeholder={t("a sentence made to hear a voice by")} onInput={(event) => onAsk({ words: event.currentTarget.value })} />
      <span class="hint">{asked.source === "speaker" ? t("a speaker says it the first time you press play") : t("a line or two in their own words; every take is held to this sample")}</span>
    </Captioned>
  );
}

function DescribeFields({ asked, languages, onAsk }: Pick<CastSideProps, "asked" | "languages" | "onAsk">): JSX.Element {
  return (
    <>
      <Captioned label={t("what the voice is like")}>
        <TextArea bare autoFocus className="notes-box" rows={5} label={t("what the voice is like")} value={asked.description} maxLength={MOST_DESCRIPTION}
          placeholder={t("Male, around 60, deep and gravelly, slow and weary, an old blacksmith.")} onInput={(event) => onAsk({ description: event.currentTarget.value })} />
        <span class="hint">{t("Age, pitch, texture, pace, in English. Describe a voice of your own, not a real person's.")}</span>
      </Captioned>
      <WordsField asked={asked} onAsk={onAsk} />
      <MoreFold summary={`${tn(asked.count, "{n} voice", "{n} voices")} · ${languageWord(asked.language)}`}>
        <Captioned label={t("how many")}><SelectBox label={t("how many")} value={asked.count} options={Array.from({ length: MOST_VOICES }, (_, at) => ({ value: at + 1, label: String(at + 1) }))} onChange={(event) => onAsk({ count: Number(event.currentTarget.value) })} /></Captioned>
        <Captioned label={t("language")}><SelectBox label={t("language")} value={asked.language} options={languageOptions(languages)} onChange={(event) => onAsk({ language: event.currentTarget.value as Language })} /></Captioned>
      </MoreFold>
    </>
  );
}

function LanguageFields({ asked, left, onAsk }: Pick<CastSideProps, "asked" | "left" | "onAsk">): JSX.Element {
  return (
    <>
      <p class="hint">{t("The same voice, heard in a language it has not spoken yet. Pick the one that still sounds like it, and its lines in that language can be recorded.")}</p>
      <Captioned label={t("language")}><SelectBox label={t("language")} value={asked.language} options={languageOptions(left)} onChange={(event) => onAsk({ language: event.currentTarget.value as Language })} /></Captioned>
      <WordsField asked={asked} onAsk={onAsk} />
    </>
  );
}

function SpeakerFields({ asked, languages, onAsk }: Pick<CastSideProps, "asked" | "languages" | "onAsk">): JSX.Element {
  return (
    <>
      <WordsField asked={asked} onAsk={onAsk} />
      <Captioned label={t("language")}><SelectBox label={t("language")} value={asked.language} options={languageOptions(languages)} onChange={(event) => onAsk({ language: event.currentTarget.value as Language })} /></Captioned>
      <p class="hint">{t("A built-in speaker is ready at once and takes direction well. It is not only yours: another game may use the same one.")}</p>
    </>
  );
}

export function CastSide(props: CastSideProps): JSX.Element {
  const { asked, left, isDown, isMaking, isHeld, onAsk, onMake } = props;
  const { source, count } = asked;
  const sources: [Source, string][] = [["describe", t("describe it")], ["speaker", t("built-in")]];
  if (left.length) sources.push(["language", t("new language")]);
  const isReady = source === "language" || !!asked.description.trim();
  return (
    <>
      <Segmented<Source> label={t("where the voice comes from")} className="wide" value={source} options={sources} onChange={(next) => onAsk({ source: next, ...(next === "language" && { language: left[0] }) })} />
      {source === "describe" ? <DescribeFields {...props} /> : source === "speaker" ? <SpeakerFields {...props} /> : <LanguageFields {...props} />}
      {isDown && <ServiceNotice state="down" compact>{t("The voice server is not reachable, so no voice can be made.")}</ServiceNotice>}
      {source !== "speaker" && <div class="row gap-8"><span class="hint grow">{t("each one comes out different")}</span>
        <button type="button" class="btn tonal small" aria-busy={isMaking} disabled={isHeld || !isReady} onClick={onMake}><IconMic size="sm" /> {tn(count, "make {n} voice", "make {n} voices")}</button></div>}
    </>
  );
}
