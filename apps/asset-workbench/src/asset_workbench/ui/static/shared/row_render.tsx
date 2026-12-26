// Render from the prompt list: one prompt, or the ones that changed, without going
// through Generate. The settings are the last render's (the server keeps them), so
// the only choices here are which prompts and how many images each. Where each row
// stands is row_render_model.ts's.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { useBanner } from "../ui/banner.js";
import { useProgress } from "../state/progress.js";
import { useComfyDown } from "../state/comfy.js";
import type { ComfyTarget } from "../state/comfy_hosts.js";
import { SelectBox } from "../ui/select.js";
import * as api from "../lib/api.js";
import { Thumb, renderRef } from "./thumb.js";
import { useAnswer } from "../lib/hooks.js";
import { IconButton } from "../ui/icon_button.js";
import { IconPlay } from "../ui/icons.js";
import { STATE_TEXT, rowStates } from "./row_render_model.js";
import type { PromptRow, RenderState, RowState } from "./row_render_model.js";
import { useBackdropDefault } from "../state/backdrop_default.js";
import { SEED_CHOICES } from "./render_options.js";
import { t, tn, tw } from "../lib/i18n.js";



// useProgress()'s track, as a row render puts its prompts on the render line.
type TrackRender = (label: string, run: null,
  options: { stage: string; render: { kind: "prompts"; body: { indices: number[]; count: number; backdrop: string }; host?: string | null } }) => Promise<{ run_image_ids?: string[] | null }>;

// `target`: where the tab's renders go, its pipeline and the ComfyUI asked for (shared/render_host.ts).
type RowRenderOptions = { rows: ReadonlyArray<PromptRow>; target: ComfyTarget; apply: () => Promise<unknown>; onChanged?: (() => void) | null };

// The prompts (by slot) whose render is in the line. Only those wait: the line queues the
// rest behind them, so another row can be sent while one renders. `hold(slots, isOn)` marks them.
function useInLine() {
  const [inLine, setInLine] = useState<Set<number | null>>(() => new Set());
  const hold = (slots: ReadonlyArray<number | null>, isOn: boolean) => setInLine((now) => {
    const next = new Set(now);
    for (const slot of slots) if (isOn) next.add(slot); else next.delete(slot);
    return next;
  });
  return { inLine, hold };
}

// What the stage needs to render from its list: the coverage, a shared image count,
// and the two actions. `apply` commits the list first, so what is rendered is what
// is on screen.
export function useRowRender({ rows, target, apply, onChanged }: RowRenderOptions) {
  const showBanner = useBanner();
  const track: TrackRender = useProgress();
  const [coverage, , load] = useAnswer(() => api.generate.coverage(), []);
  const [per, setPer] = useState(2);
  // For a last render from before backgrounds were asked for; the last render's own wins.
  const backdrop = useBackdropDefault();
  const { inLine, hold } = useInLine();

  const states = rowStates(rows, coverage);
  const todo = states.filter((row) => (row.state === "edited" || row.state === "never") && !inLine.has(row.slot));
  const isReady = Boolean(coverage && coverage.recipe);
  // The rows' render buttons are off while that ComfyUI is down; the place's ComfyNotice says why.
  const isComfyDown = useComfyDown(target);

  const render = (asked: ReadonlyArray<number | null>): Promise<unknown> => {
    const slots = asked.filter((slot) => !inLine.has(slot));
    if (slots.length === 0) return Promise.resolve();
    hold(slots, true);
    return apply()
      // A render belongs to the generate stage, which draws its progress in full. Filed under
      // "prompts" it would be taken for the prompt writer's job and hide the list while it ran.
      // Into the project's render line, behind whatever is already in it.
      .then(() => track(t("rendering"), null, { stage: "generate", render: { kind: "prompts", body: { indices: slots as number[], count: per, backdrop }, host: target.host } }))
      .then((result) => {
        const made = (result.run_image_ids || []).length;
        const wanted = slots.length * per;
        showBanner.done(made === wanted ? tn(made, "rendered {n} image", "rendered {n} images") : t("rendered {n} of {count} images", { n: made, count: wanted }));
        onChanged && onChanged();
      })
      .catch((error) => error.cancelled || showBanner.error(error))
      .then(() => load())
      .finally(() => hold(slots, false));
  };

  return {
    coverage, states, per, setPer, isReady, todo, target, isComfyDown,
    isRendering: (at: number) => inLine.has(states[at]?.slot),
    renderOne: (at: number) => render([states[at].slot]),
    // Several rows at once (the prompts step's selection); a culled or blank one is left out.
    renderSome: (ats: ReadonlyArray<number>) => render(ats.map((at) => states[at]?.slot).filter((slot) => slot != null)),
    renderTodo: () => render(todo.map((row) => row.slot)),
  };
}

export type RowRenderState = ReturnType<typeof useRowRender>;

type StaleNoteProps = { rr: RowRenderState; primary?: boolean };

// The line at the head of the list: how many prompts are behind their renders, and the
// one button that brings them up to date.
// `primary` false draws its button tonal, on a view whose one filled button is another (the
// prompts step's write button).
export function StaleNote({ rr, primary = true }: StaleNoteProps): JSX.Element | null {
  // Before the first render there is nothing to be behind and no settings to reuse.
  if (!rr.isReady || !rr.coverage || !rr.coverage.recipe) return null;
  const changed = rr.todo.filter((row) => row.state === "edited").length;
  const fresh = rr.todo.length - changed;
  if (rr.todo.length === 0 && !rr.coverage.moved) return null;
  const recipe = rr.coverage.recipe;
  return <div class="stale-note" role="status">
    <span class="stale-mark">!</span>
    <span class="stale-text">
      <b>{[changed && tn(changed, "{n} prompt changed", "{n} prompts changed"), fresh && t("{n} never rendered", { n: fresh })].filter(Boolean).join(", ")
        || t("prompt order changed")}</b>
      <span class="hint">{t("renders use the last run's settings: {size} · {pipeline} · {n} each",
        { size: recipe.size || t("the preset's size"), pipeline: recipe.workflow, n: recipe.images_per_prompt || 1 })}</span>
      {rr.coverage.moved && <span class="hint">{t("some prompts moved to another number; a set built from these would be ordered differently.")}</span>}
    </span>
    <span class="grow"></span>
    <span class="hint rr-per">{t("images each")}
      <SelectBox label={t("images for each prompt")} size="sm" value={String(rr.per)} options={SEED_CHOICES.map(String)}
        onChange={(event) => rr.setPer(Number(event.currentTarget.value))} /></span>
    <button type="button" class={"btn small " + (primary ? "filled" : "tonal")} disabled={rr.todo.length === 0 || rr.isComfyDown}
      onClick={rr.renderTodo}>{t("render the {n}", { n: rr.todo.length })}</button>
  </div>;
}

// What a row's state is called (rendered, edited since, never rendered), as `state` names it;
// null for none (skipped, or nothing rendered in this project yet).
export const renderStateOf = (rr: RowRenderState, at: number): RenderState | null => {
  const row: RowState | undefined = rr.states[at];
  return rr.isReady && row && STATE_TEXT[row.state] ? row.state : null;
};

type RowRenderProps = { rr: RowRenderState; at: number; compact?: boolean };

// On one row: where it stands, and its own render button. `compact` (the prompts step's table)
// is the button alone, an icon with its count, the state being the table's own column.
export function RowRender({ rr, at, compact = false }: RowRenderProps): JSX.Element | null {
  const row: RowState | undefined = rr.states[at];
  if (!rr.isReady || !row || row.state === "skipped") return null;
  if (compact) {
    return <IconButton icon={IconPlay} size="sm" className="rr-icon" disabled={rr.isRendering(at) || rr.isComfyDown}
      label={tn(rr.per, "render prompt {at}, {n} image", "render prompt {at}, {n} images", { at: at + 1 })} hint={t("render ×{n}", { n: rr.per })}
      onClick={() => rr.renderOne(at)}><span class="mono">×{rr.per}</span></IconButton>;
  }
  return <span class="row-render">
    <span class={"render-state " + row.state}>{tw(STATE_TEXT[row.state])}</span>
    <button type="button" class={"btn small " + (row.state === "current" ? "tonal" : "filled")}
      disabled={rr.isRendering(at) || rr.isComfyDown}
      aria-label={tn(rr.per, "render prompt {at}, {n} image", "render prompt {at}, {n} images", { at: at + 1 })}
      onClick={() => rr.renderOne(at)}>{t("render ×{n}", { n: rr.per })}</button>
  </span>;
}

type RowTakesProps = { rr: RowRenderState; at: number; onOpen: () => void; compact?: boolean };

// The newest takes of a row, small, under its text. A take is the image itself, so it
// opens in the gallery's viewer through the stage's `onOpen`.
// `compact` (the prompts step's table) is up to three small thumbs, the whole a button to assets.
export function RowTakes({ rr, at, onOpen, compact = false }: RowTakesProps): JSX.Element | null {
  const row: RowState | undefined = rr.states[at];
  if (!row || (row.takes.length === 0 && row.earlier === 0)) return null;
  if (compact) {
    const said = row.takes.length ? tn(row.takes.length, "{n} take", "{n} takes") : t("earlier takes only");
    return <button type="button" class="row-takes compact" onClick={onOpen}
      title={`${said} · ${t("open in assets")}`} aria-label={t("{takes} of prompt {at}, open in assets", { takes: said, at: at + 1 })}>
      {row.takes.slice(0, 3).map((id) => <Thumb key={id} item={renderRef(id)} w={64} />)}
      {row.takes.length === 0 && <span class="hint">{row.earlier}</span>}
    </button>;
  }
  return <div class="row-takes">
    {row.takes.map((id) => <Thumb key={id} item={renderRef(id)} w={80} alt={t("a render of this prompt")} />)}
    <button type="button" class="btn text small" onClick={onOpen}>
      {row.takes.length ? tn(row.takes.length, "{n} take", "{n} takes") : t("earlier takes only")}{row.earlier && row.takes.length
        ? " · " + t("{n} before the edit", { n: row.earlier }) : ""} · {t("open in assets")}</button>
  </div>;
}
