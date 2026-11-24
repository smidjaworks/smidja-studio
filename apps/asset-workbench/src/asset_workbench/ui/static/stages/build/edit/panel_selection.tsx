// The panel's selection tab: a rule picks pixels on this frame or the checked ones, laid on as
// `combine` says (shift on select adds, alt takes away), then one action works on them all; the
// tools paint inside them while they are held. What each rule takes is its button's title
// (select.ts has the arithmetic).

import type { JSX } from "preact";
import { Check, checkedOf, Segmented } from "../../../ui/toggles.js";
import { ColorBox } from "../../../ui/color_box.js";
import { Pills } from "./pills.js";
import { HOWS, MODES } from "./select.js";
import type { How, SelectRule } from "./select.js";
import { Body, Cap, Range } from "./panel_parts.js";
import type { Scope } from "./panel_parts.js";
import type { OnSample } from "./tools/index.js";
import type { SelectionAct } from "./selecting.js";
import { t, tw } from "../../../lib/i18n.js";
import { firstKeyOf } from "../../../lib/keymap.js";

type ActButtonProps = { kind: SelectionAct; label: string; keyName: string; title: string; isDanger?: boolean; isNone: boolean; onAct: (kind: SelectionAct) => void };

function ActButton({ kind, label, keyName, title, isDanger = false, isNone, onAct }: ActButtonProps): JSX.Element {
  return (
    <button type="button" class={"btn tonal small sel-act" + (isDanger ? " removes" : "")} disabled={isNone}
      title={title} onClick={() => onAct(kind)}>
      {keyName && <kbd class="sel-key">{keyName}</kbd>}<span>{label}</span>
    </button>
  );
}

type SelectionActsProps = { shade: number; isNone: boolean; hasFrame: boolean; onAct: (kind: SelectionAct) => void; onInvert: () => void; onNone: () => void };

// What to do to the selected pixels, and invert and none.
function SelectionActs({ shade, isNone, hasFrame, onAct, onInvert, onNone }: SelectionActsProps): JSX.Element {
  const act = { isNone, onAct };
  return (
    <div class="selection-acts" role="group" aria-label={t("on the selection")}>
      <ActButton kind="erase" label={t("erase")} keyName={firstKeyOf("edit", "erase")} title={t("clear the selected pixels (del)")} isDanger {...act} />
      <ActButton kind="fill" label={t("fill")} keyName="" title={t("paint the selected pixels the colour, whole")} {...act} />
      <ActButton kind="recolour" label={t("recolour")} keyName="" title={t("the colour's hue on the selected pixels, their lightness kept")} {...act} />
      <ActButton kind="darker" label={t("darker")} keyName="" title={t("{n}% of the way to black", { n: shade })} {...act} />
      <ActButton kind="lighter" label={t("lighter")} keyName="" title={t("{n}% of the way to white", { n: shade })} {...act} />
      <button type="button" class="btn tonal small sel-act" disabled={!hasFrame} title={t("select what is not selected (ctrl+shift+i)")}
        onClick={onInvert}><kbd class="sel-key">{firstKeyOf("edit", "invert")}</kbd><span>{t("invert")}</span></button>
      <button type="button" class="btn tonal small sel-act" disabled={isNone} title={t("deselect (ctrl+d, esc)")}
        onClick={onNone}><kbd class="sel-key">{firstKeyOf("edit", "cancel")}</kbd><span>{t("deselect")}</span></button>
    </div>
  );
}

type KeepOutlineProps = { select: SelectRule; outline: string | null; setSelect: (patch: Partial<SelectRule>) => void };

// The mismatch rule's "keep outline colour", and the colour it kept out.
function KeepOutline({ select, outline, setSelect }: KeepOutlineProps): JSX.Element {
  return (
    <div class="selection-keep">
      <Check label={t("keep outline colour")} checked={select.keepOutline}
        title={t("never take the edge's commonest colour: a drawn outline is always unlike the fill")}
        onChange={(e) => setSelect({ keepOutline: checkedOf(e) })} />
      {select.keepOutline && outline &&
        <span class="panel-meta" title={t("the colour kept out")}><i class="selection-swatch" style={`background:${outline}`}></i>{outline}</span>}
    </div>
  );
}

export type SelectionTabProps = {
  select: SelectRule; setSelect: (patch: Partial<SelectRule>) => void; how: How; setHow: (how: How) => void;
  count: number; outline: string | null; target: string; active: number; hasFrame: boolean;
  colour: string; setColour: (colour: string) => void; palette: () => string[]; sample: OnSample | null;
  onSelect: (event?: MouseEvent) => void; onInvert: () => void; onNone: () => void; onAct: (kind: SelectionAct) => void; scope: Scope;
};

export function SelectionTab({
  select, setSelect, how, setHow, count, outline, target, active, hasFrame, colour, setColour, palette, sample,
  onSelect, onInvert, onNone, onAct, scope,
}: SelectionTabProps): JSX.Element {
  const isMismatch = select.mode === "mismatch";
  return (
    <Body scope={scope} className="selection-section">
      <div class="tab-count">
        <b class="tab-big">{count ? `${count} px` : "none"}</b>
        <span class="panel-hint">{count ? t("selected on frame {n} · ants on the picture", { n: active + 1 }) : t("nothing selected on this frame")}</span>
      </div>
      <Cap>{t("pick by")}</Cap>
      <Segmented className="pills" label={t("select")} value={select.mode} options={MODES.map((mode) => ({ ...mode, label: tw(mode.label), title: tw(mode.title) }))} onChange={(mode: string) => setSelect({ mode })} />
      <Range label={t("width")} unit="px" min="1" max="8" value={select.width} onInput={(width) => setSelect({ width })} />
      {isMismatch &&
        <Range label={t("tolerance")} title={t("how unlike the pixel further in an edge pixel must be (a Lab distance)")}
          min="1" max="100" value={select.tolerance} onInput={(tolerance) => setSelect({ tolerance })} />}
      <Pills label={t("combine")} value={how} options={HOWS} onPick={setHow} />
      <button class="btn filled small" disabled={!hasFrame} title={t("shift adds to the selection, alt takes from it")}
        onClick={onSelect}>{t("select on {target}", { target })}</button>
      {isMismatch && <KeepOutline select={select} outline={outline} setSelect={setSelect} />}
      <Cap>{t("do to it")}</Cap>
      <SelectionActs shade={select.shade} isNone={!count} hasFrame={hasFrame} onAct={onAct} onInvert={onInvert} onNone={onNone} />
      <div class="knob-row pill-row">
        <span class="row-label">{t("colour")}</span>
        <ColorBox label={t("fill and recolour colour")} value={colour} palette={palette} onSample={sample} onInput={(e) => setColour(e.currentTarget.value)} />
      </div>
      <Range label={t("step")} unit="%" title={t("how far darker and lighter go toward black or white")} min="5" max="60"
        value={select.shade} onInput={(shade) => setSelect({ shade })} />
      <p class="panel-hint tab-foot">{t("tools paint inside it · each action is one undo step; making or dropping it is not")}</p>
    </Body>
  );
}
