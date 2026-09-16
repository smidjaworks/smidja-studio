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

export function IconFolder({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z" />
  <//>`;
}

export function IconArrowUp({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="m5 12 7-7 7 7" />
    <path d="M12 19V5" />
  <//>`;
}

export function IconX({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="M18 6 6 18" />
    <path d="m6 6 12 12" />
  <//>`;
}

export function IconPlus({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="M5 12h14" />
    <path d="M12 5v14" />
  <//>`;
}

export function IconLibrary({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="m16 6 4 14" />
    <path d="M12 6v14" />
    <path d="M8 8v12" />
    <path d="M4 4v16" />
  <//>`;
}

export function IconSearch({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <circle cx="11" cy="11" r="8" />
    <path d="m21 21-4.3-4.3" />
  <//>`;
}

export function IconArrowUpDown({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="m21 16-4 4-4-4" />
    <path d="M17 20V4" />
    <path d="m3 8 4-4 4 4" />
    <path d="M7 4v16" />
  <//>`;
}

export function IconExternalLink({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="M15 3h6v6" />
    <path d="M10 14 21 3" />
    <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6" />
  <//>`;
}

export function IconTrash({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="M3 6h18" />
    <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6" />
    <path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
    <line x1="10" y1="11" x2="10" y2="17" />
    <line x1="14" y1="11" x2="14" y2="17" />
  <//>`;
}

export function IconFilm({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <rect width="18" height="18" x="3" y="3" rx="2" />
    <path d="M7 3v18" />
    <path d="M3 7.5h4" />
    <path d="M3 12h18" />
    <path d="M3 16.5h4" />
    <path d="M17 3v18" />
    <path d="M17 7.5h4" />
    <path d="M17 16.5h4" />
  <//>`;
}
