// A plane's points, frames and views, and the arithmetic on them that the shared plane
// (plane.ts, plane_drag.ts) and the board (panels/board) both use.

export type Place = { x: number; y: number };
export type Frame = Place & { w: number; h: number };
export type PlaneView = { x: number; y: number; zoom: number };

// Whether `point` lies in `frame`, edges in.
export const inside = (point: Place, frame: Frame): boolean =>
  point.x >= frame.x && point.x <= frame.x + frame.w && point.y >= frame.y && point.y <= frame.y + frame.h;

// Whether two frames overlap.
export const overlaps = (a: Frame, b: Frame): boolean => a.x < b.x + b.w && a.x + a.w > b.x && a.y < b.y + b.h && a.y + a.h > b.y;

// The box with corners at `a` and `b`, whichever way it was drawn.
export const boxBetween = (a: Place, b: Place): Frame =>
  ({ x: Math.min(a.x, b.x), y: Math.min(a.y, b.y), w: Math.abs(b.x - a.x), h: Math.abs(b.y - a.y) });
