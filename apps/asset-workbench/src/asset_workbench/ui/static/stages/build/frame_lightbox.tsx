// One frame of a set looked at large, from the pick page's grid: arrows step through the frames,
// space picks the one shown, Escape closes. A render is looked at in shared/lightbox.tsx, which
// has the prompt, the marks and the history a render carries; a frame has none of those. Under
// the frame, whether it is picked and a button that picks or unpicks it, as space does (TODO
// 2026-12-22, 2).

import type { JSX } from "preact";
import { useKeys } from "../../lib/keys.js";
import { useSelfPress } from "../../lib/hooks.js";
import { t } from "../../lib/i18n.js";
import { IconCheck } from "../../ui/icons.js";

type FrameLightboxProps = {
  src: string | null;
  caption: Children;
  step: (by: number) => void;
  onToggle?: (() => void) | null;
  isPicked?: boolean;
  onClose: () => void;
};

type LightboxPickProps = { isPicked: boolean; onToggle: () => void };

// The frame's state, then the button that turns it round.
function LightboxPick({ isPicked, onToggle }: LightboxPickProps): JSX.Element {
  return (
    <div class="lightbox-pick">
      <span class={"lightbox-state" + (isPicked ? " on" : "")}>
        {isPicked ? <><IconCheck size="xs" stroke={3} /> {t("picked")}</> : t("not picked")}
      </span>
      <button type="button" class={isPicked ? "btn text small" : "btn tonal small"} onClick={onToggle}>
        {isPicked ? t("unpick it") : t("pick it")}
      </button>
    </div>
  );
}

// A modal key layer (keys.ts) while it shows a frame: the page under it hears nothing.
export function FrameLightbox({ src, caption, step, onToggle, isPicked = false, onClose }: FrameLightboxProps): JSX.Element | null {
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

  const scrimPress = useSelfPress(onClose);
  if (src == null) return null;
  return (
    <div class="lightbox" role="dialog" aria-modal="true" aria-label={t("the frame, enlarged")} {...scrimPress}>
      <img src={src} alt="" />
      {onToggle && <LightboxPick isPicked={isPicked} onToggle={onToggle} />}
      <div class="cap">{caption}</div>
    </div>
  );
}
