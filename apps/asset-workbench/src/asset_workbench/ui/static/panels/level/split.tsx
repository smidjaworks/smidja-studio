// Split a picture into layers: a picture (a render, the library's, or a file from disk) goes through
// a ComfyUI workflow that answers several pictures (Qwen-Image-Layered), and the server keeps each
// as a library picture (features/catalog/level_layers.py). Then each is placed, back to front, on a layer of
// the area: a background it has (whose picture it becomes; the old one stays in the library), a new
// parallax layer, or nowhere. Nothing is placed until *place* is pressed.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { EmptyState, GoTo } from "../../ui/empty.js";
import { useAnswer } from "../../lib/hooks.js";
import * as api from "../../lib/api.js";
import { useBanner } from "../../ui/banner.js";
import { SelectBox } from "../../ui/select.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { useProgress } from "../../state/progress.js";
import { PicturePicker, rememberPicture } from "../../shared/picturepicker.js";
import type { PictureChoice } from "../../shared/picturepicker.js";
import { ComfyOffline } from "../../shared/comfy_status.js";
import { Thumb } from "../../shared/thumb.js";
import { pictureSource } from "./picture.js";
import type { Layer } from "./model.js";
import { t, tn } from "../../lib/i18n.js";

type SplitLayer = Schema<"LevelSplit">["layers"][number];
type Workflow = Schema<"LevelSplitState">["workflows"][number];

const NEW = "+new";
const SKIP = "out";
// A result with less than this share drawn is empty, and left out to start with.
const EMPTY = 0.01;

// Where each result goes to start with: the results back to front onto the drawn layers back to front,
// any left over onto new layers; an empty one nowhere.
export function placements(results: SplitLayer[], drawn: Layer[]): string[] {
  let next = 0;
  return results.map((result) => (result.cover < EMPTY ? SKIP : next < drawn.length ? drawn[next++].id : NEW));
}

// Each result onto where it goes, in turn; answers how many were new layers.
async function placeAll(areaId: string, results: SplitLayer[], goes: string[]): Promise<number> {
  let made = 0;
  for (const [i, goal] of goes.entries()) {
    if (goal === SKIP) continue;
    const source = { kind: "library" as const, ref: results[i].entry_id };
    if (goal === NEW) {
      made += 1;
      await api.catalog.backgrounds.save({ area_id: areaId, name: t("split layer {n}", { n: i + 1 }), type: "parallax", source });
    } else {
      await api.catalog.backgrounds.save({ id: goal, source });
    }
  }
  return made;
}

type SplitOptions = { areaId: string; layers: Layer[]; onPlaced: () => void };

// The dialog's steps: the picture chosen, the workflow, the split's results and where each goes.
function useSplit({ areaId, layers, onPlaced }: SplitOptions) {
  const showBanner = useBanner();
  const track = useProgress();
  const [state] = useAnswer(() => api.levels.splitState(), [], { onError: (e) => showBanner.error(e) });
  const [picked, setPicked] = useState<PictureChoice | null>(null);
  const [isChoosing, setChoosing] = useState(true);
  const [workflow, setWorkflow] = useState("");
  const [isRunning, setRunning] = useState(false);
  const [results, setResults] = useState<SplitLayer[] | null>(null);
  const [goes, setGoes] = useState<string[]>([]);
  const drawn = layers.filter((layer) => layer.drawn);
  const workflows: Workflow[] = state ? state.workflows : [];
  const chosen = workflow || workflows[0]?.ref || "";
  const split = (choice: PictureChoice): void => {
    setRunning(true);
    track(t("splitting into layers"), (id: string) => api.levels.split({ area_id: areaId, workflow: chosen, ...pictureSource(choice) }, id), { stage: "levels" })
      .then((answer: Answer<"splitLevelPicture">) => { rememberPicture(choice); setResults(answer.layers); setGoes(placements(answer.layers, drawn)); })
      .catch((e: Error) => showBanner.error(e))
      .finally(() => setRunning(false));
  };
  const placed = goes.filter((goal) => goal !== SKIP).length;
  const place = (found: SplitLayer[]): void => {
    setRunning(true);
    placeAll(areaId, found, goes)
      .then((made) => { showBanner.done(made ? tn(placed, "placed {n} layer, {made} of them new", "placed {n} layers, {made} of them new", { made }) : tn(placed, "placed {n} layer", "placed {n} layers")); onPlaced(); })
      .catch((e) => { showBanner.error(e); setRunning(false); });
  };
  return { state, picked, setPicked, isChoosing, setChoosing, setWorkflow, isRunning, results, goes, setGoes, drawn, workflows, chosen, split, placed, place };
}

type Split = ReturnType<typeof useSplit>;

// 2 of 2: the picture chosen and the workflow to split it with.
function SplitForm({ split, picked }: { split: Split; picked: PictureChoice }): JSX.Element {
  const { state, workflows, chosen } = split;
  return (
    <div class="dialog-body lv-split-form">
      <ComfyOffline what={t("splitting")} />
      <div class="dsc-picked">
        <Thumb src={picked.preview} lazy={false} />
        <span class="hint grow"><b>{picked.name}</b><br />{picked.detail}</span>
        <button type="button" class="btn tonal small" disabled={split.isRunning} onClick={() => split.setChoosing(true)}>{t("change picture")}</button>
      </div>
      <div class="knob"><span class="knob-label">{t("workflow")}</span>
        <SelectBox label={t("workflow")} value={chosen} placeholder={t("no workflow takes a picture")}
          options={workflows.map((each) => ({ value: each.ref, label: each.name, detail: each.scope }))}
          onChange={(e) => split.setWorkflow(e.currentTarget.value)} /></div>
      {state && workflows.length === 0
        ? <EmptyState inline needs title={t("needs Qwen-Image-Layered")} action={<GoTo href="#/game?tab=pipelines">{t("pipelines")}</GoTo>}>{t("Import its workflow; it has a Load Image node.")}</EmptyState>
        : <p class="hint">{t("Every picture the workflow saves comes back as a layer, back to front, kept in assets. Qwen-Image-Layered answers the picture's layers with see-through edges.")}</p>}
    </div>
  );
}

// The results, each with where it goes.
function PlaceList({ split, results }: { split: Split; results: SplitLayer[] }): JSX.Element {
  const options = [...split.drawn.map((layer) => ({ value: layer.id, label: layer.name, detail: t("scroll {n}", { n: (layer.scroll ?? layer.suggested).toFixed(2) }) })),
    { value: NEW, label: t("a new layer") }, { value: SKIP, label: t("leave out") }];
  return (
    <div class="dialog-body">
      <p class="hint">{tn(results.length, "{n} picture came back, now in assets. Say where it goes; a layer it goes to takes it as its picture, and the old one stays in assets.",
        "{n} pictures came back, each now in assets. Say where each goes; a layer it goes to takes it as its picture, and the old one stays in assets.")}</p>
      <ul class="lv-split-list" aria-label={t("split layers")}>
        {results.map((result, i) => <li key={result.entry_id}>
          <span class="lv-split-thumb"><Thumb src={api.library.thumbUrl(result.entry_id, 160)} lazy={false} /></span>
          <span class="grow"><b>{t("layer {n}", { n: i + 1 })}</b><br /><span class="hint mono">{result.w} × {result.h} · {t("{n}% drawn", { n: Math.round(result.cover * 100) })}</span></span>
          <SelectBox label={t("layer {n} goes to", { n: i + 1 })} value={split.goes[i]} options={options}
            onChange={(e) => { const goal = e.currentTarget.value; split.setGoes((now) => now.map((each, k) => (k === i ? goal : each))); }} />
        </li>)}
      </ul>
    </div>
  );
}

function SplitFooter({ split, onClose }: { split: Split; onClose: () => void }): JSX.Element {
  const { results, isChoosing, isRunning, picked } = split;
  return (
    <div class="dialog-footer">
      <button type="button" class="btn text" disabled={isRunning} onClick={onClose}>{results ? t("close") : t("cancel")}</button>
      {!results && isChoosing && <button type="button" class="btn filled" disabled={!picked} onClick={() => split.setChoosing(false)}>
        {t("use this picture")}</button>}
      {!results && !isChoosing && <button type="button" class="btn filled" disabled={isRunning || !split.chosen || !picked} onClick={() => picked && split.split(picked)}>
        {isRunning ? t("splitting…") : t("split")}</button>}
      {results && <button type="button" class="btn filled" disabled={isRunning || split.placed === 0} onClick={() => split.place(results)}>
        {tn(split.placed, "place {n} layer", "place {n} layers")}</button>}
    </div>
  );
}

type LevelSplitDialogProps = { areaId: string; layers: Layer[]; onPlaced: () => void; onClose: () => void };

export function LevelSplitDialog({ areaId, layers, onPlaced, onClose }: LevelSplitDialogProps): JSX.Element {
  const split = useSplit({ areaId, layers, onPlaced });
  const { results, isChoosing, picked } = split;
  return (
    <Dialog size="large" className="lv-split" label={t("split a picture into layers")} locked={split.isRunning} onClose={onClose}>
      <DialogHeader title={results ? t("place the layers") : t("split a picture into layers")} disabled={split.isRunning} onClose={onClose}
        step={!results && (isChoosing ? t("1 of 2 · choose a picture") : t("2 of 2 · split"))} />
      {!results && isChoosing && <div class="dialog-body">
        <PicturePicker picked={picked} onPick={split.setPicked} onUse={(choice) => { split.setPicked(choice); split.setChoosing(false); }} /></div>}
      {!results && !isChoosing && picked && <SplitForm split={split} picked={picked} />}
      {results && <PlaceList split={split} results={results} />}
      <SplitFooter split={split} onClose={onClose} />
    </Dialog>
  );
}
