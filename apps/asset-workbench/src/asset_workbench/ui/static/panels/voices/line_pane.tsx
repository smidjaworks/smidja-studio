// *LinePane* (voices canvas 2026-12-27): the one pane a line has. Who says it and its state, its
// words (a line of the story's are changed in the story), how it is said, then its takes with
// *record again*. With several lines selected it directs them all at once.

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { t, tn } from "../../lib/i18n.js";
import { Avatar } from "../../shared/catalog_status.js";
import { DetailsPane, useDetailsPane } from "../../ui/details_pane.js";
import { Captioned, TextArea, TextField } from "../../ui/fields.js";
import { IconMic } from "../../ui/icons.js";
import { SelectBox } from "../../ui/select.js";
import { ServiceNotice } from "../../ui/service_notice.js";
import { Direction } from "./direction.js";
import { isNamed, languageWord, whyOf } from "./model.js";
import type { Line } from "./model.js";
import { LineStateCell } from "./table.js";
import { Takes } from "./takes.js";
import type { Voices } from "./use_voices.js";

const MOST_WORDS = 1000;
const MOST_NAME = 48;
export const MOST_TAKES = 4;

type NamedFieldsProps = { line: Line; onKeep: (change: { name?: string; words?: string }) => void };

// What the game calls it and its words, kept as the field is left.
function NamedFields({ line, onKeep }: NamedFieldsProps): JSX.Element {
  const [name, setName] = useState(line.name);
  const [words, setWords] = useState(line.words);
  useEffect(() => { setName(line.name); setWords(line.words); }, [line.id, line.name, line.words]);
  const keepName = (): void => { if (name.trim() && name.trim() !== line.name) onKeep({ name: name.trim() }); else setName(line.name); };
  const keepWords = (): void => { if (words.trim() && words.trim() !== line.words) onKeep({ words: words.trim() }); else setWords(line.words); };
  return (
    <>
      <Captioned label={t("called")}><TextField bare label={t("called")} value={name} maxLength={MOST_NAME} onInput={(event) => setName(event.currentTarget.value)} onEnter={keepName} onBlur={keepName} /></Captioned>
      <Captioned label={t("words")}><TextArea bare className="notes-box" rows={2} label={t("words")} value={words} maxLength={MOST_WORDS}
        onInput={(event) => setWords(event.currentTarget.value)} onSubmit={keepWords} onBlur={keepWords} /></Captioned>
    </>
  );
}

function StoryWords({ line, onScript }: { line: Line; onScript: ((dialogId: string) => void) | null }): JSX.Element {
  const { dialog_id: dialogId } = line;
  return (
    <div class="stack gap-4"><span class="line-words">{line.words}</span>
      <div class="row gap-8"><span class="hint grow">{line.dialog}</span>
        {onScript && dialogId && <button type="button" class="btn text small" title={t("its words are changed in the story")} onClick={() => onScript(dialogId)}>{t("in the script →")}</button>}</div></div>
  );
}

// How many takes, and record: filled while what is there no longer fits the line.
function TakesHead({ line, voices }: { line: Line; voices: Voices }): JSX.Element {
  const [count, setCount] = useState(2);
  const has = line.takes.some((take) => !take.dropped);
  const isHeld = line.state === "none" || voices.down !== null || voices.busy || voices.work.lines.has(line.id);
  return (
    <div class="row gap-8 takes-head"><span class="dpane-label grow">{has ? t("takes · {n}", { n: line.takes.length }) : t("takes")}</span>
      <SelectBox label={t("how many takes")} value={count} options={Array.from({ length: MOST_TAKES }, (_, at) => ({ value: at + 1, label: tn(at + 1, "{n} take", "{n} takes") }))}
        onChange={(event) => setCount(Number(event.currentTarget.value))} />
      <button type="button" class={"btn small " + (line.state === "stale" ? "filled" : "tonal")} disabled={isHeld} title={whyOf(line) || undefined}
        onClick={() => { void voices.record({ lines: [line.id], takes: count }); }}><IconMic size="sm" /> {has ? t("record again") : t("record")}</button></div>
  );
}

type LinePaneProps = {
  line: Line;
  name: string;
  voices: Voices;
  onScript: ((dialogId: string) => void) | null;
  // Has the character's voice heard in the line's language, when it has not been yet.
  onLanguage: () => void;
};

function LineBody({ line, voices, onScript, onLanguage }: LinePaneProps): JSX.Element {
  const write = (change: { name?: string; words?: string; emotion?: string; intent?: string }): void => { void voices.write([{ id: line.id, ...change }]); };
  const used = line.takes.filter((take) => take.picked && !take.dropped).length;
  return (
    <>
      {isNamed(line) ? <NamedFields line={line} onKeep={write} /> : <StoryWords line={line} onScript={onScript} />}
      <Direction lines={[line]} onKeep={write} />
      {line.why.length > 0 && <ServiceNotice state="untested" compact
        actions={line.why.includes("no_sample") && <button type="button" class="btn text small" onClick={onLanguage}>{t("hear it in {language}…", { language: languageWord(line.language) })}</button>}>{whyOf(line)}</ServiceNotice>}
      {used > 1 && <span class="hint">{t("{n} in use: the game plays one of them at random", { n: used })}</span>}
      <TakesHead line={line} voices={voices} />
      <Takes line={line} voices={voices} />
    </>
  );
}

export function LinePane(props: LinePaneProps): JSX.Element {
  const { line, name, voices } = props;
  const [isOpen, toggle] = useDetailsPane("voices.pane");
  return (
    <DetailsPane label={t("line")} open={isOpen} onFold={toggle} className="line-pane"
      title={<><Avatar name={name} size="s" /><span class="grow">{name}</span><LineStateCell line={line} work={voices.work.lines.get(line.id)} /></>}
      more={<LineBody key={line.id} {...props} />} />
  );
}

// Several lines: one direction for all of them.
export function LinesPane({ lines, voices }: { lines: Line[]; voices: Voices }): JSX.Element {
  const [isOpen, toggle] = useDetailsPane("voices.pane");
  const give = (change: { emotion?: string; intent?: string }): void => { void voices.write(lines.map((line) => ({ id: line.id, ...change }))); };
  return (
    <DetailsPane label={tn(lines.length, "{n} line", "{n} lines")} open={isOpen} onFold={toggle} className="line-pane"
      title={t("one direction for all")} hint={t("what you write here is given to all {n}", { n: lines.length })} more={<Direction lines={lines} onKeep={give} />} />
  );
}

export function NoLinePane(): JSX.Element {
  const [isOpen, toggle] = useDetailsPane("voices.pane");
  return <DetailsPane label={t("line")} open={isOpen} onFold={toggle} className="line-pane" empty={<p class="hint">{t("pick a line to see it here")}</p>} />;
}
