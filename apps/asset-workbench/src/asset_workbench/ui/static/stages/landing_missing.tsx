// A listed game whose folder is not found here (canvas "A game made elsewhere", A): moved, on a
// drive not plugged in, or made on another system. Its card says so in the warn colour, its tiles
// dimmed, and asks where it is now: in the desktop window the system's own folder window, in a
// browser a small dialog with the path to type. *remove…* asks, as a card's ⋯ does
// (RemoveGame); nothing on disk is touched.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { gameName } from "../lib/format.js";
import { t } from "../lib/i18n.js";
import { inDesktopWindow } from "../lib/shell.js";
import { pickPath } from "../lib/shell_pick.js";
import { useAction } from "../ui/action.js";
import { useBanner } from "../ui/banner.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogError } from "../ui/dialog_error.js";
import { DialogFoot } from "../ui/dialog_foot.js";
import { FormRow, FormRows } from "../ui/form_rows.js";
import { FolderField, useFolder } from "../shared/folder_browser.js";

type ProjectEntry = Schema<"ListedProject">;
// The listed game `id` read from `folder`, opened and said; rejects with the refusal.
export type Relocate = (id: string, name: string, folder: string) => Promise<void>;

// How many preview tiles a game's card has.
export const PREVIEW_SLOTS = 4;

type WhereProps = { name: string; onChoose: (folder: string) => Promise<void>; onClose: () => void };

// The browser's way to say where the game is now: the path, typed or pasted. A form of rows, as the
// one set has it (rows, FormRows, DialogFoot); the refusal said in place.
function WhereDialog({ name, onChoose, onClose }: WhereProps): JSX.Element {
  const folder = useFolder("folder");
  const { busy, problem, run } = useAction({ inline: true });
  const title = t("where is {name} now?", { name });
  const go = () => run(() => onChoose(folder.path.trim()), { onDone: onClose });
  return <Dialog size="rows" label={title} locked={busy} onClose={onClose}>
    <DialogHeader title={title} onClose={onClose} />
    <FormRows>
      <FormRow label={t("its folder now")} hint={t("another drive, or a copy from another computer")}>
        <FolderField folder={folder} name={t("its folder now")} onEnter={() => void go()} />
      </FormRow>
      <DialogError error={problem} />
    </FormRows>
    <DialogFoot outcome={t("the paths it keeps follow it")} onCancel={onClose} commit={t("open it from here")}
      onCommit={() => void go()} disabled={!folder.path.trim()} busy={busy} />
  </Dialog>;
}

// Asks where the game is now: the system's folder window in the desktop window, else the dialog.
function useWhereNow(name: string, onChoose: (folder: string) => Promise<void>) {
  const showBanner = useBanner();
  const [isAsking, setAsking] = useState(false);
  const ask = () => {
    if (!inDesktopWindow()) { setAsking(true); return; }
    void pickPath({ title: t("where is {name} now?", { name }) })
      .then((path) => (path ? onChoose(path) : undefined))
      .catch((error) => showBanner.error(error));
  };
  return { isAsking, ask, close: () => setAsking(false) };
}

type MissingCardProps = { entry: ProjectEntry; onRemove: (entry: ProjectEntry) => void; onRelocate: Relocate };

export function MissingCard({ entry, onRemove, onRelocate }: MissingCardProps): JSX.Element {
  const name = gameName(entry);
  const choose = (folder: string) => onRelocate(entry.id, name, folder);
  const where = useWhereNow(name, choose);
  return <>
    <div class="proj-card missing" title={entry.path}>
      <span class="proj-tiles">{Array.from({ length: PREVIEW_SLOTS }, (_, i) => <span class="proj-tile" key={i}></span>)}</span>
      <span class="proj-name">{name}</span>
      <span class="proj-path">{entry.path}</span>
      <span class="proj-missing">{t("not found at this path")}</span>
      <span class="proj-foot">
        <button type="button" class="btn text small" title={t("remove from the list…")} onClick={() => onRemove(entry)}>{t("remove…")}</button>
        <button type="button" class="btn tonal small" onClick={where.ask}>{t("choose where it is now…")}</button>
      </span>
    </div>
    {where.isAsking && <WhereDialog name={name} onChoose={choose} onClose={where.close} />}
  </>;
}
