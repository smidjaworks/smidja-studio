// The title bar's search (desktop look canvas 2026-12-04, T5): a field-shaped button in the
// bar's middle, *search or run a command* with its key, that opens the ctrl+K palette. It is a
// way in, not a second search: nothing is typed here. `keys` is the palette's key as bound now.
// `where`, in a game's window, is where it stands ("render › tab 1", TODO canvas 2026-12-19,
// ok-b2), said in place of the placeholder: the bar's middle reads as a title.

import type { JSX } from "preact";
import { Fragment } from "../vendor/preact.module.js";
import { t } from "../lib/i18n.js";
import { IconChevronRight, IconSearch } from "./icons.js";

type CommandSearchProps = { keys: string; onOpen: () => void; where?: ReadonlyArray<string> };

export function CommandSearch({ keys, onOpen, where = [] }: CommandSearchProps): JSX.Element {
  const label = t("search or run a command");
  return (
    <button type="button" class="command-search" aria-label={label} aria-haspopup="dialog"
      title={keys ? `${label} (${keys})` : label} onClick={onOpen}>
      <IconSearch size="sm" />
      <span class="command-search-text">{where.length ? where.map((part, at) =>
        <Fragment key={at}>{at > 0 && <IconChevronRight size="sm" className="crumb-sep" />}{part}</Fragment>) : label}</span>
      {keys && <kbd aria-hidden="true">{keys}</kbd>}
    </button>
  );
}
