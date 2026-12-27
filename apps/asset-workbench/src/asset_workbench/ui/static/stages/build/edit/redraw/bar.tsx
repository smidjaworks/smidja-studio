// The bar under the frame *with AI* (the ask bar, shared/ask_bar.tsx): it asks what should change
// and on which frames; while they render it says how far they are; and once they are in it
// compares them with the frames they were made from and saves the ones used as the set's next
// version. Nothing is saved before that.

import type { JSX } from "preact";
import { useState } from "../../../../vendor/hooks.module.js";
import { AddReference, AskFrame, AskGo, AskHowChip, AskWords } from "../../../../shared/ask_bar.js";
import { AskHow } from "../../../../shared/ask_how.js";
import { EDIT_MODE } from "../../../../shared/edit_modes.js";
import type { EditPicture } from "../../../../shared/edit_modes.js";
import { bodyOf, useEditForm } from "../../../../shared/edit_pictures.js";
import type { EditForm } from "../../../../shared/edit_pictures.js";
import { SlotPicker } from "../../../../shared/edit_slots.js";
import { useComfyDown } from "../../../../state/comfy.js";
import { GoToPipelines } from "../../../../shared/pipeline_needs.js";
import { IconChevronLeft, IconChevronRight } from "../../../../ui/icons.js";
import { IconButton } from "../../../../ui/icon_button.js";
import { Check, Segmented, checkedOf } from "../../../../ui/toggles.js";
import { t, tn } from "../../../../lib/i18n.js";
import { createDrafts } from "../../../../lib/unsaved.js";
import type { Editor } from "../editor.js";
import { newSetName } from "../editor_panel.js";
import { SaveSplitButton } from "../new_set_menu.js";
import { routes } from "../routes.js";
import { MAX_FRAMES } from "./redraw.js";
import type { Redraw } from "./redraw.js";
import { WayMark } from "./way_switch.js";

type BarProps = { editor: Editor; redraw: Redraw };
type Scope = "one" | "checked" | "all";

// The words typed last for a set, kept while the page is open: they outlive a save and a look by hand.
const redrawWords = createDrafts<{ instruction: string }>({ asks: () => false });

// Which frames go: the one shown, the checked when two or more are, or all.
function useScope(e: Editor) {
  const [chosen, setScope] = useState<Scope>("one");
  const checked = [...e.checked].sort((a, b) => a - b);
  const hasChecked = checked.length > 1 && checked.length < e.frames.length;
  const scope: Scope = chosen === "checked" && !hasChecked ? "one" : chosen;
  const frames = scope === "one" ? [e.active] : scope === "checked" ? checked : e.frames.map((frame) => frame.index);
  const tooMany = (count: number) => (count > MAX_FRAMES ? { disabled: true, title: t("at most {n} frames at once; check the ones to send", { n: MAX_FRAMES }) } : {});
  const options: Segment[] = [
    { value: "one", label: t("this frame") },
    ...(hasChecked ? [{ value: "checked", label: t("checked ({n})", { n: checked.length }), ...tooMany(checked.length) }] : []),
    ...(e.frames.length > 1 ? [{ value: "all", label: t("all {n}", { n: e.frames.length }), ...tooMany(e.frames.length) }] : []),
  ];
  return { scope, setScope, options, frames };
}

// The edit form every ask bar has, on the frames: several are sent once each with one seed, so
// they stay alike; one is sent as many times as "pictures" says.
function useFramesForm(e: Editor, frames: number[]): EditForm {
  const set = e.version?.set ?? "";
  const pictures: EditPicture[] = frames.map((index) => ({ key: String(index), thumb: routes.sourceUrl(index, 128, e.stage.revision) }));
  // The new frames go back among the set's others, so they keep the set's background.
  const sent = { instruction: lastSent(e, "instruction") };
  const form = useEditForm(pictures, EDIT_MODE, { ...sent, ...redrawWords.of(set, sent) }.instruction, { keeps: true });
  const each = frames.length > 1 ? 1 : form.seeds;
  return { ...form, seeds: each, total: frames.length * each, setInstruction: (words) => { redrawWords.keep(set, { instruction: words }, sent); form.setInstruction(words); } };
}

// What the last ask was sent with: its words, and the pipeline another go renders with.
const lastSent = (e: Editor, what: "instruction" | "workflow"): string => {
  const { asks } = e.redraw.state;
  return String(asks[asks.length - 1]?.body[what] ?? "");
};

function AskFrames({ editor: e, redraw }: BarProps): JSX.Element {
  const { scope, setScope, options, frames } = useScope(e);
  const form = useFramesForm(e, frames);
  const [isHowOpen, setHowOpen] = useState(false);
  const isDown = useComfyDown({ pipeline: form.workflow });
  const isReady = form.isReady && !redraw.isSending && !e.busy;
  const begin = () => {
    if (!isReady || isDown) return;
    const { images: _images, ...body } = bodyOf(form, []);
    redraw.send(body, frames, form.seeds);
  };
  return (
    <>
      {isHowOpen && !isDown && <AskHow form={form} isOneEach={frames.length > 1} />}
      {redraw.failed && <p class="ask-note ask-down" role="alert">{t("the redraw failed: {why}", { why: redraw.failed })}</p>}
      {form.edits && !form.edits.length && <p class="ask-note">{t("needs a pipeline that takes a picture")} <GoToPipelines /></p>}
      <AskFrame pictures={[]} onBack={null} label={t("redraw with AI")}
        words={<AskWords form={form} isPrompt={false} isNext={false} isFocused onWords={() => {}} onEnter={begin} />}>
        <WayMark way="ai" />
        {options.length > 1 && <Segmented label={t("frames")} value={scope} onChange={setScope} options={options} />}
        <span class="grow"></span>
        <AddReference form={form} />
        {!isDown && <AskHowChip form={form} isOpen={isHowOpen} onToggle={() => setHowOpen(!isHowOpen)} />}
        <AskGo total={form.total} isReady={isReady} isDown={isDown} pipeline={form.workflow} onGo={begin} />
      </AskFrame>
      <SlotPicker state={form.pictureSlots} />
    </>
  );
}

function Rendering({ redraw }: BarProps): JSX.Element {
  const total = redraw.running.reduce((sum, { run }) => sum + run.total, 0);
  const made = redraw.running.reduce((sum, { run }) => sum + run.ids.length, 0);
  return (
    <AskFrame pictures={[]} onBack={null} label={t("redraw with AI")}>
      <WayMark way="ai" />
      <b class="ask-said" role="status">{tn(total, "rendering {n} frame", "rendering {n} frames")}{made > 0 ? " · " + t("{n} ready", { n: made }) : ""}</b>
      <span class="hint grow">{t("you can go back to by hand while it works")}</span>
      <button type="button" class="btn text" onClick={redraw.stop}>{t("stop")}</button>
    </AskFrame>
  );
}

// The new frames made for the frame shown: one after another when there are several, and whether
// the one looked at is used.
function ThisFrame({ editor: e, redraw }: BarProps): JSX.Element | null {
  const ids = redraw.results.get(e.active);
  if (!ids) return <span class="hint">{t("frame {n} was not redrawn", { n: e.active + 1 })}</span>;
  const at = ids.indexOf(redraw.looked.get(e.active) ?? "");
  const step = (by: number) => { redraw.setView("after"); redraw.pick(ids[(at + by + ids.length) % ids.length]); };
  return (
    <>
      {ids.length > 1 && <span class="ask-step" role="group" aria-label={t("the new frames for frame {n}", { n: e.active + 1 })}>
        <IconButton icon={IconChevronLeft} label={t("the one before")} onClick={() => step(-1)} />
        <span>{t("{n} of {count}", { n: at + 1, count: ids.length })}</span>
        <IconButton icon={IconChevronRight} label={t("the next one")} onClick={() => step(1)} />
      </span>}
      <Check label={t("use frame {n}", { n: e.active + 1 })} title={t("off: the frame stays as it was")} checked={redraw.isUsed}
        onChange={(event) => redraw.setUsed(checkedOf(event))} />
    </>
  );
}

function Choosing({ editor: e, redraw }: BarProps): JSX.Element {
  const { results, used, isSending, isDropping } = redraw;
  const isBusy = e.busy || isSending || isDropping;
  const isDown = useComfyDown({ pipeline: lastSent(e, "workflow") });
  const label = tn(used.size, "use {n} frame", "use {n} frames");
  return (
    <AskFrame pictures={[]} onBack={null} label={t("the new frames")}>
      <WayMark way="ai" />
      <b class="ask-said" role="status">{tn(results.size, "{n} new frame", "{n} new frames")}</b>
      <Segmented label={t("show")} value={redraw.view} onChange={redraw.setView} options={[["before", t("before")], ["after", t("after")]]} />
      <ThisFrame editor={e} redraw={redraw} />
      <span class="grow"></span>
      <button type="button" class="btn text" disabled={isBusy || isDown} title={t("asked the same way, with another seed")} onClick={redraw.again}>{t("frame {n} again", { n: e.active + 1 })}</button>
      <button type="button" class="btn text" disabled={isBusy} title={t("the set stays as it is; they go to dropped in assets")} onClick={redraw.drop}>{t("drop them")}</button>
      <SaveSplitButton disabled={isBusy || !used.size} MenuButton={e.MenuButton || null} onClick={redraw.use}
        label={(choice) => (!choice ? label : choice.how === "replace" ? t("{what} · replace v{n}", { what: label, n: choice.current }) : t("{what} · save v{n}", { what: label, n: choice.next }))}
        onNewSet={() => e.setNewSetAsk({ body: redraw.body, name: newSetName(e, "redraw") })} />
    </AskFrame>
  );
}

const PHASES = { ask: AskFrames, busy: Rendering, choose: Choosing };

export function RedrawBar(props: BarProps): JSX.Element {
  const Phase = PHASES[props.redraw.phase];
  return <div class="ask-dock"><Phase {...props} /></div>;
}
