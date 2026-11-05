// Choose one image from the project's gallery, for a workflow that starts from a
// picture. It only picks: the caller holds the choice and says what happens next. A click
// picks and closes. The grid, the filters and the prompt pane are the shared picker (picker.tsx).
// A caller that can keep a picture which is not a render (generate's source image) passes
// `onLibrary(item)` and `onTake(file)`, and the library and from-disk tabs are offered too.

import type { JSX } from "preact";
import { PickerBody, PickerDialog } from "./picker.js";
import type { PickerItem } from "./picker.js";
import { isPicture } from "./pipeline_kind.js";
import type { MediaCarrier } from "./pipeline_kind.js";
import { t } from "../lib/i18n.js";

// A library picture to start from: not a clip, a track or an animation.
export const isStartPicture = (item: MediaCarrier & { kind?: string | null }): boolean => isPicture(item) && item.kind !== "animation";

// What the start picker says where a place has nothing.
const EMPTY = { renders: t("no renders yet; render something first, then come back"), library: t("nothing kept in assets yet") };

type ImagePickerProps = {
  images: ReadonlyArray<Schema<"Render">>;
  title: string;
  current?: string | null;
  onPick: (id: string) => void;
  onLibrary?: ((item: PickerItem) => void) | null;
  onTake?: ((file: File) => void) | null;
  onClose: () => void;
};

export function ImagePicker({ images, title, current, onPick, onLibrary = null, onTake = null, onClose }: ImagePickerProps): JSX.Element {
  const isWide = !!(onLibrary && onTake);
  return <PickerDialog title={title} onClose={onClose}>
    <PickerBody places={isWide ? ["renders", "library", "disk"] : ["renders"]} given={{ renders: images }}
      keep={isWide ? (item) => item.from !== "library" || isStartPicture(item) : null}
      chosen={current && !String(current).startsWith("ref:") ? ["render:" + current] : []}
      onClick={(item) => (item.from === "library" ? onLibrary?.(item) : onPick(item.id))} onTake={isWide ? onTake : null}
      empty={EMPTY} />
  </PickerDialog>;
}
