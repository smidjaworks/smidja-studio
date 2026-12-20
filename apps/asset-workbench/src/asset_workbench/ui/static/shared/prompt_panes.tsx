// The panes the prompt library is made of: the saved prompts and the saved styles. The
// drawer on the prompts step passes insert and replace handlers; the prompts place
// leaves them out, since it has no batch to put a prompt into. A prompt's versions and the
// prompt to file it under open in prompt_item_dialogs.tsx.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { useAnswer } from "../lib/hooks.js";
import { useBanner } from "../ui/banner.js";
import { Chip, TagChip } from "../ui/chip.js";
import { TextField } from "../ui/fields.js";
import { IconButton } from "../ui/icon_button.js";
import { IconArrowUp, IconChevronDown, IconChevronRight, IconLink, IconPencil, IconText, IconTrash } from "../ui/icons.js";
import { PromptSearch, PromptText, SearchEmpty, ShowMore, savedOn, usePromptSearch } from "./prompt_parts.js";
import type { LibraryPrompt } from "./prompt_parts.js";
import { EmptyState, GoTo } from "../ui/empty.js";
import { PromptRow } from "./prompt_row.js";
import { ItemMenu } from "./item_menu.js";
import { RemoveDialog } from "./remove_dialog.js";
import type { ItemAction } from "./item_menu.js";
import { ParentPicker, VersionsDialog } from "./prompt_item_dialogs.js";
import { t, tn, tx } from "../lib/i18n.js";

// What a pane's caller does with a saved prompt; without `onInsert` the insert and replace go.
type PromptHandlers = {
  replaceable?: boolean;
  onInsert?: ((entry: LibraryPrompt) => void) | null;
  onReplace: (entry: LibraryPrompt) => void;
  onRemove: (entry: LibraryPrompt) => unknown;
  onUntag: (entry: LibraryPrompt, tag: string) => void;
};

type PromptsPaneProps = PromptHandlers & { revision: number; prefKey: string };

// Filing a prompt under another one, and taking it out again.
function useFiling(changed: () => void) {
  const showBanner = useBanner();
  const [filing, setFiling] = useState<LibraryPrompt | null>(null); // the prompt being filed under another, or null
  const fail = (error: Error) => showBanner.error(error);
  const fileUnder = (entry: LibraryPrompt, parent: LibraryPrompt) =>
    api.promptLibrary.setParent(entry.id, parent.id)
      .then(() => { setFiling(null); changed(); showBanner.done(t("filed as a variation")); })
      .catch(fail);
  const makeRoot = (entry: LibraryPrompt) =>
    api.promptLibrary.setParent(entry.id, null)
      .then(() => { changed(); showBanner.done(t("no longer a variation")); })
      .catch(fail);
  return { filing, setFiling, fileUnder, makeRoot };
}

// The saved prompts, searched by the library as the box is typed in. `revision` goes up when the
// page changed the library (a prompt saved, tagged or removed), so the answer is asked for again;
// `prefKey` remembers the last search. With no `onInsert` (the prompts page, which has no batch)
// the insert and replace buttons go.
export function PromptsPane({ revision, prefKey, replaceable, onInsert, onReplace, onRemove, onUntag }: PromptsPaneProps): JSX.Element {
  // Nothing searched: the prompts that are not variations, each with its variations under it.
  const search = usePromptSearch({ revision, prefKey, options: (query) => ({ roots: query.trim() === "" }) });
  const { filing, setFiling, fileUnder, makeRoot } = useFiling(search.changed);
  const handlers = { replaceable, onInsert, onReplace, onRemove, onUntag, onFile: setFiling, onRoot: makeRoot, onChanged: search.changed };
  return <><PromptSearch search={search} />
    <div class="plib-list">
      <SearchEmpty search={search} />
      {search.entries.map((entry) => <PromptItem key={entry.id} entry={entry} isNested={!search.asked} revision={revision + search.tick}
        {...handlers} />)}
      <ShowMore search={search} />
    </div>
    {filing && <ParentPicker entry={filing} onPick={fileUnder} onClose={() => setFiling(null)} />}
    <div class="hint plib-foot">{t("Kept with this game.")}{onInsert && <> {tx("{insert} adds below the last prompt; {replace} swaps the prompt you have open for editing.",
      { insert: <b>{t("insert")}</b>, replace: <b>{t("replace")}</b> })}</>}</div></>;
}

type PromptItemProps = PromptHandlers & {
  entry: LibraryPrompt;
  isNested: boolean;
  revision: number;
  onFile: (entry: LibraryPrompt) => void;
  onRoot: (entry: LibraryPrompt) => void;
  onChanged: () => void;
};

// A prompt's variations, asked for when first opened, and again when the library changes.
function useVariations(entry: LibraryPrompt, isNested: boolean, revision: number) {
  const showBanner = useBanner();
  const [isOpen, setOpen] = useState(false);
  const isExpandable = isNested && entry.variations > 0;
  const [found] = useAnswer(() => (isOpen && isExpandable ? api.promptLibrary.search("", { parent: entry.id }) : null),
    [isOpen, isExpandable, entry.id, revision], { onError: (error) => showBanner.error(error) });
  return { isOpen, setOpen, isExpandable, variations: found && found.entries };
}

type ItemMetaProps = { entry: LibraryPrompt; isNested: boolean; isExpandable: boolean; isOpen: boolean; onOpen: (isOpen: boolean) => void; onTimeline: () => void };

// The line under a saved prompt: its variations' chevron, its version, and where and when it was saved.
function ItemMeta({ entry, isNested, isExpandable, isOpen, onOpen, onTimeline }: ItemMetaProps): JSX.Element {
  return <>{isExpandable && <Chip expanded={isOpen} title={isOpen ? t("hide the variations") : t("show the variations")}
      onClick={() => onOpen(!isOpen)}>{isOpen ? <IconChevronDown size="sm" /> : <IconChevronRight size="sm" />} {tn(entry.variations, "{n} variation", "{n} variations")}</Chip>}
    {entry.versions > 0 && <Chip title={t("see the earlier texts of this prompt")}
      onClick={onTimeline}>v{entry.versions + 1}</Chip>}
    {!isNested && entry.parent_id && <span class="hint">{t("a variation")}</span>}
    <span class="hint">{entry.project || ""}{entry.project && entry.created ? " · " : ""}{savedOn(entry.created)}</span></>;
}

type ItemActionsProps = Pick<PromptItemProps, "entry" | "replaceable" | "onInsert" | "onReplace"> & { menu: ItemAction[]; onAskRemove: () => void };

// Insert and replace (where there is a batch), then the ⋯ menu.
function ItemActions({ entry, replaceable, onInsert, onReplace, menu, onAskRemove }: ItemActionsProps): JSX.Element {
  return <>{onInsert && <><button type="button" class="btn tonal small" onClick={() => onInsert(entry)}>{t("insert")}</button>
    <button type="button" class="btn tonal small" disabled={!replaceable}
      title={replaceable ? t("swap the prompt you are editing for this one") : t("open a prompt for editing first")}
      onClick={() => onReplace(entry)}>{t("replace")}</button></>}
    <ItemMenu label={t("more for {what}", { what: entry.prompt.slice(0, 40) })} items={menu} onRemove={onAskRemove} /></>;
}

// One saved prompt. With nothing searched, a prompt with variations has a chevron that opens them
// beneath it (asked for when first opened, and again when the library changes); a search lists the
// matches flat, a variation marked as one.
function PromptItem(props: PromptItemProps): JSX.Element {
  const { entry, isNested, revision, onUntag, onFile, onRoot, onRemove, onChanged } = props;
  const { isOpen, setOpen, isExpandable, variations } = useVariations(entry, isNested, revision);
  const [draft, setDraft] = useState<string | null>(null); // the text being edited in place, or null
  const [isTimeline, setTimeline] = useState(false);
  const [isAsking, setAsking] = useState(false);
  const menu: ItemAction[] = [
    { id: "edit", label: t("edit"), icon: <IconPencil size="md" />, desc: t("change the text; the old one is kept as a version"), onPick: () => setDraft(entry.prompt) },
    { id: "file", label: t("variation of…"), icon: <IconLink size="md" />, desc: t("file it under another saved prompt"), onPick: () => onFile(entry) },
    { id: "root", label: t("make a root"), icon: <IconArrowUp size="md" />, desc: t("take it out from under its prompt"), disabled: !entry.parent_id, onPick: () => onRoot(entry) },
  ];
  return <PromptRow className={"plib-item" + (isNested && entry.parent_id ? " kid" : "")} render={entry.render}
    body={<PromptText entry={entry} draft={draft} setDraft={setDraft} onSaved={onChanged} />}
    tags={(entry.tags || []).length > 0 && <div class="tag-row">
      {entry.tags.map((tag) => <TagChip key={tag} tag={tag} onRemove={() => onUntag(entry, tag)} />)}
    </div>}
    meta={<ItemMeta entry={entry} isNested={isNested} isExpandable={isExpandable} isOpen={isOpen} onOpen={setOpen} onTimeline={() => setTimeline(true)} />}
    actions={<ItemActions {...props} menu={menu} onAskRemove={() => setAsking(true)} />}>
    {isAsking && <RemoveDialog what={t("this saved prompt")} kind={t("prompt")} stays={t("Renders made from it stay.")}
      onConfirm={() => onRemove(entry)} onClose={() => setAsking(false)} />}
    {isTimeline && <VersionsDialog entry={entry} onChanged={onChanged} onClose={() => setTimeline(false)} />}
    {isOpen && isExpandable && variations && <div class="plib-kids">
      {variations.map((variation) => <PromptItem key={variation.id} {...props} entry={variation} isNested={true} />)}
    </div>}
  </PromptRow>;
}

type Style = Answer<"listStyles">["styles"][number];

type StyleCardProps = { style: Style; hasPrompts?: boolean; onAddToRules?: ((style: Style) => void) | null; onAppendToAll?: ((style: Style) => void) | null; onAskRemove: (style: Style) => void };

// One saved style: its name, its line, and adding it to the rules or to every prompt.
function StyleCard({ style, hasPrompts, onAddToRules, onAppendToAll, onAskRemove }: StyleCardProps): JSX.Element {
  return <div class="plib-item">
    <div class="plib-meta row gap-6"><b class="plib-name">{style.name}</b><span class="grow"></span>
      <IconButton icon={IconTrash} label={t("remove the style {name}", { name: style.name })}
        hint={t("remove the style…")} onClick={() => onAskRemove(style)} /></div>
    <div class="plib-text">{style.line}</div>
    <div class="plib-meta row gap-6">
      <span class="hint">{style.project || ""}{style.project && style.created ? " · " : ""}{savedOn(style.created)}</span>
      <span class="grow"></span>
      {onAddToRules && <><button type="button" class="btn tonal small" onClick={() => onAddToRules(style)}
        title={t("add this to the rules for the writer, so new prompts follow it")}>{t("add to rules")}</button>
      <button type="button" class="btn tonal small" disabled={!hasPrompts} onClick={() => onAppendToAll?.(style)}
        title={hasPrompts ? t("add this to the end of every prompt you have kept (undo for 30 seconds)") : t("write some prompts first")}>
        {t("append to all")}</button></>}
    </div>
  </div>;
}

type SaveStyleProps = { rules?: string | null; onSave: (name: string) => unknown };

// Naming the rules for the writer, to keep them as a style.
function SaveStyle({ rules, onSave }: SaveStyleProps): JSX.Element {
  const [name, setName] = useState("");
  const canSave = name.trim() !== "" && (rules || "").trim() !== "";
  return <div class="plib-save">
    <b>{t("save the rules as a style")}</b>
    <span class="hint">{(rules || "").trim() ? t("The text in “rules for the writer” is saved under this name. A name already used is replaced.")
      : t("Write something in “rules for the writer” first.")}</span>
    <div class="plib-meta row gap-6">
      <TextField bare label={t("style name")} placeholder={t("style name")} value={name} maxLength={60}
        onInput={(event) => setName(event.currentTarget.value)} />
      <button type="button" class="btn filled small" disabled={!canSave}
        onClick={() => Promise.resolve(onSave(name)).then((isSaved) => isSaved && setName(""))}>{t("save rules as style")}</button>
    </div>
  </div>;
}

type StylesPaneProps = Pick<StyleCardProps, "hasPrompts" | "onAddToRules" | "onAppendToAll"> & {
  styles: Style[];
  rules?: string | null;
  onSave?: ((name: string) => unknown) | null;
  onRemove: (style: Style) => unknown;
};

// A style is the part of a prompt that stays the same, kept under a name.
// With no `onSave` and no `onAddToRules` (the prompts page) a style can only be read and removed.
export function StylesPane({ styles, rules, hasPrompts, onSave, onAddToRules, onAppendToAll, onRemove }: StylesPaneProps): JSX.Element {
  const [removing, setRemoving] = useState<Style | null>(null);
  return <>{removing && <RemoveDialog what={t("the style “{name}”", { name: removing.name })} kind={t("style")}
      stays={t("It goes from the styles of every game; prompts it was added to keep their text.")}
      onConfirm={() => onRemove(removing)} onClose={() => setRemoving(null)} />}
    <div class="plib-list">
      {styles.length === 0 && (onSave
        ? <EmptyState inline icon={IconText} title={t("no styles yet")}>{t("Write the rules for the writer (the part of every prompt that stays the same), name it below, and it is kept here for the game.")}</EmptyState>
        // The prompts place only reads them: a style is saved from generate's prompts step (UI review 2026-11-24, H3).
        : <EmptyState inline icon={IconText} title={t("no styles yet")} action={<GoTo href="#/projects/generate">{t("generate")}</GoTo>}>
          {t("A style is saved in generate's prompts step: the rules for the writer, under a name.")}</EmptyState>)}
      {styles.map((style) => <StyleCard key={style.id} style={style} hasPrompts={hasPrompts} onAddToRules={onAddToRules}
        onAppendToAll={onAppendToAll} onAskRemove={setRemoving} />)}
    </div>
    {onSave && <SaveStyle rules={rules} onSave={onSave} />}</>;
}
