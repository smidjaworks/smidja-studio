// A setup list as the one table (TODO canvas 2026-12-19, ok-k6, ok-a2): its head (the list's name,
// what it is for and its count, "+ noun"), its rows in a DataTable with small rows, and a row's
// own ⋯ (move up, move down, remove…). A click on a row opens it in the row, its form and a foot
// with cancel and save; "+ noun" opens an empty one at the top, whose foot says add. Nothing is
// written until that save.

import type { ComponentChildren, JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { DataTable, oneGroup } from "../../ui/data_table.js";
import type { Column } from "../../ui/data_table.js";
import { useAction } from "../../ui/action.js";
import { MenuButton } from "../../ui/menus.js";
import { EmptyState } from "../../ui/empty.js";
import { IconArrowDown, IconArrowUp, IconChecklist, IconMore, IconPlus, IconTrash } from "../../ui/icons.js";
import { RemoveAsk } from "./fields.js";
import type { RemoveAskProps } from "./fields.js";
import { t } from "../../lib/i18n.js";

// What a row's remove… asks, and does once confirmed.
export type SetupRemoval = Omit<RemoveAskProps, "onClose">;

// What a setup list's form is given: the item (empty for a new one), the table's width in
// columns (a form across the row spans them) and done.
export type RowFormProps<Item, Extra> = { item: Partial<Item>; span: number; onDone: () => void } & Extra;

type SetupTableProps<Item extends { id: string }, Extra> = {
  title: ComponentChildren;
  hint: string;
  add: string;
  none: string;
  items: ReadonlyArray<Item>;
  columns: ReadonlyArray<Column<Item>>;
  Form: (props: RowFormProps<Item, Extra>) => JSX.Element;
  formProps: Extra;
  removal?: ((item: Item) => SetupRemoval) | null;
  onMove?: ((index: number, by: number) => void) | null;
  empty?: ComponentChildren;
  actions?: ComponentChildren;
  children?: ComponentChildren;
};

export function SetupTable<Item extends { id: string }, Extra>(props: SetupTableProps<Item, Extra>): JSX.Element {
  const { title, hint, add, none, items, columns, Form, formProps, empty = null, actions = null, children } = props;
  const [editing, setEditing] = useState<string | null>(null);
  const [removing, setRemoving] = useState<SetupRemoval | null>(null);
  const done = () => setEditing(null);
  const span = columns.length + 1;
  const form = (item: Partial<Item>) => <Form item={item} span={span} onDone={done} {...formProps} />;
  return (
    <>
      <div class="cat-row head setup-head">
        <div class="grow"><h2>{title}</h2><div class="hint">{hint} · <span class="mono">{items.length}</span></div></div>
        {actions}
        <button type="button" class="btn tonal small" onClick={() => setEditing("new")}><IconPlus size="sm" /> {add}</button>
      </div>
      {children}
      <DataTable label={typeof title === "string" ? title : add} className="setup-table" size="s" columns={columns} groups={oneGroup(items)}
        keyOf={(item) => item.id} atOf={(item) => items.indexOf(item)} lead={editing === "new" ? form({}) : null}
        replace={(item) => (item.id === editing ? form(item) : null)} onRowClick={(_event, item) => setEditing(item.id)}
        actions={(item) => <RowMore {...props} item={item} onRemove={setRemoving} />} actionsLabel={t("more")}
        empty={<EmptyState inline icon={IconChecklist} title={none}>{empty}</EmptyState>} />
      {removing && <RemoveAsk {...removing} onClose={() => setRemoving(null)} />}
    </>
  );
}

type RowMoreProps<Item extends { id: string }, Extra> = SetupTableProps<Item, Extra> & { item: Item; onRemove: (removal: SetupRemoval) => void };

// A row's ⋯: move up and down where the list has an order, and remove… (red) where it can go.
function RowMore<Item extends { id: string }, Extra>({ items, item, onMove = null, removal = null, onRemove }: RowMoreProps<Item, Extra>): JSX.Element | null {
  const at = items.indexOf(item);
  const choices = [
    ...(onMove ? [{ id: "up", label: t("move up"), icon: <IconArrowUp size="md" />, disabled: at === 0 },
      { id: "down", label: t("move down"), icon: <IconArrowDown size="md" />, disabled: at === items.length - 1 }] : []),
    ...(removal ? [{ id: "remove", label: t("remove…"), danger: true, icon: <IconTrash size="md" /> }] : []),
  ];
  if (choices.length === 0) return null;
  const pick = (id: string) => {
    if (id === "remove" && removal) onRemove(removal(item));
    else if (onMove) onMove(at, id === "up" ? -1 : 1);
  };
  return <MenuButton icon={<IconMore size="md" />} label={t("more")} title={t("more")} items={choices} onPick={pick} />;
}

type EditRowProps = { span: number; children: ComponentChildren };

// A form across the whole row, for a list whose fields do not fit its columns.
export function EditRow({ span, children }: EditRowProps): JSX.Element {
  return <tr class="dt-row editing"><td colSpan={span}><div class="cat-inline">{children}</div></td></tr>;
}

type EditFootProps = { span: number; isNew: boolean; canSave: boolean; onSave: () => unknown; onCancel: () => void };

// The edited row's foot: cancel, then save (add while it is new), on the right. `onSave` answers its
// promise: until it settles a second press is ignored, so nothing is added twice.
export function EditFoot({ span, isNew, canSave, onSave, onCancel }: EditFootProps): JSX.Element {
  const saving = useAction();
  return (
    <tr class="dt-edit-foot"><td colSpan={span}><div class="cat-row">
      <span class="grow"></span>
      <button type="button" class="btn text small" onClick={onCancel}>{t("cancel")}</button>
      <button type="button" class="btn filled small" disabled={!canSave || saving.busy} aria-busy={saving.busy} onClick={() => saving.run(onSave)}>{isNew ? t("add") : t("save")}</button>
    </div></td></tr>
  );
}
