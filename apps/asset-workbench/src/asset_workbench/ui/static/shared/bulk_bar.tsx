// The bulk bar over a selection of renders or library pictures (marks.tsx's MarksBulk draws it,
// on shared/selection_bar.tsx): keep and star, the tag box, export, the rarer actions under
// "more", build sprites, and remove.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { MenuButton } from "../ui/menus.js";
import { TextField } from "../ui/fields.js";
import { IconArrowRight, IconCheck, IconChecklist, IconChevronDown, IconColumns, IconCompass, IconFilm, IconStar, IconWand } from "../ui/icons.js";
import { t } from "../lib/i18n.js";
import { RemoveSelected, SelectionBar } from "./selection_bar.js";

// The rarer actions a selection bar keeps under "more", each only where it is offered.
type BulkActions = {
  onEdit?: (() => void) | null;
  onRotate?: (() => void) | null;
  onMoves?: (() => void) | null;
  onCatalog?: (() => void) | null;
  onCompare?: (() => void) | null;
};

function moreItems(count: number, { onEdit, onRotate, onMoves, onCatalog, onCompare }: BulkActions): MenuItem[] {
  const offered: (MenuItem | false | null | undefined)[] = [
    onEdit && { id: "edit", label: t("edit with a pipeline…"), icon: <IconWand size="md" />,
      desc: t("an instruction for each picture, through a pipeline that takes one") },
    onRotate && count === 1 && { id: "rotate", label: t("change view…"), icon: <IconCompass size="md" /> },
    onMoves && count === 1 && { id: "moves", label: t("make moves…"), icon: <IconFilm size="md" /> },
    onCatalog && { id: "catalog", label: t("add to the catalog…"), icon: <IconChecklist size="md" /> },
    onCompare && count >= 2 && {
      id: "compare", label: t("compare {n}", { n: count }), icon: <IconColumns size="md" />, disabled: count > 4,
      desc: count > 4 ? t("compare takes 2 to 4 renders") : t("see them side by side"),
    },
  ];
  return offered.filter((item): item is MenuItem => !!item);
}

type BulkTagBoxProps = { count: number; tags: string[]; isUntagging: boolean; onUntagging: (isUntagging: boolean) => void; onTag: (tag: string) => void };

// The tag box of a selection: Enter or a comma tags them all; "untag" lists their tags to take off.
function BulkTagBox({ count, tags, isUntagging, onUntagging, onTag }: BulkTagBoxProps): JSX.Element {
  const [draft, setDraft] = useState("");
  const handleKeyDown = (event: KeyboardEvent) => {
    if ((event.key === "Enter" || event.key === ",") && draft.trim()) {
      event.preventDefault(); onTag(draft); setDraft("");
    }
  };
  return <span class="bulk-tag">
    <TextField bare className="tagedit-input bulk-input" label={"tag " + count + " images"} placeholder={t("add a tag…")}
      value={draft} maxLength={24} onInput={(event) => setDraft(event.currentTarget.value)}
      onKeyDown={handleKeyDown} />
    <button type="button" class="btn text small" disabled={tags.length === 0}
      aria-expanded={isUntagging} onClick={() => onUntagging(!isUntagging)}>{t("untag")} <IconChevronDown size="sm" /></button>
  </span>;
}

type BulkBarProps = BulkActions & {
  count: number;
  tags: string[];
  allStarred: boolean;
  onStar: () => void;
  onTag: (tag: string) => void;
  onUntag: (tag: string) => void;
  onClear: () => void;
  onBuild?: (() => void) | null;
  onExport?: (() => void) | null;
  onKeep?: (() => void) | null;
  allKept?: boolean;
  onDelete?: (() => void) | null;
};

// The selection bar of renders and library pictures. One row in groups: the count (its x clears the selection), keep (un-keep once all are kept) / star, the tag box, then export, a "more" menu for the rarer
// actions (edit with a pipeline, change the view of one, make moves of one, add to the catalog, compare), the one forward step, "build sprites", and last, after a
// line, the red "remove N…" every selection bar ends with (RemoveSelected).
export function BulkBar({ count, tags, allStarred, onStar, onTag, onUntag, onClear, onBuild, onExport, onKeep, allKept, onDelete, ...actions }: BulkBarProps): JSX.Element {
  const [isUntagging, setUntagging] = useState(false);
  const more = moreItems(count, actions);
  const byId: Record<string, (() => void) | null | undefined> = { edit: actions.onEdit, rotate: actions.onRotate, moves: actions.onMoves, catalog: actions.onCatalog, compare: actions.onCompare };
  const pickMore = (id: string) => byId[id]?.();
  const untag = isUntagging && tags.length > 0 && <div class="tag-row">
      {tags.map((tag) => <button type="button" class="tag-chip pick" key={tag}
        onClick={() => onUntag(tag)}>{t("remove {tag}", { tag })}</button>)}
    </div>;
  return <SelectionBar count={count} label={t("selected images")} onClear={onClear} under={untag}>
      <span class="bulk-group">
        {onKeep && <button type="button" class="btn tonal small" onClick={onKeep}
          title={allKept ? t("take the selected renders out of the kept") : t("keep the selected renders")}>
          <IconCheck size="sm" /> {allKept ? t("un-keep") : t("keep")}</button>}
        <button type="button" class="btn tonal small" onClick={onStar}>
          <IconStar size="sm" filled={allStarred} /> {allStarred ? t("unstar") : t("star")}</button>
      </span>
      <BulkTagBox count={count} tags={tags} isUntagging={isUntagging} onUntagging={setUntagging} onTag={onTag} />
      <span class="grow"></span>
      {onExport && <button type="button" class="btn tonal small" onClick={onExport}>{t("export {n}…", { n: count })}</button>}
      {more.length > 0 && <MenuButton label={<>{t("more")} <IconChevronDown size="sm" /></>} title={t("more actions")} items={more} onPick={pickMore} />}
      {onBuild && <button type="button" class="btn filled small bulk-build" onClick={onBuild}>
        {t("build sprites")} <IconArrowRight size="sm" /></button>}
      {onDelete && <RemoveSelected count={count} onClick={onDelete} />}
  </SelectionBar>;
}
