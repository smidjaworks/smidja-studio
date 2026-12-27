// Icons, hand-copied and inlined from Lucide (https://lucide.dev, ISC
// license, its notice in LICENSE-lucide here) rather than vendored as a package -- the same "copy just
// what's used" approach as vendor/. Every icon draws in currentColor, so it
// picks up whatever text color its container already has and needs no
// theme-specific markup of its own.
//
// Mostly data: each icon is one small function naming its shapes, all drawn by `Icon`, so the
// file is long by design and is not split.

import type { ComponentChildren, JSX } from "preact";

// The sizes an icon is drawn at, by name: xs for a chip's ✕ or an arrow in a line of text, sm for
// chevrons and small buttons, md for toolbar and title-bar buttons and a panel's close, lg and xl for
// a player's play or a job's state. A number is still taken, for display art (a rail place, an
// empty state, a pipeline's shape).
export const ICON = { xs: 10, sm: 12, md: 14, lg: 16, xl: 18 } as const;

export type IconSize = keyof typeof ICON | number;

const pixels = (size: IconSize): number => (typeof size === "number" ? size : ICON[size]);

// What every line icon takes. `filled` fills the shape in currentColor (a starred star, a pinned
// pin, a small stop); `stroke` is the line's width; `className` goes on the <svg>.
export type IconProps = {
  size?: IconSize;
  filled?: boolean;
  stroke?: number;
  className?: string;
};

type IconFrameProps = IconProps & { children: ComponentChildren };

function Icon({ size = "xl", filled = false, stroke = 2, className, children }: IconFrameProps): JSX.Element {
  return (
    <svg
      class={className}
      width={pixels(size)}
      height={pixels(size)}
      viewBox="0 0 24 24"
      fill={filled ? "currentColor" : "none"}
      stroke="currentColor"
      stroke-width={stroke}
      stroke-linecap="round"
      stroke-linejoin="round"
      aria-hidden="true"
    >
      {children}
    </svg>
  );
}

export function IconGear(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z" />
      <circle cx="12" cy="12" r="3" />
    </Icon>
  );
}

export function IconPlus(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M5 12h14" />
      <path d="M12 5v14" />
    </Icon>
  );
}

export function IconX(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M18 6 6 18" />
      <path d="m6 6 12 12" />
    </Icon>
  );
}

export function IconPause(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <rect x="14" y="4" width="4" height="16" rx="1" />
      <rect x="6" y="4" width="4" height="16" rx="1" />
    </Icon>
  );
}

export function IconPlay(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <polygon points="6 3 20 12 6 21 6 3" />
    </Icon>
  );
}

// Lucide's skip-back / skip-forward, drawn as one frame's step.
export function IconStepBack(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <polygon points="19 20 9 12 19 4 19 20" />
      <line x1="5" x2="5" y1="19" y2="5" />
    </Icon>
  );
}

export function IconStepForward(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <polygon points="5 4 15 12 5 20 5 4" />
      <line x1="19" x2="19" y1="5" y2="19" />
    </Icon>
  );
}

// `filled`: a solid square, for a small stop button.
export function IconStop(props: IconProps): JSX.Element {
  return <Icon {...props}><rect width="14" height="14" x="5" y="5" rx="2" /></Icon>;
}

export function IconCheck(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M20 6 9 17l-5-5" />
    </Icon>
  );
}

// Lucide "arrow-left": a way back.
export function IconArrowLeft(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="m12 19-7-7 7-7" />
      <path d="M19 12H5" />
    </Icon>
  );
}

export function IconArrowRight(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M5 12h14" />
      <path d="m12 5 7 7-7 7" />
    </Icon>
  );
}

export function IconTrash(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M3 6h18" />
      <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6" />
      <path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
      <line x1="10" y1="11" x2="10" y2="17" />
      <line x1="14" y1="11" x2="14" y2="17" />
    </Icon>
  );
}

export function IconFolder(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z" />
    </Icon>
  );
}

// The rail's two places that make things: generate (renders) and compose (frames into sheets).
export function IconSparkles(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8Z" />
      <path d="M19 16l.7 1.8 1.8.7-1.8.7-.7 1.8-.7-1.8-1.8-.7 1.8-.7Z" />
    </Icon>
  );
}

export function IconLayers(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M12 3l9 5-9 5-9-5Z" />
      <path d="M3 13l9 5 9-5" />
      <path d="M3 17l9 5 9-5" />
    </Icon>
  );
}

export function IconArrowUp(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="m5 12 7-7 7 7" />
      <path d="M12 19V5" />
    </Icon>
  );
}

export function IconArrowDown(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="m19 12-7 7-7-7" />
      <path d="M12 5v14" />
    </Icon>
  );
}

// Lucide "target": aim a prompt at what you want.
export function IconRefine(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <circle cx="12" cy="12" r="10" />
      <circle cx="12" cy="12" r="6" />
      <circle cx="12" cy="12" r="2" />
    </Icon>
  );
}

export function IconMoon(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z" />
    </Icon>
  );
}

export function IconClock(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <circle cx="12" cy="12" r="10" />
      <path d="M12 6v6l4 2" />
    </Icon>
  );
}

export function IconPencil(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M12 20h9" />
      <path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4Z" />
    </Icon>
  );
}

export function IconCopy(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <rect width="14" height="14" x="8" y="8" rx="2" ry="2" />
      <path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2" />
    </Icon>
  );
}

export function IconActivity(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M22 12h-2.48a2 2 0 0 0-1.93 1.46l-2.35 8.36a.25.25 0 0 1-.48 0L9.24 2.18a.25.25 0 0 0-.48 0l-2.35 8.36A2 2 0 0 1 4.49 12H2" />
    </Icon>
  );
}

export function IconAlert(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <circle cx="12" cy="12" r="10" />
      <path d="M12 8v4" />
      <path d="M12 16h.01" />
    </Icon>
  );
}

// How far something has come, as a ring: a track and the part done, drawn in `--ring` (the brand's
// colour where a place sets none); `spin` turns a third of it round while there is no count.
type IconRingProps = {
  percent?: number;
  spin?: boolean;
  size?: IconSize;
  className?: string;
};

export function IconRing({ percent = 0, spin = false, size = "lg", className = "" }: IconRingProps): JSX.Element {
  const radius = 6;
  const round = 2 * Math.PI * radius;
  const done = spin ? round * 0.3 : (round * percent) / 100;
  return (
    <svg class={"icon-ring" + (spin ? " spin" : "") + (className && " " + className)} width={pixels(size)} height={pixels(size)} viewBox="0 0 16 16" aria-hidden="true">
      <circle cx="8" cy="8" r={radius} class="icon-ring-track" />
      <circle cx="8" cy="8" r={radius} class="icon-ring-fill" transform="rotate(-90 8 8)"
        stroke-dasharray={`${done} ${round}`} />
    </svg>
  );
}

// Lucide "loader-circle": three quarters of a ring, turned by its CSS while a job works.
export function IconSpinner(props: IconProps): JSX.Element {
  return <Icon {...props}><path d="M12 3a9 9 0 1 0 9 9" /></Icon>;
}

export function IconInfo(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <circle cx="12" cy="12" r="10" />
      <path d="M12 16v-4" />
      <path d="M12 8h.01" />
    </Icon>
  );
}

export function IconWarn(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3" />
      <path d="M12 9v4" />
      <path d="M12 17h.01" />
    </Icon>
  );
}

// The three pipeline kinds a ComfyUI preset can be, told apart at a glance.
export function IconImage(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <rect width="18" height="18" x="3" y="3" rx="2" ry="2" />
      <circle cx="9" cy="9" r="2" />
      <path d="m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21" />
    </Icon>
  );
}

// Lucide "text" (a few lines): a pipeline that answers in words.
export function IconText(props: IconProps): JSX.Element {
  return <Icon {...props}><path d="M17 6.1H3" /><path d="M21 12.1H3" /><path d="M15.1 18H3" /></Icon>;
}

export function IconFilm(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <rect width="18" height="18" x="3" y="3" rx="2" />
      <path d="M7 3v18" />
      <path d="M3 7.5h4" />
      <path d="M3 12h18" />
      <path d="M3 16.5h4" />
      <path d="M17 3v18" />
      <path d="M17 7.5h4" />
      <path d="M17 16.5h4" />
    </Icon>
  );
}

// Lucide "audio-lines": any sound a pipeline makes (music, speech, effects), not only a song.
export function IconAudio(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M2 10v3" />
      <path d="M6 6v11" />
      <path d="M10 3v18" />
      <path d="M14 8v7" />
      <path d="M18 5v13" />
      <path d="M22 10v3" />
    </Icon>
  );
}

// The ComfyUI brand mark (blue tile, yellow glyph), inlined from the official
// logo. A real two-color logo, so unlike the line icons above it carries its
// own brand fills rather than drawing in currentColor.
export function IconComfy({ size = "xl", className }: { size?: IconSize; className?: string }): JSX.Element {
  return (
    <svg class={className} width={pixels(size)} height={pixels(size)} viewBox="0 0 84 84" fill="none" aria-hidden="true">
      <rect width="84" height="84" rx="16" fill="#172DD7" />
      <path
        d="M28.5899 69.2727C27.3242 69.2727 26.303 68.8023 25.637 67.9128C24.9524 66.9989 24.774 65.723 25.1471 64.4133L26.6455 59.1518C26.765 58.7329 26.6818 58.2821 26.4212 57.9336C26.1606 57.5858 25.7529 57.381 25.3198 57.381H21.0116C19.7453 57.381 18.724 56.9112 18.0583 56.0218C17.3738 55.1072 17.1953 53.8314 17.5687 52.5216L22.7163 34.5286L23.2847 32.5517C24.0487 29.869 26.8349 27.6888 29.4966 27.6888H34.6517C35.2668 27.6888 35.8079 27.2787 35.9773 26.6835L37.6821 20.6987C38.4453 18.0187 41.2316 15.8385 43.8933 15.8385L54.9181 15.8189L62.9891 15.8182C64.2551 15.8182 65.2763 16.288 65.942 17.1774C66.6265 18.0913 66.805 19.3672 66.4319 20.6769L64.124 28.7803C63.3611 31.4595 60.5748 33.6391 57.9131 33.6391L46.8637 33.6601H41.7104C41.0959 33.6601 40.5555 34.0695 40.3851 34.6641L36.0883 49.6722C35.9681 50.0919 36.0513 50.5441 36.3126 50.8925C36.5732 51.2403 36.9809 51.445 37.4136 51.445L44.7152 51.4308H52.7622C54.0282 51.4308 55.0494 51.9006 55.7151 52.7901C56.3996 53.7046 56.5781 54.9805 56.2047 56.2902L53.8969 64.3923C53.1339 67.0722 50.3476 69.2517 47.686 69.2517L36.6369 69.2727H28.5899Z"
        fill="#F0FF41"
      />
    </svg>
  );
}

export function IconChevronDown(props: IconProps): JSX.Element {
  return <Icon {...props}><path d="m6 9 6 6 6-6" /></Icon>;
}

export function IconChevronUp(props: IconProps): JSX.Element {
  return <Icon {...props}><path d="m18 15-6-6-6 6" /></Icon>;
}

// The marks edit places on a frame, each the shape it is drawn as: a pivot (Lucide "crosshair"),
// a hurtbox (Lucide "rectangle-horizontal"), a hitbox (Lucide "square-dashed") and a named point
// (Lucide "diamond", drawn filled).
export function IconCrosshair(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <circle cx="12" cy="12" r="10" /><path d="M22 12h-4" /><path d="M6 12H2" /><path d="M12 6V2" /><path d="M12 22v-4" />
    </Icon>
  );
}

export function IconRect(props: IconProps): JSX.Element {
  return <Icon {...props}><rect width="20" height="12" x="2" y="6" rx="2" /></Icon>;
}

export function IconRectDashed(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M5 3a2 2 0 0 0-2 2" /><path d="M19 3a2 2 0 0 1 2 2" /><path d="M21 19a2 2 0 0 1-2 2" /><path d="M5 21a2 2 0 0 1-2-2" />
      <path d="M9 3h1" /><path d="M9 21h1" /><path d="M14 3h1" /><path d="M14 21h1" />
      <path d="M3 9v1" /><path d="M21 9v1" /><path d="M3 14v1" /><path d="M21 14v1" />
    </Icon>
  );
}

export function IconDiamond(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M2.7 10.3a2.41 2.41 0 0 0 0 3.41l7.59 7.59a2.41 2.41 0 0 0 3.41 0l7.59-7.59a2.41 2.41 0 0 0 0-3.41l-7.59-7.59a2.41 2.41 0 0 0-3.41 0Z" />
    </Icon>
  );
}

export function IconChevronLeft(props: IconProps): JSX.Element {
  return <Icon {...props}><path d="m15 18-6-6 6-6" /></Icon>;
}

export function IconChevronRight(props: IconProps): JSX.Element {
  return <Icon {...props}><path d="m9 18 6-6-6-6" /></Icon>;
}

// Lucide "chevrons-right": more of a strip than it shows (a dock's tabs that do not fit).
export function IconChevronsRight(props: IconProps): JSX.Element {
  return <Icon {...props}><path d="m6 17 5-5-5-5" /><path d="m13 17 5-5-5-5" /></Icon>;
}

// Lucide "chevrons-left-right": a grip dragged sideways (a before / after split).
export function IconChevronsLeftRight(props: IconProps): JSX.Element {
  return <Icon {...props}><path d="m9 7-5 5 5 5" /><path d="m15 7 5 5-5 5" /></Icon>;
}

export function IconMinus(props: IconProps): JSX.Element {
  return <Icon {...props}><path d="M5 12h14" /></Icon>;
}

// The desktop window's maximise and restore (WindowControls): Windows' square, and its two
// squares, drawn thin as its own caption glyphs are.
export function IconWindowMaximise(props: IconProps): JSX.Element {
  return <Icon {...props}><rect width="16" height="16" x="4" y="4" rx="1" /></Icon>;
}

export function IconWindowRestore(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <rect width="13" height="13" x="4" y="7" rx="1" />
      <path d="M8 4h11a1 1 0 0 1 1 1v11" />
    </Icon>
  );
}

// Lucide "maximize-2".
export function IconExpand(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M15 3h6v6" /><path d="m21 3-7 7" /><path d="m3 21 7-7" /><path d="M9 21H3v-6" />
    </Icon>
  );
}

// Lucide "external-link".
export function IconExternal(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M15 3h6v6" /><path d="M10 14 21 3" /><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6" />
    </Icon>
  );
}

// Lucide "download": a newer version to fetch (settings › updates).
export function IconDownload(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M12 15V3" /><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" /><path d="m7 10 5 5 5-5" />
    </Icon>
  );
}

// Lucide "ellipsis".
export function IconMore(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <circle cx="12" cy="12" r="1" /><circle cx="19" cy="12" r="1" /><circle cx="5" cy="12" r="1" />
    </Icon>
  );
}

// Lucide "grip-vertical": a handle to drag a row by.
export function IconGrip(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <circle cx="9" cy="12" r="1" /><circle cx="9" cy="5" r="1" /><circle cx="9" cy="19" r="1" />
      <circle cx="15" cy="12" r="1" /><circle cx="15" cy="5" r="1" /><circle cx="15" cy="19" r="1" />
    </Icon>
  );
}

// Lucide "rotate-cw".
export function IconRefresh(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M21 12a9 9 0 1 1-3-6.7L21 8" /><path d="M21 3v5h-5" />
    </Icon>
  );
}

// Lucide "rotate-cw-square": edit's transform tool.
export function IconRotate(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M12 5H6a2 2 0 0 0-2 2v3" /><path d="m9 8 3-3-3-3" /><path d="M4 14v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-2" />
    </Icon>
  );
}

// Lucide "dice-5".
export function IconDice(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <rect width="18" height="18" x="3" y="3" rx="2" ry="2" />
      <path d="M16 8h.01" /><path d="M8 8h.01" /><path d="M8 16h.01" /><path d="M16 16h.01" /><path d="M12 12h.01" />
    </Icon>
  );
}

// Lucide "star"; `filled` is the starred state.
export function IconStar(props: IconProps): JSX.Element {
  return <Icon {...props}><path d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z" /></Icon>;
}

// Lucide "pin"; `filled` is the pinned state.
export function IconPin(props: IconProps): JSX.Element {
  return <Icon {...props}><path d="M12 17v5" /><path d="M9 10.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24V16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-.76a2 2 0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V7a1 1 0 0 1 1-1 2 2 0 0 0 0-4H8a2 2 0 0 0 0 4 1 1 0 0 1 1 1z" /></Icon>;
}

// Lucide "bookmark".
export function IconBookmark(props: IconProps): JSX.Element {
  return <Icon {...props}><path d="m19 21-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16z" /></Icon>;
}

// A list with ticks: the catalog, what exists and what is still missing.
export function IconChecklist(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="m3 6 1.5 1.5L7 5" /><path d="m3 12 1.5 1.5L7 11" /><path d="M3 18h4" />
      <path d="M10 6h11" /><path d="M10 12h11" /><path d="M10 18h11" />
    </Icon>
  );
}

// A stack of discs: how much room a project takes.
export function IconDisk(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <ellipse cx="12" cy="5" rx="8" ry="3" /><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5" /><path d="M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3" />
    </Icon>
  );
}

export function IconSliders(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6" />
    </Icon>
  );
}

// Lucide "sticky-note": a note on the board.
export function IconChat(props: IconProps): JSX.Element {
  return <Icon {...props}><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2Z" /></Icon>;
}

// A plug: something connected from outside (an agent through MCP).
export function IconPlug(props: IconProps): JSX.Element {
  return <Icon {...props}><path d="M12 22v-5" /><path d="M9 8V2" /><path d="M15 8V2" /><path d="M18 8v5a4 4 0 0 1-4 4h-4a4 4 0 0 1-4-4V8Z" /></Icon>;
}

// Lucide "globe": the web (the board chat's web search).
export function IconGlobe(props: IconProps): JSX.Element {
  return <Icon {...props}><circle cx="12" cy="12" r="10" /><path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20" /><path d="M2 12h20" /></Icon>;
}

export function IconNote(props: IconProps): JSX.Element {
  return <Icon {...props}><path d="M16 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V8Z" /><path d="M15 3v4a2 2 0 0 0 2 2h4" /></Icon>;
}

// Lucide "file-text": a page, the long note.
export function IconPage(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z" /><path d="M14 2v4a2 2 0 0 0 2 2h4" />
      <path d="M10 9H8" /><path d="M16 13H8" /><path d="M16 17H8" />
    </Icon>
  );
}

// Lucide "zoom-in" / "zoom-out": a canvas's zoom, never read as an add.
export function IconZoomIn(props: IconProps): JSX.Element {
  return <Icon {...props}><circle cx="11" cy="11" r="8" /><path d="m21 21-4.3-4.3" /><path d="M11 8v6" /><path d="M8 11h6" /></Icon>;
}

export function IconZoomOut(props: IconProps): JSX.Element {
  return <Icon {...props}><circle cx="11" cy="11" r="8" /><path d="m21 21-4.3-4.3" /><path d="M8 11h6" /></Icon>;
}

// The board: a corkboard with a picture, two lines of a note and a strip pinned to it.
export function IconBoard(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <rect x="3" y="4" width="18" height="16" rx="2" /><rect x="6" y="7" width="6" height="5" rx="0.5" />
      <path d="M14 8h4" /><path d="M14 11h3" /><rect x="11" y="14" width="7" height="3" rx="0.5" />
    </Icon>
  );
}

// Lucide "book-open": the story place.
export function IconStory(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M12 7v14" /><path d="M3 18a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h5a4 4 0 0 1 4 4 4 4 0 0 1 4-4h5a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1h-6a3 3 0 0 0-3 3 3 3 0 0 0-3-3z" />
    </Icon>
  );
}

// Lucide "flag": a flag of the story (what a step needs or gives).
export function IconFlag(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M4 22V4a1 1 0 0 1 .4-.8A6 6 0 0 1 8 2c3 0 5 2 7.333 2q2 0 3.067-.8A1 1 0 0 1 20 4v10a1 1 0 0 1-.4.8A6 6 0 0 1 16 16c-3 0-5-2-8-2a6 6 0 0 0-4 1.528" />
    </Icon>
  );
}

export function IconLevel(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="m3 18 6-8 4 5 3-4 5 7z" /><path d="M3 21h18" /><circle cx="17" cy="6" r="2" />
    </Icon>
  );
}

// A clock turning back: what happened before (the dock's sessions).
export function IconHistory(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" /><path d="M3 3v5h5" /><path d="M12 7v5l4 2" />
    </Icon>
  );
}

// Columns on an axis: how much of something (the dock's usage).
export function IconChart(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M3 3v16a2 2 0 0 0 2 2h16" /><path d="M18 17V9" /><path d="M13 17V5" /><path d="M8 17v-3" />
    </Icon>
  );
}

export function IconTerminal(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="m4 17 6-6-6-6" /><path d="M12 19h8" />
    </Icon>
  );
}

export function IconLibrary(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="m16 6 4 14" /><path d="M12 6v14" /><path d="M8 8v12" /><path d="M4 4v16" />
    </Icon>
  );
}

// Lucide "house": the start of something (the guide's overview).
export function IconHome(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M15 21v-8a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v8" />
      <path d="M3 10a2 2 0 0 1 .709-1.528l7-5.999a2 2 0 0 1 2.582 0l7 5.999A2 2 0 0 1 21 10v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" />
    </Icon>
  );
}

// The edit stage's tools and toolbars.

export function IconHand(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M18 11V6a2 2 0 0 0-2-2a2 2 0 0 0-2 2" />
      <path d="M14 10V4a2 2 0 0 0-2-2a2 2 0 0 0-2 2v2" />
      <path d="M10 10.5V6a2 2 0 0 0-2-2a2 2 0 0 0-2 2v8" />
      <path d="M18 8a2 2 0 1 1 4 0v6a8 8 0 0 1-8 8h-2c-2.8 0-4.5-.86-5.99-2.34l-3.6-3.6a2 2 0 0 1 2.83-2.82L7 15" />
    </Icon>
  );
}

export function IconBrush(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="m9.06 11.9 8.07-8.06a2.85 2.85 0 1 1 4.03 4.03l-8.06 8.08" />
      <path d="M7.07 14.94c-1.66 0-3 1.35-3 3.02 0 1.33-2.5 1.52-2 2.02 1.08 1.1 2.49 2.02 4 2.02 2.2 0 4-1.8 4-4.04a3.01 3.01 0 0 0-3-3.02z" />
    </Icon>
  );
}

export function IconEraser(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="m7 21-4.3-4.3c-1-1-1-2.5 0-3.4l9.6-9.6c1-1 2.5-1 3.4 0l5.6 5.6c1 1 1 2.5 0 3.4L13 21" />
      <path d="M22 21H7" />
      <path d="m5 11 9 9" />
    </Icon>
  );
}

// A sprite's block with pixels loose round it: edit's strays tab.
export function IconStrays(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <rect x="8" y="8" width="8" height="8" rx="1" />
      <path d="M4 4h.01" />
      <path d="M20 6h.01" />
      <path d="M5 19h.01" />
      <path d="M12 21h.01" />
      <path d="M20 18h.01" />
    </Icon>
  );
}

export function IconHighlighter(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="m9 11-6 6v3h9l3-3" />
      <path d="m22 12-4.6 4.6a2 2 0 0 1-2.8 0l-5.2-5.2a2 2 0 0 1 0-2.8L14 4" />
    </Icon>
  );
}

export function IconPalette(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <circle cx="13.5" cy="6.5" r=".5" fill="currentColor" />
      <circle cx="17.5" cy="10.5" r=".5" fill="currentColor" />
      <circle cx="8.5" cy="7.5" r=".5" fill="currentColor" />
      <circle cx="6.5" cy="12.5" r=".5" fill="currentColor" />
      <path d="M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10c.926 0 1.648-.746 1.648-1.688 0-.437-.18-.835-.437-1.125-.29-.289-.438-.652-.438-1.125a1.64 1.64 0 0 1 1.668-1.668h1.996c3.051 0 5.555-2.503 5.555-5.554C21.965 6.012 17.461 2 12 2z" />
    </Icon>
  );
}

export function IconWand(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="m21.64 3.64-1.28-1.28a1.21 1.21 0 0 0-1.72 0L2.36 18.64a1.21 1.21 0 0 0 0 1.72l1.28 1.28a1.2 1.2 0 0 0 1.72 0L21.64 5.36a1.2 1.2 0 0 0 0-1.72" />
      <path d="m14 7 3 3" />
      <path d="M5 6v4" />
      <path d="M19 14v4" />
      <path d="M10 2v2" />
      <path d="M7 8H3" />
      <path d="M21 16h-4" />
      <path d="M11 3H9" />
    </Icon>
  );
}

// A loop of rope with its tail, for the lasso.
export function IconLasso(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M7 22a5 5 0 0 1-2-4" />
      <path d="M3.3 14A6.8 6.8 0 0 1 2 10c0-4.4 4.5-8 10-8s10 3.6 10 8-4.5 8-10 8a12 12 0 0 1-5-1" />
      <path d="M5 18a2 2 0 1 0 0-4 2 2 0 0 0 0 4z" />
    </Icon>
  );
}

export function IconPipette(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="m2 22 1-1h3l9-9" />
      <path d="M3 21v-3l9-9" />
      <path d="m15 6 3.4-3.4a2.1 2.1 0 1 1 3 3L18 9l.4.4a2.1 2.1 0 1 1-3 3l-3.8-3.8a2.1 2.1 0 1 1 3-3l.4.4Z" />
    </Icon>
  );
}

export function IconUndo(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M3 7v6h6" />
      <path d="M21 17a9 9 0 0 0-9-9 9 9 0 0 0-6 2.3L3 13" />
    </Icon>
  );
}

export function IconRedo(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M21 7v6h-6" />
      <path d="M3 17a9 9 0 0 1 9-9 9 9 0 0 1 6 2.3l3 2.7" />
    </Icon>
  );
}

export function IconContrast(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <circle cx="12" cy="12" r="10" />
      <path d="M12 18a6 6 0 0 0 0-12v12z" />
    </Icon>
  );
}

export function IconGrid(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <rect width="7" height="7" x="3" y="3" rx="1" />
      <rect width="7" height="7" x="14" y="3" rx="1" />
      <rect width="7" height="7" x="14" y="14" rx="1" />
      <rect width="7" height="7" x="3" y="14" rx="1" />
    </Icon>
  );
}

export function IconAnchor(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <circle cx="12" cy="12" r="3" />
      <path d="M12 2v5M12 17v5M2 12h5M17 12h5" />
    </Icon>
  );
}

// Lucide "repeat": loop.
export function IconRepeat(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="m17 2 4 4-4 4" /><path d="M3 11v-1a4 4 0 0 1 4-4h14" />
      <path d="m7 22-4-4 4-4" /><path d="M21 13v1a4 4 0 0 1-4 4H3" />
    </Icon>
  );
}

// Lucide "mic": a voice, and a line to record.
export function IconMic(props: IconProps): JSX.Element {
  return <Icon {...props}><path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z" /><path d="M19 10v2a7 7 0 0 1-14 0v-2" /><path d="M12 19v3" /></Icon>;
}

// Lucide "volume-2" and "volume-x".
export function IconVolume(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M11 5 6 9H2v6h4l5 4z" /><path d="M15.5 8.5a5 5 0 0 1 0 7" /><path d="M19 5a10 10 0 0 1 0 14" />
    </Icon>
  );
}

export function IconMute(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M11 5 6 9H2v6h4l5 4z" /><path d="m22 9-6 6" /><path d="m16 9 6 6" />
    </Icon>
  );
}

// Lucide "maximize": fullscreen.
export function IconFullscreen(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M8 3H5a2 2 0 0 0-2 2v3" /><path d="M21 8V5a2 2 0 0 0-2-2h-3" />
      <path d="M3 16v3a2 2 0 0 0 2 2h3" /><path d="M16 21h3a2 2 0 0 0 2-2v-3" />
    </Icon>
  );
}

// Lucide "chevron-first" / "chevron-last": to the first or last frame.
export function IconFirst(props: IconProps): JSX.Element {
  return <Icon {...props}><path d="m17 18-6-6 6-6" /><path d="M7 6v12" /></Icon>;
}

export function IconLast(props: IconProps): JSX.Element {
  return <Icon {...props}><path d="m7 18 6-6-6-6" /><path d="M17 6v12" /></Icon>;
}

export function IconSearch(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <circle cx="11" cy="11" r="7" />
      <path d="m21 21-4.3-4.3" />
    </Icon>
  );
}

export function IconEye(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M2.06 12.35a1 1 0 0 1 0-.7 10.75 10.75 0 0 1 19.88 0 1 1 0 0 1 0 .7 10.75 10.75 0 0 1-19.88 0" />
      <circle cx="12" cy="12" r="3" />
    </Icon>
  );
}

export function IconEyeOff(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M10.73 5.08A10.43 10.43 0 0 1 12 5c7 0 10 7 10 7a13.16 13.16 0 0 1-1.67 2.68" />
      <path d="M6.61 6.61A13.53 13.53 0 0 0 2 12s3 7 10 7a9.74 9.74 0 0 0 5.39-1.61" />
      <path d="M14.12 14.12a3 3 0 1 1-4.24-4.24" />
      <path d="m2 2 20 20" />
    </Icon>
  );
}

export function IconLock(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <rect width="18" height="11" x="3" y="11" rx="2" ry="2" />
      <path d="M7 11V7a5 5 0 0 1 10 0v4" />
    </Icon>
  );
}

// The lock open: the layers strip's lock on a layer that may be moved.
export function IconUnlock(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <rect width="18" height="11" x="3" y="11" rx="2" ry="2" />
      <path d="M7 11V7a5 5 0 0 1 9.9-1" />
    </Icon>
  );
}

export function IconKeyboard(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <rect width="20" height="16" x="2" y="4" rx="2" />
      <path d="M6 8h.01M10 8h.01M14 8h.01M18 8h.01M8 12h.01M12 12h.01M16 12h.01M7 16h10" />
    </Icon>
  );
}

// Lucide's text marks, for a page's format row: bold, italic, heading, list, to-do, quote, link.
export function IconBold(props: IconProps): JSX.Element {
  return <Icon {...props}><path d="M6 12h9a4 4 0 0 1 0 8H7a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1h7a4 4 0 0 1 0 8" /></Icon>;
}

export function IconItalic(props: IconProps): JSX.Element {
  return <Icon {...props}><path d="M19 4h-9" /><path d="M14 20H5" /><path d="M15 4 9 20" /></Icon>;
}

export function IconHeading(props: IconProps): JSX.Element {
  return <Icon {...props}><path d="M6 12h12" /><path d="M6 20V4" /><path d="M18 20V4" /></Icon>;
}

export function IconList(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M3 12h.01" /><path d="M3 18h.01" /><path d="M3 6h.01" /><path d="M8 12h13" /><path d="M8 18h13" /><path d="M8 6h13" />
    </Icon>
  );
}

export function IconTodo(props: IconProps): JSX.Element {
  return <Icon {...props}><rect width="18" height="18" x="3" y="3" rx="2" /><path d="m9 12 2 2 4-4" /></Icon>;
}

export function IconQuote(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M16 3a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2 1 1 0 0 1 1 1v1a2 2 0 0 1-2 2 1 1 0 0 0-1 1v2a1 1 0 0 0 1 1 6 6 0 0 0 6-6V5a2 2 0 0 0-2-2z" />
      <path d="M5 3a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2 1 1 0 0 1 1 1v1a2 2 0 0 1-2 2 1 1 0 0 0-1 1v2a1 1 0 0 0 1 1 6 6 0 0 0 6-6V5a2 2 0 0 0-2-2z" />
    </Icon>
  );
}

export function IconLink(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71" />
      <path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71" />
    </Icon>
  );
}

// Lucide "circle-help": what a field takes.
export function IconHelp(props: IconProps): JSX.Element {
  return <Icon {...props}><circle cx="12" cy="12" r="10" /><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3" /><path d="M12 17h.01" /></Icon>;
}

// Lucide "columns-2": two panes side by side.
export function IconColumns(props: IconProps): JSX.Element {
  return <Icon {...props}><rect width="18" height="18" x="3" y="3" rx="2" /><path d="M12 3v18" /></Icon>;
}

// Lucide "user": a character.
export function IconUser(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <circle cx="12" cy="8" r="4" /><path d="M4 21a8 8 0 0 1 16 0" />
    </Icon>
  );
}

// Lucide "box": an asset.
export function IconBox(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z" />
      <path d="m3.3 7 8.7 5 8.7-5" /><path d="M12 22V12" />
    </Icon>
  );
}

// Lucide "compass": change view, the same subject seen from another side (shared/rotate_dialog.js).
export function IconCompass(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <circle cx="12" cy="12" r="10" />
      <path d="m16.24 7.76-1.804 5.411a2 2 0 0 1-1.265 1.265L7.76 16.24l1.804-5.411a2 2 0 0 1 1.265-1.265z" />
    </Icon>
  );
}

// Lucide "rotate-ccw": a picture turned a quarter left (the quick turn strip, the edit page's turn row).
export function IconTurnLeft(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" /><path d="M3 3v5h5" />
    </Icon>
  );
}

// Lucide "rotate-cw" with the turn row's own name: a picture turned a quarter right.
export function IconTurnRight(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M21 12a9 9 0 1 1-9-9c2.52 0 4.93 1 6.74 2.74L21 8" /><path d="M21 3v5h-5" />
    </Icon>
  );
}

// Lucide "flip-horizontal-2": a picture flipped left to right.
export function IconFlipAcross(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="m3 7 5 5-5 5V7" /><path d="m21 7-5 5 5 5V7" /><path d="M12 20v2" /><path d="M12 14v2" /><path d="M12 8v2" /><path d="M12 2v2" />
    </Icon>
  );
}

// Lucide "flip-vertical-2": a picture flipped upside down.
export function IconFlipDown(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="m17 3-5 5-5-5h10" /><path d="m17 21-5-5-5 5h10" /><path d="M4 12H2" /><path d="M10 12H8" /><path d="M16 12h-2" /><path d="M22 12h-2" />
    </Icon>
  );
}

// Lucide "ruler": match size, a picture's character brought to another's height.
export function IconRuler(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M21.3 15.3a2.4 2.4 0 0 1 0 3.4l-2.6 2.6a2.4 2.4 0 0 1-3.4 0L2.7 8.7a2.41 2.41 0 0 1 0-3.4l2.6-2.6a2.41 2.41 0 0 1 3.4 0Z" />
      <path d="m14.5 12.5 2-2" /><path d="m11.5 9.5 2-2" /><path d="m8.5 6.5 2-2" /><path d="m17.5 15.5 2-2" />
    </Icon>
  );
}

// Lucide "book-open": the guide, as a place of the rail (named in lib/nav.json, imported nowhere).
export function IconBookOpen(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M12 7v14" />
      <path d="M3 18a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h5a4 4 0 0 1 4 4 4 4 0 0 1 4-4h5a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1h-6a3 3 0 0 0-3 3 3 3 0 0 0-3-3z" />
    </Icon>
  );
}

// Lucide "frame": edit's canvas size tool.
export function IconCanvas(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M22 6H2" /><path d="M22 18H2" /><path d="M6 2v20" /><path d="M18 2v20" />
    </Icon>
  );
}

// Lucide "crop": a picture cut to a box.
export function IconCrop(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M6 2v14a2 2 0 0 0 2 2h14" /><path d="M18 22V8a2 2 0 0 0-2-2H2" />
    </Icon>
  );
}

// A feature that is experimental: it works, but may still change or go (lucide flask-conical).
export function IconFlask(props: IconProps): JSX.Element {
  return (
    <Icon {...props}>
      <path d="M14 2v6a2 2 0 0 0 .245.96l5.51 10.08A2 2 0 0 1 18 22H6a2 2 0 0 1-1.755-2.96l5.51-10.08A2 2 0 0 0 10 8V2" />
      <path d="M6.453 15h11.094" />
      <path d="M8.5 2h7" />
    </Icon>
  );
}
