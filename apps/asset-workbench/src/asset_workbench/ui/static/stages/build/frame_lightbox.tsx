// One frame of a set looked at large, from the pick page's grid: arrows step through the frames,
// space picks the one shown, Escape closes. A render is looked at in shared/lightbox.js, which
// has the prompt, the marks and the history a render carries; a frame has none of those.

import type { JSX } from "preact";
import { useKeys } from "../../lib/keys.js";

type FrameLightboxProps = {
  src: string | null;
  caption: Children;
  step: (by: number) => void;
  onToggle?: (() => void) | null;
  onClose: () => void;
};

// A modal key layer (keys.js) while it shows a frame: the page under it hears nothing.
export function FrameLightbox({ src, caption, step, onToggle, onClose }: FrameLightboxProps): JSX.Element | null {
  useKeys((event, key) => {
    if (key === "arrowleft") step(-1);
    else if (key === "arrowright") step(1);
    else if (key === "escape") onClose();
    // Only the stages that own a selection pass onToggle; space picks
    // the frame being looked at without closing the lightbox.
    else if (onToggle && key === " ") {
      event.preventDefault();
      onToggle();
    } else return false;
    return true;
  }, { modal: true, active: src != null });

  if (src == null) return null;
  return (
    <div
      class="lightbox"
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <img src={src} alt="" />
      <div class="cap">{caption}</div>
    </div>
  );
}
