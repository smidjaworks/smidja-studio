// The prompt library drawer on the prompts step: prompts and styles saved from any
// project, to search and to put into this batch. It only shows and reports; the
// stage owns the batch and the rules, so inserting, replacing and applying a style
// are the stage's to do.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { PromptsPane, StylesPane } from "../../shared/prompt_panes.js";
import { Drawer } from "../../ui/drawer.js";
import { TabPanel, Tabs, usePanelId } from "../../ui/tabs.js";
import { t } from "../../lib/i18n.js";

type PromptsPaneProps = Parameters<typeof PromptsPane>[0];
type StylesPaneProps = Parameters<typeof StylesPane>[0];

// `replaceable` is true while exactly one prompt is open for editing: the one
// "replace" would swap.
type PromptLibraryProps = {
  count: number;
  revision: number;
  styles: StylesPaneProps["styles"];
  rules: StylesPaneProps["rules"];
  hasPrompts: boolean;
  replaceable: boolean;
  onInsert: PromptsPaneProps["onInsert"];
  onReplace: PromptsPaneProps["onReplace"];
  onRemove: PromptsPaneProps["onRemove"];
  onUntag: PromptsPaneProps["onUntag"];
  onSaveStyle: StylesPaneProps["onSave"];
  onAddToRules: StylesPaneProps["onAddToRules"];
  onAppendToAll: StylesPaneProps["onAppendToAll"];
  onRemoveStyle: StylesPaneProps["onRemove"];
  onClose: () => void;
};

const counted = (words: string, n: number): JSX.Element => <>{words} <span class="mono">{n}</span></>;

export function PromptLibrary({
  count, revision, styles, rules, hasPrompts, replaceable,
  onInsert, onReplace, onRemove, onUntag, onSaveStyle, onAddToRules, onAppendToAll, onRemoveStyle, onClose,
}: PromptLibraryProps): JSX.Element {
  const [tab, setTab] = useState("prompts");
  const panel = usePanelId();
  return <Drawer className="plib" label={t("saved prompts")} title={t("saved prompts")} scrim onClose={onClose}
    hint={t("prompts and styles saved in this game")}>
    <Tabs label={t("prompts or styles")} value={tab} onChange={setTab} panel={panel}
      tabs={[["prompts", counted(t("prompts"), count)], ["styles", counted(t("styles"), styles.length)]]} />
    <TabPanel panel={panel} value={tab}>{tab === "prompts"
      ? <PromptsPane revision={revision} prefKey="prompts_drawer.query" replaceable={replaceable} onInsert={onInsert}
          onReplace={onReplace} onRemove={onRemove} onUntag={onUntag} />
      : <StylesPane styles={styles} rules={rules} hasPrompts={hasPrompts} onSave={onSaveStyle}
          onAddToRules={onAddToRules} onAppendToAll={onAppendToAll} onRemove={onRemoveStyle} />}</TabPanel>
  </Drawer>;
}
