// A variation of a character, in the bar (dialog review 2026-12-17, *a variation of a character*):
// make ▾ › describe it… opens a bar docked at the foot of the catalog that takes one sentence,
// "Moss Imp, but made of embers". Her picture goes to the edit pipeline with the words; the
// variation is made first, named from the words (renamed in its details), and the first result
// becomes its picture, as the dialog's *her picture* does (new_variation.tsx). The other ways to
// start (a picture I have, items, a recolour) and what it owns from the start are the dialog's,
// *other ways…*. A base with no picture yet has only those. The sentence stays with the base until it
// is rendered: the bar closed (Esc, another tab) opens on it again, and the dialog has it too.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { useAction } from "../../ui/action.js";
import { useBanner } from "../../ui/banner.js";
import { useProgress } from "../../state/progress.js";
import { useComfyDown } from "../../state/comfy.js";
import * as api from "../../lib/api.js";
import { t } from "../../lib/i18n.js";
import { AskFrame, AskGo, AskHowChip, WordsBox } from "../../shared/ask_bar.js";
import { AskHow } from "../../shared/ask_how.js";
import { startEdit } from "../../shared/edit_render.js";
import { heldId } from "../../shared/held_picture.js";
import { bodyOf, useEditForm } from "../../shared/edit_pictures.js";
import type { EditForm } from "../../shared/edit_pictures.js";
import type { EditPicture } from "../../shared/edit_modes.js";
import { useLibrary } from "./portrait.js";
import { BAR_MODE, asPicture, nameFrom } from "./new_variation_model.js";
import { herWords, openNewVariation } from "./new_variation.js";
import type { MadeVariation } from "./new_variation.js";
import type { Act, Character, VariationAsk } from "./state.js";

type VariationDockProps = { ask: VariationAsk; act: Act; onClose: () => void };

// The bar docked at the catalog's foot, under the page (catalog.tsx), as the ask bar sits in assets;
// the variation made is chosen once the catalog is read again, so the list and the form know it.
export function VariationDock({ ask, act, onClose }: VariationDockProps): JSX.Element {
  const { base } = ask;
  const onMade = (made: MadeVariation) => { void act(Promise.resolve(made)).then(() => ask.onMade(made.id)); };
  return (
    <div class="ask-float">
      <VariationBar key={base.id} base={base} onBack={onClose} onMade={onMade}
        onOtherWays={() => { onClose(); openNewVariation(base, { onMade }); }} />
    </div>
  );
}

type VariationBarProps = { base: Character; onBack: () => void; onMade: (made: MadeVariation) => void; onOtherWays: () => void };

function VariationBar({ base, onBack, onMade, onOtherWays }: VariationBarProps): JSX.Element {
  const { byId } = useLibrary();
  const her = asPicture(base.portrait, byId, base.name);
  if (!her) {
    return (
      <AskFrame pictures={[]} onBack={onBack} label={t("a new variation")}>
        <span class="hint" role="status">{t("{name} has no picture yet", { name: base.name })}</span>
        <span class="grow"></span>
        <button type="button" class="btn filled" onClick={onOtherWays}>{t("other ways…")}</button>
      </AskFrame>
    );
  }
  return <HerBar base={base} her={her} onBack={onBack} onMade={onMade} onOtherWays={onOtherWays} />;
}

// The variation made, then the edit of her picture aimed at it: the server gives it the first result.
function useMakeVariation(base: Character, her: EditPicture, form: EditForm, onMade: (made: MadeVariation) => void, onBack: () => void) {
  const track = useProgress();
  const showBanner = useBanner();
  const action = useAction();
  const begin = () => {
    if (!form.isReady || action.busy) return;
    action.run(async () => {
      const image = await heldId(her);
      const made = await api.catalog.characters.variation({ base_id: base.id, name: nameFrom(form.instruction), own: [] });
      const body = { ...bodyOf(form, [image]), portrait_of: made.id, maker: "variation" };
      startEdit(track, `variation-bar:${made.id}:run`, body, form.mode.job([her]), form.total);
      herWords(base.id).keep("edit", "");
      showBanner.info(form.mode.launched(form.total));
      onMade(made);
      onBack();
    });
  };
  return { begin, isBusy: action.busy };
}

type HerBarProps = VariationBarProps & { her: EditPicture };

function HerBar({ base, her, onBack, onMade, onOtherWays }: HerBarProps): JSX.Element {
  const kept = herWords(base.id);
  const form = useEditForm([her], BAR_MODE, "", { kept });
  const [isHowOpen, setHowOpen] = useState(false);
  const isDown = useComfyDown({ pipeline: form.workflow });
  const { begin, isBusy } = useMakeVariation(base, her, form, onMade, onBack);
  const asks = t("{name}, but…", { name: base.name });
  return (
    <>
      {isHowOpen && !isDown && <AskHow form={form} />}
      <AskFrame pictures={[her]} onBack={onBack} label={t("a new variation")} words={
        <WordsBox label={asks} placeholder={t("{name}, but… made of embers, in a winter coat", { name: base.name })} value={form.instruction} isFocused
          onInput={form.setInstruction} onEnter={() => { if (!isDown) begin(); }} />}>
        <span class="grow"></span>
        <button type="button" class="btn text" onClick={onOtherWays}>{t("other ways…")}</button>
        {!isDown && <AskHowChip form={form} isOpen={isHowOpen} onToggle={() => setHowOpen(!isHowOpen)} />}
        <AskGo total={form.total} isReady={form.isReady && !isBusy} isDown={isDown} pipeline={form.workflow} onGo={begin} />
      </AskFrame>
    </>
  );
}
