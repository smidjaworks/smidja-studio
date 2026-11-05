// The gallery tab of compose's source drawer: the project's renders and the library's pictures,
// several to pick, in the order they are picked. Compose is sprite-workbench's page and knows
// nothing of the gallery, so the host passes this in; each pick is {key, label, src} and compose
// uploads src, which keeps the layer when the gallery is cleared. It is the shared picker, inline.

import type { JSX } from "preact";
import { isPicture } from "../../shared/pipeline_kind.js";
import * as api from "../../lib/api.js";
import { PickerBody } from "../../shared/picker.js";
import type { PickerItem } from "../../shared/picker.js";
import { t } from "../../lib/i18n.js";

// What compose takes from the gallery: a layer's source, uploaded from `src`.
export type GalleryPick = { key: string; label: string; src: string };

type ComposeGalleryProps = { picked: Iterable<string>; onToggle: (pick: GalleryPick) => void };

// A library entry's name is a field PickerItem leaves undeclared (unknown), hence the cast.
const labelOf = (item: PickerItem): string => (item.prompt || (item.name as string | undefined) || item.id || "picture").slice(0, 24);
// Compose keeps its own keys ("renders:id", "library:id"); the picker's are by source kind.
const composeKey = (img: PickerItem): string => `${img.from === "render" ? "renders" : "library"}:${img.id}`;
const pickerKey = (key: string): string => key.replace(/^renders:/, "render:");

export function ComposeGallery({ picked, onToggle }: ComposeGalleryProps): JSX.Element {
  const keep = (img: PickerItem) => isPicture(img) && img.kind !== "animation";
  return <PickerBody inline place="picker.inline" places={["renders", "library"]} keep={keep} detail={false} multi={true}
    chosen={[...picked].map(pickerKey)} empty={{ renders: t("nothing here yet"), library: t("nothing here yet") }}
    onClick={(img) => onToggle({ key: composeKey(img), label: labelOf(img),
      src: (img.from === "render" ? api.generate.imageUrl : api.library.imageUrl)(img.id) })} />;
}
