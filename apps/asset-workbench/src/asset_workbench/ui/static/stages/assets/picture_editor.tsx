// The edit page of one picture (TODO canvas 2026-11-16 (2), EA), at #/assets?edit=<id>: the
// frame editor (stages/build/edit, in its `single` mode) on one picture of the assets. The server
// makes the picture a working set of one frame and opens it; leaving the page drops that set and
// opens the one that was open before. The editor's foot keeps the picture as a new asset or in
// its place (`POST /assets/picture/edit/keep`), then the page goes back to the assets.

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { errorText, t } from "../../lib/i18n.js";
import { dropHashParam } from "../../lib/route.js";
import { useBanner } from "../../ui/banner.js";
import { EmptyState, Loading } from "../../ui/empty.js";
import { IconArrowLeft, IconImage } from "../../ui/icons.js";
import { loadPage, sendOverwrite } from "../build/build_host.js";
import type { Page } from "../build/build_host.js";
import type { SinglePicture } from "../build/edit/single.js";
import type { TurnStep } from "../../shared/turn_model.js";

type Opened = Answer<"openPictureEditor">;
type Ready = { opened: Opened; stage: { input: string; revision: string } };

// Back to where it was opened from: the editor's address is dropped (a step back when opening it
// pushed one), so the place shows what it showed, the viewer too.
export const leaveEditor = (): void => { dropHashParam("edit"); };

// The working set for the picture, opened as the page mounts and dropped as it leaves.
function useWorkingSet(id: string): { ready: Ready | null; failed: string | null } {
  const [ready, setReady] = useState<Ready | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  useEffect(() => {
    let opened: Opened | null = null;
    let isGone = false;
    const close = (held: Opened) => { api.assets.closeEditor(held.set, held.back).catch(() => {}); };
    sendOverwrite(true);
    api.assets.openEditor(id)
      .then(async (answer) => {
        // Left while it opened: the cleanup found nothing to close, so close it now.
        if (isGone) { close(answer); return; }
        opened = answer;
        const state = await api.build.state();
        const stage = state.stages ? state.stages.edit : null;
        if (isGone) return;
        if (!stage) { setFailed(t("the picture has no frame to edit")); return; }
        setReady({ opened: answer, stage: { input: String(stage.input), revision: String(stage.revision) } });
      })
      .catch((error: Error) => { if (!isGone) setFailed(errorText(error)); });
    return () => {
      isGone = true;
      sendOverwrite(false);
      if (opened) close(opened);
    };
  }, [id]);
  return { ready, failed };
}

// The edit step's page, loaded once; a load that fails is said, and the page says it could not open.
function useEditPage(): { page: Page | null; failed: string | null } {
  const showBanner = useBanner();
  const [page, setPage] = useState<Page | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  useEffect(() => {
    loadPage("edit").then((loaded) => setPage(() => loaded))
      .catch((error: Error) => { showBanner.error(error); setFailed(errorText(error)); });
  }, []);
  return { page, failed };
}

function singleOf(id: string, opened: Opened, showBanner: ReturnType<typeof useBanner>): SinglePicture {
  const onKeep = async (how: "new" | "replace", crop: TurnStep | null): Promise<boolean> => {
    try {
      const box = crop ? { op: "crop" as const, x: crop.x || 0, y: crop.y || 0, w: crop.w || 0, h: crop.h || 0 } : null;
      await api.assets.keepEdit({ library_id: id, set: opened.set, keep: how, crop: box });
      showBanner.done(how === "new" ? t("kept as a new asset") : t("replaced; the picture it showed waits in dropped"));
      leaveEditor();
      return true;
    } catch (error) {
      showBanner.error(error as Error);
      return false;
    }
  };
  return { label: opened.label, replaceWhy: opened.kept ? null : t("only a kept asset is replaced; keep it first, or save as a new asset"), onKeep };
}

export function PictureEditor({ id }: { id: string }): JSX.Element {
  const showBanner = useBanner();
  const working = useWorkingSet(id);
  const { ready } = working;
  const edit = useEditPage();
  const Editor = edit.page;
  const failed = working.failed || edit.failed;
  const title = ready ? t("edit {name}", { name: ready.opened.label }) : t("edit…");
  return (
    <div class="stage picture-edit">
      <div class="picture-edit-head">
        <button type="button" class="btn text small" onClick={leaveEditor}><IconArrowLeft size="sm" /> {t("back to the assets")}</button>
        <h2 class="picture-edit-title">{title}</h2>
      </div>
      {failed ? <EmptyState icon={IconImage} title={t("the picture could not be opened")}>{failed}</EmptyState>
        : !ready || !Editor ? <Loading>{t("opening the picture…")}</Loading>
          : <div class="project build-scope"><Editor key={ready.opened.set} stage={ready.stage} single={singleOf(id, ready.opened, showBanner)} /></div>}
    </div>
  );
}
