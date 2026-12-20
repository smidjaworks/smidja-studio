// The panel's anchors tab: the marks of the active frame (anchors.ts) as a list, one row each, the
// selected one drawn lit and the same as on the canvas. Under it, the fields of that mark only
// (panel_marks.tsx), and which frames carry marks.

import type { ComponentChildren, ComponentType, JSX } from "preact";
import { useState } from "../../../vendor/hooks.module.js";
import { IconAnchor, IconCrosshair, IconDiamond, IconRect, IconRectDashed, IconX } from "../../../ui/icons.js";
import { EmptyState } from "../../../ui/empty.js";
import { boundsOf, entryOf, marked, shapeOf, summary as markSummary } from "./anchors.js";
import type { MarkBox, MarkEntry, MarkKind, Marks } from "./anchors.js";
import { MarkInspector, PointAdder, addItems, clearItems, clearPicked } from "./panel_marks.js";
import { Body } from "./panel_parts.js";
import type { Scope } from "./panel_parts.js";
import type { AnchorActs } from "./placing_acts.js";
import type { AnchorSettings } from "./settings.js";
import type { Size } from "./model/types.js";
import { t, tn } from "../../../lib/i18n.js";
import { firstKeyOf } from "../../../lib/keymap.js";
import { IconButton } from "../../../ui/icon_button.js";

// The host's MenuButton (ui/menus), handed in through the stage.
export type MenuButtonType = ComponentType<{
  label: string; caret?: boolean; title?: string; items: ReadonlyArray<MenuItem>; onPick: (id: string) => void;
  icon?: ComponentChildren; disabled?: boolean; className?: string;
}>;

// What each kind of mark is drawn as in its row, the shape and colour it has on the canvas.
const GLYPH: Record<MarkKind, JSX.Element> = {
  pivot: <IconCrosshair size="md" />,
  hurtbox: <IconRect size="md" />,
  hitbox: <IconRectDashed size="md" />,
  point: <IconDiamond size="sm" filled={true} />,
};

export function anchorsSummary(held: Marks, active: number, frameCount: number): string {
  return marked(held) ? `${markSummary(held, active) || t("none here")} · ${marked(held)}/${frameCount}` : t("none yet");
}

const boxChip = (value: MarkBox): string => {
  const b = boundsOf(value);
  return !Array.isArray(value) && value.shape === "polygon" ? `outline · ${value.points.length} pts` : `${shapeOf(value)} ${b[2]}×${b[3]}`;
};

type RemoveProps = { title: string; onClick: () => void };

function RemoveButton({ title, onClick }: RemoveProps): JSX.Element {
  return <IconButton icon={IconX} size="sm" look="mark-x" label={title} onClick={onClick} />;
}

type MarkRowProps = { markKey: string; kind: MarkKind; name: string; chip: string; isOn: boolean; onSelect: (key: string) => void; children?: ComponentChildren };

function MarkRow({ markKey, kind, name, chip, isOn, onSelect, children }: MarkRowProps): JSX.Element {
  return (
    <div class={"mark-row k-" + kind + (isOn ? " on" : "")}>
      <button type="button" class="mark-pick" aria-pressed={isOn} title={t("select {name}", { name })} onClick={() => onSelect(markKey)}>
        <span class="mark-glyph" aria-hidden="true">{GLYPH[kind]}</span>
        <span class="mark-name">{name}</span>
        {chip && <span class="size-chip">{chip}</span>}
      </button>
      {children}
    </div>
  );
}

type GhostRowProps = { name: string; isOn: boolean; onSelect: (key: string) => void; onDrop: () => void };

// A point of the set not placed on this frame.
function GhostRow({ name, isOn, onSelect, onDrop }: GhostRowProps): JSX.Element {
  return (
    <div class={"mark-row ghost" + (isOn ? " on" : "")}>
      <button type="button" class="mark-pick" aria-pressed={isOn} title={t("select {name}, then click the canvas", { name })} onClick={() => onSelect("point:" + name)}>
        <span class="mark-glyph" aria-hidden="true">{GLYPH.point}</span><span class="mark-name">{name}</span>
        <span class="panel-hint">{t("not on this frame")}</span>
      </button>
      <RemoveButton title={t("remove {name} from the set", { name })} onClick={onDrop} />
    </div>
  );
}

type MarkListProps = { entry: MarkEntry; names: string[]; selected: string; count: number; act: AnchorActs; onSelect: (key: string) => void };

function MarkList({ entry, names, selected, count, act, onSelect }: MarkListProps): JSX.Element {
  const row = { onSelect };
  return (
    <div class="mark-list stack gap-2" role="group" aria-label={t("marks on this frame")}>
      {entry.pivot && <MarkRow key="pivot" markKey="pivot" kind="pivot" name="pivot" chip={`${entry.pivot[0]}, ${entry.pivot[1]}`} isOn={selected === "pivot"} {...row}>
        <RemoveButton title={t("remove the pivot")} onClick={() => act.clear("pivot")} /></MarkRow>}
      {entry.hurtbox && <MarkRow key="hurtbox" markKey="hurtbox" kind="hurtbox" name="hurtbox" chip={boxChip(entry.hurtbox)} isOn={selected === "hurtbox"} {...row}>
        <RemoveButton title={t("remove the hurtbox")} onClick={() => act.clear("hurtbox")} /></MarkRow>}
      {entry.hitbox && <MarkRow key="hitbox" markKey="hitbox" kind="hitbox" name="hitbox" chip={boxChip(entry.hitbox)} isOn={selected === "hitbox"} {...row}>
        <RemoveButton title={t("remove the hitbox")} onClick={() => act.clear("hitbox")} /></MarkRow>}
      {names.map((name) => {
        const at = (entry.points || {})[name];
        const key = "point:" + name;
        return at
          ? <MarkRow key={key} markKey={key} kind="point" name={name} chip={`${at[0]}, ${at[1]}`} isOn={selected === key} {...row}>
            <RemoveButton title={t("clear {name} from this frame", { name })} onClick={() => act.clear("point", name)} /></MarkRow>
          : <GhostRow key={key} name={name} isOn={selected === key} onSelect={onSelect} onDrop={() => act.drop(name)} />;
      })}
      {count === 0 && names.length === 0 && <EmptyState inline icon={IconAnchor} title={t("no marks on this frame")}>{t("Click the canvas with a place chosen, or use + add.")}</EmptyState>}
    </div>
  );
}

type AnchorsHeadProps = { entry: MarkEntry; held: Marks; active: number; size: Size | null; anchors: AnchorSettings; act: AnchorActs; setAnchors: (patch: Partial<AnchorSettings>) => void; onNaming: () => void; MenuButton: MenuButtonType | null };

// "+ add", "copy previous" and "clear".
function AnchorsHead({ entry, held, active, size, anchors, act, setAnchors, onNaming, MenuButton }: AnchorsHeadProps): JSX.Element {
  const carried = marked(held);
  const addPick = (id: string) => {
    if (id === "point") {
      onNaming();
      return;
    }
    act.add(id as MarkKind); // the add menu's other ids are mark kinds
    setAnchors({ place: id as MarkKind }); // the same
  };
  return (
    <div class="mark-head">
      <span class="mark-tools">
        {MenuButton && <MenuButton label={t("+ add")} caret title={t("place a pivot, a box or a named point")} items={addItems(entry, size)} onPick={addPick} />}
        <button type="button" class="btn tonal small" disabled={active < 1 || !carried}
          title={t("copy the previous frame's marks onto this one (ctrl+d)")} onClick={act.copyPrevious}>{t("copy previous")} <kbd class="sel-key">{firstKeyOf("edit.tools", "anchorCopy")}</kbd></button>
      </span>
      {MenuButton && carried > 0 &&
        <MenuButton label={t("clear")} caret title={t("take marks off this frame or the whole set")} items={clearItems(held, active, entry, anchors)} onPick={(id) => clearPicked(act, id)} />}
    </div>
  );
}

export type AnchorsTabProps = {
  held: Marks; active: number; size: Size | null; anchors: AnchorSettings; setAnchors: (patch: Partial<AnchorSettings>) => void;
  act: AnchorActs; frameCount: number; MenuButton?: MenuButtonType | null; scope: Scope;
};

export function AnchorsTab({ held, active, size, anchors, setAnchors, act, frameCount, MenuButton = null, scope }: AnchorsTabProps): JSX.Element {
  const [isNaming, setNaming] = useState(false);
  const entry = entryOf(held, active);
  const selected = anchors.place === "point" ? "point:" + anchors.point : anchors.place;
  const select = (key: string) => (key.startsWith("point:") ? act.pick(key.slice(6)) : setAnchors({ place: key as MarkKind })); // a key not a point's is a mark kind
  const placed = (entry.points && Object.keys(entry.points).length) || 0;
  const count = (entry.pivot ? 1 : 0) + (entry.hurtbox ? 1 : 0) + (entry.hitbox ? 1 : 0) + placed;
  const carried = marked(held);
  return (
    <Body scope={scope} className="anchors-section">
      <AnchorsHead entry={entry} held={held} active={active} size={size} anchors={anchors} act={act} setAnchors={setAnchors}
        onNaming={() => setNaming(true)} MenuButton={MenuButton} />
      <span class="cap">{tn(count, "this frame · {n} mark", "this frame · {n} marks")}</span>
      <MarkList entry={entry} names={held.points} selected={selected} count={count} act={act} onSelect={select} />
      {isNaming && <PointAdder taken={held.points} onAdd={(name) => { act.addName(name); setNaming(false); }} />}
      <div class="mark-rule"></div>
      <MarkInspector entry={entry} anchors={anchors} act={act} />
      <p class="panel-hint tab-foot">{carried ? t("on {n} of {count} frames · a frame without takes the first that has some", { n: carried, count: frameCount }) : t("no frame carries anchors yet")}</p>
    </Body>
  );
}
