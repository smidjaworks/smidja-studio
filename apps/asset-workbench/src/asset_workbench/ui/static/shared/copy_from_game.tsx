// "copy from another game…" (canvas 2026-10-24, S1 and S3): each game keeps its own library and
// saved prompts, so this is how one game's pictures or prompts reach the open one. Pick the game,
// tick what to bring, copy. The library copies index rows only: the files stay where they are.

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogError } from "../ui/dialog_error.js";
import { Check } from "../ui/toggles.js";
import { SelectBox } from "../ui/select.js";
import { TextField } from "../ui/fields.js";
import { useAction } from "../ui/action.js";
import { useBanner } from "../ui/banner.js";
import { useAnswer } from "../lib/hooks.js";
import { EmptyState, Loading, NoMatch } from "../ui/empty.js";
import { IconBookmark, IconFolder, IconLibrary } from "../ui/icons.js";
import { ImageTile } from "./imagetile.js";
import { Thumb } from "./thumb.js";
import { toggled } from "../lib/collections.js";
import { t, tn, tw, w } from "../lib/i18n.js";

type CopyKind = "library" | "prompts";
// A picture or a prompt kept in the other game.
type CopyEntry = { id: string; label?: string; prompt?: string; kind?: string };
type Game = Answer<"listProjects">["entries"][number];

const KINDS: Record<CopyKind, {
  count: (n: number) => string; word: string;
  ask: (game: string, query: string) => Promise<{ entries: CopyEntry[] }>;
  copy: (game: string, ids: string[]) => Promise<unknown>;
}> = {
  library: {
    count: (n) => tn(n, "{n} image", "{n} images"), word: w("assets"), ask: (game, query) => api.games.library(game, query), copy: (game, ids) => api.games.copyLibrary(game, ids),
  },
  prompts: {
    count: (n) => tn(n, "{n} prompt", "{n} prompts"), word: w("prompts"), ask: (game, query) => api.games.prompts(game, query), copy: (game, ids) => api.games.copyPrompts(game, ids),
  },
};

// The other games, the one chosen, the search typed, what it found there, and what is ticked.
function useCopyFrom(kind: CopyKind) {
  const showBanner = useBanner();
  const how = KINDS[kind];
  const [game, setGame] = useState("");
  const [query, setQuery] = useState("");
  const [chosen, setChosen] = useState<Set<string>>(() => new Set());
  const [games] = useAnswer<Game[]>(() => api.projects.list().then((answer) => answer.entries.filter((entry) => !entry.is_active)), [],
    { onError: (error) => showBanner.error(error) });
  useEffect(() => { if (games && games.length) setGame(games[0].id); }, [games]);
  const [found] = useAnswer(() => (game ? how.ask(game, query.trim()) : null), [game, query],
    { delay: 200, onError: (error) => showBanner.error(error), empty: null });
  useEffect(() => setChosen(new Set()), [game]);
  const toggle = (id: string) => setChosen((was) => toggled(was, id));
  return { how, games, game, setGame, query, setQuery, found, chosen, toggle };
}

type CopyFrom = ReturnType<typeof useCopyFrom>;
type CopyPartProps = { kind: CopyKind; copyFrom: CopyFrom };

// What the chosen game keeps: its pictures as tiles, its prompts as a ticked list.
function FoundEntries({ kind, copyFrom }: CopyPartProps): JSX.Element {
  const { how, game, found, query, setQuery, chosen, toggle } = copyFrom;
  const entries = found ? found.entries : [];
  if (found === null) return <Loading inline>{t("reading its {what}…", { what: tw(how.word) })}</Loading>;
  if (entries.length === 0) {
    return query.trim()
      ? <NoMatch inline title={t("nothing matches “{query}”", { query: query.trim() })} onClear={() => setQuery("")}>{t("The search hides everything saved there.")}</NoMatch>
      : <EmptyState inline icon={kind === "library" ? IconLibrary : IconBookmark} title={t("nothing saved there yet")}>
        {t("Its {what} show here once that game keeps some.", { what: tw(how.word) })}</EmptyState>;
  }
  if (kind === "library") {
    return (
      <div class="pkr-grid copy-grid">
        {entries.map((entry) => <ImageTile pick key={entry.id} on={chosen.has(entry.id)}
          thumb={<Thumb src={api.games.libraryThumb(game, entry.id)} alt={entry.label || entry.prompt || ""} fallback="" />}
          caption={entry.label || entry.kind || t("still")} title={entry.prompt || entry.label || ""}
          label={t("copy {name}", { name: entry.label || entry.id })} onClick={() => toggle(entry.id)} />)}
      </div>
    );
  }
  return (
    <ul class="copy-list">
      {entries.map((entry) => <li key={entry.id}>
        <Check label={entry.label || entry.prompt} checked={chosen.has(entry.id)} onChange={() => toggle(entry.id)} />
        {entry.label && <span class="hint">{entry.prompt}</span>}
      </li>)}
    </ul>
  );
}

// The game to copy from and the search, over what it keeps; or why there is nothing to choose.
function CopyBody({ kind, copyFrom }: CopyPartProps): JSX.Element {
  const { how, games, game, setGame, query, setQuery } = copyFrom;
  if (games === null) return <Loading inline>{t("reading the games…")}</Loading>;
  if (games.length === 0) {
    return <EmptyState inline icon={IconFolder} title={t("no other game")}>
      {t("Open or make another game, and its {what} can be copied here.", { what: tw(how.word) })}</EmptyState>;
  }
  return (
    <>
      <div class="copy-tools">
        <SelectBox label={t("game")} value={game} options={games.map((one) => ({ value: one.id, label: one.label }))}
          onChange={(event) => setGame(event.currentTarget.value)} />
        <TextField bare type="search" label={t("search its {what}", { what: tw(how.word) })} placeholder={t("search its {what}", { what: tw(how.word) })} value={query}
          onInput={(event) => setQuery(event.currentTarget.value)} />
      </div>
      <FoundEntries kind={kind} copyFrom={copyFrom} />
    </>
  );
}

type CopyFromGameProps = { kind: CopyKind; onCopied?: (() => void) | null; onClose: () => void };

// `kind` is "library" or "prompts"; `onCopied()` after a copy (the place reads its list again).
export function CopyFromGame({ kind, onCopied, onClose }: CopyFromGameProps): JSX.Element {
  const showBanner = useBanner();
  const copyFrom = useCopyFrom(kind);
  const { how, game, chosen } = copyFrom;
  const { busy, problem, run } = useAction({ inline: true });
  const handleCopy = () => run(() => how.copy(game, [...chosen]), {
    onDone: () => {
      showBanner.done(t("copied {things}", { things: how.count(chosen.size) }));
      if (onCopied) onCopied();
      onClose();
    },
  });
  return (
    <Dialog size="medium" label={t("copy {what} from another game", { what: tw(how.word) })} locked={busy} onClose={onClose}>
      <DialogHeader title={t("copy from another game")} step={tw(how.word)} onClose={onClose} />
      <div class="dialog-body copy-body"><CopyBody kind={kind} copyFrom={copyFrom} /><DialogError error={problem} /></div>
      <div class="dialog-footer">
        <span class="hint">{kind === "library" ? t("the pictures stay where they are; the open game's assets list them too") : t("kept in the open game's saved prompts")}</span>
        <span class="grow"></span>
        <button type="button" class="btn text" disabled={busy} onClick={onClose}>{t("cancel")}</button>
        <button type="button" class="btn filled" disabled={busy || chosen.size === 0} aria-busy={busy} onClick={handleCopy}>
          {chosen.size ? t("copy {things}", { things: how.count(chosen.size) }) : t("copy")}</button>
      </div>
    </Dialog>
  );
}
