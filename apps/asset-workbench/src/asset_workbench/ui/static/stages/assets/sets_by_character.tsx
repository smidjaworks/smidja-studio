// The assets' frame sets *by character* (sets and characters canvas 2026-11-23, C1): one tree,
// character › its sets › a set's versions, the sheets packed from it and what uses it, a
// character's variations nested under it as *variation · <name>*, and *no character* last. What it
// shows is sets_tree_model.ts's, read from stored data. Each row folds with FoldSection's chevron
// (`TreeRow`); which are open is the person's, remembered (pref `framesets.tree.folds`). A set's row
// opens its frames; its ⋯ and a right-click offer show frames, open the set and *belongs to…*.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { TreeRow, TreeRows } from "../../ui/tree_row.js";
import type { TreePoint } from "../../ui/tree_row.js";
import { ContextMenu } from "../../ui/menus.js";
import { IconArrowRight, IconExpand, IconUser } from "../../ui/icons.js";
import { ItemMenu } from "../../shared/item_menu.js";
import type { ItemAction } from "../../shared/item_menu.js";
import { Thumb } from "../../shared/thumb.js";
import { belongsLabel } from "../../shared/belongs_to.js";
import { versionLabel } from "../../shared/frameset_versions.js";
import type { SetCharacter } from "../../shared/set_characters.js";
import { usePref } from "../../lib/prefs.js";
import * as api from "../../lib/api.js";
import { branchSets, currentOf, sheetCount, versionLine } from "./sets_tree_model.js";
import type { SetTree, TreeCharacter, TreeSet } from "./sets_tree_model.js";
import { keyOf } from "./frame_sets_model.js";
import type { ListedSet, ListedSheet } from "./frame_sets_model.js";
import { t, tc, tn } from "../../lib/i18n.js";

export type TreeActions = {
  onShow: (set: ListedSet) => void;
  onOpen: (set: ListedSet) => void;
  onSheet: (row: ListedSheet) => void;
  onBelongs: (set: ListedSet) => void;
};

// What the tree is drawn with: the characters (a set's menu names its owner), what a row does,
// whether a row is open (`atFirst` until it is folded by hand), and the menu at the pointer.
type TreeContext = {
  characters: SetCharacter[];
  actions: TreeActions;
  isOpen: (key: string, atFirst: boolean) => boolean;
  fold: (key: string) => (open: boolean) => void;
  onMenu: (set: ListedSet, at: TreePoint) => void;
};

const isFolds = (value: unknown): boolean => !!value && typeof value === "object" && !Array.isArray(value);

function useTreeFolds(): Pick<TreeContext, "isOpen" | "fold"> {
  const [held, setHeld] = usePref<Record<string, boolean>>("framesets.tree.folds", {}, { valid: isFolds });
  return {
    isOpen: (key, atFirst) => held[key] ?? atFirst,
    fold: (key) => (open) => setHeld((now) => ({ ...now, [key]: open })),
  };
}

// A version's kind (its mark, as the version select's tag says it: A1), in the tree's words: what
// made it when that was an import, a pick, an edit or going back, else the take's own mark (nobg,
// 32, h64), which is no word to translate.
function markWord(mark: string): string {
  if (mark === "pick") return tc("version", "pick");
  if (mark === "edit") return tc("version", "edit");
  if (mark === "back") return tc("version", "revert");
  if (mark === "import") return tc("version", "import");
  return mark;
}

// A set's actions, in its ⋯ and its right-click menu.
function setItems(set: ListedSet, { characters, actions }: TreeContext): ItemAction[] {
  return [
    { id: "show", label: t("show frames"), icon: <IconExpand size="md" />, onPick: () => actions.onShow(set) },
    { id: "open", label: t("open the set"), icon: <IconArrowRight size="md" />, onPick: () => actions.onOpen(set) },
    ...(set.id ? [{ id: "belongs", label: belongsLabel(set.character_id, characters), icon: <IconUser size="md" />, onPick: () => actions.onBelongs(set) }] : []),
  ];
}

// The mark beside a set's name: what it was made from, else the version it is at.
function setMark(entry: TreeSet): string {
  const { from } = entry;
  if (!from) return versionLabel(currentOf(entry.set));
  return from.version ? t("from {set} v{n}", { set: from.name, n: from.version }) : t("from {set}", { set: from.name });
}

// What a set's row holds, once opened: its versions, its sheets and what uses it.
function SetInside({ entry, depth, ctx }: { entry: TreeSet; depth: number; ctx: TreeContext }): JSX.Element {
  const { set } = entry;
  const versions = versionLine(set).map((one) => `${versionLabel(one.n)} ${markWord(one.mark)}`).join(" · ");
  return (
    <>
      <TreeRow depth={depth} quiet name={versions} title={t("its versions, newest first")} />
      {entry.sheets.map((row) => (
        <TreeRow key={row.name} depth={depth} name={t("sheet {name}", { name: row.name })} onOpen={() => ctx.actions.onSheet(row)}
          mark={row.version ? t("from v{n}", { n: row.version }) : undefined}
          what={row.packed ? row.animation_names.join(" · ") || tn(row.frames, "{n} frame", "{n} frames") : t("not packed yet")} />
      ))}
      {set.used_by.length > 0 && <TreeRow depth={depth} quiet name={t("used by: {what}", { what: set.used_by.join(" · ") })} />}
    </>
  );
}

function SetBranch({ entry, depth, ctx }: { entry: TreeSet; depth: number; ctx: TreeContext }): JSX.Element {
  const { set } = entry;
  const key = "s:" + keyOf(set);
  const isOpen = ctx.isOpen(key, false);
  const items = setItems(set, ctx);
  return (
    <>
      <TreeRow depth={depth} name={set.name} open={isOpen} onFold={ctx.fold(key)} mark={setMark(entry)}
        thumb={<Thumb className="tree-thumb" src={api.framesets.thumbUrl(set.project_path, set.name, 64)} />}
        what={tn(set.count, "{n} frame", "{n} frames")} title={t("show the frames of {name}", { name: set.name })}
        onOpen={() => ctx.actions.onShow(set)} onMenu={(at) => ctx.onMenu(set, at)}>
        <ItemMenu label={t("{name}: show frames, open or say whose it is", { name: set.name })} items={items} />
      </TreeRow>
      {isOpen && <SetInside entry={entry} depth={depth + 1} ctx={ctx} />}
    </>
  );
}

const setsWhat = (sets: TreeSet[]): string => {
  const sheets = sheetCount(sets);
  return tn(sets.length, "{n} set", "{n} sets") + (sheets ? " · " + tn(sheets, "{n} sheet", "{n} sheets") : "");
};

type BranchProps = { id: string; name: string; sets: TreeSet[]; depth: number; quiet?: boolean; what?: string; ctx: TreeContext; children?: JSX.Element[] };

// A row that holds sets (a character, a variation, *no character*), open until folded.
function Branch({ id, name, sets, depth, quiet = false, what, ctx, children }: BranchProps): JSX.Element {
  const isOpen = ctx.isOpen(id, true);
  return (
    <>
      <TreeRow depth={depth} name={name} quiet={quiet} open={isOpen} onFold={ctx.fold(id)} what={what ?? setsWhat(sets)} />
      {isOpen && sets.map((entry) => <SetBranch key={keyOf(entry.set)} entry={entry} depth={depth + 1} ctx={ctx} />)}
      {isOpen && children}
    </>
  );
}

function CharacterBranch({ branch, ctx }: { branch: TreeCharacter; ctx: TreeContext }): JSX.Element {
  return (
    <Branch id={"c:" + branch.character.id} name={branch.label} sets={branch.sets} depth={0} what={setsWhat(branchSets(branch))} ctx={ctx}>
      {branch.variations.map((variation) => (
        <Branch key={variation.character.id} id={"c:" + variation.character.id} quiet depth={1} ctx={ctx} sets={variation.sets}
          name={t("variation · {name}", { name: variation.character.name })} />
      ))}
    </Branch>
  );
}

type SetsByCharacterProps = { tree: SetTree; characters: SetCharacter[]; actions: TreeActions };

export function SetsByCharacter({ tree, characters, actions }: SetsByCharacterProps): JSX.Element {
  const [menu, setMenu] = useState<{ set: ListedSet; at: TreePoint } | null>(null);
  const ctx: TreeContext = { characters, actions, ...useTreeFolds(), onMenu: (set, at) => setMenu({ set, at }) };
  const menuItems = menu ? setItems(menu.set, ctx) : [];
  return (
    <>
      <TreeRows label={t("frame sets by character")} className="fs-tree">
        {tree.characters.map((branch) => <CharacterBranch key={branch.character.id} branch={branch} ctx={ctx} />)}
        {tree.none.length > 0 && <Branch id="none" name={t("no character")} quiet sets={tree.none} depth={0} ctx={ctx} />}
      </TreeRows>
      {menu && <ContextMenu at={menu.at} label={t("{name}: show frames, open or say whose it is", { name: menu.set.name })}
        items={menuItems.map(({ id, label, icon }) => ({ id, label, icon }))}
        onPick={(id) => menuItems.find((item) => item.id === id)?.onPick()} onClose={() => setMenu(null)} />}
    </>
  );
}
