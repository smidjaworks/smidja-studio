// What a bar acts on (`.ask-on`): the pictures selected, then the one's name or how many. The
// selection bar (bulk_bar.tsx) and the ask bar (ask_bar.tsx) start with it.

import type { JSX } from "preact";
import { t, tn } from "../lib/i18n.js";
import type { EditPicture } from "./edit_modes.js";
import { Thumb } from "./thumb.js";

// The pictures shown before they are only counted.
const SHOWN = 4;

// `bare` leaves the words out, where a count stands beside it already (the selection bar).
export function AskOn({ pictures, bare = false }: { pictures: ReadonlyArray<EditPicture>; bare?: boolean }): JSX.Element {
  const name = pictures.length === 1 ? pictures[0].label || t("this picture") : tn(pictures.length, "{n} picture", "{n} pictures");
  return (
    <span class="ask-on">
      {pictures.slice(0, SHOWN).map((picture) => <Thumb key={picture.key} src={picture.thumb} alt="" lazy={false} />)}
      {!bare && <span class="ask-name" title={name}>{name}</span>}
    </span>
  );
}
