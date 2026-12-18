// What a picture's page reads and does (picture_page.tsx): the picture with its edits and sides
// (GET /assets/picture/{id}/page.json), read again as the assets change; the sides drafted; and
// what a side can be given: renders, a take chosen, another side flipped.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import { useBanner } from "../../ui/banner.js";
import type { ToastWhat } from "../../ui/banner.js";
import * as api from "../../lib/api.js";
import { t } from "../../lib/i18n.js";
import { useAnswer } from "../../lib/hooks.js";
import { useProgress } from "../../state/progress.js";
import { useAction } from "../../ui/action.js";
import { knobsBody } from "../../shared/edit_knobs.js";
import type { EditForm } from "../../shared/edit_pictures.js";
import { cameraOf, useGameView } from "../../shared/game_view.js";
import { sideText, viewBody } from "../../shared/rotate_model.js";
import { hereIn, pictureSource } from "./assets_model.js";
import type { Entry } from "./assets_model.js";
import { forgetAsk, noteAsk, useBeside } from "./beside.js";
import type { Coming } from "./beside.js";
import { NO_DRAFT, askedOf, mirrorOf } from "./picture_sides_model.js";
import type { PicturePageData, SideId, SidesDraft } from "./picture_sides_model.js";
import { useRendersLanded } from "./use_assets_list.js";
import type { AssetsList } from "./use_assets_list.js";

export type PicturePage = { item: Entry; data: PicturePageData | null; coming: Coming[]; reload: () => void };

// What a picture's page takes from the place it is opened in: which renders are the open
// project's, where a failure is said, a count that moves as the assets change, and what is coming.
export type PictureHost = Pick<AssetsList, "isHere" | "fail" | "revision" | "coming">;

// The host of a page opened outside assets (a character's moves): read again as renders land.
export function usePictureHost(folder: string | null): PictureHost {
  const showBanner = useBanner();
  const [revision, setRevision] = useState(0);
  useRendersLanded(() => setRevision((n) => n + 1));
  const { coming } = useBeside();
  return { isHere: hereIn(folder), fail: (e: unknown) => showBanner.error(e as ToastWhat), revision, coming };
}

// Null data until the picture's own answer has come; `isRead` false asks nothing (a clip, a track).
// `onRead` hears the picture as read again (the viewer shows its new marks).
export function usePicturePage(host: PictureHost, item: Entry, isRead: boolean, onRead?: (picture: Entry) => void): PicturePage {
  const [answer, , reload] = useAnswer(() => (isRead ? api.assets.page(item.id) : null), [item.id, isRead, host.revision], { onError: host.fail });
  const data = answer && answer.picture.id === item.id ? answer : null;
  useEffect(() => { if (data && onRead) onRead(data.picture); }, [data]);
  return { item, data, coming: host.coming.filter((one) => one.source === item.id), reload };
}

// The sides drafted for each picture, while the page is open.
const drafts = new Map<string, SidesDraft>();

export function useSidesDraft(id: string): [SidesDraft, (change: (now: SidesDraft) => SidesDraft) => void] {
  const [draft, setDraft] = useState<SidesDraft>(() => drafts.get(id) ?? NO_DRAFT);
  const change = (next: (now: SidesDraft) => SidesDraft) => setDraft((now) => { const made = next(now); drafts.set(id, made); return made; });
  return [draft, change];
}

// Puts each side asked on the line as an edit of its own, waiting in its place on the grid.
export function useAskSides(host: PictureHost, item: Entry, form: EditForm, draft: SidesDraft) {
  const track = useProgress();
  const action = useAction();
  const camera = cameraOf(useGameView());
  const isSet = !!form.edits?.some((one) => one.ref === form.workflow);
  const asked = (ids: ReadonlyArray<SideId>) => (isSet ? askedOf(draft, ids, camera) : []);
  const ask = (ids: ReadonlyArray<SideId>) => action.run(async () => {
    const source = pictureSource(item, host.isHere(item));
    const image = source.render ?? (await api.generate.keepSource({ library_id: source.library })).id;
    const knobs = { workflow: form.workflow, seeds: form.each, fromSeed: form.fromSeed, isEnhanced: form.isEnhanced, skipEnhancer: form.skipEnhancer, snap: form.snap, edit: knobsBody(form.knobs) };
    for (const side of asked(ids)) {
      let onLine = "";
      track(t("{name} · {side} view", { name: source.name, side: sideText(side.id) }), null, {
        render: { kind: "edit", body: viewBody(source, image, side, knobs, null) }, stage: "assets",
        onId: (id) => { onLine = id; noteAsk({ id, sources: [item.id], total: form.each, side: side.id }); },
      }).catch((error) => { forgetAsk(onLine); if (!(error as { cancelled?: boolean }).cancelled) host.fail(error); });
    }
  });
  return { asked, ask, isBusy: action.busy };
}

// The take of a side chosen, the side the picture faces said, and a side made by flipping its
// opposite; `onFlipped` hears a new picture kept (the place reads its list again).
export function useSideActs(page: PicturePage, onFlipped: () => void) {
  const action = useAction();
  const { item, data } = page;
  const choose = (side: SideId, take: string | null) => action.run(() => api.assets.chooseSide({ library_id: item.id, side: side as BodyOf<"choosePictureSide">["side"], take }), { onDone: page.reload });
  const flip = (side: SideId) => {
    const other = data && mirrorOf(data, side);
    if (!other) return;
    action.run(async () => {
      const made = await api.assets.turn({ library_id: other.id, steps: [{ op: "flip_x", x: 0, y: 0, w: 0, h: 0 }], keep: "new" });
      await api.assets.chooseSide({ library_id: item.id, side: side as BodyOf<"choosePictureSide">["side"], take: made.id });
    }, { onDone: onFlipped });
  };
  return { choose, flip, isBusy: action.busy };
}

export type SideActs = ReturnType<typeof useSideActs>;
export type AskSides = ReturnType<typeof useAskSides>;
