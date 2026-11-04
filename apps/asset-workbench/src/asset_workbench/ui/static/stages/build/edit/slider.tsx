// The build pages' Slider (../slider.js, still on JSDoc-less JS) as edit's typed modules use it:
// the same component, its props said, the ones a row leaves out passed as left out.

import type { JSX } from "preact";
import { Slider as BuildSlider } from "../slider.js";

type SliderProps = {
  label: string;
  title?: string;
  min: number | string;
  max: number | string;
  step?: number | string;
  value: number | string;
  unit?: string;
  layout?: "knob" | "option" | "row";
  onInput: (event: Event) => void;
};

export function Slider({ title, step, ...rest }: SliderProps): JSX.Element {
  return <BuildSlider title={title} step={step} {...rest} />;
}
