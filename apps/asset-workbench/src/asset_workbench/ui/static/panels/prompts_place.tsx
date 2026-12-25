// The prompts place: the open game's saved prompts, and its styles. It has no batch to put a
// prompt into, so the list is the drawer on the prompts step without its insert and replace.
// Each game keeps its own list; "copy from another game…" brings prompts over (canvas
// 2026-10-24, S3).

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import { useBanner } from "../ui/banner.js";
import { Segmented } from "../ui/toggles.js";
import { StylesPane } from "../shared/prompt_panes.js";
import { onStyleSaved } from "../shared/save_style.js";
import { CopyFromGame, CopyFromGameButton } from "../shared/copy_from_game.js";
import { PromptsBrowser } from "./prompts_browser.js";
import * as api from "../lib/api.js";
import { PageHead } from "../ui/page_head.js";
import { t } from "../lib/i18n.js";
import { usePlaceStatus } from "../lib/place_status.js";

type Style = Answer<"listStyles">["styles"][number];

// How many prompts the library holds (whatever the search shows), a revision that goes up
// whenever it changed so the pane asks again, and the styles.
function usePromptLibrary() {
  const showBanner = useBanner();
  const [total, setTotal] = useState(0);
  const [revision, setRevision] = useState(0);
  const [styles, setStyles] = useState<Style[]>([]);
  const loadSaved = () => {
    setRevision((count) => count + 1);
    return api.promptLibrary.search("", { limit: 1 }).then((answer) => setTotal(answer.total)).catch((e) => showBanner.error(e));
  };
  const loadStyles = () =>
    api.promptLibrary.styles().then((answer) => setStyles(answer.styles)).catch((e) => showBanner.error(e));
  const removeStyle = (style: Style) =>
    api.promptLibrary.removeStyle(style.id).then(loadStyles).catch((e) => showBanner.error(e));
  useEffect(() => {
    loadSaved();
    loadStyles();
    return onStyleSaved(loadStyles);
  }, []);
  return { total, revision, styles, loadSaved, removeStyle };
}

type PromptsPlaceProps = { game: string | null };

export function PromptsPlace({ game }: PromptsPlaceProps): JSX.Element {
  const [tab, setTab] = useState("prompts");
  const [isCopying, setCopying] = useState(false);
  const { total, revision, styles, loadSaved, removeStyle } = usePromptLibrary();
  usePlaceStatus([t("{n} saved", { n: total })]);
  return (
    <section class="plib-page" aria-label={t("saved prompts")}>
      <PageHead title={t("prompts")} count={t("{n} saved", { n: total })} hint={game ? t("saved in {game}", { game }) : t("saved in this game")}>
        <Segmented label={t("what to show")} value={tab} onChange={setTab}
          options={[["prompts", t("prompts")], ["styles", t("styles {n}", { n: styles.length })]]} />
        <CopyFromGameButton onOpen={() => setCopying(true)} />
      </PageHead>
      {tab === "prompts"
        ? <PromptsBrowser revision={revision} onChanged={loadSaved} />
        : <div class="plib-narrow"><StylesPane styles={styles} onRemove={removeStyle} /></div>}
      {isCopying && <CopyFromGame kind="prompts" onCopied={loadSaved} onClose={() => setCopying(false)} />}
    </section>
  );
}
