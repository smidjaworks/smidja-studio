// Choose one image from the project's gallery, for a workflow that starts from a
// picture. It only picks: the caller holds the choice and says what happens next. A click
// picks and closes. The grid, the filters and the prompt pane are the shared picker (picker.tsx).
// A caller that can keep a picture which is not a render (generate's source image) passes
// `onLibrary(item)` and `onTake(file)`, and the library and from-disk tabs are offered too.

import type { JSX } from "preact";
import { PickOneDialog } from "./picker.js";
import type { PickerItem } from "./picker.js";
import { isPictureItem } from "./pipeline_kind.js";
import { isKeptId } from "./sources.js";
import { t } from "../lib/i18n.js";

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
  return <PickOneDialog title={title} onClose={onClose}
    places={isWide ? ["renders", "library", "disk"] : ["renders"]} given={{ renders: images }}
    keep={isWide ? (item) => item.from !== "library" || isPictureItem(item) : null}
    chosen={current && !isKeptId(current) ? ["render:" + current] : []}
    onPick={(item) => (item.from === "library" ? onLibrary?.(item) : onPick(item.id))} onTake={isWide ? onTake : null}
    empty={EMPTY} />;
}
