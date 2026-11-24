// Settings › programs (canvas "Settings redesign" 2026-10-26, 5B): one row per image editor the
// server knows, found or not; a found one shows where and a switch for whether it is offered,
// and each has a menu: detect again, choose its program… (FolderField, picking a program the
// way every file is picked), use the one found. "detect all" in the section's head looks again
// for every one not found. Each applies as it is made.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { Switch } from "../ui/toggles.js";
import { MenuButton } from "../ui/menus.js";
import { IconCheck, IconFolder, IconMore, IconRefresh } from "../ui/icons.js";
import { editorsChanged, editorsInfo, markOf, useEditors } from "../shared/open_in.js";
import { FolderField, useFolder } from "../shared/folder_browser.js";
import { useAction } from "../ui/action.js";
import { t, tn } from "../lib/i18n.js";

type Editor = Schema<"Editor">;
type Editors = Schema<"Editors">;
type Apply = (answer: Editors) => void;

// What a program is offered for, on its name: the extensions it opens.
const opensText = (row: Editor): string => ((row.opens || []).includes("*")
  ? t("opens any file")
  : t("opens {types}", { types: (row.opens || []).join(" ") }));

// The row's ⋯ menu: detect again, choose by hand, and back to the one found once one was set.
const rowMenu = (row: Editor): MenuItem[] => [
  { id: "detect", label: t("detect again"), icon: <IconRefresh size="sm" /> },
  { id: "choose", label: t("choose its program…"), icon: <IconFolder size="sm" /> },
  ...(row.set_path && row.found ? [{ id: "found", label: t("use the one found"), icon: <IconCheck size="sm" /> }] : []),
];

type RowProps = { row: Editor; apply: Apply };

function Row({ row, apply }: RowProps): JSX.Element {
  const { busy, run: act } = useAction();
  const [choosing, setChoosing] = useState(false);
  // Whether a detect has already come up empty, so the row can say "still not" rather than stay silent.
  const [tried, setTried] = useState(false);
  const detect = () =>
    act(() => api.editors.scanOne(row.id), {
      onDone: (answer: Editors) => { setTried(true); apply(answer); },
      say: (answer: Editors) => (answer.editors.find((r) => r.id === row.id)?.found
        ? t("{name}: found", { name: row.name }) : t("{name}: not found", { name: row.name })),
    });
  const setPath = (path: string | null) => act(() => api.editors.setPath(row.id, path), {
    onDone: (answer: Editors) => { setChoosing(false); apply(answer); },
    say: path ? t("{name}: using {path}", { name: row.name, path }) : null,
  });
  const pick = (id: string) => (id === "detect" ? detect() : id === "choose" ? setChoosing(true) : setPath(null));
  return (
    <>
      <div class={"prog-row" + (row.found ? "" : " missing")}>
        <span class="dd-mark" aria-hidden="true">{markOf(row)}</span>
        <span class="prog-name" title={opensText(row)}>{row.name}</span>
        <Where row={row} busy={busy} tried={tried} />
        {row.found
          ? <Switch ariaLabel={t("offer {name} in the open-in menus", { name: row.name })} checked={row.shown}
              onChange={(e) => act(() => api.editors.setShown(row.id, (e.currentTarget as HTMLInputElement).checked), { onDone: apply })} />
          : <span></span>}
        <MenuButton icon={<IconMore size="md" />} label={t("more for {name}", { name: row.name })}
          disabled={busy} items={rowMenu(row)} onPick={pick} />
      </div>
      {choosing && <ChooseProgram row={row} busy={busy} onUse={setPath} onCancel={() => setChoosing(false)} />}
    </>
  );
}

// Where the program is, or why there is none: set by hand and gone, still looking, not found.
function Where({ row, busy, tried }: { row: Editor; busy: boolean; tried: boolean }): JSX.Element {
  if (row.found) {
    return (
      <span class="prog-path" title={row.path ?? undefined}>{row.path}{row.source === "set" ? t(" (set by hand)") : ""}</span>
    );
  }
  return (
    <span class="prog-path missing">{row.set_path ? t("{path} is gone; ", { path: row.set_path }) : ""}{busy ? t("detecting…")
      : tried ? t("still not in the usual places") : t("not found")}</span>
  );
}

type ChooseProgramProps = {
  row: Editor;
  busy: boolean;
  onUse: (path: string) => void;
  onCancel: () => void;
};

// Choosing a program by hand: the path, choose files… for the folders and programs under it.
function ChooseProgram({ row, busy, onUse, onCancel }: ChooseProgramProps): JSX.Element {
  const [path, setPath] = useState(row.set_path || "");
  const folder = useFolder("program", { value: path, onChange: setPath });
  return (
    <div class="prog-choose">
      <FolderField folder={folder} name={t("{name} program path", { name: row.name })} onFile={setPath} chosen={path}
        className="set-browse" />
      <div class="set-folder-foot">
        <button type="button" class="btn small text" onClick={onCancel}>{t("cancel")}</button>
        <button type="button" class="btn small filled" disabled={busy || !path.trim()} onClick={() => onUse(path.trim())}>{t("use this program")}</button>
      </div>
    </div>
  );
}

// The section head's "detect all": looks again for every program not found, one after another.
export function DetectAll(): JSX.Element | null {
  const rows: Editor[] | null = useEditors();
  const { busy, run } = useAction();
  const missing = (rows || []).filter((r) => !r.found);
  const all = () => run(
    () => missing.reduce<Promise<Editors | null>>((last, r) => last.then(() => api.editors.scanOne(r.id)), Promise.resolve(null)),
    {
      onDone: (answer: Editors | null) => answer && editorsChanged(answer),
      say: (answer: Editors | null) => {
        const now = answer ? answer.editors.filter((r) => missing.some((m) => m.id === r.id) && r.found).length : 0;
        return now ? tn(now, "found one more program", "found {n} more programs") : t("none of the missing programs turned up");
      },
    },
  );
  if (!rows) return null;
  return (
    <button type="button" class="btn small tonal" disabled={busy || missing.length === 0} onClick={all}>
      <IconRefresh size="sm" /> {busy ? t("detecting…") : t("detect all")}</button>
  );
}

export function ProgramsSection(): JSX.Element | null {
  const rows: Editor[] | null = useEditors();
  if (rows === null) return null;
  const { file, problems }: { file: string; problems: string[] } = editorsInfo();
  return (
    <>
      {problems.map((problem) => <p class="set-problem" role="alert" key={problem}>{problem}</p>)}
      <div class="set-group prog-table" role="group" aria-label={t("programs")}>
        {rows.map((row) => <Row key={row.id + (row.set_path || "")} row={row} apply={editorsChanged} />)}
      </div>
      <p class="set-foot">{rows.some((r) => r.found)
        ? t("only the programs found, and switched on, are offered to open a copy, each for the files it opens.")
        : t("no program was found, so the open-in buttons stay hidden. detect one after installing it, or choose its program.")}
        {file ? t(" to add a program or a folder to search, edit {file}, then detect all.", { file }) : ""}</p>
    </>
  );
}
