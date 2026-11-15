// The layers strip as the build stages use it (edit's canvas 2026-10-25, B2; compose's 5B): the
// shared strip (shared/layers_strip.tsx) with the selected row's opacity at the top of its foot.
// `opacity` ({ value, title, onInput }) is that slider; every other prop is the shared strip's.

import type { JSX } from "preact";
import { t } from "../../lib/i18n.js";
import { LayersStrip as Strip } from "../../shared/layers_strip.js";
import { Slider } from "../../ui/slider.js";
import type { SliderInput } from "../../ui/slider.js";

type StripProps = Parameters<typeof Strip>[0];

type LayersStripProps = Omit<StripProps, "footTop"> & {
  opacity?: { value: number; title?: string; onInput: SliderInput } | null;
};

export function LayersStrip({ opacity = null, ...props }: LayersStripProps): JSX.Element {
  return <Strip {...props}
    footTop={opacity && <Slider layout="row" label={t("opacity")} min="0" max="100" unit="%" value={opacity.value}
      title={opacity.title} onInput={opacity.onInput} />} />;
}
