// The frame of a picture opened in the window, not over it (in the window canvas 2026-12-16, row p):
// a head with back, the name, the views and the place's actions; the stage with the ask bar at its
// foot; and a pane beside it. It covers the place's column (`.work-col`), which stays as it was
// underneath, so going back finds the same spot. The lightbox draws itself in it when it is given
// a `page` (lightbox.tsx); a view with a stage of its own draws it directly. `PageBody` is the same
// stage and pane without the head, for a view another place's page holds (a character's moves).

import type { JSX } from "preact";
import { IconChevronLeft } from "../ui/icons.js";
import { t } from "../lib/i18n.js";

type ViewerPageProps = {
  label: string;
  title: string;
  // Where it stands in the list, "3 of 8".
  count?: string;
  views?: Children;
  tools?: Children;
  actions?: Children;
  main: Children;
  foot?: Children;
  side: Children;
  sideLabel?: string;
  tabs?: Children;
  onBack: () => void;
};

// What every view of one picture has the same: all but its stage, its pane and its bar.
export type PageFrame = Omit<ViewerPageProps, "main" | "side" | "sideLabel" | "foot" | "tabs">;

// A view's own parts: its stage, the bar at the stage's foot, and the pane beside.
export type PageParts = Pick<ViewerPageProps, "main" | "foot" | "side" | "sideLabel" | "tabs"> & { label: string };

export function PageBody({ label, main, foot = null, side, sideLabel, tabs = null }: PageParts): JSX.Element {
  return (
    <div class="pic-main">
      <div class="pic-stage">{main}{foot && <div class="pic-foot">{foot}</div>}</div>
      <aside class="pic-side" aria-label={sideLabel || label}>{tabs}<div class="lbx-body">{side}</div></aside>
    </div>
  );
}

export function ViewerPage({ label, title, count, views = null, tools = null, actions = null, main, foot = null, side, sideLabel, tabs = null, onBack }: ViewerPageProps): JSX.Element {
  return (
    <section class="pic-page" aria-label={label}>
      <header class="pic-head">
        <button type="button" class="icon-btn" aria-label={t("back")} title={t("back (esc)")} onClick={onBack}><IconChevronLeft size="md" /></button>
        <h2 title={title}>{title}</h2>
        {count && <span class="hint">{count}</span>}
        {views}
        <span class="grow"></span>
        {tools}{actions}
      </header>
      <PageBody label={label} main={main} foot={foot} side={side} sideLabel={sideLabel} tabs={tabs} />
    </section>
  );
}
