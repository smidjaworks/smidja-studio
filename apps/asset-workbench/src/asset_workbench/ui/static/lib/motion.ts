// Whether the person asked for less motion (the system's setting): then nothing plays or flickers
// by itself.
export const isMotionReduced = (): boolean =>
  typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
