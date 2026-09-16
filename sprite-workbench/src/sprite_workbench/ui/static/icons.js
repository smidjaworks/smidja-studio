"use strict";

// Nav icons, hand-copied and inlined from Lucide (https://lucide.dev,
// ISC license) rather than vendored as a package -- the same "copy just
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

export function IconLayers({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="m12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.91a1 1 0 0 0 0-1.83Z" />
    <path d="m22 17.65-9.17 4.16a2 2 0 0 1-1.66 0L2 17.65" />
    <path d="m22 12.65-9.17 4.16a2 2 0 0 1-1.66 0L2 12.65" />
  <//>`;
}

export function IconImages({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="M18 22H4a2 2 0 0 1-2-2V6" />
    <path d="m22 13-1.296-1.296a2.41 2.41 0 0 0-3.408 0L11 18" />
    <circle cx="12" cy="8" r="2" />
    <rect width="16" height="16" x="6" y="2" rx="2" />
  <//>`;
}

export function IconLayoutGrid({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <rect width="7" height="7" x="3" y="3" rx="1" />
    <rect width="7" height="7" x="14" y="3" rx="1" />
    <rect width="7" height="7" x="14" y="14" rx="1" />
    <rect width="7" height="7" x="3" y="14" rx="1" />
  <//>`;
}

export function IconPlayCircle({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <circle cx="12" cy="12" r="10" />
    <polygon points="10 8 16 12 10 16 10 8" />
  <//>`;
}

export function IconSun({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <circle cx="12" cy="12" r="4" />
    <path d="M12 2v2" />
    <path d="M12 20v2" />
    <path d="m4.93 4.93 1.41 1.41" />
    <path d="m17.66 17.66 1.41 1.41" />
    <path d="M2 12h2" />
    <path d="M20 12h2" />
    <path d="m6.34 17.66-1.41 1.41" />
    <path d="m19.07 4.93-1.41 1.41" />
  <//>`;
}

export function IconMoon({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z" />
  <//>`;
}

export function IconFolder({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z" />
  <//>`;
}

export function IconFolderPlus({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z" />
    <path d="M12 10v6" />
    <path d="M9 13h6" />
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

export function IconChevronsLeft({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="m11 17-5-5 5-5" />
    <path d="m18 17-5-5 5-5" />
  <//>`;
}

export function IconChevronsRight({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="m6 17 5-5-5-5" />
    <path d="m13 17 5-5-5-5" />
  <//>`;
}

export function IconEraser({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="m7 21-4.3-4.3c-1-1-1-2.5 0-3.4l9.6-9.6c1-1 2.5-1 3.4 0l5.6 5.6c1 1 1 2.5 0 3.4L13 21" />
    <path d="M22 21H7" />
    <path d="m5 11 9 9" />
  <//>`;
}

export function IconChevronDown({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="m6 9 6 6 6-6" />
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
