// "Add to the catalog…" (catalog canvas 2026-10-28, C4): pictures chosen in the gallery, the library
// or on the board become a character, an asset of a type or a background. One dialog laid out as
// settings is: the kinds in a side list on the left (a search at its top, a head per group), the
// kind's form beside it, the pictures in it as make character had them. Describe reads the portrait
// and says which kind it looks like; the list marks that kind and moves to it until one is picked by
// hand. A character links every picture (one the portrait, the rest its references); an asset or a
// background links one, its source, so the others are left. Renders and board pictures are kept in
// the library first (one already kept there is reused), so what is made outlives them. Closed before
// it is made, all of it stays with the pictures (`makeDrafts`), and what describe answers meanwhile
// lands there too.
//
// What it works out is make_model.ts's; the form's parts are make_parts.tsx's.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { t, tn } from "../lib/i18n.js";
import { createDrafts, useDraft } from "../lib/unsaved.js";
import type { HeldDraft } from "../lib/unsaved.js";
import { tabPanel, usePanelId } from "../ui/tabs.js";
import { useAction } from "../ui/action.js";
import { useBanner } from "../ui/banner.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogError } from "../ui/dialog_error.js";
import { DialogFoot } from "../ui/dialog_foot.js";
import { useAnswer } from "../lib/hooks.js";
import { useProgress } from "../state/progress.js";
import { MatchField, useMatchCheck } from "./handoff_match.js";
import { describeBody, describedText, kindsOf, picturesBody, readKind, sizeBody } from "./make_model.js";
import type { KindGroup, MakePicture } from "./make_model.js";
import { KindNav, KindHead, LookField, MakeTop, PicturesField } from "./make_parts.js";

export { fromLibrary, fromRenders } from "./make_model.js";

// The words of the form: the name, a character's role, the look or notes, an asset's size and
// priority, a background's area and whether it tiles.
type MakeFields = {
  name: string; role: string; words: string; size: { w: string; h: string }; priority: string; area: string; areaName: string; isTileable: boolean;
};
// All that is set up for the pictures: the fields, the kind picked by hand and the one describe
// named (null: none), the pictures left out and the one that is the portrait (their ids), and
// whether the portrait is being described.
type MakeDraft = MakeFields & { kind: string | null; suggested: string | null; left: string[]; portrait: string; isDescribing: boolean };
const makeDrafts = createDrafts<MakeDraft>({ asks: (kept) => !!(kept.name || kept.words || kept.areaName) });
type Held = HeldDraft<MakeDraft>;

// The draft of these pictures, over what the form starts with; a background's area is the
// catalog's first (also for one kept that is gone since), once the catalog is read.
function useMakeDraft({ pictures, name = "", words = "" }: MakeDialogProps, catalog: Answer<"getCatalog"> | null): Held {
  const area = catalog ? catalog.areas[0]?.id || "new" : "";
  const held = useDraft(makeDrafts, pictures.map((picture) => picture.id).join("+"), {
    name, words, role: "other", size: { w: "", h: "" }, priority: "must", area, areaName: "", isTileable: false,
    kind: null, suggested: null, left: [], portrait: pictures[0].id, isDescribing: false,
  });
  const isAreaGone = !!catalog && held.draft.area !== "new" && !catalog.areas.some((one) => one.id === held.draft.area);
  return isAreaGone ? { ...held, draft: { ...held.draft, area } } : held;
}

// The kind chosen in the side list, the one describe suggested, and the search over the list. While
// the catalog is read only a character is offered, and the list says the rest are on their way.
function useKindChoice({ draft, set }: Held, catalog: Answer<"getCatalog"> | null, isLoading: boolean, firstKind: string) {
  const [query, setQuery] = useState("");
  const kinds = isLoading ? kindsOf(null).slice(0, 1) : kindsOf(catalog);
  // Describe moves the list to the kind it named, until one is picked by hand.
  const kind = draft.kind ?? draft.suggested ?? firstKind;
  const picked = kinds.find((one) => one.id === kind) || kinds[0];
  return { kinds, picked, group: picked.group, choose: (id: string) => set({ kind: id }), suggested: draft.suggested, query, setQuery, isLoading };
}

// The pictures still in, and the one that is the portrait (an asset's or a background's source).
function chosenPictures({ draft, set }: Held, pictures: MakePicture[]) {
  const chosen = pictures.filter((picture) => !draft.left.includes(picture.id));
  const leave = (id: string) => {
    const rest = chosen.filter((picture) => picture.id !== id);
    set({ left: [...draft.left, id], ...(id === draft.portrait ? { portrait: rest[0].id } : {}) });
  };
  return { chosen, setPortrait: (portrait: string) => set({ portrait }), leave, portraitOf: chosen.find((picture) => picture.id === draft.portrait) || chosen[0] };
}

const fieldsOf = ({ draft, set }: Held) => ({
  ...draft,
  setName: (name: string) => set({ name }), setRole: (role: string) => set({ role }), setWords: (words: string) => set({ words }),
  setSize: (change: Partial<MakeFields["size"]>) => set((now) => ({ size: { ...now.size, ...change } })), setPriority: (priority: string) => set({ priority }),
  setArea: (area: string) => set({ area }), setAreaName: (areaName: string) => set({ areaName }), setTileable: (isTileable: boolean) => set({ isTileable }),
});

type UseDescribeOptions = { held: Held; portrait: MakePicture; kinds: ReturnType<typeof kindsOf>; workflow: string | null };

// Describe the portrait: its look into the words, and the kind it named into the side list. It
// goes on when the dialog is closed, and its answer is in the draft by the next time.
function useDescribe({ held: { draft, set }, portrait, kinds, workflow }: UseDescribeOptions) {
  const showBanner = useBanner();
  const track = useProgress();
  const describe = () => {
    set({ isDescribing: true });
    const body = describeBody(portrait, kinds, workflow || null);
    track(t("describing the portrait"), (progressId) => api.describe.run(body, progressId), { stage: "describe-character" })
      .then((answer) => {
        if ("cancelled" in answer && answer.cancelled) return;
        const read = readKind(describedText(answer as { items?: { text?: string }[]; raw?: unknown }), kinds);
        set({ words: read.look, suggested: read.kind });
      })
      .catch((error: Error & { cancelled?: boolean }) => { if (!error.cancelled) showBanner.error(error); })
      .finally(() => set({ isDescribing: false }));
  };
  return { isDescribing: draft.isDescribing, describe };
}

type MakeDialogProps = {
  pictures: MakePicture[];
  kind?: string;
  name?: string;
  words?: string;
  extra?: { character?: Record<string, unknown> } | null;
  onClose: () => void;
  onMade: (made: { kind: KindGroup; id: string; name: string }) => void;
};

// Everything the dialog holds, and the make.
function useMakeDialog(props: MakeDialogProps) {
  const { kind: firstKind = "character", extra = null, onMade } = props;
  const [pictures] = useState(props.pictures); // the ones it was opened on, whatever the board does meanwhile
  const showBanner = useBanner();
  const read = useAnswer(() => api.catalog.read(), [], { onError: (error) => showBanner.error(error) });
  const catalog = read.answer;
  const held = useMakeDraft({ ...props, pictures }, catalog);
  const kind = useKindChoice(held, catalog, read.loading, firstKind);
  const pictured = chosenPictures(held, pictures);
  const fields = fieldsOf(held);
  const action = useAction({ inline: true });
  const renders = pictured.chosen.filter((picture) => picture.kind === "render");
  const isAllRenders = renders.length === pictured.chosen.length;
  const match = useMatchCheck(isAllRenders ? renders.map((picture) => picture.ref) : []);
  const describing = useDescribe({ held, portrait: pictured.portraitOf, kinds: kind.kinds, workflow: match.pick.workflow });
  const cleanName = fields.name.trim();
  const isNewArea = kind.group === "background" && fields.area === "new";
  const why = !cleanName ? t("name it first") : isNewArea && !fields.areaName.trim() ? t("name the new area") : "";
  const submit = () => {
    const pics = picturesBody(pictured.chosen, pictured.portraitOf);
    const made = (saved: { id: string }) => { held.forget(); onMade({ kind: kind.group, id: saved.id, name: cleanName }); };
    if (kind.group === "character") {
      const body = { name: cleanName, role: fields.role, description: fields.words.trim(), ...pics, ...(extra?.character || {}) };
      return action.run(() => api.catalog.characters.fromImages(body as BodyOf<"characterFromImages">), { onDone: made });
    }
    const common = { name: cleanName, priority: fields.priority as "must", notes: fields.words.trim(), ...sizeBody(fields.size), ...pics };
    if (kind.group === "asset") return action.run(() => api.catalog.assets.fromImages({ ...common, type_id: kind.picked.typeId }), { onDone: made });
    return action.run(() => api.catalog.backgrounds.fromImages({ ...common, type: kind.picked.layer as BodyOf<"backgroundFromImages">["type"],
      tileable: fields.isTileable, ...(isNewArea ? { area_name: fields.areaName.trim() } : { area_id: fields.area }) }), { onDone: made });
  };
  return { catalog, kind, pictured, fields, ...action, match, ...describing, isNewArea, why, submit, showsMatch: kind.group === "character" && isAllRenders };
}

export type MakeState = ReturnType<typeof useMakeDialog>;

// `pictures` (make_model.ts), `kind` the one picked first, `name` and `words` what the name and the
// look start with (the board's group and notes), `extra.character` more of a character's body (the
// board it is made on); `onMade({kind, id, name})`.
export function MakeDialog(props: MakeDialogProps): JSX.Element {
  const { onClose } = props;
  const make = useMakeDialog(props);
  const panel = usePanelId();
  const { kind, pictured, busy, problem, why, catalog } = make;
  const yes = kind.group === "character" ? t("make character") : t("add {kind}", { kind: kind.picked.name.toLowerCase() });
  return (
    <Dialog size="chooser" label={t("add to the catalog")} className="settings make-dialog" locked={busy} onClose={onClose}>
      <DialogHeader title={tn(pictured.chosen.length, "add to the catalog from {n} image", "add to the catalog from {n} images")} onClose={onClose} />
      <div class="settings-main">
        <KindNav kind={kind} panel={panel} />
        <div class="settings-page make-page" {...tabPanel(panel, kind.picked.id)}>
          <KindHead kind={kind} />
          <MakeTop make={make} />
          <LookField make={make} />
          <PicturesField make={make} />
          {make.showsMatch && <MatchField match={make.match} hint={t("says whether they all show the same character")} />}
          <DialogError error={problem} />
        </div>
      </div>
      <DialogFoot outcome={pictured.chosen.some((picture) => picture.kind !== "library") ? t("the pictures kept in assets, what is made linked to them") : t("what is made linked to these kept pictures")}
        onCancel={onClose} commit={yes} onCommit={make.submit} title={why} disabled={make.isDescribing || !!why || !catalog} busy={busy} busyLabel={t("adding…")} />
    </Dialog>
  );
}
