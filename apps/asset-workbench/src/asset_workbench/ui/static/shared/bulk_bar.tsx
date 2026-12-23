// The bulk bar over a selection of renders or library pictures (marks.tsx's MarksBulk draws it,
// on shared/selection_bar.tsx): keep and star, the tag box, export's menu, the rarer actions under
// "more", build sprites, and remove.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { MenuButton } from "../ui/menus.js";
import { TextField } from "../ui/fields.js";
import { IconCheck, IconChecklist, IconChevronDown, IconColumns, IconDice, IconRuler, IconStar } from "../ui/icons.js";
import { t, tn } from "../lib/i18n.js";
import { isMake, isVerb, makeVerb } from "./make_list.js";
import { AskOn } from "./ask_on.js";
import type { EditPicture } from "./edit_modes.js";
import { RemoveSelected, SelectionBar } from "./selection_bar.js";
import { exportMenu } from "./exportdialog.js";
import type { ExportWay } from "./exportdialog.js";
import { MAX_TAG_LENGTH } from "./tag_editor.js";
import { COMPARE_MIN, compareRefusal } from "./compare_limits.js";

// The rarer actions a selection bar keeps under "more", each only where it is offered: the make
// list's rows for the selection (`make`, shared/make_list.tsx; `onMake(id)` hears one picked),
// match size (shared/match_size.tsx), the catalog, compare.
type BulkActions = {
  make?: MenuItem[] | null;
  onMake?: ((id: string) => void) | null;
  // The pictures selected, drawn at the bar's start beside the count.
  pictures?: ReadonlyArray<EditPicture>;
  onMatch?: (() => void) | null;
  onCatalog?: (() => void) | null;
  onCompare?: (() => void) | null;
  // *again…*, for one asset a pipeline made: a new seed, or other words (shared/again_words.tsx).
  onAgain?: (() => void) | null;
};

function moreItems(count: number, { make, onMatch, onCatalog, onCompare }: BulkActions): MenuItem[] {
  const offered: (MenuItem | false | null | undefined)[] = [
    ...(make || []).filter((item) => item !== "divider" && !isVerb(item.id)),
    onMatch && { id: "match", label: t("match size to one picture…"), icon: <IconRuler size="md" />,
      desc: t("each picture's character scaled to one height, on its own canvas") },
    onCatalog && { id: "catalog", label: t("add to the catalog…"), icon: <IconChecklist size="md" />, group: t("keep") },
    !!make?.length && onCompare && count >= COMPARE_MIN && "divider",
    onCompare && count >= COMPARE_MIN && {
      id: "compare", label: t("compare {n}", { n: count }), icon: <IconColumns size="md" />, disabled: !!compareRefusal(count),
      desc: compareRefusal(count) || t("see them side by side"),
    },
  ];
  return offered.filter((item): item is MenuItem => !!item);
}

// What can be made of the selection, a word each, as the right-click menu has them; *again…* first.
function Verbs({ make, onMake, onAgain }: Pick<BulkActions, "make" | "onMake" | "onAgain">): JSX.Element | null {
  const verbs = (make || []).filter((item): item is Exclude<MenuItem, "divider"> => item !== "divider" && isVerb(item.id));
  if (!verbs.length && !onAgain) return null;
  return <><span class="bulk-group">
    {onAgain && <button type="button" class="btn tonal small" title={t("again with a new seed, or with other words")} onClick={onAgain}>
      <IconDice size="sm" /> {t("again…")}</button>}
    {verbs.map((item) => <button type="button" class="btn tonal small" key={item.id} disabled={item.disabled}
      title={item.desc} onClick={() => onMake?.(item.id)}>{item.icon}{makeVerb(item.id)}</button>)}</span><span class="bulk-rule" aria-hidden="true"></span></>;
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
    <TextField bare className="tagedit-input bulk-input" label={tn(count, "tag {n} image", "tag {n} images")} placeholder={t("add a tag…")}
      value={draft} maxLength={MAX_TAG_LENGTH} onInput={(event) => setDraft(event.currentTarget.value)}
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
  // Export's menu: a zip, a folder, and a contact sheet where `canContact` (shared/exportdialog.tsx).
  onExport?: ((way: ExportWay) => void) | null;
  canContact?: boolean;
  onKeep?: (() => void) | null;
  allKept?: boolean;
  onDelete?: (() => void) | null;
};

// The selection bar of renders and library pictures. One row in groups: the count (its x clears the selection), keep (un-keep once all are kept) / star, the tag box, then export's menu (a zip, a folder, a contact sheet), a "more" menu for the rarer
// actions (the make list: edit with a pipeline, change view, make moves; add to the catalog, compare), the one forward step, "build sprites →", and last, after a
// line, the red "remove N…" every selection bar ends with (RemoveSelected).
export function BulkBar({ count, tags, allStarred, onStar, onTag, onUntag, onClear, onBuild, onExport, canContact = false, onKeep, allKept, onDelete, ...actions }: BulkBarProps): JSX.Element {
  const [isUntagging, setUntagging] = useState(false);
  const more = moreItems(count, actions);
  const byId: Record<string, (() => void) | null | undefined> = { match: actions.onMatch, catalog: actions.onCatalog, compare: actions.onCompare };
  const pickMore = (id: string) => (isMake(id) ? actions.onMake?.(id) : byId[id]?.());
  const untag = isUntagging && tags.length > 0 && <div class="tag-row">
      {tags.map((tag) => <button type="button" class="tag-chip pick" key={tag}
        onClick={() => onUntag(tag)}>{t("remove {tag}", { tag })}</button>)}
    </div>;
  return <SelectionBar count={count} label={t("selected images")} onClear={onClear} under={untag}
    lead={actions.pictures?.length ? <AskOn bare pictures={actions.pictures} /> : null}>
      <Verbs make={actions.make} onMake={actions.onMake} onAgain={actions.onAgain} />
      <span class="bulk-group">
        {onKeep && <button type="button" class="btn tonal small" onClick={onKeep}
          title={allKept ? t("take the selected renders out of the kept") : t("keep the selected renders")}>
          <IconCheck size="sm" /> {allKept ? t("un-keep") : t("keep")}</button>}
        <button type="button" class="btn tonal small" onClick={onStar}>
          <IconStar size="sm" filled={allStarred} /> {allStarred ? t("unstar") : t("star")}</button>
      </span>
      <BulkTagBox count={count} tags={tags} isUntagging={isUntagging} onUntagging={setUntagging} onTag={onTag} />
      <span class="grow"></span>
      {onExport && <MenuButton label={t("export {n}", { n: count })} caret title={t("export the selected images")}
        items={exportMenu(canContact)} onPick={(way) => onExport(way as ExportWay)} />}
      {more.length > 0 && <MenuButton label={t("more")} caret title={t("more actions")} items={more} onPick={pickMore} />}
      {onBuild && <button type="button" class="btn filled small bulk-build" onClick={onBuild}>
        {t("build sprites →")}</button>}
      {onDelete && <RemoveSelected count={count} onClick={onDelete} />}
  </SelectionBar>;
}
