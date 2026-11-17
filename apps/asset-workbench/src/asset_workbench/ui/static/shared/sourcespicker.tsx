// Choose several pictures for a picture-to-video pipeline to start from, one clip prompt each.
// The order they are clicked in is the order the prompts are written in, so each tile wears its
// number. A clip or a track cannot be a first frame, and says so on its tile rather than being
// left out. Given `keep` (shared/kept_sources.tsx), library pictures and files from disk can be
// chosen too: they are kept in the project and chosen by their `ref:` id. It only picks: the
// caller holds the list (onUse, source ids in order) and decides what happens next.

import type { JSX } from "preact";
import { useRef, useState } from "../vendor/hooks.module.js";
import { isPicture } from "./pipeline_kind.js";
import { isStartPicture } from "./imagepicker.js";
import { isKeptId } from "./kept_sources.js";
import type { KeptSources } from "./kept_sources.js";
import { PickerBody, PickerDialog } from "./picker.js";
import type { PickerItem } from "./picker.js";
import { rangeBetween } from "../lib/collections.js";
import { t, tn } from "../lib/i18n.js";

// A choice: the tile's key in the picker (a library picture's own key, so its tile wears its
// number) and the source id sent on (a render's id, or a kept picture's `ref:` id).
type Choice = { key: string; id?: string; label?: string };

const ofRender = (id: string): Choice => ({ key: "render:" + id, id });

type ChoiceOptions = { images: ReadonlyArray<{ id: string }>; initial: ReadonlyArray<string>; keep: KeptSources | null; onError: (error: unknown) => void };

// The pictures chosen, in the order they were clicked, and how a click, a shift-click and a
// file from disk change them.
function useSourceChoice({ images, initial, keep, onError }: ChoiceOptions) {
  const [chosen, setChosen] = useState<Choice[]>(() => initial
    .filter((id) => isKeptId(id) || images.some((image) => image.id === id))
    .map((id) => (isKeptId(id) ? { key: id, id } : ofRender(id))));
  const [last, setLast] = useState<string | null>(null);
  const keys = chosen.map((choice) => choice.key);
  const toggle = (choice: Choice) => setChosen((now) => (now.some((each) => each.key === choice.key)
    ? now.filter((each) => each.key !== choice.key) : [...now, choice]));
  // Shift-click takes every picture between the last one clicked and this one, in view order.
  const takeRange = (item: PickerItem, view: PickerItem[]): boolean => {
    const between = rangeBetween(view, (each) => each.key, last, item.key);
    if (!between) return false;
    const range = between.filter(isPicture).map((each) => ofRender(each.id));
    setChosen((now) => [...now, ...range.filter((choice) => !now.some((each) => each.key === choice.key))]);
    return true;
  };
  const click = (item: PickerItem, event: MouseEvent, view: PickerItem[]) => {
    if (item.from === "library") {
      if (keys.includes(item.key)) toggle({ key: item.key });
      else keep?.keepLibrary(item).then((picture) => toggle({ key: item.key, id: picture.id })).catch(onError);
      setLast(null);
      return;
    }
    if (!(event.shiftKey && last && takeRange(item, view))) toggle(ofRender(item.id));
    setLast(item.key);
  };
  // Files are kept one after another, so several chosen at once stay in the order they were given.
  const line = useRef<Promise<unknown>>(Promise.resolve());
  const take = (file: File) => {
    if (!file || !keep) return;
    line.current = line.current.then(() => keep.keepFile(file)
      .then((picture) => setChosen((now) => (now.some((each) => each.key === picture.id) ? now
        : [...now, { key: picture.id, id: picture.id, label: picture.label }])))
      .catch(onError));
  };
  return { chosen, keys, click, take };
}

type SourcesFootProps = { chosen: Choice[]; onUse: (ids: string[]) => void; onClose: () => void };

// What is chosen, how many from disk, and cancel or use.
function SourcesFoot({ chosen, onUse, onClose }: SourcesFootProps): JSX.Element {
  const fromDisk = chosen.filter((choice) => choice.key.startsWith("ref:"));
  const count = chosen.length;
  return <><span><b>{tn(count, "{n} picture chosen", "{n} pictures chosen")}</b>{fromDisk.length > 0 && <> <span class="hint">· {t("{n} from disk", { n: fromDisk.length })}</span></>}
      <span class="hint">{t("· click again to take it out · shift-click a range")}</span></span>
    <span class="grow"></span>
    <button class="btn text" onClick={onClose}>{t("cancel")}</button>
    <button class="btn filled" disabled={count === 0} onClick={() => onUse(chosen.map((choice) => choice.id as string))}>
      {count === 0 ? t("choose pictures…") : tn(count, "use {n} picture", "use {n} pictures")}</button></>;
}

const EMPTY = { renders: t("no renders yet; render some pictures with an image pipeline first"), library: t("nothing kept in assets yet") };

type SourcesPickerProps = {
  images: ReadonlyArray<Schema<"Render">>; initial?: ReadonlyArray<string>; keep?: KeptSources | null;
  onUse: (ids: string[]) => void; onClose: () => void; onError?: (error: unknown) => void;
};

export function SourcesPicker({ images, initial = [], keep = null, onUse, onClose, onError = () => {} }: SourcesPickerProps): JSX.Element {
  const { chosen, keys, click, take } = useSourceChoice({ images, initial, keep, onError });
  return <PickerDialog title={t("choose source pictures")}
      hint={(keep ? t("renders, assets or files from disk") : t("this game's renders")) + " · " + t("the order you click is the prompt order")}
      className="sources-picker" onClose={onClose} footer={<SourcesFoot chosen={chosen} onUse={onUse} onClose={onClose} />}>
    <PickerBody places={keep ? ["renders", "library", "disk"] : ["renders"]} given={{ renders: [...images].reverse() }}
      multi={true} chosen={keys} onClick={click} onTake={keep ? take : null}
      keep={keep ? (item) => item.from !== "library" || isStartPicture(item) : null}
      refuse={(item) => (item.from === "library" || isPicture(item) ? null : "not a picture")}
      empty={EMPTY} />
  </PickerDialog>;
}
