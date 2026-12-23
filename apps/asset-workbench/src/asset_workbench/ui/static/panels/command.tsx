// The ctrl+K palette (feature ideas canvas 2026-10-23, 13A): one box that goes anywhere and does
// anything. Typed words are asked of the server (/search.json: projects, catalog characters and
// assets, frame sets of every project, the library, saved prompts; read through lib/commands.js's
// searchHits, which leaves out the hits of a feature turned off) and of what the page offers
// right now (lib/commands.js: the shell's places and settings, a build step's "this set" menu).
// ↑↓ move, ↵ opens, Tab shows what can be done on the highlighted hit, a leading ">" lists only
// what can be done. What was opened from here is remembered (`command.recent`) and comes first.
// A command to an experimental place ends its row in the mini badge (experimental tag canvas
// 2026-11-04, 3A), read off the command as its label is.
// A file's path instead of words (Godot's *Copy Path*) lists what made that file.
// What the list holds is worked out in command_model.ts.

import type { JSX } from "preact";
import { useEffect, useMemo, useRef, useState } from "../vendor/hooks.module.js";
import { commandsNow, isFilePath, madeByHits, searchHits } from "../lib/commands.js";
import { useAnswer } from "../lib/hooks.js";
import type { OfferedCommand } from "../lib/commands.js";
import { Dialog } from "../ui/dialog.js";
import { TextField } from "../ui/fields.js";
import { ExperimentalMark } from "../ui/experimental_mark.js";
import { t } from "../lib/i18n.js";
import { commandKey, hitKey, paletteRows, recentNow, remember, sectionsOf } from "./command_model.js";
import type { Hit, PaletteRow, PaletteSection } from "./command_model.js";

// A pause in typing before the server is asked.
const DELAY = 120;
// What the palette searches, said under the list.
const SCOPE = "projects, catalog, sets, assets, prompts, actions, settings";

// No hits: one array, so the list's cursor is not reset by a new empty one each render.
const NO_HITS: Hit[] = [];

// The server's hits for the words, asked a pause after typing stops (none for ">" or nothing, at
// once); a search that fails shows no hits, and what the page offers still lists.
function useSearchHits(needle: string, isActionsOnly: boolean): Hit[] {
  const isAsked = !isActionsOnly && !!needle;
  const [hits] = useAnswer(() => isAsked && (isFilePath(needle) ? madeByHits(needle) : searchHits(needle)), [needle, isActionsOnly],
    { delay: isAsked ? DELAY : 0, initial: NO_HITS, empty: NO_HITS });
  return hits ?? NO_HITS;
}

type UsePaletteOptions = { start: string; onOpen: (hit: Hit, step?: string) => void; onClose: () => void };

// What the palette holds: the words, the hit Tab opened (whose actions the list shows instead),
// the rows in sections and the highlighted one, and the keys that move through them.
function usePalette({ start, onOpen, onClose }: UsePaletteOptions) {
  const [text, setText] = useState(start);
  const [cursor, setCursor] = useState(0);
  const [on, setOn] = useState<Hit | null>(null);
  // Read once, as it opens: what the page offers does not change while the palette covers it.
  const commands = useMemo(() => commandsNow(), []);
  const recent = useMemo(recentNow, []);
  const isActionsOnly = text.trimStart().startsWith(">");
  const needle = (isActionsOnly ? text.trimStart().slice(1) : text).trim();
  const hits = useSearchHits(needle, isActionsOnly);
  useEffect(() => { setCursor(0); }, [text, on, hits]);
  const openHit = (found: Hit, step?: string): void => {
    // What was typed goes along: the library and the prompts open narrowed by it, so the hit is there.
    const hit = { ...found, q: found.q ?? needle };
    remember({ key: hitKey(hit), hit });
    onClose();
    onOpen(hit, step);
  };
  const runCommand = (command: OfferedCommand): void => {
    remember({ key: commandKey(command), command: { id: command.id, group: command.group, label: command.label } });
    onClose();
    command.run();
  };
  const sections = sectionsOf(paletteRows({ on, hits, commands, recent, needle, isActionsOnly, isFile: !isActionsOnly && isFilePath(needle) }, { openHit, runCommand }));
  const flat = sections.flatMap((section) => section.rows);
  const at = Math.min(cursor, Math.max(0, flat.length - 1));
  const handleKeyDown = keyHandlerOf({ flat, at, on, text, setCursor, setOn });
  return { text, setText, on, needle, sections, flat, at, setCursor, handleKeyDown };
}

type KeyHandlerOptions = {
  flat: PaletteRow[];
  at: number;
  on: Hit | null;
  text: string;
  setCursor: (index: number) => void;
  setOn: (hit: Hit | null) => void;
};

// ↑↓ move round the rows, ↵ goes, Tab opens the hit's actions (or closes them), Backspace in an
// empty box closes them too.
function keyHandlerOf({ flat, at, on, text, setCursor, setOn }: KeyHandlerOptions) {
  return (event: KeyboardEvent): void => {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      if (flat.length) setCursor((at + (event.key === "ArrowDown" ? 1 : -1) + flat.length) % flat.length);
    } else if (event.key === "Enter") {
      event.preventDefault();
      if (flat[at]) flat[at].go();
    } else if (event.key === "Tab") {
      event.preventDefault();
      if (on) setOn(null);
      else if (flat[at] && flat[at].hit) setOn(flat[at].hit ?? null);
    } else if (event.key === "Backspace" && on && text === "") {
      setOn(null);
    }
  };
}

type PaletteRowViewProps = { row: PaletteRow; isOn: boolean; onPoint: () => void };

function PaletteRowView({ row, isOn, onPoint }: PaletteRowViewProps): JSX.Element {
  return (
    <div role="option" aria-selected={isOn}
      class={"cmdk-row" + (isOn ? " on" : "")}
      onMouseMove={() => !isOn && onPoint()} onClick={() => row.go()}>
      <span class="cmdk-label">{row.label}</span>
      {row.detail && <span class="cmdk-detail">{row.detail}</span>}
      <ExperimentalMark item={row} size="mini" />
      {row.chord && <kbd class="cmdk-key">{row.chord}</kbd>}
    </div>
  );
}

type PaletteListProps = { sections: PaletteSection[]; at: number; onPoint: (index: number) => void; empty: string | null };

// The rows in their sections, the highlighted one scrolled into view.
function PaletteList({ sections, at, onPoint, empty }: PaletteListProps): JSX.Element {
  const listRef = useRef<HTMLDivElement | null>(null);
  useEffect(() => {
    const row = listRef.current && listRef.current.querySelector(".cmdk-row.on");
    if (row && row.scrollIntoView) row.scrollIntoView({ block: "nearest" });
  }, [at]);
  let index = -1;
  return (
    <div class="cmdk-list" role="listbox" aria-label={t("results")} ref={listRef}>
      {sections.map((section) => (
        <div class="cmdk-section" key={section.name}>
          <div class="cmdk-head">{section.name}</div>
          {section.rows.map((row) => {
            index += 1;
            const mine = index;
            return <PaletteRowView key={row.key} row={row} isOn={mine === at} onPoint={() => onPoint(mine)} />;
          })}
        </div>
      ))}
      {empty !== null && <div class="cmdk-none">{empty}</div>}
    </div>
  );
}

// `onOpen(hit, step)` goes where a hit lives (App knows the places); `onClose` closes the palette.
// `start` is what the box holds as it opens (a file's path, from the address's `?find=`).
type CommandPaletteProps = { start?: string; onOpen: (hit: Hit, step?: string) => void; onClose: () => void };

export function CommandPalette({ start = "", onOpen, onClose }: CommandPaletteProps): JSX.Element {
  const palette = usePalette({ start, onOpen, onClose });
  const { text, setText, on, needle, sections, flat, at } = palette;
  const inputRef = useRef<HTMLInputElement | null>(null);
  // Into the box before the dialog would focus itself, so typing starts at once.
  useEffect(() => { if (inputRef.current) inputRef.current.focus(); }, []);
  const empty = flat.length ? null : isFilePath(needle) ? t("nothing in this game says it made that file") : needle ? t("nothing fits “{query}”", { query: needle }) : t("type to search");
  return (
    <Dialog label={t("search everything")} onClose={onClose} className="cmdk" scrimClass="cmdk-scrim">
      <div class="cmdk-field">
        <TextField bare type="search" className="cmdk-input" label={t("search everything")} inputRef={inputRef}
          placeholder={on ? t("what to do on {name}", { name: on.label }) : t("go to anything, or > to do something")}
          value={text} onInput={(event) => setText(event.currentTarget.value)} onKeyDown={palette.handleKeyDown} />
      </div>
      <PaletteList sections={sections} at={at} onPoint={(index) => index !== at && palette.setCursor(index)} empty={empty} />
      <div class="cmdk-foot">
        <span class="cmdk-scope">{SCOPE}</span>
      </div>
    </Dialog>
  );
}
