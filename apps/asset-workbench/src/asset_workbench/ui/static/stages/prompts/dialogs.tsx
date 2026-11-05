// What opens over the prompts step (prompts.tsx): my own, removing the rows selected, the saved
// prompts' drawer, a row's refine panel, the pictures to write clip prompts from or a row's
// picture, and describing a picture for the anchor.

import type { JSX } from "preact";
import { t, tn } from "../../lib/i18n.js";
import { RemoveDialog } from "../../shared/remove_dialog.js";
import { SourcesPicker } from "../../shared/sourcespicker.js";
import { ImagePicker } from "../../shared/imagepicker.js";
import { isPicture } from "../../shared/pipeline_kind.js";
import { DescribeDialog } from "./describe_dialog.js";
import { OwnPromptsDialog } from "./own_prompts.js";
import { RefinePanel } from "./refine_panel.js";
import { PromptLibrary } from "./prompt_library.js";
import type { PromptsStageState } from "./use_stage.js";

type StageProps = { stage: PromptsStageState };

function RemovePrompts({ stage }: StageProps): JSX.Element | null {
  const { removing, setRemoving, setSelected } = stage.table;
  if (!removing) return null;
  return <RemoveDialog what={tn(removing.length, "{n} prompt", "{n} prompts")}
    action={tn(removing.length, "remove {n} prompt", "remove {n} prompts")}
    stays={t("Their renders stay in assets, and saved prompts are not touched.")}
    onConfirm={() => { stage.batch.setRows((now) => now.filter((row) => !removing.includes(row.rid as string))); setSelected(new Set()); }}
    onClose={() => setRemoving(null)} />;
}

function Library({ stage }: StageProps): JSX.Element | null {
  const { saved, batch, dialogs, acts } = stage;
  if (!dialogs.isLibraryOpen) return null;
  const editing = batch.rows.map((row, i) => (row.editing ? i : -1)).filter((i) => i >= 0);
  return <PromptLibrary count={saved.saved.total} revision={saved.revision} styles={saved.styles} rules={stage.line.rules}
    hasPrompts={batch.rows.some((row) => !row.culled)} replaceable={editing.length === 1}
    onSaveStyle={saved.saveStyle} onAddToRules={saved.addToRules} onAppendToAll={saved.appendToAll} onRemoveStyle={saved.removeStyle}
    onInsert={saved.insertSaved} onRemove={saved.removeSaved} onUntag={saved.untagSaved}
    onReplace={(entry) => editing.length === 1 && acts.editRow(editing[0], entry.prompt, entry.lyrics ? { lyrics: entry.lyrics } : {})}
    onClose={() => dialogs.setLibraryOpen(false)} />;
}

function Refine({ stage }: StageProps): JSX.Element | null {
  const { refineAt, refineRid, setRefineRid, applyRefined, saveRefine } = stage.refine;
  if (refineAt < 0) return null;
  return <RefinePanel key={refineRid} row={stage.batch.rows[refineAt]} slot={stage.rr.states[refineAt].slot}
    rules={stage.line.rules} onUse={(text, refine) => applyRefined(refineAt, text, refine)}
    onSave={(refine) => saveRefine(refineAt, refine)} onClose={() => setRefineRid(null)} />;
}

// The pictures to write clip prompts from, or another picture for one row.
function Pictures({ stage }: StageProps): JSX.Element | null {
  const { clips, batch, dialogs } = stage;
  const { picking, setPicking, images, keep, showError } = clips;
  if (picking === "clips") {
    return <SourcesPicker images={images} initial={clips.clipPics} keep={keep} onError={showError}
      onUse={(ids) => { clips.setClipPics(ids); setPicking(null); }} onClose={() => setPicking(null)} />;
  }
  if (typeof picking !== "number" || !batch.rows[picking]) return null;
  const take = (id: string) => { dialogs.changePicture(picking, id); setPicking(null); };
  return <ImagePicker images={images.filter(isPicture)}
    title={t("choose the picture prompt {n} starts from", { n: picking + 1 })}
    current={batch.rows[picking].source && batch.rows[picking].source?.render_id}
    onPick={take}
    onLibrary={(item) => keep.keepLibrary(item).then((picture) => take(picture.id)).catch(showError)}
    onTake={(file) => file && keep.keepFile(file).then((picture) => take(picture.id)).catch(showError)}
    onClose={() => setPicking(null)} />;
}

// Every dialog the step can have open; each draws nothing while it is shut.
export function PromptsDialogs({ stage }: StageProps): JSX.Element {
  const { dialogs, batch, from } = stage;
  return <>
    {dialogs.isOwnOpen && <OwnPromptsDialog rows={batch.rows} knownTags={stage.knownTags} onAdd={dialogs.addFromDialog}
      onClose={() => dialogs.setOwnOpen(false)} />}
    <RemovePrompts stage={stage} />
    <Library stage={stage} />
    <Refine stage={stage} />
    <Pictures stage={stage} />
    {from.describeOpen && <DescribeDialog initial={from.describeOpen === "again" ? batch.reference : null}
      onInsert={from.insertDescribed} onClose={() => from.setDescribeOpen(null)} />}
  </>;
}
