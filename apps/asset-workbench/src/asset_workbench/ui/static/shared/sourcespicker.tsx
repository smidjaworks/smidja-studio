// Choose several pictures for a picture-to-video pipeline to start from, one clip prompt each.
// The order they are clicked in is the order the prompts are written in, so each tile wears its
// number. A clip or a track cannot be a first frame, and says so on its tile rather than being
// left out. Given `keep` (shared/kept_sources.tsx), library pictures and files from disk can be
// chosen too: they are kept in the project and chosen by their `ref:` id. It only picks: the
// caller holds the list (onUse, source ids in order) and decides what happens next.

import type { JSX } from "preact";
import { useRef, useState } from "../vendor/hooks.module.js";
import { isPicture, isPictureItem } from "./pipeline_kind.js";
import type { KeptSources } from "./kept_sources.js";
import { PickerBody, PickerDialog } from "./picker.js";
import { DialogFoot } from "../ui/dialog_foot.js";
import type { PickerItem } from "./picker.js";
import { isKeptId, keyOf } from "./sources.js";
import { useOrderedPicks } from "../lib/range_pick.js";
import { t, tn } from "../lib/i18n.js";

// A choice: the tile's key in the picker (a library picture's own key, so its tile wears its
// number) and the source id sent on (a render's id, or a kept picture's `ref:` id). `isStill` is
// false for a render that cannot be a first frame (a clip or a track), which is never picked.
type Choice = { key: string; id?: string; label?: string; isStill?: boolean };

const ofRender = (id: string): Choice => ({ key: "render:" + id, id });
// A kept picture, by the library tile it was chosen as when this page knows it.
const ofKept = (id: string, libraryId: string | undefined): Choice => ({ key: libraryId ? keyOf({ kind: "library", id: libraryId }) : id, id });
const ofTile = (item: PickerItem): Choice => ({ ...ofRender(item.id), isStill: isPicture(item) });

// The choices with one more. The same picture is chosen once: chosen again as a library tile it
// takes that tile's key, so the tile wears the number.
function withChoice(chosen: Choice[], choice: Choice): Choice[] {
  if (!chosen.some((each) => each.id === choice.id)) return [...chosen, choice];
  return choice.key === choice.id ? chosen : chosen.map((each) => (each.id === choice.id ? { ...each, key: choice.key } : each));
}

type ChoiceOptions = { images: ReadonlyArray<{ id: string }>; initial: ReadonlyArray<string>; keep: KeptSources | null; onError: (error: unknown) => void };

// The pictures chosen, in the order they were clicked, and how a click, a shift-click and a
// file from disk change them.
function useSourceChoice({ images, initial, keep, onError }: ChoiceOptions) {
  // Shift-click takes every picture between the last one clicked and this one, in view order.
  const pick = useOrderedPicks((choice: Choice) => choice.key, {
    refuse: (choice) => choice.isStill === false,
    initial: () => initial
      .filter((id) => isKeptId(id) || images.some((image) => image.id === id))
      .map((id) => (isKeptId(id) ? ofKept(id, keep?.kept[id]?.libraryId) : ofRender(id))),
  });
  const { picked: chosen, setPicked: setChosen, toggle } = pick;
  const keys = chosen.map((choice) => choice.key);
  // Pictures are kept one after another, so several chosen at once stay in the order they were
  // given; `isKeeping` until the last is.
  const line = useRef<Promise<unknown>>(Promise.resolve());
  const [waiting, setWaiting] = useState(0);
  const queue = (keepOne: () => Promise<Choice>) => {
    setWaiting((count) => count + 1);
    line.current = line.current.then(keepOne).then((choice) => setChosen((now) => withChoice(now, choice))).catch(onError)
      .then(() => setWaiting((count) => count - 1));
  };
  const click = (item: PickerItem, event: MouseEvent, view: PickerItem[]) => {
    if (item.from !== "library") { pick.click(ofTile(item), event, view.map(ofTile)); return; }
    if (keys.includes(item.key)) toggle({ key: item.key });
    else if (keep) queue(() => keep.keepLibrary(item).then((picture) => ({ key: item.key, id: picture.id })));
    pick.forget();
  };
  const take = (file: File) => {
    if (file && keep) queue(() => keep.keepFile(file).then((picture) => ({ key: picture.id, id: picture.id, label: picture.label })));
  };
  return { chosen, keys, click, take, isKeeping: waiting > 0 };
}

type SourcesFootProps = { chosen: Choice[]; keep: KeptSources | null; isKeeping: boolean; onUse: (ids: string[]) => void; onClose: () => void };

// What is chosen and how many from disk, then cancel or use.
function SourcesFoot({ chosen, keep, isKeeping, onUse, onClose }: SourcesFootProps): JSX.Element {
  const fromDisk = chosen.filter(({ id = "" }) => isKeptId(id) && keep?.kept[id]?.from !== "library").length;
  const count = chosen.length;
  const outcome = tn(count, "{n} picture chosen", "{n} pictures chosen") + (fromDisk > 0 ? " · " + t("{n} from disk", { n: fromDisk }) : "");
  return <DialogFoot outcome={outcome} onCancel={onClose} disabled={count === 0 || isKeeping} onCommit={() => onUse(chosen.map((choice) => choice.id as string))}
    commit={count === 0 ? t("choose pictures…") : tn(count, "use {n} picture", "use {n} pictures")} />;
}

const EMPTY = { renders: t("no renders yet; render some pictures with an image pipeline first"), library: t("nothing kept in assets yet") };

type SourcesPickerProps = {
  images: ReadonlyArray<Schema<"Render">>; initial?: ReadonlyArray<string>; keep?: KeptSources | null;
  onUse: (ids: string[]) => void; onClose: () => void; onError?: (error: unknown) => void;
};

export function SourcesPicker({ images, initial = [], keep = null, onUse, onClose, onError = () => {} }: SourcesPickerProps): JSX.Element {
  const { chosen, keys, click, take, isKeeping } = useSourceChoice({ images, initial, keep, onError });
  return <PickerDialog title={t("choose source pictures")} onClose={onClose}>
    <PickerBody places={keep ? ["renders", "library", "disk"] : ["renders"]} given={{ renders: [...images].reverse() }}
      multi={true} chosen={keys} onClick={click} onTake={keep ? take : null}
      keep={keep ? (item) => item.from !== "library" || isPictureItem(item) : null}
      refuse={(item) => (item.from === "library" || isPicture(item) ? null : t("not a picture"))}
      empty={EMPTY} />
    <SourcesFoot chosen={chosen} keep={keep} isKeeping={isKeeping} onUse={onUse} onClose={onClose} />
  </PickerDialog>;
}
