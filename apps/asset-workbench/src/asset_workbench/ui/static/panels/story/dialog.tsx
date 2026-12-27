// A step's dialog page (story canvas 2026-10-29, 3E with 3F beside it): the screenplay is where
// the lines are written, the flow (flow.tsx) is read from it. Opened from a step's unfolded
// row (`?dialog=<id>`); the crumb goes back to the quest.
//
// The script (script.tsx) is a column of rows, one line each, drawn by its kind: a character's
// words under the speaker's name with the expression and cue as chips; a state change on a rule
// (▣ ♪ 🔊); a choice's option in the choice colour with where it goes; a label as a rule across
// the column; a jump; the end with what it gives. What a row owes rides on it as a warn chip (a
// speaker the catalog has no character for, no portrait, a background with no picture, an area or
// a dialog the catalog lacks). A click on a row turns it into its text (`Name (expression, intent) [cue]:
// words` and the rest of the grammar; features/catalog/dialog_script.py reads it): Enter keeps it and
// opens a new row under it, Escape leaves it, leaving the field keeps a change, and a line that is
// refused stays in its field. The row at the foot
// adds lines at the end; × on a row takes it out. The flow view is the Segmented *script · flow*
// (kept in the address, `?view=flow`); *flow beside* keeps the flow at the script's side, the block
// under the row being edited lit in both, a click on a block landing in the script.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { t, tn } from "../../lib/i18n.js";
import { placeHref, setHashParams, useHashParam } from "../../lib/route.js";
import { useAnswer, useInOrder, useLatest } from "../../lib/hooks.js";
import * as api from "../../lib/api.js";
import { joined } from "../../lib/format.js";
import { goneOr, refusedBy, useBanner } from "../../ui/banner.js";
import { Segmented } from "../../ui/toggles.js";
import { Chip } from "../../ui/chip.js";
import { CouldNotLoad, Loading } from "../../ui/empty.js";
import { IconLink, IconPencil, IconQuote } from "../../ui/icons.js";
import { ItemMenu } from "../../shared/item_menu.js";
import { RemoveDialog } from "../../shared/remove_dialog.js";
import { OwedChip, OwedStrip } from "../../shared/owed.js";
import { makeOwed, stagingWords } from "./model.js";
import type { DialogLine, DialogView } from "./model.js";
import { DialogFlow } from "./flow.js";
import { Script } from "./script.js";
import { StoryTitle } from "./title.js";

// Which block each row is in: the block whose starting row came last before it.
function blocksOf(data: DialogView): Map<string, string | null> {
  const anchors = new Map(data.flow.nodes.filter((node) => node.kind === "block").map((node) => [node.line_id, node.id]));
  const blocks = new Map<string, string | null>();
  let current: string | null = null;
  data.lines.forEach((line) => { if (anchors.has(line.id)) current = anchors.get(line.id) ?? null; blocks.set(line.id, current); });
  return blocks;
}

// The head's count: lines, and the choices, ends and jumps there are.
function countWords(counts: DialogView["counts"]): string {
  return joined(
    tn(counts.lines, "{n} line", "{n} lines"),
    counts.choices > 0 && tn(counts.choices, "{n} choice", "{n} choices"),
    counts.ends > 0 && tn(counts.ends, "{n} end", "{n} ends"),
    counts.jumps > 0 && tn(counts.jumps, "{n} jump", "{n} jumps"),
  );
}

type DialogPageProps = {
  dialogId: string;
  version: number;
  onChanged: () => void;
  onBack: () => void;
  onOpenQuest: (id: string) => void;
  onOpenDialog: (id: string) => void;
};

// The dialog read from the server, the row being edited, the new row opened under a line, the lit
// block, and every change to the lines and the dialog.
function useDialogPage({ dialogId, version, onChanged, onBack }: DialogPageProps) {
  const showBanner = useBanner();
  const asked = useAnswer(() => api.story.dialog(dialogId), [dialogId, version], goneOr(showBanner, onBack));
  const { answer: data, reload: load } = asked;
  const [editing, setEditing] = useState<string | null>(null);
  const [adding, setAdding] = useState<{ after: string } | null>(null);
  const [picked, setPicked] = useState<string | null>(null);
  // Lines typed quickly are saved one after another, so they keep the order they were typed in.
  const inOrder = useInOrder();
  const failed = (e: Error): void => { showBanner.error(e); load(); };
  const refused = refusedBy(showBanner);
  const latest = useLatest(editing);
  // A row's change kept: its editor closes, unless another row was opened meanwhile; Enter goes on
  // to a new row under it.
  const keepLine = (id: string, text: string, goesOn: boolean): Promise<boolean> => inOrder(() => api.story.lines.save({ id, text })).then(() => {
    if (latest.current === id) { setEditing(null); if (goesOn) setAdding({ after: id }); }
    onChanged();
    return true;
  }).catch(refused);
  // A new row kept: the one under a line closes, or with Enter goes on under the line it made.
  const addLine = (text: string, after: string | null, goesOn: boolean): Promise<boolean> =>
    inOrder(() => api.story.lines.save({ dialog_id: dialogId, text, ...(after ? { after } : {}) })).then((made) => {
      setAdding((now) => (now && now.after === after ? (goesOn ? { after: made.id } : null) : now));
      onChanged();
      return true;
    }).catch(refused);
  const landAt = (lineId: string, blockId: string | null): void => {
    setPicked(blockId);
    setEditing(null);
    requestAnimationFrame(() => document.getElementById("line-" + lineId)?.scrollIntoView({ block: "center", behavior: "smooth" }));
  };
  return {
    data, problem: asked.error, reread: load, editing, setEditing, adding, setAdding, picked, setPicked, landAt, keepLine, addLine,
    removeLine: (line: DialogLine) => inOrder(() => api.story.lines.remove(line.id)).then(() => { if (editing === line.id) setEditing(null); onChanged(); }).catch(failed),
    rename: (name: string) => api.story.dialogs.save({ id: dialogId, name }).then(() => onChanged()).catch(failed),
    removeDialog: () => api.story.dialogs.remove(dialogId).then(() => { showBanner.done(t("removed the dialog")); onBack(); }).catch(refused),
  };
}

type PageState = ReturnType<typeof useDialogPage>;

function Crumb({ data, onBack, onOpenQuest }: { data: DialogView; onBack: () => void; onOpenQuest: (id: string) => void }): JSX.Element {
  const { act, quest, step } = data;
  return (
    <div class="story-crumb hint">
      <a href="#/story" onClick={(e) => { e.preventDefault(); onBack(); }}>{t("story")}</a>
      {act && <> › {act.name}</>}
      {quest && <> › <a href={placeHref("story", { quest: quest.id })} onClick={(e) => { e.preventDefault(); onOpenQuest(quest.id); }}>{quest.name}</a></>}
      {step && <> › {t("step {n}", { n: step.position + 1 })}</>}
    </div>
  );
}

type DialogHeadProps = {
  data: DialogView;
  view: string;
  isBeside: boolean;
  onBeside: (isBeside: boolean) => void;
  onRename: (name: string) => unknown;
  onRemove: () => void;
};

function DialogHead({ data, view, isBeside, onBeside, onRename, onRemove }: DialogHeadProps): JSX.Element {
  const [isRenaming, setRenaming] = useState(false);
  const { name } = data.dialog;
  return (
    <div class="story-card-head row gap-10">
      <StoryTitle name={name} label={t("dialog name")} onRename={onRename} isRenaming={isRenaming} onRenaming={setRenaming} />
      {data.step && <span class="chip" title={t("how the step is staged")}>{stagingWords(data.step.staging)}</span>}
      <span class="mono hint">{countWords(data.counts)}</span>
      <OwedChip count={data.owed.length} />
      <span class="grow"></span>
      {view === "script" && <Chip on={isBeside} onClick={() => onBeside(!isBeside)} label={t("flow beside")} title={t("keep the flow at the script's side")}><IconLink size="xs" /> {t("flow beside")}</Chip>}
      <Segmented label={t("view")} value={view} onChange={(next) => setHashParams({ view: next === "flow" ? "flow" : null })}
        options={[
          { value: "script", label: <><IconQuote size="sm" /> {t("script")}</>, title: t("script") },
          { value: "flow", label: <><IconLink size="sm" /> {t("flow")}</>, title: t("flow") },
        ]} />
      <ItemMenu label={t("more for {name}", { name })} items={[{ id: "rename", label: t("rename…"), icon: <IconPencil size="md" />, onPick: () => setRenaming(true) }]} onRemove={onRemove} />
    </div>
  );
}

type DialogBodyProps = {
  data: DialogView; page: PageState; view: string; isBeside: boolean; onChanged: () => void; onOpenDialog: (id: string) => void;
  onRemoveLine: (line: DialogLine) => void;
};

// The script, the flow, or the script with the flow beside it; a block and a row light each other.
function DialogBody({ data, page, view, isBeside, onChanged, onOpenDialog, onRemoveLine }: DialogBodyProps): JSX.Element {
  const blocks = blocksOf(data);
  const lineOf = (nodeId: string): string | undefined => data.flow.nodes.find((node) => node.id === nodeId)?.line_id;
  const flowProps = {
    data, picked: page.picked, onChanged, onOpenDialog,
    onPick: (nodeId: string) => { const lineId = lineOf(nodeId); if (lineId) page.landAt(lineId, nodeId); else page.setPicked(nodeId); },
    onOpenLine: (lineId: string) => { setHashParams({ view: null }); page.landAt(lineId, blocks.get(lineId) ?? null); },
  };
  if (view === "flow") return <DialogFlow {...flowProps} />;
  return (
    <div class={"story-dialog-body" + (isBeside ? " beside" : "")}>
      <Script data={data} blocks={blocks} picked={page.picked} editing={page.editing} adding={page.adding}
        onEdit={(line) => { page.setEditing(line.id); page.setAdding(null); page.setPicked(blocks.get(line.id) ?? null); }}
        onKeep={(line, text, goesOn) => page.keepLine(line.id, text, goesOn)} onLeave={() => page.setEditing(null)} onRemove={onRemoveLine}
        onAdd={page.addLine} onStopAdding={() => page.setAdding(null)} onOpenDialog={onOpenDialog} />
      {isBeside && <div class="story-flow-side"><DialogFlow {...flowProps} beside={true} /></div>}
    </div>
  );
}

export function DialogPage(props: DialogPageProps): JSX.Element {
  const view = useHashParam("view") === "flow" ? "flow" : "script";
  const page = useDialogPage(props);
  const [isBeside, setBeside] = useState(false);
  const [isRemoving, setRemoving] = useState(false);
  const [removingLine, setRemovingLine] = useState<DialogLine | null>(null);
  const { data } = page;
  if (data === null && page.problem) {
    return <div class="story-card"><CouldNotLoad title={t("the dialog could not be read")} error={page.problem} onRetry={page.reread} /></div>;
  }
  if (data === null) return <div class="story-card"><Loading>{t("reading the dialog…")}</Loading></div>;
  return (
    <div class="story-card story-dialog" aria-label={data.dialog.name}>
      <Crumb data={data} onBack={props.onBack} onOpenQuest={props.onOpenQuest} />
      <DialogHead data={data} view={view} isBeside={isBeside} onBeside={setBeside} onRename={page.rename} onRemove={() => setRemoving(true)} />
      <DialogBody data={data} page={page} view={view} isBeside={isBeside} onChanged={props.onChanged} onOpenDialog={props.onOpenDialog}
        onRemoveLine={setRemovingLine} />
      <OwedStrip items={data.owed} onMake={makeOwed} />
      {isRemoving && <RemoveDialog what={data.dialog.name} kind={t("dialog")} goes={[[t("lines"), data.lines.length]]}
        stays={t("The step and the catalog's characters stay.")} onConfirm={page.removeDialog} onClose={() => setRemoving(false)} />}
      {removingLine && <RemoveDialog what={t("line {n}", { n: removingLine.position + 1 })} kind={t("line")}
        onConfirm={() => page.removeLine(removingLine)} onClose={() => setRemovingLine(null)} />}
    </div>
  );
}
