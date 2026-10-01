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

export function IconGear({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z" />
    <circle cx="12" cy="12" r="3" />
  <//>`;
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

export function IconCheck({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="M20 6 9 17l-5-5" />
  <//>`;
}

export function IconArrowRight({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="M5 12h14" />
    <path d="m12 5 7 7-7 7" />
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

export function IconClock({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <circle cx="12" cy="12" r="10" />
    <path d="M12 6v6l4 2" />
  <//>`;
}

export function IconPencil({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="M12 20h9" />
    <path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4Z" />
  <//>`;
}

// The three pipeline kinds a ComfyUI preset can be, told apart at a glance.
export function IconImage({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <rect width="18" height="18" x="3" y="3" rx="2" ry="2" />
    <circle cx="9" cy="9" r="2" />
    <path d="m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21" />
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

export function IconMusic({ size = 18 }) {
  return html`<${Icon} size=${size}>
    <path d="M9 18V5l12-2v13" />
    <circle cx="6" cy="18" r="3" />
    <circle cx="18" cy="16" r="3" />
  <//>`;
}
