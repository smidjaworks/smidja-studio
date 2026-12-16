// Again, new seed… (assets canvas 2026-12-16, 4): one more render of a picture, a clip or a
// track, asked as it was. It opens holding what the render keeps of its request (`made_with`,
// GET /generate/made-with): what went in, its words, to change or leave, and a new seed. The
// pipeline, the pictures and the settings are said, not asked: the server replays them
// (POST /generate/again), whatever the page has chosen since. Asking closes the dialog; the render
// waits its turn on the line and lands in assets beside the first.

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogError } from "../ui/dialog_error.js";
import { Captioned, TextArea } from "../ui/fields.js";
import { Loading } from "../ui/empty.js";
import { useAction } from "../ui/action.js";
import { useBanner } from "../ui/banner.js";
import { useAnswer } from "../lib/hooks.js";
import * as api from "../lib/api.js";
import { t, tn } from "../lib/i18n.js";
import { randomSeed, seedOf } from "../lib/seeds.js";
import { SeedField } from "./seed_field.js";
import { Thumb } from "./thumb.js";
import { madeFacts, picturesOf, sourceUrl } from "./again_model.js";
import type { Made } from "./again_model.js";

// The asset: a held render, or a library entry; `thumb` null for one with no picture (a track).
export type AgainOf = { render?: string; library?: string; name: string; seed: number | null; thumb: string | null };

const MAX_WORDS = 4000;

// What went in: the picture an edit was made of and the others beside it, or, for a render made
// from words, the render itself.
function AgainInput({ made, of }: { made: Made; of: AgainOf }): JSX.Element {
  const { main, others } = picturesOf(made);
  const shown = main ? sourceUrl(main, 640) : of.thumb;
  return (
    <div class="fedit-in">
      <span class="field-cap">{main ? t("what went in") : t("the render as it is")}</span>
      {shown && <div class="fedit-pic"><Thumb className="fedit-big" src={shown} alt={of.name} lazy={false} /></div>}
      {others.length > 0 && <div class="fedit-strip">
        {others.map((id) => <span class="fedit-frame" key={id}><Thumb src={sourceUrl(id, 160)} alt={t("another picture that went in")} /></span>)}
      </div>}
      <span class="hint">{main ? t("the render you asked from stays as it is") : t("it stays; the new one lands beside it")}</span>
    </div>
  );
}

// What is asked: the words, the lyrics of a track and the seed, filled in once the answer is read.
function useAgainForm(of: AgainOf) {
  const { answer, error } = useAnswer<Answer<"getMadeWith">>(() => api.generate.madeWith({ render: of.render, library: of.library }), [of.render, of.library], { empty: null });
  const [words, setWords] = useState("");
  const [lyrics, setLyrics] = useState("");
  const [seed, setSeed] = useState(() => String(randomSeed()));
  useEffect(() => { if (answer) { setWords(answer.prompt); setLyrics(answer.lyrics ?? ""); } }, [answer]);
  const isReady = !!answer?.made_with && !answer.missing.length && !!words.trim() && seedOf(seed) !== null;
  return { answer, error, words, setWords, lyrics, setLyrics, seed, setSeed, isReady };
}

type AgainForm = ReturnType<typeof useAgainForm>;

// Why it cannot be asked again, as the server would say it; null when it can.
function refusal({ answer, error }: AgainForm): unknown {
  if (error) return error;
  if (answer && !answer.made_with) return t("no pipeline made this, so it cannot be made again");
  if (answer?.missing.length) return t("a picture it was made from is no longer in this project");
  return null;
}

function AgainFields({ form, was, problem, onBegin }: { form: AgainForm; was: number | null; problem: unknown; onBegin: () => void }): JSX.Element {
  const { answer, words, setWords, lyrics, setLyrics } = form;
  const made = answer?.made_with;
  return (
    <div class="fedit-form">
      {made && !answer.recorded && <p class="hint">{t("Made before settings were kept: its words, its picture and its pipeline are known, the rest is as the pipeline has it saved.")}</p>}
      <TextArea label={made?.picture ? t("instruction") : t("prompt")} rows={5} maxLength={MAX_WORDS} value={words}
        onInput={(event) => setWords(event.currentTarget.value)} onSubmit={onBegin} />
      {answer?.lyrics && <TextArea label={t("lyrics")} rows={5} value={lyrics} onInput={(event) => setLyrics(event.currentTarget.value)} onSubmit={onBegin} />}
      <SeedField value={form.seed} onInput={form.setSeed} was={was} onEnter={onBegin} />
      {made && <Captioned label={t("as it was")}><span class="hint">{madeFacts(made).join(" · ")}</span></Captioned>}
      <DialogError error={problem || refusal(form)} />
    </div>
  );
}

export function AgainDialog({ of, onClose }: { of: AgainOf; onClose: () => void }): JSX.Element {
  const form = useAgainForm(of);
  const showBanner = useBanner();
  const action = useAction({ inline: true });
  const { answer, isReady } = form;
  const begin = () => {
    if (!isReady) return;
    action.run(() => api.generate.again({ render: of.render, library: of.library, prompt: form.words.trim(),
      lyrics: answer?.lyrics ? form.lyrics : null, seed: seedOf(form.seed)! }), {
      onDone: () => { showBanner.info(t("rendering it again with seed {seed}; it is followed in the title bar", { seed: form.seed.trim() })); onClose(); },
    });
  };
  return (
    <Dialog label={t("again, new seed")} size="large" className="fedit" locked={action.busy} onClose={onClose}>
      <DialogHeader title={t("again, new seed")} step={of.name} onClose={onClose} />
      <div class="dialog-body fedit-body">
        {answer?.made_with ? <AgainInput made={answer.made_with} of={of} /> : <div class="fedit-in">{!answer && !form.error && <Loading>{t("reading how it was made…")}</Loading>}</div>}
        <AgainFields form={form} was={answer?.seed ?? of.seed} problem={action.problem} onBegin={begin} />
      </div>
      <div class="dialog-footer">
        <span class="hint grow">{tn(1, "{n} render on the render line", "{n} renders on the render line")} · {t("everything else as it was")}</span>
        <button type="button" class="btn text" onClick={onClose}>{t("cancel")}</button>
        <button type="button" class="btn filled" disabled={!isReady || action.busy} onClick={begin}>{t("render again")}</button>
      </div>
    </Dialog>
  );
}
