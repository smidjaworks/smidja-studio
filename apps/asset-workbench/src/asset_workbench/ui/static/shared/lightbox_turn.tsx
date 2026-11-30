// The viewer's picture with the quick turn on it (lightbox.tsx; turn_strip.tsx): the picture as it
// is until a step is taken or a crop drawn, then as the steps leave it, and the strip over it.
// `compared` is the picture against its source (lightbox_compare.tsx), shown instead of the
// picture until a step is taken; `extra` (the before / after switch) joins the strip.

import type { JSX } from "preact";
import { Media } from "./media.js";
import { TurnPicture, TurnStrip } from "./turn_strip.js";
import { useTurn } from "./use_turn.js";
import type { TurnTarget } from "./use_turn.js";
import type { LightboxItem } from "./lightbox_details.js";

type TurnStageProps = { item: LightboxItem; target: TurnTarget; compared?: Children; extra?: Children };

export function TurnStage({ item, target, compared = null, extra = null }: TurnStageProps): JSX.Element {
  const src = item.fullSrc || item.src;
  const turn = useTurn(src, target);
  const isTurned = (turn.steps.length > 0 || turn.cropping) && !!turn.preview;
  return (
    <>
      {isTurned ? <TurnPicture turn={turn} alt={target.label} /> : compared || <Media item={item} src={src} className="lbx-img" />}
      <TurnStrip turn={turn} target={target} extra={extra} />
    </>
  );
}
