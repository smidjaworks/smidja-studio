"use strict";

// Character size on the pages: the median height of a set and which frames sit
// off it, with the spellings the chips and badges share. The measuring is the
// server's (size.py); this is the arithmetic the pick page repeats over the
// frames it has picked, and the same words edit and the normalise dialog use.

export const DEFAULT_FLAG = 10; // percent

export function median(values) {
  const sorted = values.filter((v) => v > 0).sort((a, b) => a - b);
  if (!sorted.length) return 0;
  const mid = sorted.length >> 1;
  return sorted.length % 2 ? sorted[mid] : Math.round((sorted[mid - 1] + sorted[mid]) / 2);
}

// A drift as a signed whole percent: "−31%", "+16%".
export function percent(drift) {
  const n = Math.round(drift * 100);
  return (n > 0 ? "+" : n < 0 ? "−" : "") + Math.abs(n) + "%";
}

// The heights against a target (their median by default): the target, and per
// height its drift and whether it is past the flag.
export function surveyOf(heights, flag = DEFAULT_FLAG, target = null) {
  const goal = target || median(heights);
  const frames = heights.map((height) => {
    const drift = goal && height ? (height - goal) / goal : 0;
    return { height, drift, off: !!height && !!goal && Math.abs(height - goal) * 100 > flag * goal };
  });
  const seen = heights.filter((h) => h > 0);
  return {
    target: goal,
    frames,
    min: seen.length ? Math.min(...seen) : 0,
    max: seen.length ? Math.max(...seen) : 0,
    off: frames.flatMap((f, i) => (f.off ? [i] : [])),
  };
}
