// What a page, a section or a slot shows when it has nothing, while it is reading, and when it
// could not read it (UI consistency canvas 2026-10-26, board 3; desktop look canvas 2026-12-04,
// A4). Seven kinds, one look each:
//
//   a page with nothing       EmptyState: the place's icon in a dashed square, a title, the line
//                             saying how things get here, the one action; centred
//   a section with nothing    EmptyState inline: the section's icon at the left of the title and
//                             the line, where the list would start
//   a slot with nothing       EmptySlot: a dashed box at the size its picture will have, the icon
//                             of what goes in, a word
//   needs something first     EmptyState needs: a warn-tinted note (inline) or a warn glyph (a
//                             page), whose action goes to the missing thing; never a red error
//   nothing matches           NoMatch: what hid it, and the way back
//   loading                   Loading: what it reads, under the anvil on a page, beside a small ring
//                             inline or in a slot; shown only after a moment, so a quick read never
//                             flashes
//   could not load            CouldNotLoad: what could not be read, the reason in the person's
//                             words, and try again; tinted danger, in the place's content, never
//                             only a toast

import type { ComponentChildren, ComponentType, CSSProperties, JSX } from "preact";
import { useEffect, useLayoutEffect, useState } from "../vendor/hooks.module.js";
import { coveredReading } from "../lib/boot.js";
import type { Reading } from "../lib/boot.js";
import { errorText, t } from "../lib/i18n.js";
import { classes } from "../lib/format.js";
import { IconAlert, IconImage, IconRing, IconSearch, IconWarn } from "./icons.js";
import type { IconProps, IconSize } from "./icons.js";
import { ProgressBar } from "./progress_bar.js";

// An icon component, or a string drawn as it is.
type EmptyIcon = ComponentType<IconProps> | string | null;

function Glyph({ icon: Icon, size }: { icon: EmptyIcon; size: IconSize }): JSX.Element | null {
  if (!Icon) return null;
  return typeof Icon === "string" ? <>{Icon}</> : <Icon size={size} />;
}

// icon     an icon component (IconLibrary, IconPlus, ...); a string is drawn as it is
// title    the headline ("nothing saved yet"), what is missing, in lower case
// children the line under it: how it gets here
// action   a button (or any node) under the line; it goes to what is missing when `needs`
// needs    it cannot start until something else exists; the icon defaults to a warning
type EmptyStateProps = {
  icon?: EmptyIcon;
  title?: ComponentChildren;
  action?: ComponentChildren;
  inline?: boolean;
  needs?: boolean;
  role?: "note" | "alert";
  className?: string;
  children?: ComponentChildren;
};

export function EmptyState({ icon, title, action, inline = false, needs = false, role, className = "", children }: EmptyStateProps): JSX.Element {
  const Icon = icon || (needs ? IconWarn : null);
  const said = role ?? (needs ? "note" : undefined);
  if (inline) {
    return (
      <div class={classes("empty-inline", needs && "needs", className)} role={said}>
        {Icon && <span class="empty-icon" aria-hidden="true"><Glyph icon={Icon} size="md" /></span>}
        <div class="empty-text">
          {title && <span class="empty-title">{title}</span>}
          {children && <span class="hint">{children}</span>}
          {action}
        </div>
      </div>
    );
  }
  return (
    <div class={classes("empty-state", needs && "needs", className)} role={said}>
      {Icon && <div class="empty-glyph" aria-hidden="true"><Glyph icon={Icon} size={20} /></div>}
      {title && <h2>{title}</h2>}
      {children && <p class="hint">{children}</p>}
      {action}
    </div>
  );
}

// The action of a `needs`: goes to the place that makes what is missing (`href` an address,
// "#/game?tab=pipelines").
export function GoTo({ href, children }: { href: string; children?: ComponentChildren }): JSX.Element {
  return <a class="btn tonal empty-go" href={href}>{children} →</a>;
}

type EmptySlotProps = {
  icon?: ComponentType<IconProps> | null;
  small?: boolean;
  action?: ComponentChildren;
  className?: string;
  style?: string | CSSProperties;
  children?: ComponentChildren;
};

// A box that will hold a picture, a sheet or an animation. `className` gives it the size the
// picture will have, so nothing moves when it arrives; `small` sets the icon beside the word, for
// a box too low to stack them. `action` fills it (assign…), after the word.
export function EmptySlot({ icon: Icon = IconImage, small = false, action = null, className = "", style = undefined, children }: EmptySlotProps): JSX.Element {
  return (
    <div class={classes("empty-slot", small && "small", className)} style={style}>
      {Icon && <Icon size={small ? "sm" : "lg"} />}
      {children && <span class="empty-slot-word">{children}</span>}
      {action}
    </div>
  );
}

type NoMatchProps = {
  title?: ComponentChildren;
  icon?: EmptyIcon;
  inline?: boolean;
  onClear?: (() => void) | null;
  clear?: string;
  className?: string;
  children?: ComponentChildren;
};

// There is something, but a search or filters hide all of it. `title` says what hid it ("nothing
// matches “fox”"), the line how much is hidden, `onClear` the way back (`clear` names it).
export function NoMatch({ title, icon = IconSearch, inline = false, onClear = null, clear = t("clear the search"), className = "", children }: NoMatchProps): JSX.Element {
  const action = onClear && <button type="button" class="btn tonal" onClick={onClear}>{clear}</button>;
  return (
    <EmptyState className={classes("no-match", className)} icon={icon} inline={inline}
      title={title} action={action}>{children}</EmptyState>
  );
}

// Says what it reads ("reading the sheet…"), and how far it is when that is known: `percent` (a bar)
// and `note` (the count). In a place's stead it is the anvil in the middle; while the opening cover
// is over the window (lib/boot.ts) the cover says it instead. `inline` sits where a section's list starts; `slot`
// is a box at its picture's size (`className` sizes it). Drawn after a moment, so a quick read
// never flashes; the anvil and the ring stand still for reduced motion.
const LOADING_DELAY = 250;

type LoadingProps = Reading & { inline?: boolean; slot?: boolean; className?: string; children?: ComponentChildren };

// A place's read, said to the cover for as long as it is on the page.
function useCovered(isPage: boolean, { percent, note }: Reading): void {
  const [reading] = useState(coveredReading);
  useLayoutEffect(() => { if (isPage) reading.read({ percent, note }); }, [percent, note]);
  useLayoutEffect(() => () => { if (isPage) reading.end(); }, []);
}

export function Loading({ inline = false, slot = false, className = "", percent, note, children = t("loading…") }: LoadingProps): JSX.Element {
  const [isShown, setShown] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => setShown(true), LOADING_DELAY);
    return () => clearTimeout(timer);
  }, []);
  const isPage = !inline && !slot;
  useCovered(isPage, { percent, note });
  const kind = slot ? "empty-slot loading-slot" : inline ? "loading-line" : "loading";
  return (
    <div class={classes(kind, className)} role="status">
      {isShown && <>
        {isPage ? <span class="anvil small" aria-hidden="true" /> : <IconRing className="load-ring" spin={true} size="sm" />}
        {isPage ? <LoadingWords percent={percent} note={note}>{children}</LoadingWords> : <span>{children}</span>}
      </>}
    </div>
  );
}

function LoadingWords({ percent, note, children }: Reading & { children: ComponentChildren }): JSX.Element {
  return (
    <div class="loading-words">
      <span>{children}</span>
      {percent != null && <ProgressBar percent={percent} label={t("how far")} />}
      {note && <span class="loading-note">{note}</span>}
    </div>
  );
}

type CouldNotLoadProps = {
  title: ComponentChildren;
  error?: unknown;
  onRetry?: (() => void) | null;
  retry?: string;
  inline?: boolean;
  className?: string;
  children?: ComponentChildren;
};

// A read failed, so the place has nothing to show. `title` says what could not be read ("the
// levels could not be read"), the line why (`errorText(error)`, or children), `onRetry` reads it
// again (`retry` names it). In the place's content, where what it read would be; an `alert`.
export function CouldNotLoad({ title, error, onRetry = null, retry = t("try again"), inline = false, className = "", children }: CouldNotLoadProps): JSX.Element {
  const action = onRetry && <button type="button" class="btn tonal" onClick={onRetry}>{retry}</button>;
  return (
    <EmptyState className={classes("could-not", className)} icon={IconAlert} inline={inline} role="alert"
      title={title} action={action}>{children ?? (error ? errorText(error) : null)}</EmptyState>
  );
}
