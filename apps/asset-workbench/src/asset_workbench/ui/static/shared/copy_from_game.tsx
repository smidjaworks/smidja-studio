// "copy from another game…" (canvas 2026-10-24, S1 and S3; the one set's D16, approved 2026-12-19):
// each game keeps its own library and saved prompts, so this is how one game's pictures or prompts
// reach the open one. A picker in two panes, 880 for prompts and 1120 for pictures: on the left the
// game it copies from on its own line, then the search, how many there are and "tick all" (and S M
// L for pictures), then a ticked list of prompts or the pickers' grid; on the right the one pointed
// at in full and what is chosen so far. A picture comes with a copy of its file, so neither game's
// changes reach the other; what this game has already is skipped, and the toast says how many came
// and how many were here. With no other game the dialog does not open: its button is off and says
// why (`CopyFromGameButton`).

import type { ComponentChildren, JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogError } from "../ui/dialog_error.js";
import { DialogFoot } from "../ui/dialog_foot.js";
import { PaneBar, PaneScroll, TwoPane } from "../ui/two_pane.js";
import { Chip } from "../ui/chip.js";
import { Check } from "../ui/toggles.js";
import { SelectBox } from "../ui/select.js";
import { TextField } from "../ui/fields.js";
import { useAction } from "../ui/action.js";
import { useBanner } from "../ui/banner.js";
import { joined } from "../lib/format.js";
import { useAnswer } from "../lib/hooks.js";
import { EmptyState, Loading, NoMatch } from "../ui/empty.js";
import { IconBookmark, IconFolder, IconLibrary } from "../ui/icons.js";
import { ImageTile, PickGrid } from "./imagetile.js";
import { Thumb } from "./thumb.js";
import { TileSize, useTileSize } from "./tilesize.js";
import type { TileSizeName } from "./tilesize.js";
import { usePointed } from "./pickdetail.js";
import { assetKindWord } from "./sources.js";
import { t, tn, tw, w } from "../lib/i18n.js";

type CopyKind = "library" | "prompts";
// A picture or a prompt kept in the other game.
type CopyEntry = { id: string; label?: string; prompt?: string; kind?: string };
type Game = api.ShownProject;
// What a copy came to: how many came in, how many this game had, and how many had lost their file.
type Copied = { fresh: number; already: number; gone: number };

const KINDS: Record<CopyKind, {
  count: (n: number) => string; found: (n: number) => string; word: string; foot: string;
  ask: (game: string, query: string) => Promise<{ entries: CopyEntry[] }>;
  copy: (game: string, ids: string[]) => Promise<Copied>;
}> = {
  library: {
    count: (n) => tn(n, "{n} image", "{n} images"), found: (n) => tn(n, "{n} picture", "{n} pictures"), word: w("pictures"),
    foot: w("each is copied into this game with its file; the other game keeps its own"),
    ask: (game, query) => api.games.library(game, query),
    copy: (game, ids) => api.games.copyLibrary(game, ids).then(({ copied, already, gone }) => ({ fresh: copied, already, gone })),
  },
  prompts: {
    count: (n) => tn(n, "{n} prompt", "{n} prompts"), found: (n) => tn(n, "{n} prompt", "{n} prompts"), word: w("prompts"),
    foot: w("kept in this game's saved prompts; the other game keeps its own"),
    ask: (game, query) => api.games.prompts(game, query),
    copy: (game, ids) => api.games.copyPrompts(game, ids).then(({ added, already }) => ({ fresh: added.length, already, gone: 0 })),
  },
};

// The games other than the open one; null until read (a failed read is said when `onError` is given).
function useOtherGames(onError?: (error: Error) => void): Game[] | null {
  const [games] = useAnswer<Game[]>(() => api.projects.list().then((answer) => answer.entries.filter((entry) => !entry.is_active)), [],
    { onError });
  return games;
}

// The places' "copy from another game…": off with no other game, saying so beside it.
export function CopyFromGameButton({ onOpen }: { onOpen: () => void }): JSX.Element {
  const games = useOtherGames();
  const isAlone = games !== null && games.length === 0;
  return (
    <>
      <button type="button" class="btn tonal small" disabled={isAlone} onClick={onOpen}>{t("copy from another game…")}</button>
      {isAlone && <span class="hint">{t("no other game yet")}</span>}
    </>
  );
}

// What is ticked, kept with its words so the chosen stay listed past another search.
function useChosen(game: string) {
  const [chosen, setChosen] = useState<Map<string, CopyEntry>>(() => new Map());
  useEffect(() => setChosen(new Map()), [game]);
  const flip = (entry: CopyEntry) => setChosen((was) => {
    const next = new Map(was);
    if (next.has(entry.id)) next.delete(entry.id);
    else next.set(entry.id, entry);
    return next;
  });
  const add = (entries: CopyEntry[]) => setChosen((was) => new Map([...was, ...entries.map((entry): [string, CopyEntry] => [entry.id, entry])]));
  return { chosen, flip, add };
}

// The other games, the one chosen, the search typed, what it found there, what is ticked and the
// one pointed at.
function useCopyFrom(kind: CopyKind) {
  const showBanner = useBanner();
  const how = KINDS[kind];
  const [game, setGame] = useState("");
  const [query, setQuery] = useState("");
  const games = useOtherGames((error) => showBanner.error(error));
  useEffect(() => { if (games && games.length) setGame(games[0].id); }, [games]);
  const [found] = useAnswer(() => (game ? how.ask(game, query.trim()) : null), [game, query],
    { delay: 200, onError: (error) => showBanner.error(error), empty: null });
  const entries = found ? found.entries : [];
  const pointed = usePointed(entries);
  const { chosen, flip, add } = useChosen(game);
  const toggle = (entry: CopyEntry) => { pointed.clicked(entry.id); flip(entry); };
  return { how, games, game, setGame, query, setQuery, found, entries, chosen, toggle, tickAll: () => add(entries), pointed };
}

type CopyFrom = ReturnType<typeof useCopyFrom>;
type CopyPartProps = { kind: CopyKind; copyFrom: CopyFrom };
type SizeProps = { size: TileSizeName; onSize: (size: TileSizeName) => void };

// The other game's picture by its id.
const thumbOf = (game: string, entry: CopyEntry, size?: number): JSX.Element =>
  <Thumb src={api.games.libraryThumb(game, entry.id, size)} alt={entry.label || entry.prompt || ""} fallback="" />;

// Its pictures as the pickers' grid, sized S M L.
function PictureGrid({ copyFrom, size }: { copyFrom: CopyFrom; size: TileSizeName }): JSX.Element {
  const { game, entries, chosen, toggle, pointed } = copyFrom;
  return (
    <PickGrid size={size}>
      {entries.map((entry) => <ImageTile pick key={entry.id} on={chosen.has(entry.id)} thumb={thumbOf(game, entry)}
        caption={entry.label || assetKindWord(entry.kind) || t("still")} title={entry.prompt || entry.label || ""} pointer={pointed.handlers(entry.id)}
        label={t("copy {name}", { name: entry.label || entry.id })} onClick={() => toggle(entry)} />)}
    </PickGrid>
  );
}

// Its prompts as a ticked list, each with its words under it.
function PromptList({ copyFrom }: { copyFrom: CopyFrom }): JSX.Element {
  const { entries, chosen, toggle, pointed } = copyFrom;
  return (
    <ul class="copy-list">
      {entries.map((entry) => <li key={entry.id} {...pointed.handlers(entry.id)}>
        <Check label={entry.label || entry.prompt} checked={chosen.has(entry.id)} onChange={() => toggle(entry)} />
        {entry.label && <span class="hint">{entry.prompt}</span>}
      </li>)}
    </ul>
  );
}

// What the chosen game keeps, or why there is nothing to tick.
function FoundEntries({ kind, copyFrom, size }: CopyPartProps & { size: TileSizeName }): JSX.Element {
  const { how, found, query, setQuery } = copyFrom;
  if (found === null) return <Loading inline>{t("reading its {what}…", { what: tw(how.word) })}</Loading>;
  if (found.entries.length === 0) {
    return query.trim()
      ? <NoMatch inline title={t("nothing matches “{query}”", { query: query.trim() })} onClear={() => setQuery("")}>{t("The search hides everything saved there.")}</NoMatch>
      : <EmptyState inline icon={kind === "library" ? IconLibrary : IconBookmark} title={t("nothing saved there yet")}>
        {t("Its {what} show here once that game keeps some.", { what: tw(how.word) })}</EmptyState>;
  }
  return kind === "library" ? <PictureGrid copyFrom={copyFrom} size={size} /> : <PromptList copyFrom={copyFrom} />;
}

// The game it copies from, on its own line.
function FromBar({ copyFrom }: { copyFrom: CopyFrom }): JSX.Element {
  const { games, game, setGame } = copyFrom;
  const at = (games || []).findIndex((one) => one.id === game) + 1;
  return (
    <PaneBar>
      <span class="field-cap">{t("from")}</span>
      <span class="copy-game"><SelectBox label={t("game")} value={game} options={(games || []).map((one) => ({ value: one.id, label: one.label }))}
        onChange={(event) => setGame(event.currentTarget.value)} /></span>
      {games && <span class="hint">{tn(games.length, "{at} of {n} other game", "{at} of {n} other games", { at })}</span>}
    </PaneBar>
  );
}

// The search, how many it found, "tick all", and S M L for pictures.
function SearchBar({ kind, copyFrom, size, onSize }: CopyPartProps & SizeProps): JSX.Element {
  const { how, query, setQuery, found, entries, chosen, tickAll } = copyFrom;
  const what = t("search its {what}", { what: tw(how.word) });
  return (
    <PaneBar>
      <span class="copy-search"><TextField bare type="search" label={what} placeholder={what} value={query} onInput={(event) => setQuery(event.currentTarget.value)} /></span>
      {found && <span class="hint">{how.found(entries.length)}</span>}
      <span class="grow"></span>
      <button type="button" class="btn text small" disabled={entries.every((entry) => chosen.has(entry.id))} onClick={tickAll}>{t("tick all")}</button>
      {kind === "library" && <TileSize value={size} onChange={onSize} />}
    </PaneBar>
  );
}

// The left pane: the game, the search, what it keeps; or why there is nothing to choose.
function CopyMain({ kind, copyFrom }: CopyPartProps): JSX.Element {
  const [size, setSize] = useTileSize("copy", "global");
  const { how, games } = copyFrom;
  if (games === null) return <Loading inline>{t("reading the games…")}</Loading>;
  if (games.length === 0) {
    return <EmptyState inline icon={IconFolder} title={t("no other game")}>
      {t("Open or make another game, and its {what} can be copied here.", { what: tw(how.word) })}</EmptyState>;
  }
  return (
    <>
      <FromBar copyFrom={copyFrom} />
      <SearchBar kind={kind} copyFrom={copyFrom} size={size} onSize={setSize} />
      <PaneScroll><FoundEntries kind={kind} copyFrom={copyFrom} size={size} /></PaneScroll>
    </>
  );
}

// The one pointed at (else the last clicked) in full: a picture with its prompt, or a prompt's words.
function Pointed({ kind, copyFrom }: CopyPartProps): JSX.Element | null {
  const { game, pointed: { shown } } = copyFrom;
  if (!shown) return null;
  if (kind === "prompts") return <div class="field-col"><b>{shown.label || shown.prompt}</b>{shown.label && <p class="pick-detail-prompt">{shown.prompt}</p>}</div>;
  return (
    <div class="pick-detail copy-detail">
      {thumbOf(game, shown, 320)}
      <div class="pick-detail-head"><span class="mono">{shown.label || assetKindWord(shown.kind) || t("still")}</span></div>
      {shown.prompt && <p class="pick-detail-prompt">{shown.prompt}</p>}
    </div>
  );
}

// The right column: the one pointed at, then what is chosen so far (a picture clicked there is left out).
function CopySide({ kind, copyFrom }: CopyPartProps): JSX.Element {
  const { game, chosen, toggle } = copyFrom;
  const picked = [...chosen.values()];
  const list: ComponentChildren = kind === "library"
    ? <div class="copy-chosen">{picked.map((entry) => <ImageTile pick mini key={entry.id} on thumb={thumbOf(game, entry, 104)}
      label={t("leave out {name}", { name: entry.label || entry.id })} onClick={() => toggle(entry)} />)}</div>
    : <div class="cat-chips row gap-8">{picked.map((entry) => <Chip key={entry.id} on title={t("leave out {name}", { name: entry.label || entry.id })}
      onClick={() => toggle(entry)}>{entry.label || entry.prompt}</Chip>)}</div>;
  return (
    <>
      <Pointed kind={kind} copyFrom={copyFrom} />
      <div class="field-col"><span class="field-cap">{t("chosen · {n}", { n: picked.length })}</span>{list}</div>
    </>
  );
}

// What the copy came to, as its toasts: what came and what was here, then what had lost its file.
function sayCopied(showBanner: ReturnType<typeof useBanner>, how: (typeof KINDS)[CopyKind], { fresh, already, gone }: Copied): void {
  const done = joined(
    fresh > 0 && t("copied {things}", { things: how.count(fresh) }),
    already > 0 && tn(already, "{n} was already here", "{n} were already here"),
  );
  if (done) showBanner.done(done);
  if (gone > 0) showBanner.warn(tn(gone, "{n} was not copied: its file is gone", "{n} were not copied: their files are gone"));
}

type CopyFromGameProps = { kind: CopyKind; onCopied?: (() => void) | null; onClose: () => void };

// `kind` is "library" or "prompts"; `onCopied()` after a copy (the place reads its list again).
export function CopyFromGame({ kind, onCopied, onClose }: CopyFromGameProps): JSX.Element {
  const showBanner = useBanner();
  const copyFrom = useCopyFrom(kind);
  const { how, game, chosen } = copyFrom;
  const { busy, problem, run } = useAction({ inline: true });
  const handleCopy = () => run(() => how.copy(game, [...chosen.keys()]), {
    onDone: (copied) => {
      sayCopied(showBanner, how, copied);
      if (onCopied) onCopied();
      onClose();
    },
  });
  const title = t("copy {what} from another game", { what: tw(how.word) });
  return (
    <Dialog size={kind === "library" ? "tool" : "chooser"} label={title} locked={busy} onClose={onClose}>
      <DialogHeader title={title} onClose={onClose} />
      <TwoPane main={<CopyMain kind={kind} copyFrom={copyFrom} />} side={<><CopySide kind={kind} copyFrom={copyFrom} /><DialogError error={problem} /></>} />
      <DialogFoot outcome={tw(how.foot)} onCancel={onClose} disabled={chosen.size === 0} busy={busy} onCommit={handleCopy}
        commit={chosen.size ? t("copy {things}", { things: how.count(chosen.size) }) : t("copy")} />
    </Dialog>
  );
}
