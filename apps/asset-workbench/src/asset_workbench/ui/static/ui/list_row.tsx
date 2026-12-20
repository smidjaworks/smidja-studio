// A row in a list of things (recipes empty-state canvas 2026-11-09, C): an icon, a name with its
// kind after it, a line under it, what it holds at the right, and what it does at the end. The
// game's sources, the recipes place's start page and its all runs list their things this way.
// `lead` stands in the icon's place when the row draws its own (a run's progress ring).
//
// `onOpen` makes the whole row one button that opens its thing, with "open →" at its end;
// without it the row is a plain item and `children` are its own buttons (remove…). `mono` sets
// the line in mono (a path). `onDragStart` makes a plain row draggable (the relations map's cast,
// dragged onto the map); `className` adds to its classes (the button's, when it opens). `ListRows` is the list that holds them.

import type { ComponentChildren, ComponentType, JSX } from "preact";
import type { IconProps } from "./icons.js";
import { t } from "../lib/i18n.js";

type ListRowProps = {
  icon?: ComponentType<IconProps> | null;
  lead?: ComponentChildren;
  name: ComponentChildren;
  kind?: ComponentChildren;
  line?: string;
  mono?: boolean;
  what?: ComponentChildren;
  onOpen?: (() => void) | null;
  openLabel?: string;
  title?: string;
  className?: string;
  onDragStart?: (event: DragEvent) => void;
  children?: ComponentChildren;
};

export function ListRow({ icon: Icon, lead, name, kind, line, mono = false, what, onOpen, openLabel, title, className = "", onDragStart, children }: ListRowProps): JSX.Element {
  const body = (
    <>
      {Icon && <Icon size="xl" />}
      {lead}
      <span class="list-row-name">
        <span>{name}{kind && <> <span class="list-row-kind">{kind}</span></>}</span>
        {line && <span class={"list-row-line" + (mono ? " mono" : "")} title={line}>{line}</span>}
      </span>
      {what && <span class="list-row-what">{what}</span>}
    </>
  );
  if (onOpen) {
    return (
      <li>
        <button type="button" class={"list-row opens" + (className ? " " + className : "")} title={title} onClick={onOpen}>
          {body}<span class="list-row-open">{openLabel ?? t("open →")}</span>
        </button>
      </li>
    );
  }
  return <li class={"list-row" + (className ? " " + className : "")} title={title} draggable={onDragStart ? true : undefined} onDragStart={onDragStart}>{body}{children}</li>;
}

export function ListRows({ label, className = "", children }: { label?: string; className?: string; children?: ComponentChildren }): JSX.Element {
  return <ul class={"list-rows" + (className ? " " + className : "")} aria-label={label}>{children}</ul>;
}
