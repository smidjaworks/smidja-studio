// The title bar's search (desktop look canvas 2026-12-04, T5): a field-shaped button in the
// bar's middle, *search or run a command* with its key, that opens the ctrl+K palette. It is a
// way in, not a second search: nothing is typed here. `keys` is the palette's key as bound now.

import type { JSX } from "preact";
import { t } from "../lib/i18n.js";
import { IconSearch } from "./icons.js";

type CommandSearchProps = { keys: string; onOpen: () => void };

export function CommandSearch({ keys, onOpen }: CommandSearchProps): JSX.Element {
  const label = t("search or run a command");
  return (
    <button type="button" class="command-search" aria-label={label} aria-haspopup="dialog"
      title={keys ? `${label} (${keys})` : label} onClick={onOpen}>
      <IconSearch size="sm" />
      <span class="command-search-text">{label}</span>
      {keys && <kbd aria-hidden="true">{keys}</kbd>}
    </button>
  );
}
