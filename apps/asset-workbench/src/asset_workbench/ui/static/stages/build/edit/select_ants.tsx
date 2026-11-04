// The selection's edge as marching ants over the frame, and the lasso's loop while it is drawn. The
// path is in frame pixels (select.ts antsPath: whole numbers, M/H/V only) and drawn at the zoom, so a
// dash is the same few screen pixels however close the frame is.

import type { JSX } from "preact";

type SelectionAntsProps = { path: string | undefined; loop: number[][] | null; zoom: number };

export function SelectionAnts({ path, loop, zoom }: SelectionAntsProps): JSX.Element {
  const scaled = path ? path.replace(/\d+/g, (n) => String(Number(n) * zoom)) : "";
  const points = loop ? loop.map((q) => `${q[0] * zoom},${q[1] * zoom}`).join(" ") : "";
  return (
    <svg class="selection-ants" aria-hidden="true">
      {scaled && (
        <>
          <path class="ants-under" d={scaled} />
          <path class="ants-over" d={scaled} />
        </>
      )}
      {loop && (
        <>
          <polyline class="ants-under" points={points} />
          <polyline class="lasso-line" points={points} />
        </>
      )}
    </svg>
  );
}
