// One saved prompt as a card, wherever saved prompts are listed (the prompts place, its
// project list, the prompt library drawer): a thumbnail of the newest image kept with it,
// then its text, its tags, a line of what is known of it, and a line of its actions.
//
// `body` takes the text's place (an editor while it is edited). With `onPick` the card is a
// button, one option of a listbox (`selected`) unless `role` is null, its text cut to two lines
// and its actions left out. `children` (its variations, a dialog) follow under the card.

import type { ComponentChildren, JSX } from "preact";
import { Thumb, libraryRef } from "./thumb.js";

// render  the library entry of the image shown (the search's `render`); none draws an empty square
// title   a name over the text (its label), when it has one
// meta    the line under it: when and where it was saved, its versions
type PromptRowProps = {
  render?: string | null;
  title?: ComponentChildren;
  text?: ComponentChildren;
  body?: ComponentChildren;
  tags?: ComponentChildren;
  meta?: ComponentChildren;
  actions?: ComponentChildren;
  onPick?: (() => void) | null;
  selected?: boolean;
  role?: "option" | null;
  className?: string;
  children?: ComponentChildren;
};

type PickRowProps = Pick<PromptRowProps, "title" | "text" | "meta" | "selected" | "role"> & {
  classes: string;
  thumb: JSX.Element;
  onPick: () => void;
};

// The card as one option to pick: its text cut to two lines, no actions.
function PickRow({ classes, thumb, title, text, meta, selected, role, onPick }: PickRowProps): JSX.Element {
  return <button type="button" role={role || undefined} class={classes + (selected ? " on" : "")}
    aria-selected={role === "option" ? selected : undefined} onClick={onPick}>
    {thumb}
    <span class="srow-main">
      {title && <b class="srow-title">{title}</b>}
      <span class="srow-text clamp">{text}</span>
      {meta && <span class="hint mono">{meta}</span>}
    </span>
  </button>;
}

export function PromptRow({ render, title, text, body, tags, meta, actions, onPick, selected = false, role = "option", className = "", children }: PromptRowProps): JSX.Element {
  const classes = "srow " + className;
  const thumb = <Thumb className="srow-thumb" item={render ? libraryRef(render) : null} w={112} fallback="" />;
  if (onPick) {
    return <PickRow classes={classes} thumb={thumb} title={title} text={text} meta={meta} selected={selected} role={role} onPick={onPick} />;
  }
  return <div class={classes}>
    <div class="srow-card">
      {thumb}
      <div class="srow-main">
        {title && <b class="srow-title">{title}</b>}
        {body || <div class="plib-text">{text}</div>}
        {tags}
        {meta && <div class="plib-meta row gap-6">{meta}</div>}
        {actions && <div class="plib-meta srow-actions row gap-6">{actions}</div>}
      </div>
    </div>
    {children}
  </div>;
}
