// A project is a game (canvas 2026-10-24, G3 and G4). The sources dialog lists the folders the
// open game reads: its own, which keeps its prompts, renders, library and catalog, and footage
// folders, which only bring frames (each opens as a set).

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogError } from "../ui/dialog_error.js";
import { IconFilm, IconFolder } from "../ui/icons.js";
import { ListRow, ListRows } from "../ui/list_row.js";
import { FolderField, useFolder } from "./folder_browser.js";
import { useAction } from "../ui/action.js";
import { useBanner } from "../ui/banner.js";
import { RemoveDialog } from "./remove_dialog.js";
import { t, tn } from "../lib/i18n.js";

type Listing = Answer<"listSources">;
type SourceListed = Listing["sources"][number];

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
