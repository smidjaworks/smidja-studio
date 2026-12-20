// The saved prompts on the prompts place: a list on the left, the picked prompt on the right with its
// text, tags, versions and variations. The drawer on the prompts step keeps its own panes
// (shared/prompt_panes.tsx); this one has no batch to put a prompt into, so it is for reading,
// keeping tidy and writing variations from.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { hashParams } from "../lib/route.js";
import * as api from "../lib/api.js";
import { copyText } from "../lib/download.js";
import { useBanner } from "../ui/banner.js";
import { Chip } from "../ui/chip.js";
import { IconBookmark, IconCopy, IconPencil } from "../ui/icons.js";
import {
  PromptDiff,
  PromptSearch,
  PromptText,
  SearchEmpty,
  ShowMore,
  VersionList,
  savedOn,
  usePromptSearch,
  usePromptVersions,
} from "../shared/prompt_parts.js";
import type { LibraryPrompt, PromptSearchState, PromptVersions } from "../shared/prompt_parts.js";
import { useAnswer } from "../lib/hooks.js";
import { EmptyState } from "../ui/empty.js";
import { PageHead } from "../ui/page_head.js";
import { PromptRow } from "../shared/prompt_row.js";
import { ItemMenu } from "../shared/item_menu.js";
import { RemoveDialog } from "../shared/remove_dialog.js";
import { TagEditor } from "../shared/tag_editor.js";
import { t } from "../lib/i18n.js";

type TagChange = Omit<BodyOf<"tagLibraryPrompt">, "id">;

const nameOf = (entry: LibraryPrompt): string => entry.label || entry.prompt.slice(0, 40);
const historyOf = (entry: LibraryPrompt): string =>
  [entry.variations > 0 && `${entry.variations} var`, entry.versions > 0 && `v${entry.versions + 1}`].filter(Boolean).join(" · ");

type PromptsBrowserProps = { revision: number; onChanged: () => void };

export function PromptsBrowser({ revision, onChanged }: PromptsBrowserProps): JSX.Element {
  const search = usePromptSearch({ revision, prefKey: "prompts_place.query" });
  // The prompt the address names (the ctrl+K palette opens one so), else none yet.
  const [pickedId, setPickedId] = useState<string | null>(() => hashParams().item ?? null);
  const handleChanged = (): void => { search.changed(); onChanged(); };
  const { entries } = search;
  // The prompt open on the right: the one picked, else the first the list shows.
  const picked = entries.find((entry) => entry.id === pickedId) || entries[0] || null;
  return (
    <div class="pbrowse">
      <div class="pbrowse-list">
        <PromptSearch search={search} />
        <div class="pbrowse-items" role="listbox" aria-label={t("saved prompts")}>
          <SearchEmpty search={search} />
          {entries.map((entry) => <PromptRow key={entry.id} className="pitem" render={entry.render}
            title={nameOf(entry)} text={entry.prompt} meta={historyOf(entry)}
            selected={!!picked && picked.id === entry.id} onPick={() => setPickedId(entry.id)} />)}
          <ShowMore search={search} />
        </div>
      </div>
      {picked
        ? <PromptDetail key={picked.id} entry={picked} facets={search.facets} revision={revision + search.tick}
          onChanged={handleChanged} onPick={setPickedId} />
        : <div class="pdetail pdetail-empty"><EmptyState icon={IconBookmark} title={t("no prompt picked")}>{t("pick a saved prompt to see its text, versions and variations")}</EmptyState></div>}
    </div>
  );
}

// One saved prompt's state: removed (its versions and variations are no longer asked for), its
// versions, its variations, and the changes it takes.
function usePromptDetail(entry: LibraryPrompt, revision: number, onChanged: () => void) {
  const showBanner = useBanner();
  const fail = (e: Error): void => { showBanner.error(e); };
  const [isGone, setGone] = useState(false);
  const versionPick = usePromptVersions(entry, { deps: [entry.prompt, revision], skip: isGone, onRestored: onChanged });
  const [kids] = useAnswer(() => (isGone ? null : api.promptLibrary.search("", { parent: entry.id }).then((answer) => answer.entries)),
    [entry.id, entry.prompt, revision, isGone], { initial: [], onError: fail });
  const retag = (change: TagChange) => api.promptLibrary.tag(entry.id, change).then(onChanged).catch(fail);
  const remove = () => {
    setGone(true);
    return api.promptLibrary.remove(entry.id).then(onChanged).catch((e) => { setGone(false); fail(e); });
  };
  const makeRoot = () => api.promptLibrary.setParent(entry.id, null).then(onChanged).catch(fail);
  return { versionPick, kids: kids || [], retag, remove, makeRoot };
}

type DetailHeadProps = { entry: LibraryPrompt; onEdit: () => void; onRemove: () => void };

// Its name and where it was saved, with copy, edit and its menu.
function DetailHead({ entry, onEdit, onRemove }: DetailHeadProps): JSX.Element {
  const showBanner = useBanner();
  return (
    <PageHead className="pdetail-head" help={false} title={nameOf(entry)}
      hint={`${entry.project || ""}${entry.project ? " · " : ""}${t("saved {when}", { when: savedOn(entry.created) })}`}>
      <button type="button" class="icon-btn" aria-label={t("copy the prompt")} title={t("copy")}
        onClick={() => copyText(entry.prompt).then((ok) => ok && showBanner.done(t("prompt copied")))}><IconCopy size="md" /></button>
      <button type="button" class="icon-btn" aria-label={t("edit the text")} title={t("edit; the old text is kept as a version")}
        onClick={onEdit}><IconPencil size="md" /></button>
      <ItemMenu label={t("more for {name}", { name: nameOf(entry) })} onRemove={onRemove} />
    </PageHead>
  );
}

// Its versions, and the one chosen against the text now, with restore.
function VersionsColumn({ versionPick }: { versionPick: PromptVersions }): JSX.Element {
  const versions = versionPick.versions || [];
  const chosen = versionPick.chosen;
  return (
    <div>
      <div class="cap">{t("versions")}</div>
      {versions.length <= 1 && <div class="hint">{t("One text so far. Editing keeps the old one here.")}</div>}
      {versions.length > 1 && <><VersionList versionPick={versionPick} line={true} />
        {chosen && !chosen.current && versionPick.now && <><PromptDiff before={chosen.prompt} after={versionPick.now.prompt} className="pdiff" /><div class="plib-meta"><button type="button" class="btn tonal small" disabled={versionPick.busy} aria-busy={versionPick.busy} onClick={versionPick.restore}>{t("restore this version")}</button></div></>}</>}
    </div>
  );
}

// The prompts written as variations of it.
function VariationsColumn({ kids, onPick }: { kids: LibraryPrompt[]; onPick: (id: string) => void }): JSX.Element {
  return (
    <div>
      <div class="cap">{t("variations")} {kids.length > 0 && <span class="mono">{kids.length}</span>}</div>
      {kids.length === 0 && <EmptyState inline icon={IconCopy} title={t("no variations")}>{t("Write variations of it on the prompts step, or file another saved prompt here.")}</EmptyState>}
      <div class="pkids">
        {kids.map((kid) => <PromptRow key={kid.id} className="pitem" role={null} render={kid.render}
          title={nameOf(kid)} text={kid.prompt} onPick={() => onPick(kid.id)} />)}
      </div>
    </div>
  );
}

type PromptDetailProps = {
  entry: LibraryPrompt;
  facets: PromptSearchState["facets"];
  revision: number;
  onChanged: () => void;
  onPick: (id: string) => void;
};

type RemovePromptProps = { versions: number; variations: number; onConfirm: () => unknown; onClose: () => void };

// Removing a saved prompt: its earlier texts go with it, its variations stay as prompts of their own.
function RemovePrompt({ versions, variations, onConfirm, onClose }: RemovePromptProps): JSX.Element {
  return <RemoveDialog what={t("this saved prompt")} kind={t("prompt")}
    goes={versions > 1 ? [[t("earlier versions of its text"), versions - 1]] : undefined}
    used={variations > 0 ? [[t("variations, prompts of their own from now on"), variations]] : undefined}
    usedLead={t("These stay, and are left without it:")} stays={t("Renders made from it stay.")}
    onConfirm={onConfirm} onClose={onClose} />;
}

function PromptDetail({ entry, facets, revision, onChanged, onPick }: PromptDetailProps): JSX.Element {
  const [draft, setDraft] = useState<string | null>(null); // the text being edited, or null
  const [isAsking, setAsking] = useState(false);
  const { versionPick, kids, retag, remove, makeRoot } = usePromptDetail(entry, revision, onChanged);
  return (
    <section class="pdetail" aria-label={t("saved prompt {name}", { name: nameOf(entry) })}>
      <DetailHead entry={entry} onEdit={() => setDraft(entry.prompt)} onRemove={() => setAsking(true)} />
      {isAsking && <RemovePrompt versions={(versionPick.versions || []).length} variations={kids.length}
        onConfirm={remove} onClose={() => setAsking(false)} />}
      {entry.parent_id && <div class="hint">{t("a variation of another saved prompt")} ·
        <Chip onClick={makeRoot}>{t("make it a prompt of its own")}</Chip></div>}
      <PromptText entry={entry} draft={draft} setDraft={setDraft} onSaved={onChanged} className="pdetail-text" rows="4" chat={true} />
      <TagEditor tags={entry.tags || []} suggestions={(facets?.tags ?? []).map(([tag]) => tag)}
        onAdd={(tag) => retag({ add_tags: [tag] })} onRemove={(tag) => retag({ remove_tags: [tag] })} />
      <div class="pdetail-cols">
        <VersionsColumn versionPick={versionPick} />
        <VariationsColumn kids={kids} onPick={onPick} />
      </div>
    </section>
  );
}
