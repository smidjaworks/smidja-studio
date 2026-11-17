// A project is a game (canvas 2026-10-24, G3 and G4). The sources dialog lists the folders the
// open game reads: its own, which keeps its prompts, renders, library and catalog, and footage
// folders, which only bring frames (each opens as a set). The merge dialog is asked once, when
// the workbench still has the shared catalog of before: each project becomes a game, or footage
// of the project whose folder it is in, and the library, prompts and catalog go to their game.

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogError } from "../ui/dialog_error.js";
import { SelectBox } from "../ui/select.js";
import { IconFilm, IconFolder } from "../ui/icons.js";
import { ListRow, ListRows } from "../ui/list_row.js";
import { FolderField, useFolder } from "./folder_browser.js";
import { useAction } from "../ui/action.js";
import { useBanner } from "../ui/banner.js";
import { RemoveDialog } from "./remove_dialog.js";
import { t, tn } from "../lib/i18n.js";

type Listing = Answer<"listSources">;
type SourceListed = Listing["sources"][number];
type Proposal = Answer<"proposeGameMerge">;
type ProposedRow = Proposal["rows"][number];

type SourceRowProps = {
  icon: typeof IconFolder; label: string; kind: string; path: string; what: string;
  onRemove?: (() => void) | null; isBusy?: boolean;
};

function SourceRow({ icon, label, kind, path, what, onRemove, isBusy }: SourceRowProps): JSX.Element {
  return <ListRow icon={icon} name={label} kind={kind} line={path} mono what={what}>
    {onRemove && <button type="button" class="btn text small" disabled={isBusy} title={t("stop reading this folder; nothing in it is deleted")}
      onClick={onRemove}>{t("remove…")}</button>}
  </ListRow>;
}

type SourcesOptions = { adding?: boolean; onChanged?: (() => void) | null; onBusy?: ((isBusy: boolean) => void) | null };

// The folders the open game reads, with "+ add a folder…": the game place's sources tab, and the
// body of the sources dialog. `adding` opens straight on the folder field (the set bar's
// "+ add footage…"); `onChanged()` tells the page the game's sets changed; `onBusy(busy)` lets a
// dialog lock while a folder is added or dropped. The dialog puts the add's buttons in its own
// foot (board 2 A: one foot), the tab under the field.
function useSources({ adding: startAdding = false, onChanged, onBusy }: SourcesOptions) {
  const showBanner = useBanner();
  const [listing, setListing] = useState<Listing | null>(null);
  const [isAdding, setAdding] = useState(startAdding);
  const [removing, setRemoving] = useState<SourceListed | null>(null);
  const folder = useFolder("folder");
  const { busy: isBusy, problem, run } = useAction({ inline: true });

  useEffect(() => { api.sources.list().then(setListing).catch((error) => showBanner.error(error)); }, []);
  useEffect(() => { onBusy && onBusy(isBusy); }, [isBusy]);

  const changed = (answer: Listing) => { setListing(answer); onChanged && onChanged(); };
  const add = () => run(() => api.sources.add(folder.path), { onDone: (answer) => { changed(answer); setAdding(false); } });
  // A refused remove is said by the RemoveDialog that asked.
  const remove = (id: string) => api.sources.remove(id).then(changed);
  return { listing, isAdding, setAdding, removing, setRemoving, folder, isBusy, problem, add, remove };
}

type Sources = ReturnType<typeof useSources>;

function SourcesBody({ sources }: { sources: Sources }): JSX.Element {
  const { listing, isAdding, setAdding, removing, setRemoving, folder, isBusy, remove } = sources;
  return <div class="src-body">
    <p class="hint">{t("The folders this game reads. The main folder keeps the game's prompts, renders, assets and catalog; footage folders only bring frame sets, and what is built from them goes to their own out/.")}</p>
    {listing && <ListRows>
      <SourceRow icon={IconFolder} label={listing.main.label} kind={t("main folder")} path={listing.main.path}
        what={tn(listing.main.sets, "{n} set", "{n} sets")} />
      {listing.sources.map((row) => <SourceRow key={row.id || row.path} icon={IconFilm} label={row.label} kind={t("footage")}
        path={row.path} what={tn(row.sets ?? 0, "{n} set", "{n} sets")} isBusy={isBusy} onRemove={row.id ? () => setRemoving(row) : null} />)}
    </ListRows>}
    {removing && <RemoveDialog what={t("the footage folder {name}", { name: removing.label })} kind={t("source")}
      goes={[[t("frame sets this game stops listing"), removing.sets ?? 0]]}
      used={removing.used ? [[t("catalog links to those sets"), removing.used]] : undefined}
      usedLead={t("The catalog links to its sets. Those links count as gone, and the game export holds them back, until the folder is added again:")}
      stays={t("Nothing in the folder is deleted: its frames and what was built from them stay on disk, and the folder can be added again.")}
      onConfirm={() => remove(removing.id || "")} onClose={() => setRemoving(null)} />}
    {isAdding
      ? <FolderField folder={folder} open className="import-list" label={t("footage folder")} />
      : <button type="button" class="btn tonal src-more" onClick={() => setAdding(true)}>{t("+ add a folder…")}</button>}
    <DialogError error={sources.problem} />
  </div>;
}

function AddButtons({ sources }: { sources: Sources }): JSX.Element {
  return <><button type="button" class="btn text" onClick={() => sources.setAdding(false)}>{t("cancel")}</button>
    <button type="button" class="btn filled" disabled={!sources.folder.path || sources.isBusy} onClick={sources.add}>{t("add this folder")}</button></>;
}

export function SourcesPanel(props: SourcesOptions): JSX.Element {
  const sources = useSources(props);
  return <><SourcesBody sources={sources} />
    {sources.isAdding && <div class="src-add-foot"><AddButtons sources={sources} /></div>}</>;
}

type SourcesDialogProps = { game: string; adding?: boolean; onChanged?: (() => void) | null; onClose: () => void };

// The same, as a dialog: the set bar's "+ add footage…". While a folder is being chosen its foot
// is cancel and add this folder; otherwise close.
export function SourcesDialog({ game, adding = false, onChanged, onClose }: SourcesDialogProps): JSX.Element {
  const [isBusy, setBusy] = useState(false);
  const sources = useSources({ adding, onChanged, onBusy: setBusy });
  return <Dialog size="medium" label={t("{game} · sources", { game })} locked={isBusy} onClose={onClose}>
    <DialogHeader title={t("{game} · sources", { game })} onClose={onClose} />
    <div class="dialog-body">
      <SourcesBody sources={sources} />
    </div>
    <div class="dialog-footer">
      {sources.isAdding ? <AddButtons sources={sources} /> : <button type="button" class="btn text" onClick={onClose}>{t("close")}</button>}
    </div>
  </Dialog>;
}

// What a project has, in a few words.
function has(row: ProposedRow): string {
  const parts: string[] = [];
  if (row.library) parts.push(tn(row.library, "{n} kept asset", "{n} kept assets"));
  if (row.prompts) parts.push(tn(row.prompts, "{n} saved prompt", "{n} saved prompts"));
  parts.push(tn(row.sets, "{n} set", "{n} sets"));
  return parts.join(", ");
}

type Becomes = Record<string, string>;

type MergeRowProps = { row: ProposedRow; rows: ProposedRow[]; becomes: Becomes; onBecome: (value: string) => void };

// One project today: what it has, and what it becomes (its own game, or footage of another).
function MergeRow({ row, rows, becomes, onBecome }: MergeRowProps): JSX.Element {
  return <div class="merge-row" role="row">
    <span class="list-row-name" role="cell"><span>{row.label}</span><span class="list-row-line mono" title={row.path}>{row.path}</span></span>
    <span class="list-row-what" role="cell">{has(row)}</span>
    <span role="cell"><SelectBox label={t("{name} becomes", { name: row.label })} value={becomes[row.id]}
      options={[
        { value: "", label: t("its own game") },
        // Footage joins a game that stays one; a project that has footage stays a game.
        ...(Object.values(becomes).includes(row.id) ? []
          : rows.filter((other) => other.id !== row.id && !becomes[other.id]).map((other) => ({ value: other.id, label: `${other.label} · ${t("footage")}` }))),
      ]}
      onChange={(event) => onBecome(event.currentTarget.value)} /></span>
  </div>;
}

type MergeNoteProps = { proposal: Proposal; games: ProposedRow[]; rest: string; onRest: (id: string) => void };

// What moves, and the game the catalog and the rows of no listed project go to.
function MergeNote({ proposal, games, rest, onRest }: MergeNoteProps): JSX.Element {
  const moves = proposal.moves;
  const catalogCount = Object.values(moves.catalog).reduce((sum, count) => sum + count, 0);
  const saved = [moves.library && tn(moves.library, "{n} kept asset", "{n} kept assets"), moves.prompts && tn(moves.prompts, "{n} saved prompt", "{n} saved prompts")]
    .filter(Boolean).join(" " + t("and") + " ") || t("nothing saved yet");
  const restNames = proposal.rest.map((row) => row.label).join(", ");
  const restCount = proposal.rest.length;
  const labelOf = (id: string) => proposal.rows.find((row) => row.id === id)?.label || id;
  return <div class="merge-note">
    {t("What moves: {saved}, each to the game its project becomes", { saved })}
    {catalogCount ? tn(catalogCount, ", the catalog ({n} entry)", ", the catalog ({n} entries)") : ""} {t("and the item history.")}{" "}
    {restCount > 0 && tn(restCount, "{names} matches no project; it goes with the catalog to", "{names} match no project; they go with the catalog to",
      { names: restNames })}
    {!restCount && catalogCount ? t("The catalog goes to") : ""}
    {(restCount > 0 || catalogCount > 0) && games.length > 1
      ? <><SelectBox label={t("the rest goes to")} value={rest} options={games.map((game) => ({ value: game.id, label: game.label }))}
          onChange={(event) => onRest(event.currentTarget.value)} />.</>
      : (restCount > 0 || catalogCount > 0) ? <><b>{labelOf(rest)}</b>.</> : ""}
    {t("A copy of the old catalog file is kept, and the activity calendar stays as it is.")}
  </div>;
}

type MergeDialogProps = { proposal: Proposal; onDone: () => void; onLater: () => void };

// `proposal` is /games/merge.json; `onDone()` after the games are made (the page reloads its lists).
export function MergeDialog({ proposal, onDone, onLater }: MergeDialogProps): JSX.Element {
  const [becomes, setBecomes] = useState<Becomes>(() => Object.fromEntries(proposal.rows.map((row) => [row.id, row.becomes || ""])));
  const games = proposal.rows.filter((row) => !becomes[row.id]);
  const [restTo, setRestTo] = useState("");
  const rest = games.some((game) => game.id === restTo) ? restTo : games[0]?.id || "";
  const { busy: isBusy, problem, run } = useAction({ inline: true });
  const make = (choice: Becomes) => run(() => api.games.merge(
    Object.fromEntries(Object.entries(choice).map(([id, game]) => [id, game || null])), rest || null), { onDone });
  return <Dialog size="medium" label={t("projects are games now")} locked={isBusy} onClose={onLater}>
    <DialogHeader title={t("projects are games now")} closeTitle={t("not now")} onClose={onLater} />
    <div class="dialog-body merge-body">
      <p class="hint">{t("Each game keeps its own assets, prompts, catalog and frame sets. Folders that live inside another project join it as footage.")}</p>
      <div class="merge-grid" role="table" aria-label={t("what each project becomes")}>
        <div class="merge-head" role="row"><span role="columnheader">{t("project today")}</span><span role="columnheader">{t("what it has")}</span>
          <span role="columnheader">{t("becomes")}</span></div>
        {proposal.rows.map((row) => <MergeRow key={row.id} row={row} rows={proposal.rows} becomes={becomes}
          onBecome={(value) => setBecomes((now) => ({ ...now, [row.id]: value }))} />)}
      </div>
      <MergeNote proposal={proposal} games={games} rest={rest} onRest={setRestTo} />
      <DialogError error={problem} />
    </div>
    <div class="dialog-footer">
      <button type="button" class="btn text" disabled={isBusy} onClick={onLater}>{t("not now")}</button>
      <span class="grow"></span>
      <button type="button" class="btn tonal" disabled={isBusy}
        onClick={() => make(Object.fromEntries(proposal.rows.map((row) => [row.id, ""])))}>{t("each its own game")}</button>
      <button type="button" class="btn filled" disabled={isBusy || games.length === 0} onClick={() => make(becomes)}>
        {isBusy ? t("making…") : tn(games.length, "make {n} game", "make {n} games")}</button>
    </div>
  </Dialog>;
}
