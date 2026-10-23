"use strict";

// Icons, hand-copied and inlined from Lucide (https://lucide.dev, ISC
// license) rather than vendored as a package -- the same "copy just
// what's used" approach as vendor/. Every icon draws in currentColor, so it
// picks up whatever text color its container already has and needs no
// theme-specific markup of its own.

import { html } from "./html.js";

function Icon({ size = 18, children }) {
  return html`<svg
    width=${size}
    height=${size}
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    stroke-width="2"
    stroke-linecap="round"
    stroke-linejoin="round"
    aria-hidden="true"
  >${children}</svg>`;
}

export function IconHand({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="M18 11V6a2 2 0 0 0-2-2a2 2 0 0 0-2 2" />
    <path d="M14 10V4a2 2 0 0 0-2-2a2 2 0 0 0-2 2v2" />
    <path d="M10 10.5V6a2 2 0 0 0-2-2a2 2 0 0 0-2 2v8" />
    <path d="M18 8a2 2 0 1 1 4 0v6a8 8 0 0 1-8 8h-2c-2.8 0-4.5-.86-5.99-2.34l-3.6-3.6a2 2 0 0 1 2.83-2.82L7 15" />
  <//>`;
}

export function IconBrush({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="m9.06 11.9 8.07-8.06a2.85 2.85 0 1 1 4.03 4.03l-8.06 8.08" />
    <path d="M7.07 14.94c-1.66 0-3 1.35-3 3.02 0 1.33-2.5 1.52-2 2.02 1.08 1.1 2.49 2.02 4 2.02 2.2 0 4-1.8 4-4.04a3.01 3.01 0 0 0-3-3.02z" />
  <//>`;
}

export function IconEraser({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="m7 21-4.3-4.3c-1-1-1-2.5 0-3.4l9.6-9.6c1-1 2.5-1 3.4 0l5.6 5.6c1 1 1 2.5 0 3.4L13 21" />
    <path d="M22 21H7" />
    <path d="m5 11 9 9" />
  <//>`;
}

export function IconPalette({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <circle cx="13.5" cy="6.5" r=".5" fill="currentColor" />
    <circle cx="17.5" cy="10.5" r=".5" fill="currentColor" />
    <circle cx="8.5" cy="7.5" r=".5" fill="currentColor" />
    <circle cx="6.5" cy="12.5" r=".5" fill="currentColor" />
    <path d="M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10c.926 0 1.648-.746 1.648-1.688 0-.437-.18-.835-.437-1.125-.29-.289-.438-.652-.438-1.125a1.64 1.64 0 0 1 1.668-1.668h1.996c3.051 0 5.555-2.503 5.555-5.554C21.965 6.012 17.461 2 12 2z" />
  <//>`;
}

export function IconWand({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="m21.64 3.64-1.28-1.28a1.21 1.21 0 0 0-1.72 0L2.36 18.64a1.21 1.21 0 0 0 0 1.72l1.28 1.28a1.2 1.2 0 0 0 1.72 0L21.64 5.36a1.2 1.2 0 0 0 0-1.72" />
    <path d="m14 7 3 3" />
    <path d="M5 6v4" />
    <path d="M19 14v4" />
    <path d="M10 2v2" />
    <path d="M7 8H3" />
    <path d="M21 16h-4" />
    <path d="M11 3H9" />
  <//>`;
}

// A pencil: the one-pixel tool.
export function IconPencil({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="M17 3a2.85 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z" />
    <path d="m15 5 4 4" />
  <//>`;
}

// A pipette: takes the colour of a pixel.
export function IconPipette({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="m2 22 1-1h3l9-9" />
    <path d="M3 21v-3l9-9" />
    <path d="m15 6 3.4-3.4a2.1 2.1 0 1 1 3 3L18 9l.4.4a2.1 2.1 0 1 1-3 3l-3.8-3.8a2.1 2.1 0 1 1 3-3l.4.4Z" />
  <//>`;
}

export function IconUndo({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="M3 7v6h6" />
    <path d="M21 17a9 9 0 0 0-9-9 9 9 0 0 0-6 2.3L3 13" />
  <//>`;
}

export function IconRedo({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="M21 7v6h-6" />
    <path d="M3 17a9 9 0 0 1 9-9 9 9 0 0 1 6 2.3l3 2.7" />
  <//>`;
}

// Edit's "preview mask": half the circle filled, the frame and its mask.
export function IconContrast({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <circle cx="12" cy="12" r="10" />
    <path d="M12 18a6 6 0 0 0 0-12v12z" />
  <//>`;
}

// Edit's "compare methods": the frame keyed several ways, side by side.
export function IconGrid({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <rect width="7" height="7" x="3" y="3" rx="1" />
    <rect width="7" height="7" x="14" y="3" rx="1" />
    <rect width="7" height="7" x="14" y="14" rx="1" />
    <rect width="7" height="7" x="3" y="14" rx="1" />
  <//>`;
}

// A crosshair: the anchors tool (a pivot, boxes and points on a frame).
export function IconAnchor({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <circle cx="12" cy="12" r="3" />
    <path d="M12 2v5M12 17v5M2 12h5M17 12h5" />
  <//>`;
}

export function IconAlert({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <circle cx="12" cy="12" r="10" />
    <path d="M12 8v4" />
    <path d="M12 16h.01" />
  <//>`;
}

export function IconInfo({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <circle cx="12" cy="12" r="10" />
    <path d="M12 16v-4" />
    <path d="M12 8h.01" />
  <//>`;
}

// A triangle with a bang: a notice that something is off (the pick page's size advisory).
export function IconWarn({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="m10.3 3.9-8.5 14.1A2 2 0 0 0 3.5 21h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z" />
    <path d="M12 9v4" />
    <path d="M12 17h.01" />
  <//>`;
}

export function IconCheck({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="M20 6 9 17l-5-5" />
  <//>`;
}

export function IconChevronDown({ size = 18 }) {
  return html`<${Icon} size=${size}><path d="m6 9 6 6 6-6" /><//>`;
}

export function IconMinus({ size = 18 }) {
  return html`<${Icon} size=${size}><path d="M5 12h14" /><//>`;
}

export function IconPlus({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="M5 12h14" />
    <path d="M12 5v14" />
  <//>`;
}

export function IconX({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="M18 6 6 18" />
    <path d="m6 6 12 12" />
  <//>`;
}
