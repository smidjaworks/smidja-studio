// The file list row: one file from the person's disk in a list (import canvas 2026-11-15, 1B): a
// small picture of it (or a file glyph when it has none), its name, a mono line of facts under
// the name, and at the end what the caller says of it (`children`: a hint, a badge). `off` dims
// the name of a file that is not taken. Rows stand in a `.file-rows` list, a line between them.

import type { ComponentChildren, JSX } from "preact";
import { IconPage } from "./icons.js";

// name     the file's name
// facts    a mono line under it ("256×256 · 18 KB")
// picture  a URL to draw it by; none, the file glyph
// off      not taken: the name is dimmed
// onPicture hears the picture once it is drawn (its natural size is the file's)
type FileRowProps = {
  name: string;
  facts?: ComponentChildren;
  picture?: string | null;
  off?: boolean;
  onPicture?: (image: HTMLImageElement) => void;
  children?: ComponentChildren;
};

export function FileRow({ name, facts = null, picture = null, off = false, onPicture, children }: FileRowProps): JSX.Element {
  return (
    <li class={"file-row" + (off ? " off" : "")}>
      <span class="file-row-thumb" aria-hidden="true">
        {picture ? <img src={picture} alt="" onLoad={(event) => onPicture?.(event.currentTarget)} /> : <IconPage size="xl" />}
      </span>
      <span class="file-row-words">
        <b>{name}</b>
        {facts && <span class="hint mono">{facts}</span>}
      </span>
      {children}
    </li>
  );
}

// The list the rows stand in; `label` names it.
export function FileRows({ label, children }: { label: string; children?: ComponentChildren }): JSX.Element {
  return <ul class="file-rows" aria-label={label}>{children}</ul>;
}
