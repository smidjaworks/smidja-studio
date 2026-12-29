// The takes of a line or a sound in its pane (voices canvas 2026-12-27): *TakesHead*, how many to make
// and the button that makes them; *TakeRow*, one take, heard, used or put aside, with what there is to
// say of it under it.

import type { ComponentChildren, ComponentType, JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { classes } from "../../lib/format.js";
import { t, tc, tn } from "../../lib/i18n.js";
import { TrackLine } from "../../shared/track_player.js";
import type { IconProps } from "../../ui/icons.js";
import { SelectBox } from "../../ui/select.js";

export const MOST_TAKES = 4;

type TakesHeadProps = {
  takes: number;
  // How many it offers to make at first.
  first: number;
  icon: ComponentType<IconProps>;
  make: string;
  why?: string;
  isHeld: boolean;
  // Making is what comes next: what is there no longer fits, or nothing is.
  isNext: boolean;
  onMake: (takes: number) => void;
};

export function TakesHead({ takes, first, icon: Icon, make, why, isHeld, isNext, onMake }: TakesHeadProps): JSX.Element {
  const [count, setCount] = useState(first);
  return (
    <div class="row gap-8 takes-head"><span class="dpane-label grow">{takes ? t("takes · {n}", { n: takes }) : tc("voices", "takes")}</span>
      <SelectBox label={t("how many takes")} value={count} options={Array.from({ length: MOST_TAKES }, (_, at) => ({ value: at + 1, label: tn(at + 1, "{n} take", "{n} takes") }))}
        onChange={(event) => setCount(Number(event.currentTarget.value))} />
      <button type="button" class={"btn small " + (isNext ? "filled" : "tonal")} disabled={isHeld} title={why} onClick={() => onMake(count)}><Icon size="sm" /> {make}</button></div>
  );
}

type TakeRowProps = { id: string; src: string; isDropped?: boolean; loops?: boolean; act: ComponentChildren; menu: ComponentChildren; children?: ComponentChildren };

// `act` is what is done with it (use this, in use, take it back), `children` what is said under it.
export function TakeRow({ id, src, isDropped = false, loops = false, act, menu, children }: TakeRowProps): JSX.Element {
  return (
    <div class={classes("take-row stack gap-4", isDropped && "dropped")}>
      <div class="take-top"><TrackLine key={src} id={id} src={src} label={t("this take")} loops={loops} grow />{act}{menu}</div>
      {children && <div class="take-under">{children}</div>}
    </div>
  );
}

type TakeActProps = { isDropped: boolean; isUsed: boolean; title?: string; onUse: () => void; onRestore: () => void };

export function TakeAct({ isDropped, isUsed, title, onUse, onRestore }: TakeActProps): JSX.Element {
  if (isDropped) return <button type="button" class="btn text small" onClick={onRestore}>{t("take it back")}</button>;
  return isUsed ? <span class="chip ok">{t("in use")}</span> : <button type="button" class="btn tonal small" title={title} onClick={onUse}>{t("use this")}</button>;
}
