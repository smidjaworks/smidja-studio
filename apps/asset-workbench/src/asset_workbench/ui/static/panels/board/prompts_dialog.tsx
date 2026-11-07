// "prompts…" (make.tsx, idea board canvas 2026-10-25, M): what the writer reads of a group or a
// selection (its pictures described first, its notes, its colours, its relations, the board's loose
// notes), how many prompts, for which pipeline and into which tab. The tab is opened (or made)
// first, the writer writes into it, and the prompts are kept there.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { plural } from "../../lib/format.js";
import { useAction } from "../../ui/action.js";
import { Check } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { NumberField } from "../../ui/fields.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { useProgress } from "../../state/progress.js";
import { kindOf } from "../../shared/pipeline_kind.js";
import { targetModelOf } from "../../lib/media.js";
import type { Workflow } from "../../shared/pipelines_model.js";
import type { BoardDoc, MadeLink } from "./model.js";
import { describePictures, isCancelled } from "./make.js";
import type { GenerateTabs, Track } from "./make.js";
import { describedOf, ideaOf, partsOf, scopeName } from "./making.js";
import type { Parts, Scope } from "./making.js";
import { t, tn } from "../../lib/i18n.js";

const MAX_COUNT = 50;

type ReadKey = "pictures" | "notes" | "colours" | "relations" | "loose";
type Reads = Record<ReadKey, boolean>;

const pipelinesOf = (workflows: ReadonlyArray<Workflow>): Workflow[] => workflows.filter((workflow) => workflow.type !== "text");
const titleOfPipeline = (workflow: { title?: string | null; name?: string; ref: string }): string =>
  (workflow.title || workflow.name || workflow.ref).replace(/\.json$/, "");

export type PromptsDialogProps = {
  doc: BoardDoc;
  scope: Scope;
  tabs: GenerateTabs | null;
  workflows: ReadonlyArray<Workflow>;
  onMade: (link: MadeLink, answer: GenerateTabs | null, thenOpen: boolean) => void;
  onClose: () => void;
};

// The parts the writer reads, each a tick with what it holds.
function readsOf(parts: Parts): [ReadKey, string][] {
  const notes = parts.notes.length === 1
    ? t("the note: \"{text}…\"", { text: parts.notes[0].text.trim().slice(0, 40) }) : tn(parts.notes.length, "{n} note", "{n} notes");
  const rows: [ReadKey, string | false][] = [
    ["pictures", parts.pictures.length > 0 && tn(parts.pictures.length, "{n} picture, described first", "{n} pictures, described first")],
    ["notes", parts.notes.length > 0 && notes],
    ["colours", parts.colours.length > 0 && tn(parts.colours.length, "{n} colour, as the palette", "{n} colours, as the palette")],
    ["relations", parts.relations.length > 0 && tn(parts.relations.length, "{n} relation", "{n} relations")],
    ["loose", parts.loose.length > 0 && t("the board's loose notes ({n})", { n: parts.loose.length })],
  ];
  return rows.filter((row): row is [ReadKey, string] => !!row[1]);
}

type WriteOptions = { parts: Parts; read: Reads; name: string; into: string; pipeline: string; count: number; target: string };

// The prompts written: the pictures described, the tab opened (or made), the writer's prompts kept;
// the made link, the tabs as they now are, or null when the person took it off the line.
async function writePrompts(track: Track, setStep: (step: string) => void, options: WriteOptions): Promise<[MadeLink, GenerateTabs] | null> {
  const { parts, read, name, into, pipeline, count, target } = options;
  setStep(read.pictures && parts.pictures.length ? t("describing the pictures…") : t("writing…"));
  const said = read.pictures ? await describePictures(track, parts.pictures) : {};
  // The tab is opened (or made) first: the writer writes into the active one.
  const tabs = into === "new" ? await api.generate.newTab("blank", { pipeline }) : await api.generate.openTab(into);
  const tabId = tabs.active;
  setStep(t("writing…"));
  const existing = into === "new" ? null : (await api.prompts.read()).prompts;
  const idea = ideaOf({
    name,
    notes: [...(read.notes ? parts.notes : []), ...(read.loose ? parts.loose : [])],
    described: describedOf(parts.pictures, said),
    relations: read.relations ? parts.relations : [],
    colours: read.colours ? parts.colours : [],
    colourNames: parts.colourNames,
  });
  // The body leaves out axes and temperature; the server fills their defaults (hence the cast).
  const answer = await track(tn(count, "writing {n} prompt from the board", "writing {n} prompts from the board"),
    (id) => api.prompts.generate({ idea, count, target_model: target, existing } as BodyOf<"writePrompts">, id), { stage: "prompts", tab: tabId });
  if (isCancelled(answer)) return null;
  await api.prompts.save();
  return [{ kind: "prompts", label: `${plural(answer.added, "prompt")} · tab ${tabId}`, tab: tabId }, tabs];
}

// What the dialog holds: the ticks, how many, into which tab, for which pipeline; why it cannot
// write yet, and the write.
function usePromptsDialog({ doc, scope, tabs, workflows, onMade }: PromptsDialogProps) {
  const track = useProgress();
  const parts = partsOf(doc, scope);
  const name = scopeName(scope);
  const pipelines = pipelinesOf(workflows);
  const open = tabs?.tabs || [];
  const active = open.find((tab) => tab.id === tabs?.active);
  const [read, setRead] = useState<Reads>({ pictures: parts.pictures.length > 0, notes: true, colours: true, relations: true, loose: false });
  const [count, setCount] = useState<string | number>(6);
  const [into, setInto] = useState("new");
  const [pipeline, setPipeline] = useState(active?.pipeline || pipelines[0]?.ref || "");
  const [step, setStep] = useState("");
  const action = useAction({ inline: true });
  const tab = open.find((each) => each.id === into);
  const chosen = pipelines.find((workflow) => workflow.ref === (tab ? tab.pipeline : pipeline));
  const target = targetModelOf(kindOf(chosen?.type)) || "qwen";
  const hasAnything = (read.pictures && parts.pictures.length) || (read.notes && parts.notes.length) ||
    (read.colours && parts.colours.length) || (read.relations && parts.relations.length) || (read.loose && parts.loose.length) || name;
  const howMany = Math.max(1, Math.min(MAX_COUNT, Number(count) || 1));
  const why = !hasAnything ? t("there is nothing here to write from")
    : into === "new" && !pipeline ? t("choose a pipeline: there is none yet")
    : tab && !tab.pipeline ? t("that tab has no pipeline yet") : "";
  const write = (thenOpen: boolean) => action.run(async () => {
    const made = await writePrompts(track, setStep, { parts, read, name, into, pipeline, count: howMany, target });
    if (made) onMade(made[0], made[1], thenOpen);
  });
  return { parts, name, pipelines, open, read, setRead, count, setCount, into, setInto, pipeline, setPipeline, step, action, target, howMany, why, write };
}

type PromptsState = ReturnType<typeof usePromptsDialog>;

// How many, into which tab, and (a new one) for which pipeline.
function PromptsWhere({ dialog }: { dialog: PromptsState }): JSX.Element {
  const { count, setCount, into, setInto, open, pipelines, pipeline, setPipeline, action } = dialog;
  const busy = action.busy;
  const tabOptions: Choice[] = [["new", t("a new tab")], ...open.map((one): Choice => [one.id, t("tab {id}", { id: one.id }),
    one.pipeline ? titleOfPipeline(pipelines.find((workflow) => workflow.ref === one.pipeline) || { ref: one.pipeline }) : t("no pipeline")])];
  return (
    <div class="bd-make-row">
      <NumberField label={t("how many")} value={count} min={1} max={MAX_COUNT} disabled={busy} onInput={(e) => setCount(e.currentTarget.value)} />
      <label class="handoff-field"><span class="cap">{t("into")}</span>
        <SelectBox label={t("into tab")} value={into} disabled={busy} options={tabOptions}
          onChange={(e) => setInto(e.currentTarget.value)} /></label>
      {into === "new" && <label class="handoff-field grow"><span class="cap">{t("for")}</span>
        <SelectBox label={t("pipeline")} value={pipeline} disabled={busy || !pipelines.length} placeholder={t("no pipelines yet")}
          options={pipelines.map((workflow): Choice => [workflow.ref, titleOfPipeline(workflow)])} onChange={(e) => setPipeline(e.currentTarget.value)} /></label>}
    </div>
  );
}

export function PromptsDialog(props: PromptsDialogProps): JSX.Element {
  const { scope, onClose } = props;
  const dialog = usePromptsDialog(props);
  const { parts, name, read, setRead, step, action, target, howMany, why, write } = dialog;
  const { busy, problem } = action;
  const reads = readsOf(parts);
  const prompts = tn(howMany, "{n} prompt", "{n} prompts");
  return (
    <Dialog label={t("prompts from the board")} className="bd-make-dialog" locked={busy} onClose={onClose}>
      <DialogHeader title={t("prompts from {what}", { what: name || tn(scope.things.length, "{n} thing", "{n} things") })} disabled={busy} onClose={onClose} />
      <div class="dialog-body bd-make">
        <div class="handoff-field"><span class="cap">{t("the writer reads")}</span>
          {reads.length ? reads.map(([key, label]) => <Check key={key} label={label} checked={read[key]} disabled={busy}
            onChange={() => setRead((was) => ({ ...was, [key]: !was[key] }))} />)
            : <span class="hint">{t("only the name: put notes or pictures in it first")}</span>}
        </div>
        <PromptsWhere dialog={dialog} />
        <span class="hint">{read.pictures && parts.pictures.length ? t("Each picture is described by the describe pipeline, then the writer writes {prompts} for {target}; they wait in the tab's prompts step.", { prompts, target })
          : t("The writer writes {prompts} for {target}; they wait in the tab's prompts step.", { prompts, target })}</span>
        {problem && <div class="note-error" role="alert">{problem}</div>}
      </div>
      <div class="dialog-footer">
        <span class="hint grow">{busy ? step : why}</span>
        <button type="button" class="btn text" disabled={busy} onClick={onClose}>{t("cancel")}</button>
        <button type="button" class="btn tonal" disabled={busy || !!why} onClick={() => write(false)}>{t("write, stay here")}</button>
        <button type="button" class="btn filled" disabled={busy || !!why} onClick={() => write(true)}>{t("write, open in generate")}</button>
      </div>
    </Dialog>
  );
}
