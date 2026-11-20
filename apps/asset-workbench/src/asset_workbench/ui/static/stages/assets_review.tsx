// Review (assets canvas 2026-10-31, U2): what waits for review, one picture at a time. The
// picture fills the stage with its details beside it and a strip of the whole queue at its foot
// (kept, dropped, the one now, what is still to do). Keep, drop, star and skip are a key each
// (the `review` scope, rebound in settings › keys); Esc goes back to the assets. *side by side*
// shows the next one beside the one decided on, for telling two takes apart.
//
// The queue is read once as the stage opens (the search shown, on what waits for review), so a
// decision never moves the picture under the pointer; the assets read again on the way out.
//
// Opened on one run (TODO canvas 2026-11-16, RA: ?job=, shared/run_review.ts), it names the run,
// its queue and counts are the run's alone, and the chip *this run only* drops that for
// everything that waits (the queue is read again).

import type { JSX } from "preact";
import { useRef, useState } from "../vendor/hooks.module.js";
import { useAnswer } from "../lib/hooks.js";
import * as api from "../lib/api.js";
import { sizeText } from "../lib/format.js";
import { t, tn, tw, w } from "../lib/i18n.js";
import { usePref } from "../lib/prefs.js";
import { defineKeys, handle } from "../lib/keymap.js";
import { isTyping } from "../lib/keys.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { Segmented } from "../ui/toggles.js";
import { Chip } from "../ui/chip.js";
import { KeyHints } from "../ui/key_hints.js";
import { Facts } from "../ui/facts.js";
import type { Fact } from "../ui/facts.js";
import { Loading, EmptyState } from "../ui/empty.js";
import { IconCheck, IconGrid } from "../ui/icons.js";
import { Media } from "../shared/media.js";
import { Thumb } from "../shared/thumb.js";
import { runLabel } from "../shared/gallery_scope.js";
import { StarButton } from "../shared/star_button.js";

defineKeys("review", {
  keep: { keys: ["k"], label: w("keep") },
  drop: { keys: ["d"], label: w("drop") },
  star: { keys: ["s"], label: w("star") },
  skip: { keys: ["arrowright"], label: w("skip") },
  back: { keys: ["arrowleft"], label: w("back") },
  close: { keys: ["escape"], label: w("back to the assets"), fixed: true },
});

const MODES = [["one", w("one")], ["two", w("side by side")]] as const;
type Said = "kept" | "dropped" | "skipped";
// What the strip says of each cell.
const SAID: Record<Said, string> = { kept: w("kept"), dropped: w("dropped"), skipped: w("skipped") };
const LIMIT = 1000;

type Entry = Schema<"LibraryEntry">;

const factsOf = (item: Entry): Fact[] => [
  [t("seed"), item.seed ?? null, { mono: true }],
  [t("size"), sizeText(item.width, item.height) || null, { mono: true }],
  [t("pipeline"), (item.params && item.params.workflow) || null, { wide: true }],
  [t("run"), item.run ? runLabel(item.run) : null],
  [t("project"), item.project || null],
  [t("tags"), (item.tags || []).length ? item.tags.join(", ") : null, { wide: true }],
];

// The run reviewed alone: its name, and how to drop the filter for everything that waits.
export type ReviewedRun = { title: string; onAll: () => void };

type ReviewStageProps = {
  query: string;
  run?: ReviewedRun | null;
  sort: string;
  srcOf: (item: Entry) => string;
  onState: (item: Entry, next: string) => Promise<boolean>;
  onStar: (item: Entry) => Promise<unknown> | void;
  onClose: () => void;
  onError: (error: unknown) => void;
};

// The queue, read once; where the review is; what was decided here, by id. The decisions still on
// their way to the server are held, so leaving waits for them and the assets read again show them.
function useQueue({ query, sort, onClose, onError }: ReviewStageProps) {
  const [at, setAt] = useState(0);
  // Read again only when what is reviewed changes (the run's chip dropped); while it is read
  // there is no queue, so nothing is decided on the one read before.
  const asked = useAnswer<Entry[]>(() => {
    setAt(0);
    return api.assets.search(query, { sort, limit: LIMIT }).then((answer) => answer.entries);
  }, [query], { onError, empty: [] });
  const queue = asked.loading ? null : asked.answer;
  const setQueue = asked.setAnswer;
  const [said, setSaid] = useState<Record<string, Said>>({});
  const pending = useRef<Set<Promise<unknown>>>(new Set());
  const hold = (sent: Promise<unknown>) => {
    pending.current.add(sent);
    sent.finally(() => pending.current.delete(sent));
  };
  const leave = () => { Promise.allSettled([...pending.current]).then(() => onClose()); };
  return { queue, setQueue, at, setAt, said, setSaid, hold, leave };
}

// The next one with nothing said about it, after `from`; the end when there is none.
function ahead(items: ReadonlyArray<Entry>, from: number, said: Record<string, Said>): number {
  for (let i = from + 1; i < items.length; i++) if (!said[items[i].id]) return i;
  return items.length;
}

function useReview(props: ReviewStageProps) {
  const { onState, onStar } = props;
  const review = useQueue(props);
  const { queue, at, said, setSaid, setAt, hold } = review;
  const items = queue || [];
  const item = items[at] || null;
  const decide = (state: Exclude<Said, "skipped">) => {
    if (!item) return;
    const target = item;
    const now = { ...said, [target.id]: state };
    setSaid(now);
    setAt(ahead(items, at, now));
    hold(onState(target, state === "kept" ? "kept" : "dropped").then((isDone) => {
      if (!isDone) setSaid((then) => { const rest = { ...then }; delete rest[target.id]; return rest; });
    }));
  };
  const star = () => {
    if (!item) return;
    const target = item;
    review.setQueue((now) => (now || []).map((each) => (each.id === target.id ? { ...each, starred: !each.starred } : each)));
    hold(Promise.resolve(onStar(target)));
  };
  // Skip and back step one each way, so going back and on again comes back to where it was: skip
  // passes over nothing (keep and drop go on to the next one not yet decided), and never undoes a
  // keep or a drop gone back to.
  const skip = () => {
    if (!item) return;
    if (!said[item.id]) setSaid((then) => ({ ...then, [item.id]: "skipped" }));
    setAt((i) => Math.min(items.length, i + 1));
  };
  const back = () => setAt((i) => Math.max(0, Math.min(i, items.length) - 1));
  const own = handle("review", { keep: () => decide("kept"), drop: () => decide("dropped"), star, skip, back });
  const handleKey = (event: KeyboardEvent, key: string) => {
    if (key === "escape" || isTyping(event)) return false;
    if (event.ctrlKey || event.metaKey || event.altKey) return false;
    return own(event, key);
  };
  return { ...review, items, item, next: items[at + 1] || null, isDone: queue !== null && at >= items.length, decide, skip, star, back, handleKey };
}

type Review = ReturnType<typeof useReview>;

function Picture({ shown, isLead, srcOf }: { shown: Entry; isLead: boolean; srcOf: (item: Entry) => string }): JSX.Element {
  return <figure class={"review-pic" + (isLead ? " lead" : " next")} key={shown.id}>
    <Media item={shown} src={srcOf(shown)} className="review-img" />
    {!isLead && <figcaption class="hint">{t("next")}</figcaption>}
  </figure>;
}

// What was decided, and the ways back.
function Done({ review }: { review: Review }): JSX.Element {
  const counts = Object.values(review.said).reduce<Record<string, number>>((all, said) => ({ ...all, [said]: (all[said] || 0) + 1 }), {});
  return <div class="review-done">
    <p>{t("kept {kept} · dropped {dropped} · skipped {skipped}", { kept: counts.kept || 0, dropped: counts.dropped || 0, skipped: counts.skipped || 0 })}</p>
    <div class="review-done-actions">
      <button type="button" class="btn tonal" onClick={review.back}>{t("← back")}</button>
      <button type="button" class="btn filled" onClick={review.leave}>{t("back to the assets")}</button>
    </div>
  </div>;
}

// The one now: its prompt, its details, and keep, drop, star and skip.
function Side({ review, item }: { review: Review; item: Entry }): JSX.Element {
  return <aside class="review-side" aria-label={t("details")}>
    <p class="review-prompt">{item.prompt || item.label || t("no prompt")}</p>
    <Facts columns={2} items={factsOf(item)} label={t("details")} />
    <div class="review-actions">
      <button type="button" class="btn tonal" onClick={() => review.decide("dropped")}>{t("drop")}</button>
      <StarButton on={!!item.starred} label={t("this render")} onClick={review.star} />
      <button type="button" class="btn text" onClick={review.skip}>{t("skip")}</button>
      <button type="button" class="btn filled" onClick={() => review.decide("kept")}>
        <IconCheck size="sm" /> {t("keep")}</button>
    </div>
  </aside>;
}

// The whole queue at the foot: kept, dropped, the one now, what is still to do; a cell goes to its picture.
function Strip({ review }: { review: Review }): JSX.Element {
  const { items, at, said } = review;
  return <ol class="review-strip" aria-label={t("the queue")}>
    {items.map((one, i) => <li key={one.id}
      class={"review-cell " + (i === at ? "now" : said[one.id] || "todo")}
      title={said[one.id] ? tw(SAID[said[one.id]]) : i === at ? t("now") : t("to do")}>
      <button type="button" class="icon-btn" aria-label={t("go to {n}", { n: i + 1 })} aria-current={i === at ? "true" : undefined}
        onClick={() => review.setAt(i)}><Thumb src={api.library.thumbUrl(one.id, 96)} /></button>
    </li>)}
  </ol>;
}

function Body({ review, mode, srcOf }: { review: Review; mode: string; srcOf: (item: Entry) => string }): JSX.Element {
  const { item, next, isDone, items, said } = review;
  return <>
    <div class="review-body">
      <div class={"review-stage" + (mode === "two" && next && !isDone ? " two" : "")}>
        {isDone || !item
          ? <Done review={review} />
          : <><Picture shown={item} isLead={true} srcOf={srcOf} />{mode === "two" && next && <Picture shown={next} isLead={false} srcOf={srcOf} />}</>}
      </div>
      {item && <Side review={review} item={item} />}
    </div>
    <Strip review={review} />
    <p class="review-tally hint">{tn(items.length - Object.keys(said).length, "{n} still to do", "{n} still to do")}</p>
  </>;
}

// The head's words: where the review is, and, of one run, its name with where it is beside.
function headOf({ queue, items, at, isDone }: Review, run: ReviewedRun | null | undefined): { title: string; step: string | null } {
  if (!run) {
    return { title: queue === null ? t("review") : isDone ? t("review · done") : t("review · {n} of {total}", { n: at + 1, total: items.length }), step: null };
  }
  const where = queue === null ? null : isDone ? t("done · this run") : t("{n} of {total} · this run", { n: at + 1, total: items.length });
  return { title: t("review · {name}", { name: run.title }), step: where };
}

export function ReviewStage(props: ReviewStageProps): JSX.Element {
  const review = useReview(props);
  const { queue, items } = review;
  const [mode, setMode] = usePref("review.mode", "one", { valid: (value) => MODES.some(([id]) => id === value) });
  const { title, step } = headOf(review, props.run);
  return <Dialog label={t("review")} className="review-shell" scrimClass="review-scrim" onClose={review.leave} onKey={review.handleKey}>
    <DialogHeader title={title} step={step} onClose={review.leave}>
      {props.run && <Chip on onRemove={props.run.onAll} label={t("this run only")}
        removeLabel={t("show everything that waits")}>{t("this run only")}</Chip>}
      <span class="grow"></span>
      <Segmented label={t("show")} value={mode} onChange={setMode} options={MODES.map(([id, label]) => [id, tw(label)])} />
    </DialogHeader>
    {queue === null
      ? <Loading>{t("reading what waits for review…")}</Loading>
      : items.length === 0
      ? <EmptyState icon={IconGrid} title={props.run ? t("nothing of this run waits for review") : t("nothing waits for review")}>{t("What generate renders waits here until it is kept or dropped.")}</EmptyState>
      : <Body review={review} mode={mode} srcOf={props.srcOf} />}
    <KeyHints className="review-keys" scope="review" />
  </Dialog>;
}
