// Open an image in another program (the ones built in and those in editors.yaml): the icon a tile,
// a lightbox and a pick frame carry. The server looks for the programs when it starts and
// the page asks once, here; an editor not installed, or hidden in settings, is not offered,
// and with none to offer there is no icon at all. Which programs are offered is set in
// settings › programs only; the menu holds no way there. Each program says which file types it
// opens (`opens`, extensions), and is offered only for those: a clip is never handed to a paint
// program. The program is started on a copy of the image, so what is saved there never reaches
// the render or its thumbnail.

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { pref, setPref } from "../lib/prefs.js";
import { folderName } from "../lib/format.js";
import { useBanner } from "../ui/banner.js";
import { MenuButton } from "../ui/menus.js";
import { IconButton } from "../ui/icon_button.js";
import { IconExternal } from "../ui/icons.js";
import { t } from "../lib/i18n.js";

const LAST = "editor.last";

export type Editor = Schema<"Editor">;
type EditorsAnswer = Answer<"getEditors">;
type EditorsInfo = { file: string; problems: string[] };

// One list for the page, fetched on first use and again when settings change it (module state on
// purpose: every icon on the page shares it).
let held: Editor[] | null = null;
let loading: Promise<void> | null = null;
// Where the user's editors.yaml is and what in it could not be used, from the same answer.
let info: EditorsInfo = { file: "", problems: [] };
const listeners = new Set<(rows: Editor[]) => void>();

function publish(rows: Editor[], about?: EditorsInfo) {
  held = rows;
  if (about) info = about;
  listeners.forEach((listener) => listener(rows));
}

export const editorsInfo = (): EditorsInfo => info;

function loadEditors(): Promise<void> {
  if (!loading) {
    loading = api.editors.read()
      .then((answer) => publish(answer.editors, answer))
      // Without the list the icon stays hidden, which is the right thing to show.
      .catch(() => publish([]))
      .finally(() => { loading = null; });
  }
  return loading;
}

// What a change in settings (a scan, a path, a switch) answered with.
export const editorsChanged = (answer: EditorsAnswer): void => publish(answer.editors, answer);

// Every known editor, or null until the server has answered.
export function useEditors(): Editor[] | null {
  const [rows, setRows] = useState<Editor[] | null>(held);
  useEffect(() => {
    listeners.add(setRows);
    if (held === null) loadEditors();
    else setRows(held);
    return () => { listeners.delete(setRows); };
  }, []);
  return rows;
}

// The editor used last, shared by every icon on the page: one used from a tile must be where
// the list opens on all the others, which were drawn before it was.
const lastListeners = new Set<(id: string) => void>();
function useLastEditor(): string {
  const [id, setId] = useState(() => pref(LAST, "", (value) => typeof value === "string"));
  useEffect(() => {
    lastListeners.add(setId);
    return () => { lastListeners.delete(setId); };
  }, []);
  return id;
}
function rememberEditor(id: string) {
  setPref(LAST, id);
  lastListeners.forEach((listener) => listener(id));
}

export const markOf = (row: Pick<Editor, "mark" | "id">): string => row.mark || row.id.slice(0, 2);

// Whether a program opens `file` (a name or a path), by its extension; "*" opens anything.
function canOpen(row: Pick<Editor, "opens">, file: string | null | undefined): boolean {
  const opens = row.opens || [];
  if (opens.includes("*")) return true;
  const name = folderName(file || "");
  const dot = name.lastIndexOf(".");
  return dot > 0 && opens.includes(name.slice(dot).toLowerCase());
}

// Which image a program opens: a render's or a library entry's id, or a frame of the pick grid.
export type OpenTarget = Omit<BodyOf<"openInEditor">, "editor">;

type OpenInProps = { target: OpenTarget; file?: string | null; label?: string; wide?: boolean };

// The programs offered for `file` and the one to start from (the one used last); `open(id)`
// starts one on a copy and says so.
export function useOpenIn(target: OpenTarget, file: string | null | undefined) {
  const rows = useEditors();
  const showBanner = useBanner();
  const remembered = useLastEditor();
  const offered = (rows || []).filter((row) => row.found && row.shown && canOpen(row, file));
  const last = offered.find((row) => row.id === remembered) || offered[0];
  const open = (id: string) => {
    const chosen = offered.find((row) => row.id === id);
    if (!chosen) return;
    rememberEditor(id);
    api.editors
      .open({ editor: id, ...target })
      .then((answer) => showBanner.done(t("opened a copy in {editor}", { editor: answer.editor })))
      .catch((error) => showBanner.error(error));
  };
  return { offered, last, open };
}

// `target` says which image: { kind: "render" | "library", id } or { kind: "pick", index }; `file`
// is its file's name or path, for which programs open it. With `wide` it is a labelled button for a panel's foot, not the bare icon of a tile. It only
// opens: the workbench's own actions on the picture and remove are the ItemMenu beside it.
export function OpenIn({ target, file, label = t("open in another program"), wide = false }: OpenInProps): JSX.Element | null {
  const { offered, last, open } = useOpenIn(target, file);
  if (offered.length === 0) return null;
  // A click or double click here is about the editor, not the tile or frame under it.
  const apart = (event: MouseEvent) => event.stopPropagation();
  const icon = <IconExternal size="md" />;
  if (offered.length === 1) {
    const copyIn = t("open a copy in {editor}", { editor: last.name });
    return <span class="open-in" onClick={apart} onDblClick={apart}>
      {wide
        ? <button type="button" class="btn tonal" aria-label={copyIn} title={copyIn} onClick={() => open(last.id)}>{icon}{" " + t("open in {editor}", { editor: last.name })}</button>
        : <IconButton icon={IconExternal} label={copyIn} onClick={() => open(last.id)} />}
    </span>;
  }
  const items: MenuItem[] = offered.map((row) => ({ id: row.id, label: row.name, mark: markOf(row), on: row.id === last.id }));
  return <span class="open-in" onClick={apart} onDblClick={apart}>
    <MenuButton icon={wide ? null : icon} label={wide ? <>{icon} {t("open in")}</> : label}
      title={t("open a copy in another program")} items={items} onPick={open} />
  </span>;
}
