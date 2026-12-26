// The bar under a picture's moves (picture_moves.tsx): how many go on the sheet, what is not made
// yet, how the clips render (a panel over the bar, as an edit's), the missing ones made at once,
// and the sheet. While the sheet is built the bar leads back to the moves and on to the build half.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { t, tn } from "../../lib/i18n.js";
import { useComfyDown } from "../../state/comfy.js";
import { Chip } from "../../ui/chip.js";
import { Captioned } from "../../ui/fields.js";
import { IconChevronDown } from "../../ui/icons.js";
import { SelectBox } from "../../ui/select.js";
import { Segmented } from "../../ui/toggles.js";
import { AskDown, AskFrame } from "../../shared/ask_bar.js";
import { pipelineLabel } from "../../shared/edit_render.js";
import { editPicture } from "../../shared/make_list.js";
import { PictureBackdrop } from "../../shared/backdrop_field.js";
import { SEED_CHOICES } from "../../shared/render_options.js";
import { AskKnobs } from "../build/moves_ask.js";
import { SheetStatus, isBuilding } from "../build/moves_sheet.js";
import { UnwantedField } from "../build/moves_shared.js";
import { makeSubject } from "./assets_model.js";
import type { Entry } from "./assets_model.js";
import { isMissing, sheetOf } from "./picture_moves_model.js";
import type { PictureMoves } from "./use_picture_moves.js";
import type { PictureHost } from "./use_picture_page.js";

const pipelineOf = ({ ask, moves }: PictureMoves): string => {
  const chosen = ask.clips.find((one) => one.ref === moves.knobs.workflow);
  return chosen ? pipelineLabel(chosen) : t("choose a pipeline");
};

// How every clip renders: the pipeline, how many of each move, from which seed, what is not wanted.
function MovesHow({ works }: { works: PictureMoves }): JSX.Element {
  const { moves, ask } = works;
  const { knobs, source } = moves;
  const seeds = [{ value: "new", label: t("new each time") }, ...(ask.canSeed ? [{ value: "own", label: t("from its seed, {seed}", { seed: source.seed }) }] : [])];
  if (knobs.workflows && !ask.clips.length) return <div class="ask-how" role="group" aria-label={t("how it renders")}><AskKnobs moves={moves} ask={ask} /></div>;
  return (
    <div class="ask-how" role="group" aria-label={t("how it renders")}>
      <div class="ask-how-grid">
        <Captioned label={t("clip pipeline")}><SelectBox label={t("clip pipeline")} value={knobs.workflow} options={ask.clips.map((one) => ({ value: one.ref, label: pipelineLabel(one) }))}
          onChange={(event) => knobs.setWorkflow(event.currentTarget.value)} /></Captioned>
        <Captioned label={t("clips of each move")}><Segmented label={t("clips of each move")} value={knobs.seeds} onChange={knobs.setSeeds}
          options={SEED_CHOICES.map((count) => [count, String(count)] as [number, string])} /></Captioned>
        <Captioned label={t("seed")}><SelectBox label={t("seed")} value={ask.fromSeed ? "own" : "new"} options={seeds}
          onChange={(event) => knobs.setSameSeed(event.currentTarget.value === "own")} /></Captioned>
        <Captioned label={t("background")}><PictureBackdrop colour={ask.picture.corner} /></Captioned>
      </div>
      <UnwantedField moves={moves} ask={ask} />
    </div>
  );
}

export function MovesBar({ host, item, works }: { host: PictureHost; item: Entry; works: PictureMoves }): JSX.Element {
  const [isHowOpen, setHowOpen] = useState(false);
  const { moves, ask, acts } = works;
  const isDown = useComfyDown({ pipeline: moves.knobs.workflow });
  const places = works.places || [];
  const picked = places.filter((place) => place.isPicked);
  const missing = places.filter(isMissing).map(({ type }) => type);
  const make = () => { setHowOpen(false); acts.render(missing); };
  // A sheet being built is gone back to, not begun again.
  const isGoing = isBuilding(moves.session.sheet);
  const build = () => moves.update(isGoing ? { phase: "sheet" } : { phase: "sheet", sheet: null, ...sheetOf(places, ask.sent, moves.session.picks) });
  return (
    <>
      {isHowOpen && <MovesHow works={works} />}
      <AskFrame pictures={[editPicture(makeSubject(item, host.isHere(item)))]} onBack={null} label={t("what to do with the moves")}>
        <span class="ask-on">{tn(picked.length, "{n} on the sheet", "{n} on the sheet")}</span>
        {missing.length > 0 && <span class="hint mv-missing" title={missing.map(({ name }) => name).join(", ")}>{t("not made yet: {moves}", { moves: missing.map(({ name }) => name).join(", ") })}</span>}
        {!missing.length && <span class="grow"></span>}
        <Chip expanded={isHowOpen} title={t("how it renders")} onClick={() => setHowOpen(!isHowOpen)}>{pipelineOf(works)} · {moves.knobs.seeds} <IconChevronDown size="sm" /></Chip>
        {isDown && <AskDown pipeline={moves.knobs.workflow} />}
        {missing.length > 0 && <button type="button" class={"btn " + (picked.length ? "tonal" : "filled")} disabled={isDown || acts.isBusy || !missing.every(({ id }) => ask.canAsk(id))}
          onClick={make}>{tn(missing.length, "render the {n} missing", "render the {n} missing")}</button>}
        <button type="button" class={"btn " + (picked.length || !missing.length ? "filled" : "text")} disabled={!picked.length && !isGoing} onClick={build}>{isGoing ? t("the sheet →") : t("build the sheet →")}</button>
      </AskFrame>
    </>
  );
}

// While the sheet is built, and after.
export function SheetBar({ works }: { works: PictureMoves }): JSX.Element {
  const { moves } = works;
  const back = () => moves.update({ phase: "ask" });
  return (
    <div class="ask" role="group" aria-label={t("the sheet")}>
      <button type="button" class="btn text" onClick={back}>{t("← the moves")}</button>
      <SheetStatus moves={moves} onOpen={moves.onOpen} />
    </div>
  );
}
