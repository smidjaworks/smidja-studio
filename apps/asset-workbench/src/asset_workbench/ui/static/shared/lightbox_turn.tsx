// The viewer's picture with the quick turn on it (lightbox.tsx; turn_strip.tsx): the picture as it
// is until a step is taken or a crop drawn, then as the steps leave it, and the strip over it.

import type { JSX } from "preact";
import { Media } from "./media.js";
import { TurnPicture, TurnStrip } from "./turn_strip.js";
import { useTurn } from "./use_turn.js";
import type { TurnTarget } from "./use_turn.js";
import type { LightboxItem } from "./lightbox_details.js";

export function TurnStage({ item, target }: { item: LightboxItem; target: TurnTarget }): JSX.Element {
  const src = item.fullSrc || item.src;
  const turn = useTurn(src, target);
  const isTurned = (turn.steps.length > 0 || turn.cropping) && !!turn.preview;
  return (
    <>
      {isTurned ? <TurnPicture turn={turn} alt={target.label} /> : <Media item={item} src={src} className="lbx-img" />}
      <TurnStrip turn={turn} target={target} />
    </>
  );
}
