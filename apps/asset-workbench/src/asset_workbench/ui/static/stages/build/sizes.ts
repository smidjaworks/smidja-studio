// Character size on the pages: the median height of a set and which frames sit
// off it, with the spellings the chips and badges share. The measuring is the
// server's (size.py); this is the arithmetic the pick page repeats over the
// frames it has picked, and the same words edit and the normalise dialog use.

export const DEFAULT_FLAG = 10; // percent

// A frame's height against the target: how far it drifts, and whether past the flag.
type SurveyFrame = { height: number; drift: number; off: boolean };
export type Survey = { target: number; frames: SurveyFrame[]; min: number; max: number; off: number[] };

export function median(values: number[]): number {
  const sorted = values.filter((value) => value > 0).sort((a, b) => a - b);
  if (!sorted.length) return 0;
  const mid = sorted.length >> 1;
  if (sorted.length % 2) return sorted[mid];
  // A half goes to the even number, as frame-sizer's median_height rounds it.
  const between = (sorted[mid - 1] + sorted[mid]) / 2;
  return Number.isInteger(between) ? between : 2 * Math.round(between / 2);
}

// A drift as a signed whole percent: "−31%", "+16%".
export function percent(drift: number): string {
  const whole = Math.round(drift * 100);
  return (whole > 0 ? "+" : whole < 0 ? "−" : "") + Math.abs(whole) + "%";
}

// The heights against a target (their median by default): the target, and per
// height its drift and whether it is past the flag.
export function surveyOf(heights: number[], flag: number = DEFAULT_FLAG, target: number | null = null): Survey {
  const goal = target || median(heights);
  const frames = heights.map((height) => {
    const drift = goal && height ? (height - goal) / goal : 0;
    return { height, drift, off: !!height && !!goal && Math.abs(height - goal) * 100 > flag * goal };
  });
  const seen = heights.filter((height) => height > 0);
  return {
    target: goal,
    frames,
    min: seen.length ? Math.min(...seen) : 0,
    max: seen.length ? Math.max(...seen) : 0,
    off: frames.flatMap((frame, i) => (frame.off ? [i] : [])),
  };
}
